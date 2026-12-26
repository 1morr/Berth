"""訂閱一部作品的命令：Mikan 的番組 × 字幕組、nyaa / acg.rip 的關鍵字搜尋，與以作品訂閱（brief §15
「從 Media 頁訂閱」、M3 票 19、M5.6 票 08、09；票 347 從 `services.rss` 搬出來）。

**只往一個方向匯入**：這裡匯入 `services.rss` 與 `services.bangumi`，它們不匯入這裡。訂閱建 Feed、
綁 RSS Series、寫下 Item 都用 `services.rss` 的那幾支；等著的 Item 只由它的 `submit_waiting` 送出，
這裡不另開一條送單的路。

命令的名字仍是 `rss.*`（`COMMAND_GROUP`）：存著的確認卡、給模型的工具清單與 API 都認它。
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from typing import Annotated, Any

from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnElement

from berth.adapters.http import ServiceError
from berth.adapters.rss import FeedItem, acgrip, mikan, nyaa
from berth.domain import (
    FeedItemStatus,
    FeedKind,
    MediaKind,
    MediaSnapshot,
    PrimeMode,
    RssRefusal,
    SkipCode,
)
from berth.models import Media, Route, RssFeed, RssItem, RssSeries, parse_media_id
from berth.models.types import utcnow
from berth.parser.bangumi import names as bangumi_names
from berth.parser.release import parse_release
from berth.parser.title import normalize_title
from berth.services.bangumi import BangumiView, match_bangumi, read_bangumi, subgroup_named
from berth.services.clients import ServiceClientFactory
from berth.services.commands import Effect, Flag, command
from berth.services.downloading import DownloadRound, download_round
from berth.services.rss import (
    FeedView,
    KindRoutes,
    RssRejectedError,
    SeriesView,
    backfill,
    bind_in_round,
    default_name,
    delete_feed,
    feed_view_of,
    home_feed,
    kind_of,
    parse_items,
    poll_feed,
    remember_names,
    routes_for,
    series_view,
    set_routes,
    skip_of,
    submit_waiting,
    subscribing,
    target,
    unread,
)

#: 命令名的前一半（`commands.group_of`）：搬檔之前就存著的確認卡寫的是 `rss.subscribe`。
COMMAND_GROUP = "rss"


# --- 從 Media 頁訂閱 ----------------------------------------------------


@dataclass(frozen=True, slots=True)
class ExcludedCount:
    """一種排除理由擋下了幾筆。"""

    code: SkipCode
    count: int


@dataclass(frozen=True, slots=True)
class SentRoute:
    """一條 Route 的 id 與名字：訂閱的集數實際送去哪裡（票 324）。"""

    id: int
    name: str


@dataclass(frozen=True, slots=True)
class Subscription:
    """訂閱 Mikan 番組 × 字幕組的結果：它所在的 Feed 與綁好的 RSS Series（`submitted` 含整季）。"""

    feed: FeedView
    series: SeriesView
    #: 這個 RSS Series 被排除條件擋下、沒有自動下載的，照理由分（M4 票 112）：畫面說出幾筆、
    #: 為什麼，指向「只下載現有的」。算的是整個 Series（就地綁定時含聚合 feed 之前擋下的），
    #: 不只這一次讀到的。照 `SkipCode` 的宣告順序，沒有的不列。
    excluded: tuple[ExcludedCount, ...]
    #: qBittorrent 沒收下的幾筆，不算在 `submitted` 裡。暫時的失敗之後自動再送（`jobs.retry_due`）。
    unsent: int = 0
    #: 以作品訂閱時照使用者說的第幾季核對出來的那一季；人改選別頁、或從作品頁訂的是 `None`。
    season: int | None = None
    #: 這次訂的 RSS Series 裡還有綁好而沒送出的（`_left`）；原因在 RSS 頁。
    pending: bool = False
    #: 實際送去的 Route。
    routes: tuple[SentRoute, ...] = ()


async def _can_subscribe_mikan(
    session: AsyncSession, *, bangumi_id: int, subgroup_id: int, media_id: str, route_id: int
) -> None:
    """`subscribe_mikan` 的乾跑：讀單一 feed 之前的檢查（讀不讀得到要真的去讀才知道）。"""
    await target(session, media_id, route_id)
    series = await session.scalar(
        select(RssSeries).where(RssSeries.key == _mikan_key(bangumi_id, subgroup_id))
    )
    if series is not None and series.media_id is not None:
        raise RssRejectedError(RssRefusal.SERIES_BOUND, series.media_id)
    if series is not None and await home_feed(session, series) is not None:
        return
    url = mikan.bangumi_feed_url(bangumi_id, subgroup_id)
    if await session.scalar(select(RssFeed.id).where(RssFeed.url == url)) is not None:
        raise RssRejectedError(RssRefusal.FEED_DUPLICATE, url)


def _mikan_key(bangumi_id: int, subgroup_id: int) -> str:
    return f"mikan:{bangumi_id}:{subgroup_id}"


@command(
    Effect.REVERSIBLE,
    flags={Flag.DOWNLOADS},
    about=(
        "Subscribe a work to one Mikan bangumi and subgroup: Berth reads the whole season, "
        "downloads what is out and keeps downloading new episodes into the route. Use ids "
        "taken from earlier tool results."
    ),
    refusals=(RssRefusal,),
    validate=_can_subscribe_mikan,
)
async def subscribe_mikan(
    session: AsyncSession,
    factory: ServiceClientFactory,
    *,
    bangumi_id: int,
    subgroup_id: int,
    media_id: str,
    route_id: int,
    user_id: int | None,
    actor: str,
    name: str = "",
    subgroup_name: str = "",
    now: datetime | None = None,
) -> Subscription:
    """從 Media 頁訂閱一個 Mikan 番組 × 字幕組（brief §15「從 Media 頁訂閱」、票 19）。

    `subgroup_name` 是畫面讓人挑的時候從番組頁讀過的名字（M4 票 13），記在 RSS Series 上；
    番組名由單一 feed 的 channel 標題來（`backfill`）。

    建它的單一 feed（`/RSS/Bangumi?bangumiId=&subgroupid=`）、當場長出那一個 RSS Series 並走
    `bind_series` 綁上，讀到的整季寫成這個 Feed 的 Item 送出。**鍵從網址就知道**：單一 feed 只有一個
    RSS Series，不必一筆一筆抓單集頁。整季一律補（票 12、M4 票 78）。

    **那個 RSS Series 已經在待綁定**（聚合 feed 帶過）時就地綁它，不多開一條 Feed：補舊集由
    `bind_series` 寫進它原本的 Feed。已經綁了是 `series_bound`。人在場，所以**讀不到單一 feed 就當場
    拒絕**（`feed_unreachable`），不留下沒讀過的 Feed 與沒有名字的 Series。

    **沒有單一的反向命令**：新建 Feed 那一條是 `delete_feed`（綁定留著），就地綁定那一條是
    `unbind_series`——拿前者撤銷後者會刪掉使用者的聚合 feed。已經送出的 Job 有自己的刪除範圍。
    """
    moment = now or utcnow()
    # 綁定與補舊集送出的是同一輪「正在下載」，不告訴按的人（M4 票 126）。
    async with download_round(session, presser=user_id, now=moment) as batch:
        return await _subscribe(
            session,
            factory,
            bangumi_id=bangumi_id,
            subgroup_id=subgroup_id,
            media_id=media_id,
            route_id=route_id,
            bound_by=actor,
            name=name,
            subgroup_name=subgroup_name,
            moment=moment,
            batch=batch,
        )


async def _subscribe(
    session: AsyncSession,
    factory: ServiceClientFactory,
    *,
    bangumi_id: int,
    subgroup_id: int,
    media_id: str,
    route_id: int,
    bound_by: str,
    name: str,
    subgroup_name: str,
    moment: datetime,
    batch: DownloadRound,
) -> Subscription:
    await _can_subscribe_mikan(
        session,
        bangumi_id=bangumi_id,
        subgroup_id=subgroup_id,
        media_id=media_id,
        route_id=route_id,
    )
    key = _mikan_key(bangumi_id, subgroup_id)
    series = await session.scalar(select(RssSeries).where(RssSeries.key == key))
    home = await home_feed(session, series) if series is not None else None
    if series is not None and home is not None:
        bound = await bind_in_round(
            session,
            factory,
            series.id,
            media_id=media_id,
            route_id=route_id,
            bound_by=bound_by,
            moment=moment,
            batch=batch,
        )
        await remember_names(session, series.id, "", subgroup_name)
        named = await session.get(RssSeries, series.id, populate_existing=True)
        assert named is not None
        return Subscription(
            feed=await feed_view_of(session, home.id),
            series=replace(
                await series_view(session, named), submitted=bound.submitted - batch.unsent
            ),
            excluded=await _excluded_counts(session, series.id),
            unsent=batch.unsent,
            pending=await _left(session, home.id, media_id, series_id=series.id),
            routes=await _sent_routes(session, home.id, media_id, route_id, series_id=series.id),
        )

    url = mikan.bangumi_feed_url(bangumi_id, subgroup_id)
    fetcher = factory.rss()
    try:
        try:
            season = mikan.parse_single_feed(await fetcher.fetch(url))
        except ServiceError as exc:
            raise unread(exc) from exc
        feed = RssFeed(
            name=name.strip() or default_name(url),
            url=url,
            kind=FeedKind.MIKAN,
            primed_at=moment,
            first_round=PrimeMode.ALL,
            last_polled_at=moment,
            first_listed_at=moment,
        )
        set_routes(feed, await _subscribed_routes(session, media_id, route_id, others=True))
        session.add(feed)
        if series is None:
            series = RssSeries(
                key=key,
                title_raw=season.items[0].title if season.items else "",
                mikan_bangumi_id=bangumi_id,
                mikan_subgroup_id=subgroup_id,
            )
            session.add(series)
        await session.flush()
        try:
            bound = await bind_in_round(
                session,
                factory,
                series.id,
                media_id=media_id,
                route_id=route_id,
                bound_by=bound_by,
                moment=moment,
                batch=batch,
            )
        except RssRejectedError:
            # 另一個分頁在這幾秒裡先綁了：剛加的 Feed 與 Series 都還沒 commit。
            await session.rollback()
            raise
        # 單一 feed 就是整季：讀到的每一筆照補舊集的規矩寫下（`known`），這一次也算補過。
        await backfill(session, feed, series, season, moment)
        await session.commit()
    finally:
        await fetcher.aclose()
    submitted = await submit_waiting(session, factory, RssItem.feed_id == feed.id, batch)
    await remember_names(session, series.id, "", subgroup_name)
    row = await session.get(RssSeries, series.id)
    assert row is not None
    return Subscription(
        feed=await feed_view_of(session, feed.id),
        series=replace(
            await series_view(session, row),
            submitted=bound.submitted + submitted - batch.unsent,
        ),
        excluded=await _excluded_counts(session, series.id),
        unsent=batch.unsent,
        pending=await _left(session, feed.id, media_id, series_id=series.id),
        routes=await _sent_routes(session, feed.id, media_id, route_id, series_id=series.id),
    )


async def _left(
    session: AsyncSession, feed_id: int, media_id: str, *, series_id: int | None = None
) -> bool:
    """這次訂的 RSS Series 裡，有沒有綁好而還沒送出的（`matched`）。只答有沒有：幾個、為什麼、會不會
    自己好，都看 RSS 頁。同一筆發佈已經從別的 Feed 送出的不算。"""
    rows = (
        await session.scalars(
            select(RssItem)
            .join(RssSeries, RssSeries.id == RssItem.series_id)
            .where(
                RssSeries.media_id == media_id,
                _carried(feed_id, series_id),
                RssItem.status.in_((FeedItemStatus.MATCHED, FeedItemStatus.DOWNLOADED)),
            )
        )
    ).all()
    went = {
        value
        for row in rows
        if row.status is FeedItemStatus.DOWNLOADED
        for value in (row.info_hash, row.guid, row.torrent_url)
        if value
    }
    return any(
        row.status is FeedItemStatus.MATCHED
        and went.isdisjoint((row.info_hash, row.guid, row.torrent_url))
        for row in rows
    )


def _carried(feed_id: int, series_id: int | None) -> ColumnElement[bool]:
    """這次訂的是哪幾個 RSS Series：Mikan 是那一個，關鍵字是這條 Feed 帶到的。"""
    if series_id is not None:
        return RssSeries.id == series_id
    return RssSeries.id.in_(select(RssItem.series_id).where(RssItem.feed_id == feed_id))


async def _sent_routes(
    session: AsyncSession,
    feed_id: int,
    media_id: str,
    route_id: int,
    *,
    series_id: int | None = None,
) -> tuple[SentRoute, ...]:
    """這條訂閱的集數實際送去哪裡：綁在這部作品上的 RSS Series 各自的 Route。早就綁好的照它原本的，
    不看這次選的；一個都還沒長出來時才是這次選的那一條。"""
    rows = (
        await session.execute(
            select(Route.id, Route.name)
            .join(RssSeries, RssSeries.route_id == Route.id)
            .where(RssSeries.media_id == media_id, _carried(feed_id, series_id))
            .distinct()
            .order_by(Route.id)
        )
    ).tuples()
    found = tuple(SentRoute(id=route, name=name) for route, name in rows)
    if found:
        return found
    chosen = await session.get(Route, route_id)
    return (SentRoute(id=chosen.id, name=chosen.name),) if chosen is not None else ()


# 只讀：確認卡的預覽用，按下去之前說出有些發佈不照這次選的 Route 走。
@command(Effect.READ, flags={Flag.INTERNAL})
async def bound_groups(session: AsyncSession, media_id: str) -> dict[str, tuple[SentRoute, ...]]:
    """這部作品在關鍵字站上已經綁好的字幕組（正規化後的名字）→ 它綁過的每一條 Route。

    只說綁過哪幾條，不預測這次搜到的會去哪一條：綁的是 RSS Series（發佈名的骨幹加字幕組，兩個站
    共用），同一組換了季名就是另一個，照這次選的走。Mikan 的不算：綁過的本來就不列在卡片上。
    """
    rows = (
        await session.execute(
            select(RssSeries, Route)
            .join(Route, Route.id == RssSeries.route_id)
            .where(RssSeries.media_id == media_id, RssSeries.mikan_bangumi_id.is_(None))
            .order_by(Route.id)
        )
    ).tuples()
    found: dict[str, dict[int, SentRoute]] = {}
    for series, route in rows:
        routes = found.setdefault(normalize_title(_subgroup_of(series)), {})
        routes[route.id] = SentRoute(id=route.id, name=route.name)
    return {group: tuple(routes.values()) for group, routes in found.items()}


async def _can_subscribe(session: AsyncSession, *, media_id: str, route_id: int) -> None:
    """`subscribe` 的乾跑：作品與 Route 的檢查。番組要找過 Mikan 才知道，留給執行時說。"""
    await target(session, media_id, route_id)


# --- 以作品訂閱：Mikan 找不到就退到關鍵字站（M5.6 票 08、09） ---


@dataclass(frozen=True, slots=True)
class SubscriptionOffer:
    """以作品訂閱時可以選的一個字幕組，帶著它是哪一個來源找到的（M5.6 票 09）。

    卡片與命令共用這一份：卡片照它畫選項，核准時照選項的 `source` 與 `term` 解回同一條路。
    """

    kind: FeedKind
    #: 關鍵字站的搜尋詞；Mikan 是空字串。
    term: str
    name: str
    releases: int
    updated: date | None
    latest: str
    #: 關鍵字訂閱的第一批（新的在前）；Mikan 是空的（整季）。
    titles: tuple[str, ...]
    #: Mikan 的字幕組 id；關鍵字站是 `None`。
    subgroup_id: int | None = None
    #: 這一組的 RSS Series 已經綁在別的作品上；Mikan 才有。卡片上不列（訂了也是 `series_bound`）。
    bound_to: str | None = None
    #: 這一組在哪一頁番組上；關鍵字站是 `None`。核准時照它讀那一頁，不再用名字重找。
    bangumi_id: int | None = None
    #: `releases` 只是下限（番組頁列滿了）；關鍵字站一律是確切的。
    at_least: bool = False
    #: 這一組（關鍵字站）有些發佈已經綁在這部作品上的 Route：綁過的不照卡片上選的走（票 324）。
    bound_routes: tuple[SentRoute, ...] = ()


@dataclass(frozen=True, slots=True)
class BangumiChoice:
    """要人選是哪一季時的一個候選番組。"""

    id: int
    title: str
    #: 番組頁的「放送开始」。讀不到是 `None`。
    premiere: date | None
    #: 番組頁打得開。打不開的列出來但選不了。
    readable: bool


@dataclass(frozen=True, slots=True)
class SubscriptionOffers:
    """一次以作品訂閱時找到的字幕組，照卡片上的順序：Mikan、nyaa、acg.rip。"""

    offers: tuple[SubscriptionOffer, ...]
    #: 不知道要哪一季時的候選番組，開播晚的在前；空的是不必問（只有一頁，或 Mikan 上沒有）。
    bangumi: tuple[BangumiChoice, ...] = ()
    #: 沒有讀到的番組名：不在 `bangumi` 裡，要說出來。
    unlisted: tuple[str, ...] = ()
    #: 使用者說的第幾季核對得上的那一頁（`bangumi` 裡的一個）；`None` 是要人選，或不必問。
    picked: PickedSeason | None = None


@dataclass(frozen=True, slots=True)
class PickedSeason:
    """使用者說的第幾季對上的那一頁番組，與那一季在 TMDB 是哪幾集（票 324）。"""

    bangumi_id: int
    #: 使用者說的第幾季。
    season: int
    #: TMDB 的季號：TMDB 把後面幾季併成一季時與上面不同。
    tmdb_season: int
    first_episode: int
    last_episode: int


#: 退回關鍵字站時每個站最多試幾個名字：每個名字真的讀一次站上的搜尋頁。
MAX_KEYWORD_TERMS = 2


def keyword_terms(snapshot: MediaSnapshot) -> dict[FeedKind, tuple[str, ...]]:
    """退回關鍵字來源時，兩個站各拿哪幾個名字搜（M5.6 票 09）。

    acg.rip 的發佈名多數是中文、nyaa 的是原文或英文，所以兩邊從不同的名字開始；名字與 Mikan
    那一輪同一份（`parser.bangumi.names`：拆掉季名、去重、中文優先），各取前 `MAX_KEYWORD_TERMS`
    個。第一個有字幕組的名字就夠了，站上沒有才往後試。
    """
    return {
        FeedKind.NYAA: bangumi_names(snapshot, latin_first=True)[:MAX_KEYWORD_TERMS],
        FeedKind.ACGRIP: bangumi_names(snapshot)[:MAX_KEYWORD_TERMS],
    }


def offer_named(offers: SubscriptionOffers, subgroup: str) -> SubscriptionOffer | None:
    """卡片預選與核准時解回的那一個：名字正規化後相等（同一套 `normalize_title`）。

    兩條路都有同一個字幕組時取先在卡片上的那一個（Mikan、nyaa、acg.rip 的順序）。挑好了是哪一季時，
    別季的番組頁不算。
    """
    wanted = normalize_title(subgroup)
    if not wanted:
        return None
    return next(
        (
            offer
            for offer in offers.offers
            if normalize_title(offer.name) == wanted
            and (
                offers.picked is None
                or offer.bangumi_id is None
                or offer.bangumi_id == offers.picked.bangumi_id
            )
        ),
        None,
    )


def _mikan_offers(view: BangumiView) -> list[SubscriptionOffer]:
    return [
        SubscriptionOffer(
            kind=FeedKind.MIKAN,
            term="",
            name=group.name,
            releases=group.releases,
            updated=group.updated,
            latest=group.latest,
            titles=(),
            subgroup_id=group.id,
            bound_to=group.bound_to,
            bangumi_id=view.id,
            at_least=group.at_least,
        )
        for group in view.subgroups
    ]


async def _keyword_offers(
    factory: ServiceClientFactory, snapshot: MediaSnapshot
) -> tuple[list[SubscriptionOffer], int, RssRejectedError | None]:
    """兩個關鍵字站各試前面幾個名字，第一個有字幕組的名字就夠了。

    回（找到的字幕組、有回應的幾次、第一次讀不到的那一次）。讀不到一次不擋其餘的：站上偶爾一次
    逾時不該讓整張卡出不來（與 `bangumi._search` 同一個取捨）。
    """
    offers: list[SubscriptionOffer] = []
    answered = 0
    failure: RssRejectedError | None = None
    for kind, terms in keyword_terms(snapshot).items():
        for term in terms:
            try:
                found = await search_subgroups(factory, kind=kind, term=term)
            except RssRejectedError as exc:
                failure = failure or exc
                continue
            answered += 1
            if found:
                offers.extend(
                    SubscriptionOffer(
                        kind=kind,
                        term=term,
                        name=group.name,
                        releases=group.releases,
                        updated=group.updated,
                        latest=group.latest,
                        titles=group.titles,
                    )
                    for group in found
                )
                break
    return offers, answered, failure


# 只讀：以作品訂閱時要找哪些來源、各有哪些字幕組，`rss.subscribe` 與確認卡的預覽自己叫它。
@command(Effect.READ, flags={Flag.INTERNAL})
async def subscription_offers(
    session: AsyncSession,
    factory: ServiceClientFactory,
    media_id: str,
    subgroup: str,
    season: int | None = None,
    *,
    now: datetime | None = None,
) -> SubscriptionOffers:
    """作品 → 訂閱可以選的來源與字幕組（M5.6 票 08、09）。

    先用作品的名字找 Mikan 的番組（`services.bangumi.match_bangumi`）：找到而且有 `subgroup`
    這個字幕組時就只有 Mikan 的選項；確認不了是哪一頁時每一頁都列，`bangumi` 是要人選的那幾頁。
    `season` 是使用者說的第幾季：核對得上時 `picked` 是那一頁，其餘的頁照列，人可以改選。
    找不到番組、番組上沒有這個字幕組、或第一季那一頁不在清單上時，改問 nyaa 與 acg.rip
    的關鍵字搜尋，兩條路的字幕組一起列出來——Mikan 那一頁的照樣列（人也可能想改訂別組）。

    **整個讀不到 Mikan 不退回關鍵字**（只有幾次搜尋讀不到、其餘沒結果時會）：
    分不出「站上沒有」與「暫時讀不到」，模型會照 `feed_unreachable`
    處理。關鍵字站讀不到的才跳過：至少一個站有回應就是讀得到，一個都沒有才是 `feed_unreachable`；
    讀得到而一個字幕組都沒有是 `subgroups_not_found`。
    """
    media = await session.get(Media, media_id)
    if media is None:
        raise RssRejectedError(RssRefusal.MEDIA_MISSING, media_id)
    snapshot = media.snapshot()
    offers: list[SubscriptionOffer] = []
    asked: tuple[BangumiChoice, ...] = ()
    unlisted: tuple[str, ...] = ()
    unread_mikan: RssRejectedError | None = None
    picked: PickedSeason | None = None
    try:
        match = await match_bangumi(session, factory, media_id, season, now=now)
    except RssRejectedError as exc:
        if exc.reason not in (
            RssRefusal.BANGUMI_NOT_FOUND,
            RssRefusal.BANGUMI_WITHOUT_SUBGROUPS,
        ):
            raise
    else:
        for page in match.pages:
            offers.extend(_mikan_offers(page.view))
        unlisted = match.unlisted
        unread_mikan = match.failure
        if season is not None and match.picked is not None and match.span is not None:
            picked = PickedSeason(
                bangumi_id=match.picked.view.id,
                season=season,
                tmdb_season=match.span.season,
                first_episode=match.span.first,
                last_episode=match.span.last,
            )
        if match.picked is None or picked is not None:
            asked = tuple(
                BangumiChoice(
                    id=page.view.id,
                    title=page.view.title,
                    premiere=page.premiere,
                    readable=page.readable,
                )
                for page in match.pages
            )
        if match.picked is not None:
            enough = subgroup_named(match.picked.view, subgroup) is not None
        else:
            enough = match.first_season and any(
                subgroup_named(page.view, subgroup) is not None for page in match.pages
            )
        if enough:
            return SubscriptionOffers(
                offers=tuple(offers), bangumi=asked, unlisted=unlisted, picked=picked
            )
    found, answered, failure = await _keyword_offers(factory, snapshot)
    bound = await bound_groups(session, media_id)
    offers.extend(
        replace(offer, bound_routes=bound.get(normalize_title(offer.name), ())) for offer in found
    )
    if not offers:
        if unread_mikan is not None:
            raise unread_mikan
        if answered == 0 and failure is not None:
            raise failure
        raise RssRejectedError(RssRefusal.SUBGROUPS_NOT_FOUND, snapshot.title)
    return SubscriptionOffers(
        offers=tuple(offers),
        bangumi=asked,
        unlisted=unlisted,
        picked=picked,
    )


@command(
    Effect.REVERSIBLE,
    flags={Flag.DOWNLOADS},
    about=(
        "Subscribe a work: give the work's id, the subgroup you recommend, and the season when "
        "the user named one or accepted a recommendation that did; never fill it in from your "
        "own guess, because Berth can check the air dates but not what the user meant. Berth "
        "finds the bangumi on Mikan by the work's titles and checks the season against air "
        "dates; when it cannot be sure, or no season was named, the card asks the user which "
        "one, so never guess it. When Mikan has no bangumi for the work, or none of its "
        "subgroups is the one you named, Berth also searches nyaa and acg.rip by keyword. The "
        "card lists every subgroup it found with its source (Mikan, nyaa, acgrip) and the user "
        "picks one. From Mikan it downloads the whole season that is out and then new episodes."
        " From a keyword search it only follows what comes next, unless the user chooses on the"
        " card to download what is already out. When no source has a subgroup it refuses and "
        "says why."
    ),
    refusals=(RssRefusal,),
    validate=_can_subscribe,
)
async def subscribe(
    session: AsyncSession,
    factory: ServiceClientFactory,
    *,
    media_id: str,
    subgroup: Annotated[str, Field(min_length=1, pattern=r"\S")],
    route_id: int,
    user_id: int | None,
    actor: str,
    kind: FeedKind | None = None,
    term: str = "",
    bangumi_id: int | None = None,
    season: int | None = None,
    first_batch: PrimeMode = PrimeMode.LATER,
    now: datetime | None = None,
) -> Subscription | KeywordSubscription:
    """以作品訂閱（M5.6 票 08、09）：模型只說要訂哪部、要哪個字幕組。

    「用作品的名字搜番組」在 `services.bangumi.match_bangumi`。`season` 是使用者說的第幾季，核對得上
    才照它挑（票 324）。**確認不了是哪一頁時不挑**：沒帶 `bangumi_id` 就是 `bangumi_required`。帶了
    `bangumi_id`（卡片一定帶）就只讀那一頁，不再用名字重找；那一頁讀不到是
    `feed_unreachable`，不改訂別的。找到番組就走 `subscribe_mikan` 的那一支
    `_subscribe`：同一條單一 feed、
    同一個 RSS Series、同一套補舊集。Mikan 沒有這個字幕組時退回關鍵字站（票 09），走
    `subscribe_search` 的同一支：一個字幕組一條搜尋 feed，第一批照卡上列出的送出。

    `subgroup` 是番組頁或發佈名上的字幕組名。卡片上人改選的那一個與它來自哪一個站、哪一個搜尋詞
    蓋掉的都是這幾格，所以核准之後照樣從這裡解；`kind` 沒給（模型那一條）時伺服器自己找
    （`subscription_offers`）。Mikan 上沒有那一組是 `subgroup_not_found`。

    `kind`、`term`、`bangumi_id`、`first_batch` 都不在給模型的卡片列裡
    （`agent.WorkSubscriptionRow`）：來源與搜尋詞由伺服器找，哪一季與第一輪由人在卡上選（第一輪只有
    關鍵字那條路看得到，Mikan 一律整季）。第一輪沒給就只追之後的：
    關鍵字搜的是不帶季名的作品名，現有的可能混著舊季，要人明白說「全部」才送。
    """
    if bangumi_id is not None:
        kind = FeedKind.MIKAN
    if kind is None or (kind is not FeedKind.MIKAN and not term.strip()):
        offers = await subscription_offers(session, factory, media_id, subgroup, season, now=now)
        offer = offer_named(offers, subgroup)
        if offers.bangumi and offers.picked is None:
            raise RssRejectedError(RssRefusal.BANGUMI_REQUIRED, media_id)
        if offer is None:
            raise RssRejectedError(RssRefusal.SUBGROUP_NOT_FOUND, subgroup)
        kind, term, bangumi_id = offer.kind, offer.term, offer.bangumi_id
    moment = now or utcnow()
    if kind is not FeedKind.MIKAN:
        return await _subscribe_search(
            session,
            factory,
            kind=kind,
            term=term,
            media_id=media_id,
            route_id=route_id,
            subgroup=subgroup,
            user_id=user_id,
            first_batch=first_batch,
            now=moment,
        )
    if bangumi_id is None:
        match = await match_bangumi(session, factory, media_id, season, now=now)
        if not match.pages and match.failure is not None:
            raise match.failure
        if match.picked is None:
            raise RssRejectedError(RssRefusal.BANGUMI_REQUIRED, media_id)
        view = match.picked.view
    else:
        view = await read_bangumi(session, factory, bangumi_id)
    group = subgroup_named(view, subgroup)
    if group is None:
        raise RssRejectedError(RssRefusal.SUBGROUP_NOT_FOUND, subgroup)
    async with download_round(session, presser=user_id, now=moment) as batch:
        done = await _subscribe(
            session,
            factory,
            bangumi_id=view.id,
            subgroup_id=group.id,
            media_id=media_id,
            route_id=route_id,
            bound_by=actor,
            name="",
            subgroup_name=group.name,
            moment=moment,
            batch=batch,
        )
    return replace(done, season=season)


async def _excluded_counts(session: AsyncSession, series_id: int) -> tuple[ExcludedCount, ...]:
    rows = await session.scalars(
        select(RssItem).where(
            RssItem.series_id == series_id, RssItem.status == FeedItemStatus.EXCLUDED
        )
    )
    counts = Counter(skip.code for row in rows if (skip := skip_of(row)) is not None)
    return tuple(ExcludedCount(code=code, count=counts[code]) for code in SkipCode if counts[code])


def _search_url(kind: FeedKind, term: str) -> str:
    match kind:
        case FeedKind.NYAA:
            return nyaa.search_url(term.strip())
        case FeedKind.ACGRIP:
            return acgrip.search_url(term.strip())
        case FeedKind.MIKAN:
            raise RssRejectedError(RssRefusal.FEED_UNSUPPORTED, "mikan has no search feed")


async def _can_subscribe_search(
    session: AsyncSession,
    *,
    kind: FeedKind,
    term: str,
    media_id: str,
    route_id: int,
    subgroup: str,
) -> None:
    """`subscribe_search` 的乾跑：建 Feed 之前的檢查。字幕組只驗不是空的（輸入模型）：沒搜到的
    字幕組也訂得了（還沒出第一集的），讓人挑的選項是這一次搜到的（`search_subgroups`）。"""
    await target(session, media_id, route_id)
    url = _search_url(kind, term)
    if await session.scalar(select(RssFeed.id).where(RssFeed.url == url)) is None:
        return
    if await _unfinished(session, url, media_id, subgroup) is None:
        raise RssRejectedError(RssRefusal.FEED_DUPLICATE, url)


@command(
    Effect.REVERSIBLE,
    inverse="rss.delete_feed",
    # 選了 `all` 時建好就送第一批（人在作品頁或卡片上看過了）。
    flags={Flag.DOWNLOADS},
    about=(
        "Subscribe a work to one subgroup's releases in a nyaa or acgrip keyword search feed, "
        "for works Mikan does not carry. Give the subgroup you recommend as it appears in "
        "release names; the card lists every subgroup the search finds and the user picks "
        "one. Only that subgroup is bound. It only follows what comes next, unless first_batch "
        "is all, which also downloads its releases already out."
    ),
    refusals=(RssRefusal,),
    validate=_can_subscribe_search,
)
async def subscribe_search(
    session: AsyncSession,
    factory: ServiceClientFactory,
    *,
    kind: FeedKind,
    term: str,
    media_id: str,
    route_id: int,
    subgroup: Annotated[str, Field(min_length=1, pattern=r"\S")],
    user_id: int | None,
    first_batch: PrimeMode = PrimeMode.LATER,
    now: datetime | None = None,
) -> FeedView:
    """從 Media 頁或對話以作品的標題建一條 Nyaa / acg.rip 搜尋 feed，只收一個字幕組（brief §15、
    票 19、M5 票 26）。

    Feed 記下作品、Route、這個人與字幕組（`RssFeed.subgroup`）：別組的發佈不寫，那一組長出的 RSS
    Series 直接綁上（`_prebind`）。**當場讀一輪，第一輪也當場選**：第一批（作品頁或卡片上列出的
    發佈名）人看過了，`first_batch` 是他在那裡選的——「下載這些並追之後的」（`all`）或「只追
    之後的」（`later`，沒說就是它），
    做的事同 RSS 頁第一輪（`prime_feed`），不必再到 RSS 頁按。這一組的 RSS Series 別的 Feed
    先長出、還在待綁定時一起綁上，它等著的舊集也照這個選擇送或略過。選 `all` 時這一輪
    綁上的 Series 記成第一批已確認（`confirmed`）：人看過的就是要入庫的那幾集；選 `later` 的入庫
    的是之後的集數，照一般規則走第一批。送出的是按下去那一刻 feed 上的，列出的那一份不是上限：
    之間新出的也送，已經有 Job 的、被排除條件擋下的不送。

    **讀不到就不建**（`feed_unreachable`，同 Mikan 的訂閱）：人在場，第一輪選不了的 Feed 不留下。
    """
    done = await _subscribe_search(
        session,
        factory,
        kind=kind,
        term=term,
        media_id=media_id,
        route_id=route_id,
        subgroup=subgroup,
        user_id=user_id,
        first_batch=first_batch,
        now=now or utcnow(),
    )
    return done.feed


@dataclass(frozen=True, slots=True)
class KeywordSubscription:
    """以作品訂閱走關鍵字那一條的結果。確認卡照它說做了什麼，不拿提出時的預覽推測。"""

    feed: FeedView
    #: 實際用的第一輪。
    first_batch: PrimeMode
    #: 這一次送進 qBittorrent 幾筆，含一起綁上的 RSS Series 在別的 Feed 裡等著的。
    submitted: int
    #: qBittorrent 沒收下的幾筆。暫時的失敗之後自動再送（`jobs.retry_due`）。
    unsent: int
    #: `submitted` 裡有幾筆是別的 Feed 剛抓到、不在這次清單上的新一集（票 324）。
    elsewhere: int = 0
    #: 這次訂的 RSS Series 裡還有綁好而沒送出的（`_left`）；原因在 RSS 頁。
    pending: bool = False
    #: 實際送去的 Route：早就綁好的字幕組照它原本的，不是這次選的。
    routes: tuple[SentRoute, ...] = ()


async def _unfinished(
    session: AsyncSession, url: str, media_id: str, subgroup: str
) -> RssFeed | None:
    """同一個搜尋、同一部作品、同一個字幕組，上一次訂到一半就中斷的那一列；沒有是 `None`。

    中斷的樣子：還沒讀到過站上，或還沒選過第一輪（0.5.2 以前先讀才選），而這個行程沒有正在訂它。
    別的字幕組訂到一半的不接手：那一列裡等著的是舊組的，人這次沒有選它。
    """
    feed: RssFeed | None = await session.scalar(select(RssFeed).where(RssFeed.url == url))
    if feed is None or feed.media_id != media_id or feed.id in subscribing:
        return None
    if normalize_title(feed.subgroup) != normalize_title(subgroup):
        return None
    if feed.first_round is not None and feed.first_listed_at is not None:
        return None
    return feed


#: 接手訂到一半的那一列時會改的幾格：讀不到站上就寫回原本的。
_CHOSEN = (
    "name",
    "user_id",
    "subgroup",
    "first_round",
    "primed_at",
    "tv_route_id",
    "movie_route_id",
)


async def _subscribe_search(
    session: AsyncSession,
    factory: ServiceClientFactory,
    *,
    kind: FeedKind,
    term: str,
    media_id: str,
    route_id: int,
    subgroup: str,
    user_id: int | None,
    first_batch: PrimeMode,
    now: datetime,
) -> KeywordSubscription:
    await _can_subscribe_search(
        session, kind=kind, term=term, media_id=media_id, route_id=route_id, subgroup=subgroup
    )
    chosen = subgroup.strip()
    url = _search_url(kind, term)
    feed = await _unfinished(session, url, media_id, chosen)
    # `Any`：這幾格的型別各不相同，原樣寫回同一格。
    before: dict[str, Any] | None = (
        {name: getattr(feed, name) for name in _CHOSEN} if feed is not None else None
    )
    if feed is None:
        feed = RssFeed(url=url, kind=kind, media_id=media_id)
    feed.name = f"{default_name(url)} · {term.strip()} · {chosen}"
    feed.user_id = user_id
    feed.subgroup = chosen
    # 選了什麼在第一次讀站之前就寫下：中途重啟時背景輪詢照它接完。
    feed.first_round = first_batch
    feed.primed_at = now
    # 它只用得到作品那一種（`_route_kinds`）：另一格留空。
    set_routes(feed, await _subscribed_routes(session, media_id, route_id, others=False))
    session.add(feed)
    feed_id: int | None = None
    try:
        try:
            await session.flush()
            feed_id = feed.id
            # commit 之前就標：背景 poller 一看得到這一列就可能去讀它。
            subscribing.add(feed_id)
            await session.commit()
        except IntegrityError as exc:
            # 檢查之後、commit 之前別人建了同一條（M5 票 24：同一步並行的兩個工具呼叫）：
            # 由 `rss_feeds.url` 的 unique 判，與檢查擋下的是同一個拒絕；別的約束照原樣丟。
            await session.rollback()
            if await session.scalar(select(RssFeed.id).where(RssFeed.url == url)) is None:
                raise
            raise RssRejectedError(RssRefusal.FEED_DUPLICATE, url) from exc
        polled = await poll_feed(session, factory, feed_id, user_id=user_id, now=now)
    finally:
        if feed_id is not None:
            subscribing.discard(feed_id)
    if polled.failed:
        if before is None:
            await delete_feed(session, feed_id)
        else:
            await session.execute(update(RssFeed).where(RssFeed.id == feed_id).values(before))
            await session.commit()
        raise RssRejectedError(RssRefusal.FEED_UNREACHABLE, polled.failed)
    if first_batch is PrimeMode.ALL:
        await session.execute(
            update(RssSeries)
            .where(
                RssSeries.media_id == media_id,
                RssSeries.id.in_(select(RssItem.series_id).where(RssItem.feed_id == feed.id)),
            )
            .values(confirmed=True)
        )
        await session.commit()
    return KeywordSubscription(
        feed=await feed_view_of(session, feed.id),
        first_batch=first_batch,
        submitted=polled.submitted - polled.unsent,
        unsent=polled.unsent,
        elsewhere=polled.elsewhere,
        pending=await _left(session, feed_id, media_id),
        routes=await _sent_routes(session, feed_id, media_id, route_id),
    )


@dataclass(frozen=True, slots=True)
class SearchSubgroup:
    """一次關鍵字搜尋裡的一個字幕組（M5 票 26）：確認卡讓人挑的那一個選項。"""

    #: 發佈名裡的寫法（最新那一筆的），訂閱照它比對（`parser.binding.of_group`）。
    name: str
    releases: int
    #: 最新一筆的發佈日；站上沒報是 `None`。
    updated: date | None
    latest: str
    #: 這一組的每一筆發佈名，新的在前：訂閱它、按下確認就送出的第一批。
    titles: tuple[str, ...]


@command(
    Effect.READ,
    about=(
        "Read one nyaa or acgrip keyword search and list the subgroups releasing in it: "
        "each one's release count, last update, latest release and every release name."
    ),
    refusals=(RssRefusal,),
)
async def search_subgroups(
    factory: ServiceClientFactory, *, kind: FeedKind, term: str
) -> tuple[SearchSubgroup, ...]:
    """這一次 Nyaa / acg.rip 搜尋裡的字幕組，筆數多的在前（同數照最近更新）。讀不出組名的發佈不算
    任何一組。作品頁訂閱與確認卡讓人挑的就是這一份（M5 票 26）。讀不到是 `feed_unreachable`：
    人在場，列不出第一批就不訂。"""
    fetcher = factory.rss()
    try:
        try:
            found = parse_items(kind, await fetcher.fetch(_search_url(kind, term)))
        except ServiceError as exc:
            raise unread(exc) from exc
    finally:
        await fetcher.aclose()
    groups: dict[str, list[FeedItem]] = {}
    for item in found:
        group = parse_release(item.title).group
        if group:
            groups.setdefault(normalize_title(group), []).append(item)
    views = []
    for items in groups.values():
        newest = sorted(items, key=_published, reverse=True)
        latest = newest[0]
        views.append(
            SearchSubgroup(
                name=parse_release(latest.title).group,
                releases=len(newest),
                updated=latest.published_at.date() if latest.published_at else None,
                latest=latest.title,
                titles=tuple(item.title for item in newest),
            )
        )
    return tuple(
        sorted(views, key=lambda view: (view.releases, view.updated or date.min), reverse=True)
    )


def _published(item: FeedItem) -> datetime:
    return item.published_at or datetime.min.replace(tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class SubscriptionRef:
    """一部作品現有的一條訂閱（M5 票 26：訂閱之前說出來，由人決定留不留）。"""

    feed_id: int
    #: Feed 的名字。網址不給：聚合 feed 的網址帶 token。
    name: str
    kind: FeedKind
    #: 這條訂閱收的字幕組；空字串是搜到的每一組都收（票 26 之前的關鍵字 Feed）。
    subgroup: str
    #: 綁的是哪一部（票 28：不帶作品列每一條時模型要它）。Feed 還沒綁任何作品是空字串；
    #: 票 28 之前存的確認卡沒有這兩格。
    media_id: str = ""
    #: 那一部的標題（TMDB 快照的顯示用標題）。
    title: str = ""


@command(
    Effect.READ,
    about=(
        "List RSS subscriptions: each feed's id, name, site, the subgroup it takes (empty "
        "means every subgroup the search finds) and the work it is for (media_id, title). "
        "Pass media_id for one work's subscriptions; leave it empty for every subscription. "
        "Check before subscribing a work again; delete_feed removes one."
    ),
)
async def list_subscriptions(
    session: AsyncSession, media_id: str = ""
) -> tuple[SubscriptionRef, ...]:
    """這部作品現在被哪幾條 Feed 訂著，照 Feed 建立的順序：預先綁定它的關鍵字 Feed，與帶著綁到它的
    RSS Series 的 Feed（Mikan 的單一 feed、聚合 feed）。一條 Feed 帶著好幾個綁到它的 Series 時
    一個字幕組一列。`media_id` 空的是每一條訂閱（`_every_subscription`，票 28）。"""
    every = await _every_subscription(session)
    return every if not media_id else tuple(row for row in every if row.media_id == media_id)


@command(Effect.READ, flags={Flag.INTERNAL})
async def subscribed_media(session: AsyncSession, media_ids: Iterable[str]) -> frozenset[str]:
    """這幾部作品裡，哪幾部現在有一條訂閱（時間表的「已訂閱」，M5.5 票 09）。

    與 `_every_subscription` 同一個來源：預先綁定作品的 Feed，或帶著綁到它的 RSS Series 的 Feed（經
    Feed Item 走過去）。所以刪掉 Feed 就不算了，即使 RSS Series 與它的綁定還留著（`delete_feed`）。
    一次問一整週，不逐部組清單。
    """
    wanted = {media_id for media_id in media_ids if media_id}
    if not wanted:
        return frozenset()
    bound = await session.scalars(
        select(RssFeed.media_id).where(RssFeed.media_id.in_(wanted)).distinct()
    )
    carried = await session.scalars(
        select(RssSeries.media_id)
        .join(RssItem, RssItem.series_id == RssSeries.id)
        .where(RssSeries.media_id.in_(wanted))
        .distinct()
    )
    return frozenset(media_id for media_id in (*bound, *carried) if media_id is not None)


async def _every_subscription(session: AsyncSession) -> tuple[SubscriptionRef, ...]:
    """每一條 Feed，照建立的順序：預先綁定作品的一列；帶著綁到（別的）作品的 RSS Series 的，一部作品
    一個字幕組一列；兩者都沒有的（還沒綁的聚合 feed、手動加的）照 Feed 自己一列，作品空的。
    一部作品的那幾列（`list_subscriptions(media_id)`）就是從這裡挑，兩種問法的答案一致。"""
    feeds = list(await session.scalars(select(RssFeed).order_by(RssFeed.created_at, RssFeed.id)))
    carried = (
        await session.execute(
            select(RssItem.feed_id, RssSeries)
            .join(RssSeries, RssSeries.id == RssItem.series_id)
            .where(RssSeries.media_id.is_not(None))
            .distinct()
        )
    ).tuples()
    series_of: dict[int, set[tuple[str, str]]] = {}
    for feed_id, series in carried:
        assert series.media_id is not None  # `where` 擋掉了 NULL
        series_of.setdefault(feed_id, set()).add((series.media_id, _subgroup_of(series)))
    works = {feed.media_id for feed in feeds if feed.media_id} | {
        work for pairs in series_of.values() for work, _ in pairs
    }
    title = await _titles(session, sorted(works))
    found: list[SubscriptionRef] = []
    for feed in feeds:
        own = [(feed.media_id, feed.subgroup)] if feed.media_id else []
        others = sorted(pair for pair in series_of.get(feed.id, set()) if pair[0] != feed.media_id)
        pairs = own + others or [("", feed.subgroup)]
        found.extend(
            SubscriptionRef(
                feed_id=feed.id,
                name=feed.name,
                kind=feed.kind,
                subgroup=subgroup,
                media_id=work,
                title=title.get(work, ""),
            )
            for work, subgroup in pairs
        )
    return tuple(found)


async def _titles(session: AsyncSession, works: Sequence[str]) -> dict[str, str]:
    rows = await session.scalars(select(Media).where(Media.id.in_(list(works))))
    return {row.id: row.snapshot().title for row in rows}


# 加 Feed 的確認卡預覽（M5 票 26）：只讀；不是給人或 AI 按的命令。
@command(Effect.READ, flags={Flag.INTERNAL})
async def subscriptions_of_feed_url(session: AsyncSession, url: str) -> tuple[SubscriptionRef, ...]:
    """要加的網址是某個 Mikan 番組的單一 feed、而那個番組（任一個字幕組）已經綁在作品上時，那幾部
    作品現有的訂閱（`list_subscriptions`）。其他網址看不出是哪一部作品，是空的。"""
    ids = mikan.feed_ids(url) if kind_of(url.strip()) is FeedKind.MIKAN else None
    if ids is None:
        return ()
    works = await session.scalars(
        select(RssSeries.media_id)
        .where(RssSeries.mikan_bangumi_id == ids[0], RssSeries.media_id.is_not(None))
        .distinct()
        .order_by(RssSeries.media_id)
    )
    found: dict[tuple[int, str], SubscriptionRef] = {}
    for media_id in works:
        assert media_id is not None
        for ref in await list_subscriptions(session, media_id):
            found.setdefault((ref.feed_id, ref.subgroup), ref)
    return tuple(found.values())


def _subgroup_of(series: RssSeries) -> str:
    """RSS Series 的字幕組：Mikan 記下的名字，其他來源讀長出它的那一筆發佈名。"""
    return series.mikan_subgroup_name or parse_release(series.title_raw).group


async def _subscribed_routes(
    session: AsyncSession, media_id: str, route_id: int, *, others: bool
) -> KindRoutes:
    """從 Media 頁訂閱建的 Feed 的兩格（M4 票 105）：選的那一條寫在作品那一種的那一欄。`others` 時
    另一種只有一條啟用中的 Route 就填它（同 migration 的「能推就推」），否則留 `None`——Mikan 的單一
    feed 不預先綁定作品，兩種都用得到；搜尋 feed 只用得到作品那一種，另一格一律空著。"""
    # 作品 id 讀得出來才走到這裡：`target` 已經讀到了那一列 Media。
    parsed = parse_media_id(media_id)
    assert parsed is not None
    kind = parsed[0]
    other = MediaKind.MOVIE if kind is MediaKind.TV else MediaKind.TV
    candidates = await routes_for(session, other) if others else []
    rest = candidates[0].id if len(candidates) == 1 else None
    if kind is MediaKind.TV:
        return KindRoutes(tv=route_id, movie=rest)
    return KindRoutes(tv=rest, movie=route_id)
