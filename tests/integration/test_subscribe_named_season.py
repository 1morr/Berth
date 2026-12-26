"""使用者說了第幾季：核對得上就先選好那一頁番組，對不上照舊問人（票 324）。

替身頁照真站量到的形狀（facts §20.29）；一頁對不對得上的每一條規則在 `test_parser_bangumi.py`。
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from berth.adapters.rss import mikan
from berth.domain import EpisodeSnapshot, MediaSnapshot, RssRefusal
from berth.services import subscriptions
from berth.services.rss import RssRejectedError
from berth.services.subscriptions import PickedSeason, Subscription, SubscriptionOffers
from tests.integration.factories import FakeClientFactory
from tests.integration.test_rss import KIMI_ID
from tests.integration.test_rss_subscribe import feeds
from tests.integration.test_rss_subscribe_work import frieren, page, with_snapshot
from tests.integration.test_subscribe_season import (
    ANI,
    LOLI,
    clover,
    clover_pages,
    eighty_six,
    eighty_six_pages,
    frieren_pages,
    nothing_sent,
    order,
    searched,
)

pytestmark = pytest.mark.asyncio

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)


def aired(snapshot: MediaSnapshot, *runs: tuple[int, date, int, int]) -> MediaSnapshot:
    """補上每一集的播出日：（TMDB 第幾季, 第一集哪天, 從第幾集, 幾集）。"""
    seasons = tuple(
        season.model_copy(
            update={
                "episodes": tuple(
                    EpisodeSnapshot(
                        episode_number=first + one, air_date=start + timedelta(weeks=one)
                    )
                    for number, start, first, count in runs
                    if number == season.season_number
                    for one in range(count)
                )
            }
        )
        for season in snapshot.seasons
    )
    return snapshot.model_copy(update={"seasons": seasons})


def aired_clover() -> MediaSnapshot:
    return aired(clover(), (1, date(2017, 10, 3), 1, 170), (2, date(2026, 10, 4), 1, 26))


def aired_frieren() -> MediaSnapshot:
    return aired(frieren(), (1, date(2023, 9, 29), 1, 28), (1, date(2026, 1, 16), 29, 10))


async def offered(
    session: AsyncSession, factory: FakeClientFactory, subgroup: str, season: int | None
) -> SubscriptionOffers:
    return await subscriptions.subscription_offers(
        session, factory, KIMI_ID, subgroup, season, now=NOW
    )


async def test_the_second_season_of_a_work_with_a_page_each(
    session: AsyncSession, roots: dict[str, Path]
) -> None:
    """brief §20.29 的情境一：《黑色五葉草》第二季。"""
    _, route, factory = await with_snapshot(session, roots, aired_clover())
    clover_pages(factory)

    offers = await offered(session, factory, "ANi", 2)
    done = await order(session, factory, route, season=2, now=NOW)

    assert offers.picked == PickedSeason(
        bangumi_id=3999, season=2, tmdb_season=2, first_episode=1, last_episode=26
    )
    assert [one.id for one in offers.bangumi] == [3999, 1433]
    assert isinstance(done, Subscription)
    assert (done.series.key, done.season) == ("mikan:3999:583", 2)


async def test_a_season_tmdb_folded_into_the_first(
    session: AsyncSession, roots: dict[str, Path]
) -> None:
    """情境二：《葬送的芙莉蓮》第二季在 TMDB 是第 1 季第 29 集起；第一季那一頁打不開。"""
    _, _, factory = await with_snapshot(session, roots, aired_frieren())
    frieren_pages(factory)
    factory.rss_.pages.pop(mikan.bangumi_url(3141))
    factory.rss_.pages[mikan.bangumi_url(3821)] = page(
        "葬送的芙莉莲 第二季", "1/16/2026", (LOLI,), releases=10, released=(date(2026, 3, 21),)
    )

    offers = await offered(session, factory, "LoliHouse", 2)

    assert offers.picked == PickedSeason(
        bangumi_id=3821, season=2, tmdb_season=1, first_episode=29, last_episode=38
    )


async def test_a_season_not_named_is_still_asked(
    session: AsyncSession, roots: dict[str, Path]
) -> None:
    _, route, factory = await with_snapshot(session, roots, aired_clover())
    clover_pages(factory)

    offers = await offered(session, factory, "ANi", None)

    assert offers.picked is None and len(offers.bangumi) == 2
    with pytest.raises(RssRejectedError) as refused:
        await order(session, factory, route, now=NOW)
    assert refused.value.reason is RssRefusal.BANGUMI_REQUIRED


async def test_a_season_split_over_two_pages_is_asked(
    session: AsyncSession, roots: dict[str, Path]
) -> None:
    """真站錄下來的《86》兩頁。"""
    shot = aired(eighty_six(), (1, date(2021, 4, 11), 1, 11), (1, date(2021, 10, 3), 12, 12))
    _, route, factory = await with_snapshot(session, roots, shot)
    eighty_six_pages(factory)

    offers = await offered(session, factory, "ANi", 1)

    assert offers.picked is None
    assert {one.id for one in offers.bangumi} == {2456, 2586}
    with pytest.raises(RssRejectedError):
        await order(session, factory, route, season=1, now=NOW)
    assert await nothing_sent(session)


async def test_a_page_that_holds_several_seasons_is_asked(
    session: AsyncSession, roots: dict[str, Path]
) -> None:
    """《航海王》的形狀：Mikan 只有一頁，第一季開播，現在還在更新。"""
    _, _, factory = await with_snapshot(session, roots, aired_clover())
    searched(factory, clover(), (1433, "黑色五叶草"))
    factory.rss_.pages[mikan.bangumi_url(1433)] = page(
        "黑色五叶草", "10/3/2017", (ANI,), released=(date(2021, 1, 5), date(2026, 12, 20))
    )

    for season in (1, 2):
        offers = await offered(session, factory, "ANi", season)
        assert offers.picked is None
        assert [one.id for one in offers.bangumi] == [1433]


async def test_a_failed_search_means_asking(session: AsyncSession, roots: dict[str, Path]) -> None:
    _, _, factory = await with_snapshot(session, roots, aired_clover())
    clover_pages(factory)
    factory.rss_.pages.pop(mikan.search_url("黑色五葉草"))

    assert (await offered(session, factory, "ANi", 2)).picked is None


async def test_a_page_whose_name_is_not_recognised_is_listed_by_its_date(
    session: AsyncSession, roots: dict[str, Path]
) -> None:
    """《無職轉生》：搜尋頁寫「Ⅱ」，名字認不出，開播日落在播出期間。別部作品的頁不列。"""
    _, _, factory = await with_snapshot(session, roots, aired_clover())
    clover_pages(factory)
    searched(factory, clover(), (1433, "黑色五叶草"), (3999, "黑色Ⅱ 五叶草"), (77, "别部作品"))
    factory.rss_.pages[mikan.bangumi_url(77)] = page("别部作品", "4/1/2024", (ANI,))

    offers = await offered(session, factory, "ANi", None)
    named = await offered(session, factory, "ANi", 2)

    assert {one.id for one in offers.bangumi} == {1433, 3999}
    assert offers.unlisted == ()
    assert named.picked is not None and named.picked.bangumi_id == 3999


async def test_one_that_cannot_be_opened_is_named_and_means_asking(
    session: AsyncSession, roots: dict[str, Path]
) -> None:
    _, _, factory = await with_snapshot(session, roots, aired_clover())
    clover_pages(factory)
    searched(
        factory, clover(), (1433, "黑色五叶草"), (3999, "黑色五叶草 第二季"), (77, "黑色Ⅱ 五叶草")
    )

    offers = await offered(session, factory, "ANi", 2)

    assert offers.picked is None
    assert offers.unlisted == ("黑色Ⅱ 五叶草",)


async def test_the_chosen_page_is_not_looked_up_again(
    session: AsyncSession, roots: dict[str, Path]
) -> None:
    """核准照卡片帶的番組與季：搜尋頁之後變了也訂到同一頁。"""
    _, route, factory = await with_snapshot(session, roots, aired_clover())
    clover_pages(factory)
    searched(factory, clover(), (1433, "黑色五叶草"))

    done = await order(session, factory, route, bangumi_id=3999, season=2, now=NOW)

    assert isinstance(done, Subscription)
    assert (done.series.key, done.season) == ("mikan:3999:583", 2)
    assert mikan.search_url("黑色五葉草") not in factory.rss_.requested
    assert len(await feeds(session)) == 1
