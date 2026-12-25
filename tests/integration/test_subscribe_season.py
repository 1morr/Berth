"""以作品訂閱、分不出是哪一季時先問人，不自己挑番組。

TMDB 一部作品一個條目，Mikan 多半每季一頁。用首播日比對會挑到第一季，按下確認就把舊集送進下載，
送出的收不回。兩種形狀都要問：TMDB 也分季的（《黑色五葉草》），與 TMDB 把後面幾季併成一季、只有
Mikan 分頁的（《葬送的芙莉蓮》）。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from berth.adapters.rss import acgrip, mikan, nyaa
from berth.domain import (
    Actor,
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
from berth.parser.bangumi import names
from berth.services import proposals
from berth.services import rss as rss_service
from berth.services.proposals import ProposalView, SubgroupAsk, SubgroupOption
from berth.services.rss import RssRejectedError
from tests.integration.factories import FakeClientFactory
from tests.integration.test_executor import Loops
from tests.integration.test_proposal_subgroups import admin
from tests.integration.test_rss import KIMI_ID, NOW
from tests.integration.test_rss_screen import mikan_feed
from tests.integration.test_rss_screen import release as synthetic
from tests.integration.test_rss_subscribe import feeds, skipper
from tests.integration.test_rss_subscribe_work import (
    frieren,
    keyword_feed,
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


async def order(
    session: AsyncSession, factory: FakeClientFactory, route: Route, **given: Any
) -> object:
    """直接叫命令，不經卡片。"""
    return await rss_service.subscribe(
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

        offers = await rss_service.subscription_offers(session, factory, media.id, "ANi")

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

        offers = await rss_service.subscription_offers(session, factory, media.id, "LoliHouse")

        assert [one.id for one in offers.bangumi] == [3821, 3141]

    async def test_several_tmdb_seasons_with_one_page_are_still_asked(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """只剩一頁不代表就是要的那一季。"""
        media, _, factory = await with_snapshot(session, roots, clover())
        clover_pages(factory)
        searched(factory, clover(), (1433, "黑色五叶草"))

        offers = await rss_service.subscription_offers(session, factory, media.id, "ANi")

        assert [one.id for one in offers.bangumi] == [1433]

    async def test_one_season_and_one_page_asks_nothing(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        """特別篇不算一季。"""
        media, _, factory = await with_snapshot(session, roots, one_season(clover()))
        clover_pages(factory)
        searched(factory, clover(), (1433, "黑色五叶草"))

        offers = await rss_service.subscription_offers(session, factory, media.id, "ANi")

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

        offers = await rss_service.subscription_offers(session, factory, media.id, "LoliHouse")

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
            await rss_service.subscription_offers(session, factory, media.id, "ANi")

        assert refused.value.reason is RssRefusal.FEED_UNREACHABLE

    async def test_a_failed_search_may_have_hidden_a_page_so_it_asks(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        media, _, factory = await with_snapshot(session, roots, one_season(clover()))
        clover_pages(factory)
        searched(factory, clover(), (1433, "黑色五叶草"))
        factory.rss_.pages.pop(mikan.search_url("Black Clover"))

        offers = await rss_service.subscription_offers(session, factory, media.id, "ANi")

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


class TestTheKeywordRoute:
    """關鍵字搜的是不帶季名的作品名：第一批會有舊季，所以不預設下載現有的。"""

    @pytest.mark.parametrize("given", [{}, {"kind": FeedKind.NYAA, "term": "Black Clover"}])
    async def test_a_work_with_several_seasons_sends_nothing_already_out(
        self, session: AsyncSession, roots: dict[str, Path], given: dict[str, Any]
    ) -> None:
        _, route, factory = await with_snapshot(session, roots, clover())
        nyaa_only(factory, clover())

        await order(session, factory, route, user_id=await skipper(session), **given)

        items = list(await session.scalars(select(RssItem)))
        assert items and {item.status for item in items} == {FeedItemStatus.PASSED}
        assert await session.scalar(select(Job.hash)) is None

    async def test_a_work_with_one_season_keeps_its_first_batch(
        self, session: AsyncSession, roots: dict[str, Path]
    ) -> None:
        single = one_season(clover())
        _, route, factory = await with_snapshot(session, roots, single)
        nyaa_only(factory, single)

        offers = await rss_service.subscription_offers(session, factory, KIMI_ID, "ANi")
        await order(session, factory, route, user_id=await skipper(session))

        assert offers.first_batch is PrimeMode.ALL
        items = list(await session.scalars(select(RssItem)))
        assert items and FeedItemStatus.PASSED not in {item.status for item in items}


# ---------------------------------------------------------------- 卡片


async def card_from_before(
    session: AsyncSession, loops: Loops, user: User, media: Media, route: Route
) -> ProposalView:
    """0.5.1 存下的確認卡：選項只有站與字幕組，沒有番組。"""
    old = SubgroupOption(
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
        subgroups=[SubgroupAsk(options=(old,), preselected="mikan:583", required=False)],
    )
    row = await session.get(Proposal, card.id)
    assert row is not None
    # `Any`：`preview_json` 是 JSON 欄位。
    preview: dict[str, Any] = {**row.preview_json}
    [ask] = preview["subgroups"]
    ask.pop("bangumi")
    for option in ask["options"]:
        option.pop("bangumi_id")
        option.pop("first_batch")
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
    session: AsyncSession, loops: Loops, card: ProposalView, user: User
) -> ProposalView:
    return await proposals.decide(
        session,
        loops.executor,
        card.id,
        approve=True,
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
