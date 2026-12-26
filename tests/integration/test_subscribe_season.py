"""以作品訂閱、分不出是哪一季時先問人，不自己挑番組。

TMDB 一部作品一個條目，Mikan 多半每季一頁。用首播日比對會挑到第一季，按下確認就把舊集送進下載，
送出的收不回。兩種形狀都要問：TMDB 也分季的（《黑色五葉草》），與 TMDB 把後面幾季併成一季、只有
Mikan 分頁的（《葬送的芙莉蓮》）。
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from berth.adapters.http import ServiceUnavailableError
from berth.adapters.rss import acgrip, mikan, nyaa
from berth.adapters.torrent import TorrentSource
from berth.domain import (
    Actor,
    ActorKind,
    FeedItemStatus,
    FeedKind,
    MediaKind,
    MediaSnapshot,
    PrimeMode,
    ProposalRowOutcome,
    ProposalStatus,
    RssRefusal,
    SeasonSnapshot,
    label_of,
)
from berth.models import Job, Media, Proposal, Route, RssItem, User
from berth.models.types import utcnow
from berth.parser.bangumi import names
from berth.services import proposals, subscriptions
from berth.services import rss as rss_service
from berth.services.bangumi import MAX_BANGUMI_PAGES
from berth.services.proposals import ProposalView, SubgroupAsk, SubgroupOption
from berth.services.registry import commands
from berth.services.rss import RssRejectedError
from berth.services.subscriptions import KeywordSubscription, Subscription
from tests.conftest import FIXTURES
from tests.integration.factories import FakeClientFactory
from tests.integration.test_executor import Loops
from tests.integration.test_proposal_subgroups import admin
from tests.integration.test_rss import KIMI_ID, NOW
from tests.integration.test_rss_screen import mikan_feed
from tests.integration.test_rss_screen import release as synthetic
from tests.integration.test_rss_subscribe import ACGRIP_FEED, TERM, feeds, skipper
from tests.integration.test_rss_subscribe_work import (
    MIKAN,
    frieren,
    keyword_feed,
    kimi_setup,
    page,
    search_results,
    with_snapshot,
)

pytestmark = pytest.mark.asyncio

ANI = (583, "ANi")
LOLI = (370, "LoliHouse")


def clover() -> MediaSnapshot:
    """《黑色五葉草》：TMDB 一個條目、兩季，加上不算數的特別篇。"""
    first = date(2017, 10, 3)
    return MediaSnapshot(
        tmdb_id=73223,
        kind=MediaKind.TV,
        title="黑色五葉草",
        title_en="Black Clover",
        title_original="ブラッククローバー",
        titles=("黑色五叶草",),
        year=first.year,
        first_air_date=first,
        seasons=(
            SeasonSnapshot(season_number=0, name="Specials"),
            SeasonSnapshot(season_number=1, name="Season 1", air_date=first),
            SeasonSnapshot(season_number=2, name="Season 2", air_date=date(2026, 10, 4)),
        ),
    )


def one_season(snapshot: MediaSnapshot) -> MediaSnapshot:
    """只有第一季與特別篇：TMDB 上不算「不只一季」。"""
    return snapshot.model_copy(
        update={"seasons": tuple(one for one in snapshot.seasons if one.season_number < 2)}
    )


def searched(factory: FakeClientFactory, snapshot: MediaSnapshot, *hits: tuple[int, str]) -> None:
    for term in names(snapshot):
        factory.rss_.pages[mikan.search_url(term)] = search_results(*hits)


def clover_pages(factory: FakeClientFactory) -> None:
    searched(factory, clover(), (1433, "黑色五叶草"), (3999, "黑色五叶草 第二季"))
    factory.rss_.pages[mikan.bangumi_url(1433)] = page(
        "黑色五叶草", "10/3/2017", (ANI, LOLI), releases=100
    )
    factory.rss_.pages[mikan.bangumi_url(3999)] = page(
        "黑色五叶草 第二季", "10/4/2026", (ANI,), releases=3
    )
    for bangumi_id, episodes in ((1433, 5), (3999, 3)):
        factory.rss_.pages[mikan.bangumi_feed_url(bangumi_id, 583)] = mikan_feed(
            [synthetic(583, f"ANi {bangumi_id}", f"{one:02d}") for one in range(1, episodes + 1)]
        )


def frieren_pages(factory: FakeClientFactory) -> None:
    searched(factory, frieren(), (3141, "葬送的芙莉莲"), (3821, "葬送的芙莉莲 第二季"))
    factory.rss_.pages[mikan.bangumi_url(3141)] = page("葬送的芙莉莲", "9/29/2023", (ANI, LOLI))
    factory.rss_.pages[mikan.bangumi_url(3821)] = page("葬送的芙莉莲 第二季", "1/16/2026", (LOLI,))


def eighty_six() -> MediaSnapshot:
    """《86－不存在的戰區－》：TMDB 一季 23 集，Mikan 拆成兩頁，後一頁叫「第2部分」。"""
    first = date(2021, 4, 11)
    return MediaSnapshot(
        tmdb_id=100565,
        kind=MediaKind.TV,
        title="86－不存在的戰區－",
        title_en="86 EIGHTY-SIX",
        title_original="８６―エイティシックス―",
        title_zh_cn="86-不存在的战区-",
        titles=("86-不存在的地域-", "86", "Eighty Six"),
        year=first.year,
        first_air_date=first,
        seasons=(SeasonSnapshot(season_number=1, name="Season 1", air_date=first),),
    )


def eighty_six_pages(factory: FakeClientFactory) -> None:
    """真站錄下來的：簡體名那一次搜尋是空的，繁體名才搜得到兩頁。"""
    for term in names(eighty_six()):
        factory.rss_.pages[mikan.search_url(term)] = (MIKAN / "home-search.none.html").read_bytes()
    factory.rss_.pages[mikan.search_url("86－不存在的戰區－")] = (
        MIKAN / "home-search.86.html"
    ).read_bytes()
    for bangumi_id in (2456, 2586):
        factory.rss_.pages[mikan.bangumi_url(bangumi_id)] = (
            MIKAN / f"home-bangumi.{bangumi_id}.html"
        ).read_bytes()


async def order(
    session: AsyncSession, factory: FakeClientFactory, route: Route, **given: Any
) -> object:
    """直接叫命令，不經卡片。"""
    return await subscriptions.subscribe(
        session,
        factory,
        **{
            "media_id": KIMI_ID,
            "subgroup": "ANi",
            "route_id": route.id,
            "user_id": 1,
            "actor": label_of(1),
            "now": NOW,
            **given,
        },
    )


async def nothing_sent(session: AsyncSession) -> bool:
    return await feeds(session) == [] and await session.scalar(select(Job.hash)) is None


class TestWhichSeasonIsAsked:
    async def test_a_page_per_season_lists_every_page_newest_first(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        media, _, factory = await with_snapshot(session, roots, clover())
        clover_pages(factory)

        offers = await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert [(one.id, one.title, one.premiere) for one in offers.bangumi] == [
            (3999, "黑色五叶草 第二季", date(2026, 10, 4)),
            (1433, "黑色五叶草", date(2017, 10, 3)),
        ]
        assert [(one.bangumi_id, one.name) for one in offers.offers] == [
            (3999, "ANi"),
            (1433, "ANi"),
            (1433, "LoliHouse"),
        ]

    async def test_one_tmdb_season_split_over_two_pages_is_asked(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        media, _, factory = await with_snapshot(session, roots, frieren())
        frieren_pages(factory)

        offers = await subscriptions.subscription_offers(session, factory, media.id, "LoliHouse")

        assert [one.id for one in offers.bangumi] == [3821, 3141]

    async def test_several_tmdb_seasons_with_one_page_are_still_asked(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """只剩一頁不代表就是要的那一季。"""
        media, _, factory = await with_snapshot(session, roots, clover())
        clover_pages(factory)
        searched(factory, clover(), (1433, "黑色五叶草"))

        offers = await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert [one.id for one in offers.bangumi] == [1433]

    async def test_one_season_and_one_page_asks_nothing(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """特別篇不算一季。"""
        media, _, factory = await with_snapshot(session, roots, one_season(clover()))
        clover_pages(factory)
        searched(factory, clover(), (1433, "黑色五叶草"))

        offers = await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert offers.bangumi == ()
        assert [(one.bangumi_id, one.name) for one in offers.offers] == [
            (1433, "ANi"),
            (1433, "LoliHouse"),
        ]

    async def test_a_page_that_cannot_be_read_is_not_left_out(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """站上真的有：搜尋列著第一季、它的番組頁 404。少列一頁，剩下的看起來就像唯一的答案。"""
        media, _, factory = await with_snapshot(session, roots, frieren())
        frieren_pages(factory)
        factory.rss_.pages.pop(mikan.bangumi_url(3141))

        offers = await subscriptions.subscription_offers(session, factory, media.id, "LoliHouse")

        assert [(one.id, one.title, one.readable) for one in offers.bangumi] == [
            (3821, "葬送的芙莉莲 第二季", True),
            (3141, "葬送的芙莉莲", False),
        ]
        assert {one.bangumi_id for one in offers.offers} == {3821}

    async def test_no_page_that_can_be_read_is_unreachable(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        media, _, factory = await with_snapshot(session, roots, frieren())
        frieren_pages(factory)
        for bangumi_id in (3141, 3821):
            factory.rss_.pages.pop(mikan.bangumi_url(bangumi_id))

        with pytest.raises(RssRejectedError) as refused:
            await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert refused.value.reason is RssRefusal.FEED_UNREACHABLE

    async def test_a_failed_search_may_have_hidden_a_page_so_it_asks(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        media, _, factory = await with_snapshot(session, roots, one_season(clover()))
        clover_pages(factory)
        searched(factory, clover(), (1433, "黑色五叶草"))
        factory.rss_.pages.pop(mikan.search_url("Black Clover"))

        offers = await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert [one.id for one in offers.bangumi] == [1433]

    async def test_a_page_named_after_the_work_with_more_behind_it_is_asked(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """「第2部分」不是認得的季名：名字以作品名開頭、後面還有字就當成可能的另一頁。"""
        media, _, factory = await with_snapshot(session, roots, eighty_six())
        eighty_six_pages(factory)

        offers = await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert [(one.id, one.title, one.premiere) for one in offers.bangumi] == [
            (2586, "86 -不存在的战区- 第2部分", date(2021, 10, 2)),
            (2456, "86 -不存在的战区-", date(2021, 4, 10)),
        ]
        assert offers.unlisted == ()

    async def test_a_short_name_reads_a_bounded_number_of_pages_and_names_the_rest(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """「86」會帶出不相干的番組：先讀名字最像的，讀不完的也說出來。"""
        media, _, factory = await with_snapshot(session, roots, eighty_six())
        eighty_six_pages(factory)
        others = [(9000 + one, f"86 号房 {one}") for one in range(MAX_BANGUMI_PAGES)]
        factory.rss_.pages[mikan.search_url("86-不存在的战区-")] = search_results(
            *others, (9999, "860 万年后")
        )
        for bangumi_id, title in others:
            factory.rss_.pages[mikan.bangumi_url(bangumi_id)] = page(title, "1/1/2020", (ANI,))

        offers = await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        read = [url for url in factory.rss_.requested if url.startswith(mikan.bangumi_url(0)[:-1])]
        assert len(read) == MAX_BANGUMI_PAGES == len(offers.bangumi)
        assert {2456, 2586} <= {one.id for one in offers.bangumi}
        assert offers.unlisted == (*(title for _, title in others[-2:]), "860 万年后")

    async def test_only_the_second_season_on_mikan_is_asked_beside_the_keyword_sites(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """開播日對不上不代表 Mikan 上沒有這部：列出那一頁，沒有第一季可選所以也給關鍵字站。"""
        media, _, factory = await with_snapshot(session, roots, frieren())
        frieren_pages(factory)
        searched(factory, frieren(), (3821, "葬送的芙莉莲 第二季"))
        frieren_on_nyaa(factory)

        offers = await subscriptions.subscription_offers(session, factory, media.id, "LoliHouse")

        assert [one.id for one in offers.bangumi] == [3821]
        assert {one.kind for one in offers.offers} == {FeedKind.MIKAN, FeedKind.NYAA}

    @pytest.mark.parametrize("title", ["黑色五叶草 追忆篇", "黑色五叶草 第二季"])
    async def test_a_page_titled_otherwise_than_the_search_said_is_asked(
        self, session: AsyncSession, roots: dict[str, Path], title: str
    ) -> None:
        """一季、一頁、開播日也對得上，但番組頁自己的標題和搜尋頁不一樣。"""
        media, _, factory = await with_snapshot(session, roots, one_season(clover()))
        searched(factory, clover(), (1433, "黑色五叶草"))
        factory.rss_.pages[mikan.bangumi_url(1433)] = page(title, "10/3/2017", (ANI,))

        offers = await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert [one.id for one in offers.bangumi] == [1433]

    async def test_a_bangumi_answered_with_another_page_cannot_be_opened(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """回 200 的維護頁：那一季是打不開，不是「沒有字幕組」；選了它也說讀不到。"""
        media, route, factory = await with_snapshot(session, roots, frieren())
        frieren_pages(factory)
        factory.rss_.pages[mikan.bangumi_url(3141)] = b"<title>Mikan Project</title>maintenance"

        offers = await subscriptions.subscription_offers(session, factory, media.id, "LoliHouse")
        with pytest.raises(RssRejectedError) as refused:
            await order(session, factory, route, bangumi_id=3141)

        assert [(one.id, one.readable) for one in offers.bangumi] == [(3821, True), (3141, False)]
        assert refused.value.reason is RssRefusal.FEED_UNREACHABLE

    async def test_a_search_answered_with_another_page_counts_as_unread(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        media, _, factory = await with_snapshot(session, roots, one_season(clover()))
        clover_pages(factory)
        searched(factory, clover(), (1433, "黑色五叶草"))
        factory.rss_.pages[mikan.search_url("Black Clover")] = b"<title>Maintenance</title>"

        offers = await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert [one.id for one in offers.bangumi] == [1433]

    async def test_every_search_answered_with_another_page_is_unreachable(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        media, _, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())
        for term in names(clover()):
            factory.rss_.pages[mikan.search_url(term)] = b"<title>Maintenance</title>"

        with pytest.raises(RssRejectedError) as refused:
            await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert refused.value.reason is RssRefusal.FEED_UNREACHABLE

    async def test_a_premiere_that_cannot_be_checked_is_asked(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        media, _, factory = await with_snapshot(session, roots, one_season(clover()))
        clover_pages(factory)
        searched(factory, clover(), (1433, "黑色五叶草"))
        factory.rss_.pages[mikan.bangumi_url(1433)] = page("黑色五叶草", "", (ANI,))

        offers = await subscriptions.subscription_offers(session, factory, media.id, "ANi")

        assert [one.id for one in offers.bangumi] == [1433]


class TestTheCommandWithoutTheCard:
    @pytest.mark.parametrize("kind", [None, FeedKind.MIKAN])
    @pytest.mark.parametrize("which", ["clover", "frieren"])
    async def test_no_bangumi_is_refused_and_nothing_is_sent(
        self, session: AsyncSession, roots: dict[str, Path], kind: FeedKind | None, which: str
    ) -> None:
        snapshot, serve = {
            "clover": (clover(), clover_pages),
            "frieren": (frieren(), frieren_pages),
        }[which]
        _, route, factory = await with_snapshot(session, roots, snapshot)
        serve(factory)

        with pytest.raises(RssRejectedError) as refused:
            await order(session, factory, route, kind=kind)

        assert refused.value.reason is RssRefusal.BANGUMI_REQUIRED
        assert await nothing_sent(session)

    async def test_the_named_bangumi_is_the_one_subscribed(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """照 id 走：不再用名字與開播日找，搜尋頁一次都沒讀。"""
        _, route, factory = await with_snapshot(session, roots, clover())
        clover_pages(factory)

        await order(session, factory, route, bangumi_id=3999)

        (feed,) = await feeds(session)
        assert feed.url == mikan.bangumi_feed_url(3999, 583)
        assert not any(url.startswith(mikan.search_url("")) for url in factory.rss_.requested)

    async def test_a_named_bangumi_that_cannot_be_read_is_not_swapped_for_another(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        _, route, factory = await with_snapshot(session, roots, clover())
        clover_pages(factory)
        factory.rss_.pages.pop(mikan.bangumi_url(3999))

        with pytest.raises(RssRejectedError) as refused:
            await order(session, factory, route, bangumi_id=3999)

        assert refused.value.reason is RssRefusal.FEED_UNREACHABLE
        assert await nothing_sent(session)


def nyaa_only(factory: FakeClientFactory, snapshot: MediaSnapshot) -> None:
    """Mikan 沒有番組；nyaa 用作品名搜，新舊季混在一起。"""
    searched(factory, snapshot)
    factory.rss_.pages[nyaa.search_url("Black Clover")] = keyword_feed(
        [
            ("[ANi] Black Clover S2 - 01 [1080P]", "Sun, 04 Oct 2026 04:00:00"),
            ("[ANi] Black Clover - 170 [1080P]", "Tue, 30 Mar 2021 04:00:00"),
        ]
    )
    factory.rss_.pages[acgrip.search_url(names(snapshot)[0])] = keyword_feed([])
    factory.rss_.pages[acgrip.search_url(names(snapshot)[1])] = keyword_feed([])


def frieren_on_nyaa(factory: FakeClientFactory) -> None:
    """nyaa 上新舊集混在一起，acg.rip 沒有。"""
    for term in names(frieren()):
        factory.rss_.pages[acgrip.search_url(term)] = keyword_feed([])
        factory.rss_.pages[nyaa.search_url(term)] = keyword_feed([])
    factory.rss_.pages[nyaa.search_url(FRIEREN_TERM)] = keyword_feed(
        [
            ("[SubsPlease] Frieren S2 - 01 (1080p)", "Fri, 16 Jan 2026 04:00:00"),
            ("[SubsPlease] Frieren - 28 (1080p)", "Fri, 22 Mar 2024 04:00:00"),
        ]
    )


FRIEREN_TERM = names(frieren(), latin_first=True)[0]


async def statuses(session: AsyncSession) -> set[FeedItemStatus]:
    return {item.status for item in await session.scalars(select(RssItem))}


class TestTheKeywordRoute:
    """關鍵字搜的是不帶季名的作品名，第一批可能混著舊季：沒說就只追之後的，不看作品有幾季。"""

    @pytest.mark.parametrize("given", [{}, {"kind": FeedKind.NYAA, "term": "Black Clover"}])
    @pytest.mark.parametrize("seasons", ["several", "one"])
    async def test_without_a_first_round_nothing_already_out_is_sent(
        self, session: AsyncSession, roots: dict[str, Path], given: dict[str, Any], seasons: str
    ) -> None:
        """只有一季、一頁也一樣（那一頁沒有這個字幕組）。"""
        snapshot = clover() if seasons == "several" else one_season(clover())
        _, route, factory = await with_snapshot(session, roots, snapshot)
        nyaa_only(factory, snapshot)
        if seasons == "one":
            searched(factory, snapshot, (1433, "黑色五叶草"))
            factory.rss_.pages[mikan.bangumi_url(1433)] = page("黑色五叶草", "10/3/2017", (LOLI,))

        done = await order(session, factory, route, user_id=await skipper(session), **given)

        assert isinstance(done, KeywordSubscription)
        assert (done.first_batch, done.submitted) == (PrimeMode.LATER, 0)
        assert await statuses(session) == {FeedItemStatus.PASSED}
        assert await session.scalar(select(Job.hash)) is None

    async def test_saying_all_sends_what_is_out_and_says_how_many(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        _, route, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())

        done = await order(
            session,
            factory,
            route,
            user_id=await skipper(session),
            kind=FeedKind.NYAA,
            term="Black Clover",
            first_batch=PrimeMode.ALL,
        )

        assert isinstance(done, KeywordSubscription)
        assert done.first_batch is PrimeMode.ALL
        assert done.submitted == len(list(await session.scalars(select(Job)))) > 0

    async def test_a_search_that_failed_is_not_mikan_having_nothing(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """有一次讀不到、其餘沒結果：關鍵字站照列；關鍵字站也沒有時說讀不到。"""
        media, _, factory = await with_snapshot(session, roots, frieren())
        searched(factory, frieren())
        factory.rss_.pages.pop(mikan.search_url(names(frieren())[0]))
        frieren_on_nyaa(factory)

        offers = await subscriptions.subscription_offers(session, factory, media.id, "SubsPlease")
        assert {one.kind for one in offers.offers} == {FeedKind.NYAA}

        factory.rss_.pages[nyaa.search_url(FRIEREN_TERM)] = keyword_feed([])
        with pytest.raises(RssRejectedError) as refused:
            await subscriptions.subscription_offers(session, factory, media.id, "SubsPlease")
        assert refused.value.reason is RssRefusal.FEED_UNREACHABLE


WIDE = "https://nyaa.si/?page=rss&q=ANi&c=1_2&f=0"


async def wide_feed_waiting(
    session: AsyncSession, factory: FakeClientFactory, route: Route, *, primed: bool = True
) -> int:
    """一條較寬的 nyaa Feed，帶著同一部作品、同一字幕組的三集舊集，還在待綁定。"""
    each_torrent_its_own(factory)
    factory.rss_.pages[WIDE] = keyword_feed(
        [
            (f"[ANi] Black Clover - {one:03d} [1080P]", f"Tue, {one:02d} Oct 2017 04:00:00")
            for one in (3, 2, 1)
        ]
    )
    feed = await rss_service.add_feed(session, url=WIDE, tv_route_id=route.id)
    await rss_service.poll_feed(session, factory, feed.id, now=NOW)
    if primed:
        await rss_service.prime_feed(session, factory, feed.id, mode=PrimeMode.ALL, now=NOW)
    assert await statuses(session) == {FeedItemStatus.UNBOUND}
    return feed.id


def each_torrent_its_own(factory: FakeClientFactory) -> None:
    """每條下載連結是另一個 torrent（替身預設全是同一個，會被去重）。"""

    async def fetch(url: str) -> TorrentSource:
        info_hash = hashlib.sha1(url.encode()).hexdigest()
        return TorrentSource(info_hash=info_hash, magnet=f"magnet:?xt=urn:btih:{info_hash}")

    factory.torrent_.fetch = fetch  # type: ignore[method-assign]  # 只換這一個測試的替身


async def of_feed(session: AsyncSession, feed_id: int) -> set[FeedItemStatus]:
    rows = await session.scalars(select(RssItem).where(RssItem.feed_id == feed_id))
    return {row.status for row in rows}


NYAA_CLOVER = {"kind": FeedKind.NYAA, "term": "Black Clover"}


class TestAnotherFeedHoldsOldEpisodes:
    """訂閱會綁上別的 Feed 先長出、還在待綁定的同一個 RSS Series，它等著的舊集跟著有了去處。"""

    async def test_following_only_what_comes_next_skips_them_too(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        _, route, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())
        wide = await wide_feed_waiting(session, factory, route)

        done = await order(session, factory, route, user_id=await skipper(session), **NYAA_CLOVER)
        await rss_service.poll_feed(session, factory, wide, now=NOW + timedelta(hours=1))

        assert isinstance(done, KeywordSubscription)
        assert (done.submitted, done.unsent) == (0, 0)
        assert factory.qbittorrent_.added == []
        assert await of_feed(session, wide) == {FeedItemStatus.PASSED}

    async def test_a_feed_still_waiting_for_its_first_round_keeps_its_own_choice(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """那條 Feed 的第一輪還沒選：沒有東西會自己送出去，留給人在 RSS 頁選。"""
        _, route, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())
        wide = await wide_feed_waiting(session, factory, route, primed=False)

        await order(session, factory, route, user_id=await skipper(session), **NYAA_CLOVER)

        assert factory.qbittorrent_.added == []
        assert await of_feed(session, wide) == {FeedItemStatus.MATCHED}

    async def test_saying_all_sends_them_and_counts_them(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        _, route, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())
        await wide_feed_waiting(session, factory, route)

        done = await order(
            session,
            factory,
            route,
            user_id=await skipper(session),
            first_batch=PrimeMode.ALL,
            **NYAA_CLOVER,
        )

        assert isinstance(done, KeywordSubscription)
        assert (done.submitted, done.unsent) == (len(factory.qbittorrent_.added), 0)
        # 兩條 Feed 共五筆，其中兩筆是同一個 torrent（替身的下載網址照順序編號）。
        assert done.submitted == 3


class TestQbittorrentIsDown:
    async def test_a_keyword_subscription_tells_sent_from_not_sent(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        _, route, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())
        each_torrent_its_own(factory)
        factory.qbittorrent_.add_error = ServiceUnavailableError("connection refused")

        done = await order(
            session,
            factory,
            route,
            user_id=await skipper(session),
            first_batch=PrimeMode.ALL,
            **NYAA_CLOVER,
        )

        assert isinstance(done, KeywordSubscription)
        assert (done.submitted, done.unsent) == (0, 2)

    async def test_a_mikan_subscription_does_too(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        _, route, factory = await with_snapshot(session, roots, clover())
        clover_pages(factory)
        each_torrent_its_own(factory)
        factory.qbittorrent_.add_error = ServiceUnavailableError("connection refused")

        done = await order(session, factory, route, bangumi_id=3999)

        assert isinstance(done, Subscription)
        assert (done.series.submitted, done.unsent) == (0, 3)


class TestTheSiteFailsRightAfterTheFirstRead:
    async def test_the_subscription_still_stands_and_nothing_is_left_half_made(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """第一輪選哪一個在讀之前就知道了，不必再讀一次：不會因為第二次失敗留下沒選的 Feed。"""
        _, route, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())
        read = factory.rss_.fetch
        feed_url = nyaa.search_url("Black Clover")

        async def once(url: str) -> bytes:
            if url == feed_url and url in factory.rss_.requested:
                raise ServiceUnavailableError("GET nyaa: 429")
            return await read(url)

        factory.rss_.fetch = once  # type: ignore[method-assign]  # 只換這一個測試的替身

        await order(session, factory, route, user_id=await skipper(session), **NYAA_CLOVER)

        (feed,) = await feeds(session)
        assert feed.primed_at is not None
        assert await statuses(session) == {FeedItemStatus.PASSED}

    async def test_when_the_first_read_fails_a_retry_can_subscribe(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        _, route, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())
        page_ = factory.rss_.pages.pop(nyaa.search_url("Black Clover"))
        user_id = await skipper(session)

        with pytest.raises(RssRejectedError):
            await order(session, factory, route, user_id=user_id, **NYAA_CLOVER)
        assert await feeds(session) == []
        factory.rss_.pages[nyaa.search_url("Black Clover")] = page_
        await order(session, factory, route, user_id=user_id, **NYAA_CLOVER)

        assert len(await feeds(session)) == 1


async def test_the_keyword_command_itself_follows_only_what_comes_next_by_default(
    session: AsyncSession, roots: dict[str, Path]
) -> None:
    _, route, factory = await with_snapshot(session, roots, clover())
    nyaa_only(factory, clover())

    await subscriptions.subscribe_search(
        session,
        factory,
        media_id=KIMI_ID,
        route_id=route.id,
        subgroup="ANi",
        user_id=await skipper(session),
        now=NOW,
        kind=FeedKind.NYAA,
        term="Black Clover",
    )

    assert await statuses(session) == {FeedItemStatus.PASSED}


@pytest.mark.parametrize("name", ["rss.subscribe", "rss.subscribe_search"])
async def test_what_the_model_reads_says_what_is_out_is_not_sent_by_itself(name: str) -> None:
    about = commands()[name].about

    assert "only follows what comes next" in about
    assert "first batch from a keyword search" not in about
    assert "are downloaded when the user confirms" not in about


# ---------------------------------------------------------------- 卡片


OLD_KEYWORD = SubgroupOption(
    key="nyaa:ANi",
    name="ANi",
    releases=2,
    updated=None,
    latest="[ANi] Black Clover S2 - 01 [1080P]",
    titles=("[ANi] Black Clover S2 - 01 [1080P]", "[ANi] Black Clover - 170 [1080P]"),
    arguments={"kind": "nyaa", "subgroup": "ANi", "term": "Black Clover"},
    kind=FeedKind.NYAA,
    term="Black Clover",
)


async def card_from_before(
    session: AsyncSession,
    loops: Loops,
    user: User,
    media: Media,
    route: Route,
    old: SubgroupOption | None = None,
) -> ProposalView:
    """0.5.1 存下的確認卡：選項只有站與字幕組，沒有番組。"""
    old = old or SubgroupOption(
        key="mikan:583",
        name="ANi",
        releases=100,
        updated=None,
        latest="[ANi] 黑色五叶草 - 170",
        titles=(),
        arguments={"kind": "mikan", "subgroup": "ANi"},
        kind=FeedKind.MIKAN,
    )
    card = await proposals.propose(
        session,
        loops.hub,
        "rss.subscribe",
        [{"media_id": media.id, "subgroup": "ANi", "route_id": route.id}],
        actor=Actor.ai(user.id, user.role),
        subgroups=[SubgroupAsk(options=(old,), preselected=old.key, required=False)],
    )
    row = await session.get(Proposal, card.id)
    assert row is not None
    # `Any`：`preview_json` 是 JSON 欄位。
    preview: dict[str, Any] = {**row.preview_json}
    [ask] = preview["subgroups"]
    ask.pop("bangumi")
    ask.pop("unlisted", None)
    for option in ask["options"]:
        option.pop("bangumi_id")
        option.pop("at_least")
    row.preview_json = preview
    # 0.5.1 存的參數也沒有番組，第一輪是當時的預設。
    row.arguments_json = [
        {
            "media_id": media.id,
            "subgroup": "ANi",
            "route_id": route.id,
            "kind": None,
            "term": "",
            "first_batch": "all",
        }
    ]
    row.arguments_hash = proposals.arguments_hash("rss.subscribe", row.arguments_json)
    await session.commit()
    return card


async def press(
    session: AsyncSession,
    loops: Loops,
    card: ProposalView,
    user: User,
    first_batch: list[PrimeMode | None] | None = None,
) -> ProposalView:
    return await proposals.decide(
        session,
        loops.executor,
        card.id,
        approve=True,
        first_batch=first_batch,
        user_id=user.id,
        role=user.role,
    )


class TestACardFromBeforeTheUpgrade:
    async def test_pressing_it_is_refused_instead_of_taking_the_first_season(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        media, route, factory = await with_snapshot(session, roots, clover())
        clover_pages(factory)
        user = await admin(session)
        loops = Loops(factory)
        card = await card_from_before(session, loops, user, media, route)

        [listed] = await proposals.list_proposals(session, user_id=user.id, role=user.role)
        [ask] = listed.preview.subgroups
        assert ask is not None and ask.bangumi == ()
        assert [one.at_least for one in ask.options] == [False]

        view = await press(session, loops, card, user)

        assert view.status is ProposalStatus.FAILED
        assert view.results is not None
        assert [(one.outcome, one.reason) for one in view.results] == [
            (ProposalRowOutcome.REFUSED, "bangumi_required")
        ]
        assert await nothing_sent(session)

    async def test_a_work_with_one_season_and_one_page_still_goes_through(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        single = one_season(clover())
        media, route, factory = await with_snapshot(session, roots, single)
        clover_pages(factory)
        searched(factory, single, (1433, "黑色五叶草"))
        user = await admin(session)
        loops = Loops(factory)
        card = await card_from_before(session, loops, user, media, route)

        view = await press(session, loops, card, user)

        assert view.status is ProposalStatus.EXECUTED, view.results
        assert [feed.url for feed in await feeds(session)] == [mikan.bangumi_feed_url(1433, 583)]

    @pytest.mark.parametrize(
        ("said", "sends"), [(None, False), ([None], False), ([PrimeMode.ALL], True)]
    )
    async def test_a_keyword_choice_sends_old_seasons_only_when_told_to(
        self,
        session: AsyncSession,
        roots: dict[str, Path],
        said: list[PrimeMode | None] | None,
        sends: bool,
    ) -> None:
        """那張卡存的參數寫著 `all`，但那是當時的預設，不是人選的：決定裡沒說就是只追之後的。"""
        media, route, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())
        user = await admin(session)
        loops = Loops(factory)
        card = await card_from_before(session, loops, user, media, route, OLD_KEYWORD)

        view = await press(session, loops, card, user, said)

        assert view.status is ProposalStatus.EXECUTED, view.results
        assert (FeedItemStatus.PASSED not in await statuses(session)) is sends
        assert view.results is not None
        assert view.results[0].result["first_batch"] == ("all" if sends else "later")
        assert (view.results[0].result["submitted"] > 0) is sends


@pytest.mark.parametrize(
    "command", ["rss.subscribe", "rss.subscribe_mikan", "rss.subscribe_search"]
)
async def test_a_card_stored_before_the_commands_moved_still_runs(
    session: AsyncSession, roots: dict[str, Path], command: str
) -> None:
    """命令搬到 `services.subscriptions` 之前存下的三種卡（票 347）：資料列是搬之前的程式寫的，逐字
    放回資料庫，名字、參數與雜湊都不動，按下去照樣訂得成。"""
    cards = json.loads((FIXTURES / "proposals" / "subscribe-cards.0-5-2.json").read_text("utf-8"))
    [stored] = [card for card in cards if card["command"] == command]
    media, route, factory = await kimi_setup(session, roots)
    factory.rss_.pages[acgrip.search_url(TERM)] = ACGRIP_FEED
    [arguments] = stored["arguments"]
    assert (arguments["media_id"], arguments["route_id"]) == (media.id, route.id)
    user = await admin(session)
    row = Proposal(
        command=command,
        arguments_json=stored["arguments"],
        arguments_hash=stored["arguments_hash"],
        preview_json=stored["preview"],
        user_id=user.id,
        proposer=ActorKind.AI,
        expires_at=utcnow() + timedelta(hours=1),
    )
    session.add(row)
    await session.commit()
    [ask] = stored["preview"]["subgroups"]

    view = await proposals.decide(
        session,
        Loops(factory).executor,
        row.id,
        approve=True,
        subgroups=[ask["preselected"]] if ask else None,
        user_id=user.id,
        role=user.role,
    )

    assert view.status is ProposalStatus.EXECUTED, view.results
    mikan_feed_url = mikan.bangumi_feed_url(4009, 370)
    wanted = acgrip.search_url(TERM) if command == "rss.subscribe_search" else mikan_feed_url
    assert [feed.url for feed in await feeds(session)] == [wanted]
