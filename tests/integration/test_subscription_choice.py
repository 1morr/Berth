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
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from berth.adapters.http import ServiceUnavailableError
from berth.adapters.qbittorrent import TorrentAdd
from berth.adapters.rss import nyaa
from berth.adapters.torrent import TorrentSource
from berth.db.engine import create_session_factory
from berth.domain import FeedKind, PrimeMode, RssRefusal
from berth.models import Route
from berth.services import rss as rss_service
from berth.services import subscriptions
from berth.services.rss import RssRejectedError
from berth.services.subscriptions import KeywordSubscription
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


def serve(factory: FakeClientFactory, url: str, releases: Sequence[Release]) -> None:
    items = "".join(
        f"<item><title>{episode(number)}</title>"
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
) -> KeywordSubscription:
    done = await subscriptions.subscribe(
        session,
        factory,
        media_id=KIMI_ID,
        subgroup="ANi",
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
