"""從 0.5.2 的資料庫升級：原有的訂閱照舊追、不補送舊集、不漏新集（票 324）。

0.5.2 只記了選第一輪的時刻，沒記選了哪一個。這裡用真的命令跑出資料，拿掉新欄位、當成舊版的檔案，再走
啟動時同一支 migration。
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import select, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from berth.db.migrate import alembic_config
from berth.domain import PrimeMode
from berth.models import Route, RssFeed, RssItem
from berth.services import rss as rss_service
from tests.integration.factories import FakeClientFactory
from tests.integration.test_rss import FEED_URL, KIMI_ID, NOW
from tests.integration.test_rss_backfill import SEASON, episode, rss_jobs, subscribed
from tests.integration.test_rss_screen import SINGLE_URL
from tests.integration.test_subscription_choice import (
    AFTER,
    LATER,
    OLD,
    SEARCH,
    WIDE,
    dock,
    sent,
    serve,
    subscribe,
    wide_feed,
)

pytestmark = pytest.mark.asyncio

__all__ = ["dock"]

Dock = tuple[Route, FakeClientFactory, int]

BEFORE = "b8d4f2a6c193"


async def upgrade_from_0_5_2(session: AsyncSession, engine: AsyncEngine) -> None:
    """這份資料庫退回 0.5.2 的 schema（選了什麼就此丟掉），再升到現在。"""

    def there_and_back(connection: Connection) -> None:
        config = alembic_config()
        config.attributes["connection"] = connection
        command.downgrade(config, BEFORE)
        columns = {row[1] for row in connection.execute(text("PRAGMA table_info(rss_feeds)"))}
        assert "first_round" not in columns
        command.upgrade(config, "head")

    await session.commit()
    async with engine.begin() as connection:
        await connection.run_sync(there_and_back)
    session.expire_all()


async def choice_of(session: AsyncSession, url: str) -> PrimeMode | None:
    return await session.scalar(select(RssFeed.first_round).where(RssFeed.url == url))


async def feed_id(session: AsyncSession, url: str) -> int:
    found = await session.scalar(select(RssFeed.id).where(RssFeed.url == url))
    assert found is not None
    return found


async def test_one_that_only_follows_what_comes_next_goes_on(
    session: AsyncSession, engine: AsyncEngine, dock: Dock
) -> None:
    route, factory, user_id = dock
    serve(factory, SEARCH, [(11, OLD)])
    await subscribe(session, factory, route, user_id)

    await upgrade_from_0_5_2(session, engine)
    serve(factory, SEARCH, [(13, AFTER), (11, OLD), (2, OLD)])
    await rss_service.poll_feed(session, factory, await feed_id(session, SEARCH), now=LATER)

    assert await choice_of(session, SEARCH) is PrimeMode.LATER
    assert sent(factory) == {13}


async def test_one_that_took_everything_goes_on(
    session: AsyncSession, engine: AsyncEngine, dock: Dock
) -> None:
    route, factory, user_id = dock
    serve(factory, SEARCH, [(11, OLD)])
    await subscribe(session, factory, route, user_id, PrimeMode.ALL)

    await upgrade_from_0_5_2(session, engine)
    serve(factory, SEARCH, [(13, AFTER), (11, OLD)])
    await rss_service.poll_due(session, factory, now=LATER)

    # 只剩送出過的：逐筆放行過的長得一樣，證明不了選的是「全部」，所以只認之後的。
    assert await choice_of(session, SEARCH) is PrimeMode.LATER
    assert sent(factory) == {11, 13}


async def test_one_let_through_by_hand_does_not_mean_everything(
    session: AsyncSession, engine: AsyncEngine, dock: Dock
) -> None:
    """選了「只追之後的」、把被排除的那一筆逐筆放行過：升級後舊集照樣不送。"""
    route, factory, user_id = dock
    await rss_service.set_exclusions(session, not_single=True, rules=["Clover - 11"])
    serve(factory, SEARCH, [(11, OLD)])
    await subscribe(session, factory, route, user_id)
    await rss_service.set_exclusions(session, not_single=True, rules=[])
    [item] = await session.scalars(select(RssItem))
    await rss_service.release_item(session, factory, item.id, user_id=user_id)
    assert sent(factory) == {11}

    await upgrade_from_0_5_2(session, engine)
    serve(factory, SEARCH, [(13, AFTER), (12, OLD), (11, OLD)])
    await rss_service.poll_feed(session, factory, await feed_id(session, SEARCH), now=LATER)

    assert await choice_of(session, SEARCH) is PrimeMode.LATER
    assert sent(factory) == {11, 13}


async def test_what_still_waits_to_be_bound_is_not_lost(
    session: AsyncSession, engine: AsyncEngine, dock: Dock
) -> None:
    """選過「全部」、RSS Series 還沒綁：升級後綁上，等著的照舊送。"""
    route, factory, _ = dock
    route_id = route.id
    await wide_feed(session, factory, route, [(3, OLD), (2, OLD)])

    await upgrade_from_0_5_2(session, engine)
    assert await choice_of(session, WIDE) is PrimeMode.ALL
    series_id = await session.scalar(select(RssItem.series_id))
    assert series_id is not None
    await rss_service.bind_series(
        session, factory, series_id, media_id=KIMI_ID, route_id=route_id, user_id=1, now=LATER
    )

    assert sent(factory) == {2, 3}


async def test_one_with_no_trace_of_its_choice_only_follows_what_comes_next(
    session: AsyncSession, engine: AsyncEngine, dock: Dock
) -> None:
    route, factory, user_id = dock
    serve(factory, SEARCH, [])
    await subscribe(session, factory, route, user_id, PrimeMode.ALL)

    await upgrade_from_0_5_2(session, engine)
    serve(factory, SEARCH, [(13, AFTER), (2, OLD)])
    await rss_service.poll_feed(session, factory, await feed_id(session, SEARCH), now=LATER)

    assert await choice_of(session, SEARCH) is PrimeMode.LATER
    assert sent(factory) == {13}


async def test_one_not_chosen_yet_still_waits_for_a_person(
    session: AsyncSession, engine: AsyncEngine, dock: Dock
) -> None:
    route, factory, _ = dock
    serve(factory, WIDE, [(3, OLD)])
    feed = await rss_service.add_feed(session, url=WIDE, tv_route_id=route.id)
    await rss_service.poll_feed(session, factory, feed.id, now=NOW)

    await upgrade_from_0_5_2(session, engine)

    assert await choice_of(session, WIDE) is None
    assert sent(factory) == set()


async def test_a_mikan_feed_still_fills_the_whole_season_and_the_daily_gaps(
    session: AsyncSession, engine: AsyncEngine, roots: dict[str, Path]
) -> None:
    """RSS 頁加的 Mikan 聚合 Feed：升級後綁定新作品照舊補整季，隔天的補漏照舊送。"""
    media, route, factory, feed_id, series_id = await subscribed(session, roots)
    media_id, route_id = media.id, route.id
    whole = factory.rss_.pages[SINGLE_URL]
    # 單一 feed 先少一集（第 3 集），隔天才補上。
    head, *items = whole.split(b"<item>")
    third = next(item for item in items if episode(3).encode() in item)
    factory.rss_.pages[SINGLE_URL] = b"<item>".join([head, *(i for i in items if i != third)])

    await upgrade_from_0_5_2(session, engine)
    assert await choice_of(session, FEED_URL) is PrimeMode.ALL
    await rss_service.bind_series(
        session, factory, series_id, media_id=media_id, route_id=route_id, user_id=1, now=NOW
    )
    every = {one.info_hash for one in SEASON}
    assert await rss_jobs(session) == every - {episode(3)}

    factory.rss_.pages[SINGLE_URL] = whole
    await rss_service.poll_feed(session, factory, feed_id, now=NOW + timedelta(days=2))
    assert await rss_jobs(session) == every


@pytest.mark.parametrize("read", [True, False])
async def test_whether_the_first_list_was_read_is_kept(
    session: AsyncSession, engine: AsyncEngine, dock: Dock, read: bool
) -> None:
    """還沒選第一輪的 Feed：讀到過空清單的可以選「全部」，只有失敗過的不行。"""
    route, factory, _ = dock
    if read:
        serve(factory, WIDE, [])
    feed = await rss_service.add_feed(session, url=WIDE, tv_route_id=route.id)
    await rss_service.poll_feed(session, factory, feed.id, now=NOW)

    await upgrade_from_0_5_2(session, engine)

    [view] = await rss_service.list_feeds(session)
    assert view.ever_read is read
