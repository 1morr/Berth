"""「只追之後的／全部」跟著訂閱存進資料庫，送單只看它（票 324）。

看的都是替身 qBittorrent 真的收到哪幾筆：送出去的收不回，所以每一條都從那一頭斷言。
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from datetime import timedelta
from email.utils import format_datetime
from pathlib import Path

import anyio
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from berth.adapters import fs
from berth.adapters.http import ServiceUnavailableError
from berth.adapters.qbittorrent import TorrentAdd
from berth.adapters.rss import nyaa
from berth.adapters.torrent import TorrentSource
from berth.db.engine import create_session_factory
from berth.domain import CollectionType, FeedKind, PrimeMode, RssRefusal
from berth.models import Job, Route
from berth.services import rss as rss_service
from berth.services import subscriptions
from berth.services.rss import RssRejectedError
from berth.services.subscriptions import (
    KeywordSubscription,
    SentRoute,
    WaitingCount,
    bound_groups,
)
from tests.integration.factories import FakeClientFactory
from tests.integration.test_rss import KIMI_ID, NOW, harbour
from tests.integration.test_rss_subscribe import feeds, skipper

pytestmark = pytest.mark.asyncio

#: 另一條較寬的 Feed，與訂閱自己的搜尋。
WIDE = "https://nyaa.si/?page=rss&q=ANi&c=1_2&f=0"
TERM = "Clover"
SEARCH = nyaa.search_url(TERM)
LATER = NOW + timedelta(hours=1)


def episode(number: int) -> str:
    return f"[ANi] Clover - {number:02d} [1080P]"


#: 一筆發佈：（第幾集, 選的那一刻之前多久發佈的；負的是之後）。
Release = tuple[int, timedelta]
OLD = timedelta(days=30)
FRESH = timedelta(hours=2)
AFTER = -timedelta(minutes=30)


def serve(
    factory: FakeClientFactory, url: str, releases: Sequence[Release], *, tag: str = ""
) -> None:
    """`tag` 接在發佈名後面：站上替同一筆改了名。"""
    items = "".join(
        f"<item><title>{episode(number)}{tag}</title>"
        f"<link>https://nyaa.si/download/{number}.torrent</link>"
        f"<guid>https://nyaa.si/view/{number}</guid>"
        f"<pubDate>{format_datetime(NOW - ago)}</pubDate></item>"
        for number, ago in releases
    )
    factory.rss_.pages[url] = (
        '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
        f"<title>search</title>{items}</channel></rss>"
    ).encode()


def torrent_of(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()


def sent(factory: FakeClientFactory) -> set[int]:
    """替身 qBittorrent 收到的是哪幾集。"""
    number = {torrent_of(f"https://nyaa.si/download/{one}.torrent"): one for one in range(1, 100)}
    return {number[add.magnet.rsplit(":", 1)[-1]] for add in factory.qbittorrent_.added}


@pytest_asyncio.fixture
async def dock(
    session: AsyncSession, roots: dict[str, Path]
) -> tuple[Route, FakeClientFactory, int]:
    _, route, factory = await harbour(session, roots)

    async def fetch(url: str) -> TorrentSource:
        return TorrentSource(
            info_hash=torrent_of(url), magnet=f"magnet:?xt=urn:btih:{torrent_of(url)}"
        )

    factory.torrent_.fetch = fetch  # type: ignore[method-assign]  # 每條連結是另一個 torrent
    return route, factory, await skipper(session)


async def subscribe(
    session: AsyncSession,
    factory: FakeClientFactory,
    route: Route,
    user_id: int,
    first_batch: PrimeMode = PrimeMode.LATER,
    *,
    term: str = TERM,
    subgroup: str = "ANi",
) -> KeywordSubscription:
    done = await subscriptions.subscribe(
        session,
        factory,
        media_id=KIMI_ID,
        subgroup=subgroup,
        route_id=route.id,
        user_id=user_id,
        actor=str(user_id),
        kind=FeedKind.NYAA,
        term=term,
        first_batch=first_batch,
        now=NOW,
    )
    assert isinstance(done, KeywordSubscription)
    return done


async def wide_feed(
    session: AsyncSession, factory: FakeClientFactory, route: Route, releases: Sequence[Release]
) -> int:
    """選過「全部」的較寬 Feed，帶著同一組字幕、還在待綁定。"""
    serve(factory, WIDE, releases)
    feed = await rss_service.add_feed(session, url=WIDE, tv_route_id=route.id)
    before = NOW - timedelta(minutes=5)
    await rss_service.poll_feed(session, factory, feed.id, now=before)
    await rss_service.prime_feed(session, factory, feed.id, mode=PrimeMode.ALL, now=before)
    assert sent(factory) == set()
    return feed.id


class TestWhatAnotherFeedHolds:
    async def test_a_fresh_episode_the_search_did_not_list_is_sent_and_counted(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        route, factory, user_id = dock
        await wide_feed(session, factory, route, [(12, FRESH), (3, OLD)])
        serve(factory, SEARCH, [(11, OLD)])

        done = await subscribe(session, factory, route, user_id)

        assert sent(factory) == {12}
        assert (done.submitted, done.elsewhere) == (1, 1)

    async def test_one_the_search_listed_is_not(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        """卡片說了「現有的一筆都不送」。"""
        route, factory, user_id = dock
        await wide_feed(session, factory, route, [(12, FRESH)])
        serve(factory, SEARCH, [(12, FRESH), (11, OLD)])

        done = await subscribe(session, factory, route, user_id)

        assert sent(factory) == set()
        assert (done.submitted, done.elsewhere) == (0, 0)

    @pytest.mark.parametrize("choice", list(PrimeMode))
    async def test_a_listed_one_that_was_renamed_is_still_the_same_release(
        self,
        session: AsyncSession,
        dock: tuple[Route, FakeClientFactory, int],
        choice: PrimeMode,
    ) -> None:
        """站上改了名、不給 hash（acg.rip）：GUID 與下載連結認得出是同一筆。"""
        route, factory, user_id = dock
        await wide_feed(session, factory, route, [(12, FRESH)])
        serve(factory, SEARCH, [(12, FRESH)], tag="[WEB-DL]")

        done = await subscribe(session, factory, route, user_id, choice)

        wanted = {12} if choice is PrimeMode.ALL else set()
        assert sent(factory) == wanted
        assert (done.submitted, done.elsewhere) == (len(wanted), 0)

    async def test_the_same_name_on_the_list_is_the_same_release_whatever_its_hash(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        """清單上看到的是名字：同名而 hash 不同的那一筆也算在「現有的」裡。"""
        route, factory, user_id = dock
        await wide_feed(session, factory, route, [(12, FRESH)])
        serve(factory, SEARCH, [(12, FRESH)])
        for part, other in (("download/12", "download/52"), ("view/12", "view/52")):
            page = factory.rss_.pages[SEARCH].replace(part.encode(), other.encode())
            factory.rss_.pages[SEARCH] = page

        done = await subscribe(session, factory, route, user_id)

        assert sent(factory) == set()
        assert (done.submitted, done.elsewhere) == (0, 0)

    async def test_what_waits_elsewhere_is_sent_once_this_search_shows_the_same_group(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        """這次的搜尋是空的，還不知道別的 Feed 等著的是同一組；之後讀到才綁，照選的那一刻判斷。"""
        route, factory, user_id = dock
        await wide_feed(session, factory, route, [(12, FRESH), (3, OLD)])
        serve(factory, SEARCH, [])
        await subscribe(session, factory, route, user_id)
        assert sent(factory) == set()
        week = NOW + timedelta(days=7)
        serve(factory, SEARCH, [(13, -timedelta(days=6))])

        await rss_service.poll_feed(session, factory, (await feeds(session))[-1].id, now=week)

        assert sent(factory) == {12, 13}

    async def test_the_choice_still_holds_when_the_subgroup_shows_up_later(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        route, factory, user_id = dock
        await wide_feed(session, factory, route, [(3, OLD)])
        serve(factory, SEARCH, [])
        await subscribe(session, factory, route, user_id)
        serve(factory, SEARCH, [(13, AFTER)])

        await rss_service.poll_feed(session, factory, (await feeds(session))[-1].id, now=LATER)

        assert sent(factory) == {13}

    async def test_what_that_feed_catches_afterwards_follows_its_own_choice(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        route, factory, user_id = dock
        wide = await wide_feed(session, factory, route, [(3, OLD)])
        serve(factory, SEARCH, [(11, OLD)])
        await subscribe(session, factory, route, user_id)
        serve(factory, WIDE, [(4, OLD), (3, OLD)])

        await rss_service.poll_feed(session, factory, wide, now=LATER)

        assert sent(factory) == {4}

    async def test_choosing_everything_later_on_another_feed_wins(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        route, factory, user_id = dock
        serve(factory, SEARCH, [(3, OLD)])
        await subscribe(session, factory, route, user_id)
        assert sent(factory) == set()
        serve(factory, nyaa.search_url("Clover ANi"), [(3, OLD), (2, OLD)])

        await subscribe(session, factory, route, user_id, PrimeMode.ALL, term="Clover ANi")

        assert sent(factory) == {2, 3}


class TestWhatTheSearchShowsLater:
    async def test_an_old_episode_that_turns_up_later_is_not_sent(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        route, factory, user_id = dock
        serve(factory, SEARCH, [(11, OLD)])
        await subscribe(session, factory, route, user_id)
        serve(factory, SEARCH, [(13, AFTER), (12, FRESH), (11, OLD), (2, OLD)])

        await rss_service.poll_feed(session, factory, (await feeds(session))[0].id, now=LATER)

        assert sent(factory) == {12, 13}

    async def test_the_first_episode_after_an_empty_list_is_new(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        """訂的時候一集都還沒出。NAS 的時鐘快一點時，第一集的發佈時間會落在選的那一刻之前。"""
        route, factory, user_id = dock
        serve(factory, SEARCH, [])
        await subscribe(session, factory, route, user_id)
        serve(factory, SEARCH, [(1, FRESH)])

        await rss_service.poll_feed(session, factory, (await feeds(session))[0].id, now=LATER)

        assert sent(factory) == {1}

    async def test_a_failed_read_in_between_does_not_forget_the_empty_list(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        route, factory, user_id = dock
        serve(factory, SEARCH, [])
        await subscribe(session, factory, route, user_id)
        feed_id = (await feeds(session))[0].id
        factory.rss_.pages.pop(SEARCH)
        await rss_service.poll_feed(session, factory, feed_id, now=NOW + timedelta(minutes=30))
        serve(factory, SEARCH, [(12, FRESH)])

        await rss_service.poll_feed(session, factory, feed_id, now=LATER)

        assert sent(factory) == {12}

    async def test_subscribing_again_while_the_site_is_down_keeps_the_subscription(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        route, factory, user_id = dock
        serve(factory, SEARCH, [])
        await subscribe(session, factory, route, user_id)
        feed_id = (await feeds(session))[0].id
        factory.rss_.pages.pop(SEARCH)
        await rss_service.poll_feed(session, factory, feed_id, now=NOW + timedelta(minutes=30))

        with pytest.raises(RssRejectedError) as refused:
            await subscribe(session, factory, route, user_id, PrimeMode.ALL)

        assert refused.value.reason is RssRefusal.FEED_DUPLICATE
        [kept] = await feeds(session)
        assert (kept.id, kept.first_round) == (feed_id, PrimeMode.LATER)


class TestInterrupted:
    """讀站之前行程就沒了：選擇已經在資料庫裡。"""

    @staticmethod
    async def crash_while_reading(
        engine: AsyncEngine,
        factory: FakeClientFactory,
        route: Route,
        user_id: int,
        choice: PrimeMode,
    ) -> None:
        read = factory.rss_.fetch

        async def hang(url: str) -> bytes:
            await anyio.sleep_forever()
            raise AssertionError("unreachable")

        factory.rss_.fetch = hang  # type: ignore[method-assign]  # 讀到一半時中斷
        with anyio.move_on_after(0.2):
            async with create_session_factory(engine)() as doomed:
                await subscribe(doomed, factory, route, user_id, choice)
        factory.rss_.fetch = read  # type: ignore[method-assign]

    async def test_the_background_poll_finishes_it_by_the_stored_choice(
        self,
        session: AsyncSession,
        engine: AsyncEngine,
        dock: tuple[Route, FakeClientFactory, int],
    ) -> None:
        route, factory, user_id = dock
        serve(factory, SEARCH, [(13, AFTER), (11, OLD)])
        await self.crash_while_reading(engine, factory, route, user_id, PrimeMode.LATER)

        await rss_service.poll_due(session, factory, now=LATER)

        assert sent(factory) == {13}

    @pytest.mark.parametrize("restarted", [timedelta(seconds=30), timedelta(minutes=10)])
    async def test_however_soon_it_restarts_only_what_came_out_since_is_new(
        self,
        session: AsyncSession,
        engine: AsyncEngine,
        dock: tuple[Route, FakeClientFactory, int],
        restarted: timedelta,
    ) -> None:
        route, factory, user_id = dock
        serve(factory, SEARCH, [(13, -timedelta(seconds=10)), (12, FRESH), (11, OLD)])
        await self.crash_while_reading(engine, factory, route, user_id, PrimeMode.LATER)

        await rss_service.poll_due(session, factory, now=NOW + restarted)

        assert sent(factory) == {13}

    async def test_taking_over_never_deletes_what_was_there(
        self,
        session: AsyncSession,
        engine: AsyncEngine,
        dock: tuple[Route, FakeClientFactory, int],
    ) -> None:
        """接手時站上讀不到：說讀不到，原本那一列與它的選擇照舊。"""
        route, factory, user_id = dock
        serve(factory, SEARCH, [(11, OLD)])
        await self.crash_while_reading(engine, factory, route, user_id, PrimeMode.LATER)
        page = factory.rss_.pages.pop(SEARCH)

        with pytest.raises(RssRejectedError) as refused:
            await subscribe(session, factory, route, user_id, PrimeMode.ALL)

        assert refused.value.reason is RssRefusal.FEED_UNREACHABLE
        [kept] = await feeds(session)
        assert kept.first_round is PrimeMode.LATER
        factory.rss_.pages[SEARCH] = page
        await rss_service.poll_feed(session, factory, kept.id, now=LATER)
        assert sent(factory) == set()

    async def test_another_subgroup_does_not_take_it_over(
        self,
        session: AsyncSession,
        engine: AsyncEngine,
        dock: tuple[Route, FakeClientFactory, int],
    ) -> None:
        """訂到一半的是別的字幕組：說已經訂過，不把舊組等著的一起送。"""
        route, factory, user_id = dock
        serve(factory, SEARCH, [(11, OLD)])
        await self.crash_while_reading(engine, factory, route, user_id, PrimeMode.LATER)

        with pytest.raises(RssRejectedError) as refused:
            await subscribe(session, factory, route, user_id, PrimeMode.ALL, subgroup="LoliHouse")

        assert refused.value.reason is RssRefusal.FEED_DUPLICATE
        [kept] = await feeds(session)
        assert kept.subgroup == "ANi"
        assert sent(factory) == set()

    async def test_everything_is_still_everything(
        self,
        session: AsyncSession,
        engine: AsyncEngine,
        dock: tuple[Route, FakeClientFactory, int],
    ) -> None:
        route, factory, user_id = dock
        serve(factory, SEARCH, [(12, FRESH), (11, OLD)])
        await self.crash_while_reading(engine, factory, route, user_id, PrimeMode.ALL)

        await rss_service.poll_due(session, factory, now=LATER)

        assert sent(factory) == {11, 12}

    async def test_subscribing_again_takes_over_the_unfinished_one(
        self,
        session: AsyncSession,
        engine: AsyncEngine,
        dock: tuple[Route, FakeClientFactory, int],
    ) -> None:
        route, factory, user_id = dock
        serve(factory, SEARCH, [(12, FRESH), (11, OLD)])
        await self.crash_while_reading(engine, factory, route, user_id, PrimeMode.ALL)

        done = await subscribe(session, factory, route, user_id, PrimeMode.LATER)

        assert done.first_batch is PrimeMode.LATER
        assert sent(factory) == set()
        assert len(await feeds(session)) == 1

    async def test_a_finished_one_is_already_subscribed(
        self, session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
    ) -> None:
        route, factory, user_id = dock
        serve(factory, SEARCH, [(11, OLD)])
        await subscribe(session, factory, route, user_id)

        with pytest.raises(RssRejectedError) as refused:
            await subscribe(session, factory, route, user_id, PrimeMode.ALL)

        assert refused.value.reason is RssRefusal.FEED_DUPLICATE
        assert sent(factory) == set()


async def test_a_timeout_after_qbittorrent_took_it_is_said_as_not_confirmed(
    session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
) -> None:
    """收下了但回應逾時：Berth 當下無從得知，只能說沒有確認收下，不算送出。"""
    route, factory, user_id = dock
    serve(factory, SEARCH, [(12, FRESH)])
    take = factory.qbittorrent_.add_torrent

    async def take_and_time_out(request: TorrentAdd) -> None:
        await take(request)
        raise ServiceUnavailableError("timed out")

    factory.qbittorrent_.add_torrent = take_and_time_out  # type: ignore[method-assign]
    done = await subscribe(session, factory, route, user_id, PrimeMode.ALL)

    assert sent(factory) == {12}
    assert (done.submitted, done.unsent) == (0, 1)


async def test_what_the_new_feed_lists_too_is_not_counted_as_from_elsewhere(
    session: AsyncSession, dock: tuple[Route, FakeClientFactory, int]
) -> None:
    route, factory, user_id = dock
    await wide_feed(session, factory, route, [(12, FRESH), (3, OLD)])
    serve(factory, SEARCH, [(12, FRESH)])

    done = await subscribe(session, factory, route, user_id, PrimeMode.ALL)

    assert sent(factory) == {3, 12}
    assert (done.submitted, done.elsewhere) == (2, 1)


async def test_what_the_disk_has_no_room_for_is_said_to_be_waiting(
    session: AsyncSession,
    dock: tuple[Route, FakeClientFactory, int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """一個都沒送不等於「現有的都不送」：說有幾個在等、為什麼。空間回來之後照送。"""
    route, factory, user_id = dock
    serve(factory, SEARCH, [(12, FRESH), (11, OLD)])
    monkeypatch.setattr(fs, "free_space", lambda _path: 0)

    done = await subscribe(session, factory, route, user_id, PrimeMode.ALL)

    assert (done.submitted, done.unsent) == (0, 0)
    assert done.waiting == (WaitingCount(reason="low_disk_space", count=2),)
    monkeypatch.setattr(fs, "free_space", lambda _path: 1024**4)
    await rss_service.poll_feed(session, factory, done.feed.id, now=LATER)
    assert sent(factory) == {11, 12}


async def test_a_group_already_bound_goes_on_to_its_own_route(
    session: AsyncSession, dock: tuple[Route, FakeClientFactory, int], roots: dict[str, Path]
) -> None:
    """同一組已經綁在 Route A：第二條選了 Route B 也送到 A。結果照實說，提出時就看得出來。"""
    first, factory, user_id = dock
    first_id, first_name = first.id, first.name
    other = Route(
        slug="tv-b",
        name="Route B",
        jellyfin_library_id="lib-b",
        jellyfin_library_name="B",
        collection_type=CollectionType.TVSHOWS,
        target_path=str(roots["library"] / "b"),
        category="berth-tv-b",
    )
    session.add(other)
    await session.commit()
    serve(factory, SEARCH, [(11, OLD)])
    told = await subscribe(session, factory, first, user_id)
    assert told.routes == (SentRoute(id=first_id, name=first_name),)
    serve(factory, nyaa.search_url("Clover ANi"), [(12, FRESH), (11, OLD)])

    bound = await bound_groups(session, KIMI_ID)
    done = await subscribe(session, factory, other, user_id, PrimeMode.ALL, term="Clover ANi")

    assert bound == {"ani": SentRoute(id=first_id, name=first_name)}
    assert done.routes == (SentRoute(id=first_id, name=first_name),)
    assert {job.route_id for job in await session.scalars(select(Job))} == {first_id}
