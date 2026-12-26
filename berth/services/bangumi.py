"""Mikan 的番組：從 Media 頁訂閱之前的兩個查詢，與以作品訂閱時伺服器自己找番組
（brief §15、M3 票 19、M5.6 票 08）。

Berth 代搜而不是讓人貼網址（2026-09-26 使用者拍板）：Mikan 的搜尋頁用英文、羅馬字、日文、繁中都
搜得到（brief §20.12），所以搜尋框預填這部作品的標題就夠。兩支 `search_bangumi` / `read_bangumi`
只讀，畫面用；選好之後的訂閱是 `rss.subscribe_mikan`。`match_bangumi` 是給 `rss.subscribe` 的那一條
（模型只給作品，與使用者說的第幾季）：用作品的名字搜；確認不了是哪一頁時把每一頁都交出去讓人選
（`parser.bangumi`）。讀不到 Mikan 與 RSS 同一個理由
（`feed_unreachable`）。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from berth.adapters.http import ServiceError
from berth.adapters.rss import FeedFetcher, mikan
from berth.domain import MediaSnapshot, RssRefusal
from berth.models import Media, RssSeries
from berth.models.types import utcnow
from berth.parser import bangumi
from berth.parser.title import normalize_title
from berth.services.clients import ServiceClientFactory
from berth.services.commands import Effect, Flag, command
from berth.services.rss import RssRejectedError, unread

#: `rss.subscribe` 一次最多搜幾個名字：每個詞要真的打一次 Mikan 的搜尋頁（約 1.5 秒）。
MAX_SEARCH_TERMS = 4

#: 一次最多讀幾頁番組：一頁將近 1 MB。短片名會帶出不相干的番組，讀不到的那幾頁照樣說出名字
#: （`BangumiMatch.unlisted`）。
MAX_BANGUMI_PAGES = 8


@dataclass(frozen=True, slots=True)
class SubgroupView:
    id: int
    name: str
    updated: date | None
    releases: int
    #: 番組頁列滿了，`releases` 只是下限（`mikan.PAGE_RELEASE_LIMIT`）。
    at_least: bool
    latest: str
    #: 這一組的 RSS Series 已經綁在哪一部作品上；沒綁（或還沒長出來）是 `None`。
    bound_to: str | None
    #: 番組 × 這一組的單一 feed（M4 票 112）：「只下載現有的」拿它走一次性連結。
    feed_url: str


@dataclass(frozen=True, slots=True)
class BangumiView:
    id: int
    title: str
    subgroups: tuple[SubgroupView, ...]


@dataclass(frozen=True, slots=True)
class BangumiPage:
    """名字對得上作品的一頁番組：人靠番組名與開播日認出是哪一季。"""

    view: BangumiView
    #: 番組頁的「放送开始」。讀不到是 `None`。
    premiere: date | None
    #: 搜尋頁列著、番組頁卻打不開（站上真的有這種 404）：名字取搜尋頁的，沒有字幕組可選。
    readable: bool = True
    #: 頁上每一筆發佈的名字與日子。
    released: tuple[tuple[str, date], ...] = ()


@dataclass(frozen=True, slots=True)
class BangumiMatch:
    """作品在 Mikan 上的番組。

    `picked` 是確認過的那一頁；`None` 是要人選。`pages` 是每一個候選（開播晚的在前），一頁都沒有是
    有一次搜尋讀不到（`failure`），不能當成 Mikan 沒有這部作品。
    """

    pages: tuple[BangumiPage, ...]
    picked: BangumiPage | None
    #: 名字像、但超過 `MAX_BANGUMI_PAGES` 沒有讀的番組名。
    unlisted: tuple[str, ...] = ()
    #: 有一頁的開播日對得上作品的首播日：第一季那一頁在清單上。
    first_season: bool = False
    #: 第一次讀不到的那一次（搜尋或番組頁）。
    failure: RssRejectedError | None = None
    #: 照使用者說的第幾季核對出來的（`picked` 才有）：那一季在 TMDB 是哪幾集。
    span: bangumi.SeasonSpan | None = None


def subgroup_named(view: BangumiView, wanted: str) -> SubgroupView | None:
    """番組頁上名字相等的那一組（`normalize_title`）：卡片的預選與 `rss.subscribe` 共用。"""
    key = normalize_title(wanted)
    return next((group for group in view.subgroups if normalize_title(group.name) == key), None)


# 讀不到 Mikan 是 `feed_unreachable`（`rss.unread`）。
@command(
    Effect.READ,
    about=(
        "Search Mikan (mikanani.me) for a bangumi by title; English, romaji, Japanese and "
        "Chinese titles all work. Gives each bangumi's id for read_bangumi."
    ),
    refusals=(RssRefusal,),
)
async def search_bangumi(factory: ServiceClientFactory, term: str) -> tuple[mikan.BangumiHit, ...]:
    """Mikan 搜尋頁上的番組，照頁上的順序。"""
    fetcher = factory.rss()
    try:
        return await _hits(fetcher, term.strip())
    finally:
        await fetcher.aclose()


@command(
    Effect.READ,
    about=(
        "Read one Mikan bangumi (bangumi_id from search_bangumi): its Chinese title and the "
        "subgroups releasing it, with their ids, latest release and whether a work is already "
        "subscribed to that subgroup (bound_to)."
    ),
    refusals=(RssRefusal,),
)
async def read_bangumi(
    session: AsyncSession, factory: ServiceClientFactory, bangumi_id: int
) -> BangumiView:
    """一個番組的中文名與字幕組，每一組說出它是不是已經綁在某部作品上。"""
    fetcher = factory.rss()
    try:
        page, about = await _bangumi(fetcher, bangumi_id)
    finally:
        await fetcher.aclose()
    return await _view(session, bangumi_id, page, about)


# 只讀：找出這部作品在 Mikan 上是哪一個番組，`rss.subscribe` 與確認卡的預覽自己叫它。
@command(Effect.READ, flags={Flag.INTERNAL})
async def match_bangumi(
    session: AsyncSession,
    factory: ServiceClientFactory,
    media_id: str,
    season: int | None = None,
    *,
    now: datetime | None = None,
) -> BangumiMatch:
    """作品 → 它在 Mikan 上的番組：用作品的名字搜，讀名字相等的，與名字以它開頭的那幾頁。

    **只有確認得了才不問人**（其餘 `picked` 是 `None`）：

    - `season` 是使用者說的第幾季（票 324）：每次搜尋都有回應、像的頁都讀過，而且
      `parser.bangumi.page_of_season` 認出剛好一頁。
    - 沒說時：TMDB 剛好一季、只搜到一頁、名字相等（搜尋頁與番組頁自己的標題都是）、開播日對得上
      首播日、每一次搜尋都有回應。

    TMDB 一部作品一個條目、Mikan 多半每季
    一頁；TMDB 把後面幾季併成一季時（《葬送的芙莉蓮》）只有頁數看得出來；後半季寫成「第2部分」的名字
    不相等；讀不到的那一次搜尋可能藏著另一頁。名字認不出、開播日卻落在作品播出期間的（季名寫成「Ⅱ」）
    也列出來。

    每個名字真的打一次 Mikan 的搜尋頁（最多 `MAX_SEARCH_TERMS` 個），番組頁最多讀
    `MAX_BANGUMI_PAGES` 頁，名字最像的先讀。番組頁打不開的照樣列出來（`readable` 是假），少列一頁
    會讓剩下的看起來像唯一的答案。全部搜尋讀不到、或每一頁都打不開是 `feed_unreachable`；每一次都有
    回應而沒有一個名字像的是 `bangumi_not_found`；確認過的那一頁沒有字幕組是
    `bangumi_without_subgroups`。
    """
    media = await session.get(Media, media_id)
    if media is None:
        raise RssRejectedError(RssRefusal.MEDIA_MISSING, media_id)
    snapshot = media.snapshot()
    fetcher = factory.rss()
    pages: list[BangumiPage] = []
    unlisted: list[str] = []
    #: 最後讀的那一頁自己的標題和搜尋頁說的一樣；只有一頁時才用得到。
    same_title = False
    try:
        search = await _search(fetcher, snapshot)
        failure = search.failure
        if not search.answered and failure is not None:
            raise failure
        ranked = sorted(
            search.found.items(),
            key=lambda hit: (
                bangumi.same_work(snapshot, hit[1]),
                bangumi.name_ahead(snapshot, hit[1]),
            ),
            reverse=True,
        )
        for bangumi_id, title in ranked[:MAX_BANGUMI_PAGES]:
            try:
                page, about = await _bangumi(fetcher, bangumi_id)
            except RssRejectedError as exc:
                failure = failure or exc
                gone = BangumiView(id=bangumi_id, title=title, subgroups=())
                pages.append(BangumiPage(view=gone, premiere=None, readable=False))
                continue
            same_title = normalize_title(about.title) == normalize_title(title)
            pages.append(
                BangumiPage(
                    view=await _view(session, bangumi_id, page, about),
                    premiere=about.premiere,
                    released=about.released,
                )
            )
        unlisted.extend(title for _, title in ranked[MAX_BANGUMI_PAGES:])
        sure = (
            bangumi.one_season(snapshot)
            and len(ranked) == 1
            and same_title
            and bangumi.same_work(snapshot, ranked[0][1])
            and bangumi.on_premiere(snapshot, pages[0].premiere)
            and search.failure is None
        )
        if not sure:
            for bangumi_id, title in search.strangers.items():
                if len(pages) >= MAX_BANGUMI_PAGES:
                    unlisted.append(title)
                    continue
                try:
                    page, about = await _bangumi(fetcher, bangumi_id)
                except RssRejectedError:
                    unlisted.append(title)
                    continue
                if bangumi.airing_day(snapshot, about.premiere):
                    pages.append(
                        BangumiPage(
                            view=await _view(session, bangumi_id, page, about),
                            premiere=about.premiere,
                            released=about.released,
                        )
                    )
    finally:
        await fetcher.aclose()
    if not pages:
        if failure is None:
            raise RssRejectedError(RssRefusal.BANGUMI_NOT_FOUND, snapshot.title)
        return BangumiMatch(pages=(), picked=None, failure=failure)
    if failure is not None and not any(page.readable for page in pages):
        raise failure
    first_season = any(bangumi.on_premiere(snapshot, page.premiere) for page in pages)
    if sure and not pages[0].view.subgroups:
        raise RssRejectedError(RssRefusal.BANGUMI_WITHOUT_SUBGROUPS, pages[0].view.title)
    pages.sort(key=lambda page: page.premiere or date.min, reverse=True)
    found: int | None = None
    if season is None:
        found = pages[0].view.id if sure else None
    elif search.failure is None and not unlisted:
        clues = tuple(_clue(page) for page in pages)
        found = bangumi.page_of_season(snapshot, season, clues, (now or utcnow()).date())
    return BangumiMatch(
        pages=tuple(pages),
        picked=next((page for page in pages if page.view.id == found), None),
        unlisted=tuple(unlisted),
        first_season=first_season,
        failure=failure,
        span=(
            bangumi.season_span(snapshot, season)
            if season is not None and found is not None
            else None
        ),
    )


def _clue(page: BangumiPage) -> bangumi.PageClue:
    return bangumi.PageClue(
        id=page.view.id,
        title=page.view.title,
        premiere=page.premiere,
        released=page.released,
        readable=page.readable,
        subgroups=bool(page.view.subgroups),
    )


@dataclass(frozen=True, slots=True)
class _Search:
    """每一個名字搜過一輪之後的結果：搜到什麼、有沒有讀不到、有幾次有回應。"""

    #: 名字相等或以作品名開頭的番組 id → 搜尋頁上的名字。
    found: dict[int, str]
    #: 其餘搜到的：名字認不出是這部作品的。多半是別部，也可能是季名換了寫法的（「无职转生Ⅱ」）。
    strangers: dict[int, str]
    #: 第一次讀不到的那一次（其餘照跑）。
    failure: RssRejectedError | None
    #: 有回應的幾次搜尋（真的搜尋頁，什麼都沒找到也算）。
    answered: int


async def _search(fetcher: FeedFetcher, snapshot: MediaSnapshot) -> _Search:
    """作品的名字 → 名字相等或以它開頭的番組。

    讀不到一次不擋其餘的：站上偶爾一次逾時不該讓整張卡出不來。
    """
    found: dict[int, str] = {}
    strangers: dict[int, str] = {}
    failure: RssRejectedError | None = None
    answered = 0
    for term in bangumi.names(snapshot)[:MAX_SEARCH_TERMS]:
        try:
            hits = await _hits(fetcher, term)
        except RssRejectedError as exc:
            failure = failure or exc
            continue
        answered += 1
        for hit in hits:
            if bangumi.same_work(snapshot, hit.title) or bangumi.name_ahead(snapshot, hit.title):
                found.setdefault(hit.id, hit.title)
            else:
                strangers.setdefault(hit.id, hit.title)
    return _Search(found=found, strangers=strangers, failure=failure, answered=answered)


async def _bangumi(fetcher: FeedFetcher, bangumi_id: int) -> tuple[str, mikan.MikanBangumi]:
    """一頁番組。站上回的不是番組頁（維護頁）與連不上一樣是 `feed_unreachable`：番組頁都有番組名
    （`p.bangumi-title`），搜尋頁與首頁沒有。"""
    url = mikan.bangumi_url(bangumi_id)
    page = await _page(fetcher, url)
    about = mikan.bangumi_page(page)
    if not about.title:
        raise RssRejectedError(RssRefusal.FEED_UNREACHABLE, f"GET {url}: not a bangumi page")
    return page, about


async def _hits(fetcher: FeedFetcher, term: str) -> tuple[mikan.BangumiHit, ...]:
    """一次搜尋的番組。站上回的不是搜尋頁（維護頁）與連不上一樣是 `feed_unreachable`。"""
    url = mikan.search_url(term)
    page = await _page(fetcher, url)
    if not mikan.is_search_page(page):
        raise RssRejectedError(RssRefusal.FEED_UNREACHABLE, f"GET {url}: not a search page")
    return mikan.search_page(page)


async def _view(
    session: AsyncSession,
    bangumi_id: int,
    page: str,
    about: mikan.MikanBangumi,
) -> BangumiView:
    """番組頁 → 畫面要的那一份。"""
    rows = await session.execute(
        select(RssSeries.mikan_subgroup_id, RssSeries.media_id).where(
            RssSeries.mikan_bangumi_id == bangumi_id, RssSeries.media_id.is_not(None)
        )
    )
    bound: dict[int | None, str | None] = dict(rows.tuples().all())
    return BangumiView(
        id=bangumi_id,
        title=about.title,
        subgroups=tuple(
            SubgroupView(
                id=group.id,
                name=group.name,
                updated=group.updated,
                releases=group.releases,
                at_least=group.at_least,
                latest=group.latest,
                bound_to=bound.get(group.id),
                feed_url=mikan.bangumi_feed_url(bangumi_id, group.id),
            )
            for group in mikan.subgroups(page)
        ),
    )


async def _page(fetcher: FeedFetcher, url: str) -> str:
    """一頁 HTML；讀不到是 `feed_unreachable`（`rss.unread`）。"""
    try:
        return (await fetcher.fetch(url)).decode("utf-8", errors="replace")
    except ServiceError as exc:
        raise unread(exc) from exc
