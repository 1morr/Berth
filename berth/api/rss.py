"""`/rss` 的端點（plan §6 rss 群組、brief §15、M3 票 08）。

整組只有 admin（門禁的 `ADMIN_PREFIXES`）：Mikan 聚合 feed 的網址帶著 token，它就是憑證；而綁定會
替整個家送單。規則不掛在這裡的相依上。

plan 原本那一組 `rss/rules` 在 2026-09-24 改成 RSS Series（brief §15）：綁定是 `PUT` 一個
`binding` 子資源、解除是 `DELETE` 同一個，與 Jellyfin 的 `UserPlayedItems` 成對動詞同一個形狀。
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, WithJsonSchema

from berth.api.commands import Command, Run
from berth.api.deps import ClientFactoryDep, SessionDep, SourceCacheDep
from berth.api.errors import refusal_responses
from berth.api.gate import current_user
from berth.api.schemas import FirstBatchAskOut
from berth.api.search import TagsOut
from berth.domain import (
    BindReasonCode,
    FeedItemStatus,
    FeedKind,
    MappingStrategy,
    MediaKind,
    PrimeMode,
    ReleaseKind,
    RssRefusal,
    SkipCode,
)
from berth.services.bangumi import BangumiView
from berth.services.executor import CommandRefusedError
from berth.services.oneshot import read_oneshot
from berth.services.rss import (
    DEFAULT_INTERVAL_SEC,
    FEED_INTERVALS,
    OVERDUE_DAYS_MAX,
    FeedView,
    RssRejectedError,
    bind_series,
    delete_feed,
    list_feeds,
    list_items,
    list_series,
    list_series_items,
    poll_feed,
    preview_feed,
    prime_feed,
    read_exclusions,
    read_overdue_days,
    release_item,
    set_exclusions,
    set_feed_exclusions,
    set_feed_interval,
    set_feed_routes,
    set_overdue_days,
    set_series_exclusions,
    set_series_overdue_days,
    unbind_series,
)
from berth.services.subscriptions import Subscription

router = APIRouter(prefix="/rss", tags=["rss"])


def _user_id(request: Request) -> int | None:
    """按下去的人：他送出的那一輪「正在下載」不告訴他自己（M4 票 126）。"""
    user = current_user(request)
    return user.id if user is not None else None


#: 拒絕理由 → 狀態碼。**每一種都要在這裡**（`tests/unit/test_openapi_contract.py` 守著）。
_STATUS: dict[RssRefusal, int] = {
    RssRefusal.FEED_MISSING: status.HTTP_404_NOT_FOUND,
    RssRefusal.FEED_UNSUPPORTED: status.HTTP_422_UNPROCESSABLE_CONTENT,
    RssRefusal.FEED_DUPLICATE: status.HTTP_409_CONFLICT,
    RssRefusal.SERIES_MISSING: status.HTTP_404_NOT_FOUND,
    #: 另一個分頁先綁了。選擇本身沒錯，重新看一次再決定。
    RssRefusal.SERIES_BOUND: status.HTTP_409_CONFLICT,
    RssRefusal.MEDIA_MISSING: status.HTTP_422_UNPROCESSABLE_CONTENT,
    RssRefusal.ROUTE_MISSING: status.HTTP_422_UNPROCESSABLE_CONTENT,
    #: 與送單的 `route_disabled` 同一個判斷：Route 在，只是現在不收。
    RssRefusal.ROUTE_DISABLED: status.HTTP_409_CONFLICT,
    RssRefusal.ROUTE_KIND_MISMATCH: status.HTTP_422_UNPROCESSABLE_CONTENT,
    #: 那一種有啟用中的 Route，Feed 卻沒說送進哪一條：選一條再送（M4 票 105）。
    RssRefusal.ROUTE_REQUIRED: status.HTTP_422_UNPROCESSABLE_CONTENT,
    #: 規則寫壞了：`detail` 是 `<規則>: <原因>`，什麼都沒存。
    RssRefusal.RULE_INVALID: status.HTTP_422_UNPROCESSABLE_CONTENT,
    #: 另一個分頁先選了。重讀清單就看得到選了哪一個。
    RssRefusal.FEED_PRIMED: status.HTTP_409_CONFLICT,
    #: 與送單的 `source_unavailable` 同一個判斷：上游那一站這一刻讀不到。
    RssRefusal.FEED_UNREACHABLE: status.HTTP_502_BAD_GATEWAY,
    #: 先輪詢一次（背景半分鐘內，或「立即輪詢」）再選。
    RssRefusal.FEED_UNREAD: status.HTTP_409_CONFLICT,
    #: 上游回了東西，但不是 RSS：與 `feed_unreachable` 同樣是上游那一頭的事。
    RssRefusal.FEED_NOT_RSS: status.HTTP_502_BAD_GATEWAY,
    RssRefusal.ITEM_MISSING: status.HTTP_404_NOT_FOUND,
    #: 另一個分頁先放行了、或這一筆本來就不是被排除的：重讀清單看它現在的狀態。
    RssRefusal.ITEM_NOT_EXCLUDED: status.HTTP_409_CONFLICT,
    #: 先綁定 RSS Series 再放行。
    RssRefusal.SERIES_UNBOUND: status.HTTP_409_CONFLICT,
    #: 先選第一輪再放行。
    RssRefusal.FEED_UNPRIMED: status.HTTP_409_CONFLICT,
    RssRefusal.INTERVAL_UNSUPPORTED: status.HTTP_422_UNPROCESSABLE_CONTENT,
    #: 這部作品在 Mikan 找不到番組（M5.6 票 08）：換一個來源，不是重試。
    RssRefusal.BANGUMI_NOT_FOUND: status.HTTP_422_UNPROCESSABLE_CONTENT,
    #: 番組上沒有字幕組：Mikan 上還沒有人發這部作品。
    RssRefusal.BANGUMI_WITHOUT_SUBGROUPS: status.HTTP_422_UNPROCESSABLE_CONTENT,
    #: 給的字幕組不在番組頁上：從卡片上的清單選一個。
    RssRefusal.SUBGROUP_NOT_FOUND: status.HTTP_422_UNPROCESSABLE_CONTENT,
    #: Mikan 與兩個關鍵字站都沒有這部作品的字幕組（M5.6 票 09）：換一個來源，不是重試。
    RssRefusal.SUBGROUPS_NOT_FOUND: status.HTTP_422_UNPROCESSABLE_CONTENT,
    RssRefusal.BANGUMI_REQUIRED: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


class RssRefusalOut(BaseModel):
    """與其他群組的拒絕同形：`reason` 挑句子，`detail` 是原文或那一個 id。"""

    reason: RssRefusal
    detail: str


def _responses(*reasons: RssRefusal) -> dict[int | str, dict[str, Any]]:
    """這一支端點真的會回的那幾種（`api/jobs.py` 的 `_refusals` 同一個形狀）。"""
    return refusal_responses(RssRefusalOut, {reason: _STATUS[reason] for reason in reasons})


def rss_refusal(refusal: RssRejectedError | CommandRefusedError) -> HTTPException:
    reason = RssRefusal(refusal.reason)
    body = RssRefusalOut(reason=reason, detail=refusal.detail)
    return HTTPException(status_code=_STATUS[reason], detail=body.model_dump(mode="json"))


class KindCountsOut(BaseModel):
    """劇集、電影各幾個。"""

    model_config = ConfigDict(from_attributes=True)

    tv: int
    movie: int


class KindRoutesOut(BaseModel):
    """劇集、電影各一條 Route 的 id；`null` 是沒有。"""

    model_config = ConfigDict(from_attributes=True)

    tv: int | None
    movie: int | None


#: 輪詢間隔的秒數，只收固定檔位（M4 票 109）。檔位寫進 schema 的 `enum`，畫面的型別跟著它；
#: 檢查在命令裡（422 `interval_unsupported`），拒絕的形狀才與其他 `/rss` 的一樣。
FeedInterval = Annotated[int, WithJsonSchema({"type": "integer", "enum": list(FEED_INTERVALS)})]


class FeedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    url: str
    kind: FeedKind
    #: 檔位同 `FeedIn`：寫得進來的只有這幾個，舊的列是預設的 900。
    interval_sec: FeedInterval
    last_polled_at: datetime | None
    #: 上一輪輪詢失敗的原文（英文）。空字串是上一輪好好的。
    poll_error: str
    #: 上一次每日補漏讀不到的那幾個 RSS Series 與原文（Mikan，M4 票 130 從輪詢那一欄拆出來）。
    #: 空字串是該補的都讀到了；輪詢抓不到 Feed 的那幾輪補漏沒跑，這一欄停在之前的樣子。
    backfill_error: str
    #: 這個 Feed 長出了幾筆 Item；刪除的確認說出會刪掉幾筆。
    items: int
    #: 這一層的排除條件（一般字詞不分大小寫；`/…/` 是正則，`/…/i` 不分大小寫）。
    exclusions: list[str]
    #: 第一輪預覽選過的那一刻。`null` 是還沒選：這個 Feed 一筆都不送，畫面列出預覽（票 11）。
    #: Mikan 加的那一刻就有值。
    primed_at: datetime | None
    #: 自動綁定送進的 Route，劇集與電影各一條（M4 票 105）。`null` 是那一種沒有啟用中的 Route，
    #: 或票 105 之前加的 Feed 推不出來（畫面標「要選 Route」，`PUT /rss/feeds/{id}/routes`）。
    tv_route_id: int | None
    movie_route_id: int | None
    #: 這個 Feed 用得到哪幾種的 Route：從作品頁訂閱建的搜尋 feed 只有那部作品那一種——另一格不
    #: 提示「要選 Route」、`PUT /rss/feeds/{id}/routes` 不要求、自動綁定不讀；其他的是
    #: `["tv", "movie"]`。
    route_kinds: list[MediaKind]
    #: 至少讀到過一次：輪過、而且不是「一筆都沒有又失敗」。`false` 時第一輪不給選「全部下載」
    #: （`POST /rss/feeds/{id}/prime` 回 409 `feed_unread`，M3 票 21）。
    ever_read: bool
    #: 它長出的、因為 Route 不只一條而停在待綁定的，照認出來的種類數：選了那一種的 Route 會當場
    #: 綁上幾部（M4 票 105）。
    awaiting_route: KindCountsOut


class FeedIn(BaseModel):
    """加一個 Feed。來源種類由網址的主機認出來：Mikan、Nyaa、acg.rip。"""

    url: str = Field(min_length=1)
    #: 選填，空的就用網址的主機名。
    name: str = ""
    #: 自動綁定送進的 Route，劇集與電影各一條（照 Sonarr Import List 的 Root Folder，M4 票 105）。
    #: 那一種有啟用中的 Route 就必填（422 `route_required`），給的要收那一種（422
    #: `route_kind_mismatch`）；那一種一條啟用中的 Route 都沒有時不收、存 `null`。
    tv_route: int | None = None
    movie_route: int | None = None
    #: 選填，與 Feed 一起存（M4 票 110）：Mikan 不預覽、第一輪就送單，要排除的得在這裡給。
    #: 寫壞的那一條讓整個 Feed 都不加（422 `rule_invalid`，同 `PUT /rss/feeds/{id}/exclusions`）。
    exclusions: list[str] = Field(default_factory=list)
    #: 選填，預設 15 分鐘。
    interval_sec: FeedInterval = DEFAULT_INTERVAL_SEC


class FeedIntervalIn(BaseModel):
    """改 Feed 的輪詢間隔；檔位同 `POST /rss/feeds`。"""

    interval_sec: FeedInterval


class FeedRoutesIn(BaseModel):
    """選或改 Feed 的兩條 Route；檢查同 `POST /rss/feeds`，只看 Feed 的 `route_kinds`（用不到的
    那一格不要求，給了也存 `null`）。"""

    tv_route: int | None = None
    movie_route: int | None = None


class FeedRoutesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    feed: FeedOut
    #: 當場綁上的 RSS Series：這個 Feed 長出的、因為 Route 不只一條而停在待綁定的那幾部。
    bound: int
    #: 綁上之後送出去的。
    submitted: int


class FeedDeletedOut(BaseModel):
    #: 跟著刪掉的 Feed Item 筆數。
    items: int


class PollOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: int
    series: int
    #: 新長出的 Series 裡自動綁上的（票 09）。
    bound: int
    submitted: int
    #: Feed 本身抓不到時的原文（同那一列的 `poll_error`）；抓到了是空字串。畫面照它說「這一輪
    #: 沒讀到」，而不是「新 0 筆」（M3 票 21 的 critique）。
    failed: str


class PrimeIn(BaseModel):
    """第一輪預覽選哪一個：`all` 全部下載、`later` 只追之後的。"""

    mode: PrimeMode


class PrimeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    feed: FeedOut
    #: 這一次送出去的（`all` 時綁好的那幾筆）。
    submitted: int
    #: `later` 略過的。
    passed: int
    #: 第一輪被排除條件擋下的（兩個選項都不動它們）。
    excluded: int


class BindReasonOut(BaseModel):
    """自動綁定的一條理由：封閉集合的 code 加參數，句子由前端照 code 挑（`rss.grounds.*`，票 09）。

    參數是標題、日期、Route 名這種**不翻譯**的事實（`ItemReasonOut` 同一個形狀）。
    """

    model_config = ConfigDict(from_attributes=True)

    code: BindReasonCode
    params: dict[str, str | int]


class CandidateOut(BaseModel):
    """待綁定那一列給人一鍵選的作品。"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: MediaKind
    title: str
    title_en: str
    year: int | None


class SeriesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    title_raw: str
    mikan_bangumi_id: int | None
    mikan_subgroup_id: int | None
    #: Mikan 的番組名與字幕組名（M4 票 13）：畫面上的來源說名字、不說 id。沒讀到是空字串。
    mikan_bangumi_name: str
    mikan_subgroup_name: str
    #: `null` 是待綁定。
    media_id: str | None
    media_title: str
    media_title_en: str
    route_id: int | None
    route_name: str
    #: 長出它的 Feed（它最早那一筆 Feed Item 的 Feed）的兩條 Route：手動綁定的「入庫到」先預選作品
    #: 那一種的這一條（M4 票 105）。那個 Feed 被刪了是兩個 `null`。
    feed_routes: KindRoutesOut
    season: int | None
    episode_offset: int | None
    bound_by: str
    #: 還沒送出去的 Item：待綁定時是綁定之後會送出的那幾筆（確認區塊的「將送出 N 集」）。
    waiting: int
    #: 自動綁定查到的結果：`bound_by` 是 `system` 時是依據，待綁定時是為什麼沒綁。沒查過是空的。
    reasons: list[BindReasonOut]
    #: 給人一鍵選的作品，照 TMDB 搜尋結果的順序。
    candidates: list[CandidateOut]
    #: 這一層的排除條件。
    exclusions: list[str]
    #: 這個字幕組的遲到門檻（天，M5.5 票 11）；`null` 用全域的（`GET /rss/overdue`）。
    overdue_days: int | None
    #: 第一批確認過了沒（票 13）：還沒的期間每一集入庫之後都等人看一眼。
    confirmed: bool
    #: 綁定時搜尋框預填的字：發佈名讀出的作品名，季名拿掉、英文或羅馬字優先（M4 票 88）。
    search_term: str
    #: 從哪一站來的；一筆 Item 都沒有的非 Mikan Series 是 `null`。
    source: FeedKind | None
    #: 發佈名讀出的字幕組。
    group: str
    #: 最近的一筆（排除條件擋下的不算）；沒有是空字串與 `null`（票 19 的詳情頁）。
    latest_title: str
    latest_at: datetime | None
    #: 最近那一筆的集數（發佈名讀出的）；讀不出是 `null`。
    latest_episode: int | None
    #: 它送出去的 Item：Job 已入庫的、在路上的（`/jobs` 預設那一組的狀態，需要人的也在
    #: 裡面），與排除條件擋下的（M4 票 13）。
    imported: int
    active: int
    excluded: int
    #: 完結了：TMDB 說完結而且它入庫過的那幾季都在庫、沒有在路上的、一週內沒有新的一筆，
    #: 或最近一筆發佈之後 30 天沒有新的（`parser.series_finished`）。RSS 頁收進「已完結」；
    #: 新的一筆出現時自己變回 `false`。
    finished: bool
    #: 上一次讀它的 Mikan 單一 feed 補舊集或補漏的那一刻（M4 票 108）；還沒補過、或不是 Mikan
    #: 的是 `null`。完結的不再補漏（`finished`），這一格停在最後一次。
    backfilled_at: datetime | None
    #: 只有綁定回的那一份有值：這一次送出去了幾筆。
    submitted: int
    #: 還沒確認時第一批在問什麼（M4 票 11）；確認過、或還沒有已入庫的集數在等人是 `null`。
    ask: FirstBatchAskOut | None


class BindingIn(BaseModel):
    """綁到哪一部作品、入庫到哪一條 Route。作品要先打過 `GET /media/{id}`（它才有那一列）。"""

    media: str = Field(min_length=1)
    route: int


class SkipReasonOut(BaseModel):
    """一筆 Item 為什麼沒送出去：code 加參數，句子由前端照 code 挑（`rss.skip.*`，票 10）。"""

    model_config = ConfigDict(from_attributes=True)

    code: SkipCode
    params: dict[str, str | int]


class RulesIn(BaseModel):
    """一層的排除條件，整組覆寫。寫壞的那一條讓整組都不存（422 `rule_invalid`）。"""

    rules: list[str]


class ExclusionsIn(RulesIn):
    """全域那一層：規則加上合集預設。"""

    #: 預設只排合集：不是單集的不自動下載。
    not_single: bool


class ExclusionsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    not_single: bool
    rules: list[str]


class OverdueIn(BaseModel):
    #: 天，從播出日隔天 00:00 起算。
    days: int = Field(ge=0, le=OVERDUE_DAYS_MAX)


class OverdueOut(BaseModel):
    days: int


class SeriesOverdueIn(BaseModel):
    #: 天；`null` 回到全域的門檻。
    days: int | None = Field(ge=0, le=OVERDUE_DAYS_MAX)


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    feed_id: int
    title: str
    link: str
    published_at: datetime | None
    series_id: int | None
    status: FeedItemStatus
    job_hash: str
    #: 上一次送單被拒的原文（`reason: detail`）。
    error: str
    #: `excluded` / `duplicate` 的那一條理由；其他狀態是 `null`。重複的那一種連到的 Job 在
    #: `job_hash`。
    skip: SkipReasonOut | None
    #: 近似的位元組數，只供顯示（三站都不準）；來源不報時 `null`。
    size: int | None
    #: 發佈名讀出的集數；讀不出是 `null`（M4 票 13）。
    episode: int | None
    #: 「仍然下載」（`POST /rss/items/{id}/release`）現在會怎麼被拒：`series_unbound`、
    #: `feed_unprimed`，不是 `excluded` 的一律 `item_not_excluded`；放行得了是 `null`（M4 票 111）。
    release_blocked: RssRefusal | None


class OneshotIn(BaseModel):
    """一次性 RSS 連結（票 18）。網址放在 body：Mikan 聚合 feed 的網址帶 token，不進 query。"""

    url: str = Field(min_length=1)
    #: 選了作品之後才給：季集照它的 TMDB 快照換算。作品要先打過 `GET /media/{id}`。
    media: str | None = None
    #: 與 `media` 一起給時比帳本（同一個資料夾裡有沒有同一個版本）。
    route: int | None = None


class OneshotItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    guid: str
    title: str
    link: str
    #: 送單時放進 `POST /jobs` 的 `source_id`（M4 票 79）。下載連結記在伺服器上，
    #: 與搜尋結果同一條路。
    source_id: str
    size: int | None
    published_at: datetime | None
    #: 合集、區間也照樣勾得了：排除條件只作用在自動下載（brief §15）。
    release_kind: ReleaseKind
    tags: TagsOut
    #: 選了作品時是照它換算的預估（搜尋結果表同一個算法），沒選時是發佈名寫的。
    season: int | None
    episode_start: int | None
    episode_end: int | None
    whole_season: bool
    strategy: MappingStrategy | None
    #: 同一個 info hash 的 Job 已經在了；沒有是空字串。
    job_hash: str
    #: 帳本已有同一個版本：媒體庫裡的檔名。沒給作品與 Route 時是 `null`。
    known: str | None
    #: 選作品時搜尋框預填的字（`SeriesOut.search_term` 同一個讀法，M4 票 88）。
    search_term: str


class OneshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: FeedKind
    #: 照 feed 的順序（新的在前）。
    items: list[OneshotItemOut]


@router.post(
    "/oneshot",
    responses=_responses(
        RssRefusal.FEED_UNSUPPORTED,
        RssRefusal.FEED_UNREACHABLE,
        RssRefusal.FEED_NOT_RSS,
        RssRefusal.MEDIA_MISSING,
        RssRefusal.ROUTE_MISSING,
    ),
)
async def post_oneshot(
    session: SessionDep, factory: ClientFactoryDep, sources: SourceCacheDep, body: OneshotIn
) -> OneshotOut:
    """讀一條 RSS 網址的每一筆。**只讀**：不建 Feed、不長 RSS Series，勾好的那幾筆走 `POST /jobs`。

    `POST` 是因為網址放在 body，不是因為它改了什麼。
    """
    try:
        view = await read_oneshot(
            session, factory, sources, body.url, media_id=body.media, route_id=body.route
        )
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal
    return OneshotOut.model_validate(view)


@router.get("/feeds")
async def get_feeds(session: SessionDep) -> list[FeedOut]:
    return [FeedOut.model_validate(row) for row in await list_feeds(session)]


@router.post(
    "/feeds",
    status_code=status.HTTP_201_CREATED,
    responses=_responses(
        RssRefusal.FEED_UNSUPPORTED,
        RssRefusal.FEED_DUPLICATE,
        RssRefusal.ROUTE_MISSING,
        RssRefusal.ROUTE_DISABLED,
        RssRefusal.ROUTE_KIND_MISMATCH,
        RssRefusal.ROUTE_REQUIRED,
        RssRefusal.RULE_INVALID,
        RssRefusal.INTERVAL_UNSUPPORTED,
    ),
)
async def post_feed(run: Annotated[Run, Depends(Command("rss.add_feed"))], body: FeedIn) -> FeedOut:
    """記下這個 Feed。不當場輪詢——背景迴圈在半分鐘內輪到它，畫面上也有「立即輪詢」。"""
    try:
        view: FeedView = await run(
            url=body.url,
            name=body.name,
            tv_route_id=body.tv_route,
            movie_route_id=body.movie_route,
            exclusions=body.exclusions,
            interval_sec=body.interval_sec,
        )
        return FeedOut.model_validate(view)
    except CommandRefusedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.put(
    "/feeds/{feed_id}/routes",
    responses=_responses(
        RssRefusal.FEED_MISSING,
        RssRefusal.ROUTE_MISSING,
        RssRefusal.ROUTE_DISABLED,
        RssRefusal.ROUTE_KIND_MISMATCH,
        RssRefusal.ROUTE_REQUIRED,
    ),
)
async def put_feed_routes(
    session: SessionDep,
    factory: ClientFactoryDep,
    request: Request,
    feed_id: int,
    body: FeedRoutesIn,
) -> FeedRoutesOut:
    """選或改 Feed 的兩條 Route（M4 票 105）。存下之後當場綁上它長出的、因為 Route 不只一條而停在
    待綁定的那幾部（用自動綁定判出來的那一部，不重新上網查），送出它們留著的 Item；已經綁上的
    不搬家。送單被拒不讓它失敗（同 `PUT /rss/series/{id}/binding`）。"""
    try:
        outcome = await set_feed_routes(
            session,
            factory,
            feed_id,
            tv_route_id=body.tv_route,
            movie_route_id=body.movie_route,
            user_id=_user_id(request),
        )
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal
    return FeedRoutesOut.model_validate(outcome)


@router.put(
    "/feeds/{feed_id}/interval",
    responses=_responses(RssRefusal.FEED_MISSING, RssRefusal.INTERVAL_UNSUPPORTED),
)
async def put_feed_interval(session: SessionDep, feed_id: int, body: FeedIntervalIn) -> FeedOut:
    """改這個 Feed 的輪詢間隔（M4 票 109）。不當場輪：下一輪是上一輪加上新的間隔。"""
    try:
        return FeedOut.model_validate(await set_feed_interval(session, feed_id, body.interval_sec))
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.delete("/feeds/{feed_id}", responses=_responses(RssRefusal.FEED_MISSING))
async def delete_one_feed(session: SessionDep, feed_id: int) -> FeedDeletedOut:
    try:
        return FeedDeletedOut(items=await delete_feed(session, feed_id))
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.post("/feeds/{feed_id}/poll", responses=_responses(RssRefusal.FEED_MISSING))
async def post_poll(
    session: SessionDep, factory: ClientFactoryDep, request: Request, feed_id: int
) -> PollOut:
    """立刻輪這一個。抓不到 Feed 仍是 200：失敗記在那一列的 `poll_error`，畫面重讀清單就看得到。"""
    try:
        polled = await poll_feed(session, factory, feed_id, user_id=_user_id(request))
        return PollOut.model_validate(polled)
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.get("/feeds/{feed_id}/preview", responses=_responses(RssRefusal.FEED_MISSING))
async def get_preview(session: SessionDep, feed_id: int) -> list[ItemOut]:
    """這個 Feed 的每一筆，新的在前，說出各自會怎樣：待綁定、會送出、排除、重複（票 11）。

    重複是當場看的（只讀）；送單時還會再看一次。
    """
    try:
        return [ItemOut.model_validate(row) for row in await preview_feed(session, feed_id)]
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.post(
    "/feeds/{feed_id}/prime",
    responses=_responses(
        RssRefusal.FEED_MISSING,
        RssRefusal.FEED_PRIMED,
        RssRefusal.FEED_UNREACHABLE,
        RssRefusal.FEED_UNREAD,
    ),
)
async def post_prime(
    session: SessionDep, factory: ClientFactoryDep, request: Request, feed_id: int, body: PrimeIn
) -> PrimeOut:
    """選第一輪。`later` 當場再讀一次 feed（讀不到是 502 `feed_unreachable`，什麼都沒改）；
    還沒讀過的 Feed 不收 `all`（409 `feed_unread`）。"""
    try:
        primed = await prime_feed(
            session, factory, feed_id, mode=body.mode, user_id=_user_id(request)
        )
        return PrimeOut.model_validate(primed)
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.put(
    "/feeds/{feed_id}/exclusions",
    responses=_responses(RssRefusal.FEED_MISSING, RssRefusal.RULE_INVALID),
)
async def put_feed_exclusions(session: SessionDep, feed_id: int, body: RulesIn) -> FeedOut:
    """整組覆寫這個 Feed 的排除條件；它還沒送出去的 Item 照新規則再看一次。"""
    try:
        return FeedOut.model_validate(await set_feed_exclusions(session, feed_id, body.rules))
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.get("/exclusions")
async def get_exclusions(session: SessionDep) -> ExclusionsOut:
    """全域那一層。"""
    return ExclusionsOut.model_validate(await read_exclusions(session))


@router.put("/exclusions", responses=_responses(RssRefusal.RULE_INVALID))
async def put_exclusions(session: SessionDep, body: ExclusionsIn) -> ExclusionsOut:
    """整組覆寫全域那一層。放寬不把已經擋下的放回來（brief §15）。"""
    try:
        view = await set_exclusions(session, not_single=body.not_single, rules=body.rules)
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal
    return ExclusionsOut.model_validate(view)


@router.get("/overdue")
async def get_overdue(session: SessionDep) -> OverdueOut:
    """遲到門檻（M5.5 票 10）。"""
    return OverdueOut(days=await read_overdue_days(session))


@router.put("/overdue")
async def put_overdue(session: SessionDep, body: OverdueIn) -> OverdueOut:
    """改遲到門檻；下一輪巡檢照新的門檻開或收。"""
    return OverdueOut(days=await set_overdue_days(session, body.days))


@router.get("/series")
async def get_series(session: SessionDep, media: str | None = None) -> list[SeriesOut]:
    """待綁定的排前面。給 `media` 時只列綁在那部作品上的（詳情頁，票 19）。"""
    return [SeriesOut.model_validate(row) for row in await list_series(session, media_id=media)]


@router.get("/series/{series_id}/items", responses=_responses(RssRefusal.SERIES_MISSING))
async def get_series_items(session: SessionDep, series_id: int) -> list[ItemOut]:
    """這個 RSS Series 的每一筆，發佈新的在前（M4 票 13）。"""
    try:
        rows = await list_series_items(session, series_id)
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal
    return [ItemOut.model_validate(row) for row in rows]


@router.put(
    "/series/{series_id}/binding",
    responses=_responses(
        RssRefusal.SERIES_MISSING,
        RssRefusal.SERIES_BOUND,
        RssRefusal.MEDIA_MISSING,
        RssRefusal.ROUTE_MISSING,
        RssRefusal.ROUTE_DISABLED,
        RssRefusal.ROUTE_KIND_MISMATCH,
    ),
)
async def put_binding(
    session: SessionDep,
    factory: ClientFactoryDep,
    request: Request,
    series_id: int,
    body: BindingIn,
) -> SeriesOut:
    """綁定並把留著的 Item 送出去，Mikan 的同時補舊集。送單被拒的那幾筆不讓這一支失敗：它們留在
    `matched` 帶著原文。"""
    try:
        view = await bind_series(
            session,
            factory,
            series_id,
            media_id=body.media,
            route_id=body.route,
            user_id=_user_id(request),
        )
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal
    return SeriesOut.model_validate(view)


@router.delete("/series/{series_id}/binding", responses=_responses(RssRefusal.SERIES_MISSING))
async def delete_binding(session: SessionDep, series_id: int) -> SeriesOut:
    try:
        return SeriesOut.model_validate(await unbind_series(session, series_id))
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.put("/series/{series_id}/overdue", responses=_responses(RssRefusal.SERIES_MISSING))
async def put_series_overdue(
    session: SessionDep, series_id: int, body: SeriesOverdueIn
) -> SeriesOut:
    """覆寫這個 RSS Series 的遲到門檻；`null` 用全域的。一部作品多條訂閱時巡檢取最大值。"""
    try:
        return SeriesOut.model_validate(
            await set_series_overdue_days(session, series_id, body.days)
        )
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.put(
    "/series/{series_id}/exclusions",
    responses=_responses(RssRefusal.SERIES_MISSING, RssRefusal.RULE_INVALID),
)
async def put_series_exclusions(session: SessionDep, series_id: int, body: RulesIn) -> SeriesOut:
    """整組覆寫這個 RSS Series 的排除條件；它還沒送出去的 Item 照新規則再看一次。"""
    try:
        return SeriesOut.model_validate(await set_series_exclusions(session, series_id, body.rules))
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


@router.get("/items")
async def get_items(session: SessionDep) -> list[ItemOut]:
    """最近看到的 50 筆，新的在前。"""
    return [ItemOut.model_validate(row) for row in await list_items(session)]


@router.post(
    "/items/{item_id}/release",
    responses=_responses(
        RssRefusal.ITEM_MISSING,
        RssRefusal.ITEM_NOT_EXCLUDED,
        RssRefusal.SERIES_UNBOUND,
        RssRefusal.ROUTE_MISSING,
        RssRefusal.FEED_UNPRIMED,
    ),
)
async def post_item_release(
    session: SessionDep, factory: ClientFactoryDep, request: Request, item_id: int
) -> ItemOut:
    """放行一筆被排除的 Item，當場送出（M4 票 111）。回這一筆的新狀態：`downloaded` 帶 Job 的
    hash、`duplicate` 帶理由；送單被拒時留在 `excluded`，原文在 `error`。"""
    try:
        released = await release_item(session, factory, item_id, user_id=_user_id(request))
        return ItemOut.model_validate(released)
    except RssRejectedError as refusal:
        raise rss_refusal(refusal) from refusal


# --- 從 Media 頁訂閱（票 19） ---------------------------------------------


class BangumiHitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    #: Mikan 上的中文名（多半是簡體），原樣。
    title: str


class SubgroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    #: 最近一次發佈的日期；讀不到是 `null`。
    updated: date | None
    #: 這一組在這個番組下的發佈筆數。
    releases: int
    #: 番組頁列滿了，`releases` 只是下限：畫面說「至少」。
    at_least: bool
    #: 最新一筆的發佈名（看得出語言、解析度）。
    latest: str
    #: 這一組的 RSS Series 已經綁在哪一部作品上；沒有是 `null`。
    bound_to: str | None
    #: 番組 × 這一組的單一 feed（M4 票 112）：「只下載現有的」拿它走 `POST /rss/oneshot`，
    #: 網址格式只住在後端。
    feed_url: str


class BangumiOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    #: 照番組頁左欄的順序。
    subgroups: list[SubgroupOut]


class MikanSubscriptionIn(BaseModel):
    """訂閱一個 Mikan 番組 × 字幕組並綁到這部作品。作品要先打過 `GET /media/{id}`。"""

    media: str = Field(min_length=1)
    route: int
    bangumi: int
    subgroup: int
    #: Feed 的名字；空的就用網址的主機名。
    name: str = ""
    #: 挑的時候畫面從番組頁讀過的字幕組名（`GET /rss/mikan/bangumi/{id}`），記在 RSS Series 上給
    #: RSS 頁的來源那一格說（M4 票 13）。空的就不記。番組名由單一 feed 自己帶。
    subgroup_name: str = ""


class ExcludedCountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: SkipCode
    count: int


class WaitingCountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    #: `JobRefusal` 的值；認不得的照原文。
    reason: str
    count: int


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    feed: FeedOut
    #: `submitted` 是這一次送進 qBittorrent 的（整季）。
    series: SeriesOut
    #: qBittorrent 沒收下的幾筆，不算在 `submitted` 裡；暫時的失敗之後自動再送。
    unsent: int
    #: 還沒送、之後的輪詢會再送的幾筆，照理由分（票 324）；沒有是空的。
    waiting: list[WaitingCountOut]
    #: 這個 RSS Series 被排除條件擋下、沒有自動下載的，照理由分（M4 票 112）；沒有是空的。
    #: 畫面說出幾筆、為什麼，指向「只下載現有的」（`POST /rss/oneshot`）。
    excluded: list[ExcludedCountOut]


class SearchSubscriptionIn(BaseModel):
    """以作品的一個標題建 Nyaa / acg.rip 搜尋 feed，只收一個字幕組、綁到這部作品（M5 票 26）。"""

    media: str = Field(min_length=1)
    route: int
    kind: FeedKind
    term: str = Field(min_length=1)
    #: 字幕組，照發佈名裡的寫法（`GET /rss/search/subgroups` 的 `name`）。
    subgroup: str = Field(min_length=1, pattern=r"\S")
    #: 第一輪（M5 票 26，同 `POST /rss/feeds/{id}/prime`）：`all` 下載搜到的這一組並追之後的
    #: （預設），`later` 只追之後的。
    first_batch: PrimeMode = PrimeMode.ALL


class SearchSubgroupOut(BaseModel):
    """一次關鍵字搜尋裡的一個字幕組（M5 票 26）：作品頁訂閱讓人挑的那一個。"""

    model_config = ConfigDict(from_attributes=True)

    #: 發佈名裡的寫法；訂閱時原樣送回來。
    name: str
    releases: int
    #: 最新一筆的發佈日；站上沒報是 `null`。
    updated: date | None
    latest: str
    #: 這一組的每一筆發佈名，新的在前：訂閱它就送出的第一批。
    titles: list[str]


_BINDING_REFUSALS = (
    RssRefusal.MEDIA_MISSING,
    RssRefusal.ROUTE_MISSING,
    RssRefusal.ROUTE_DISABLED,
    RssRefusal.ROUTE_KIND_MISMATCH,
)


@router.get(
    "/mikan/search",
    responses=_responses(RssRefusal.FEED_UNREACHABLE),
)
async def get_mikan_search(
    run: Annotated[Run, Depends(Command("bangumi.search_bangumi"))],
    q: str = Query(min_length=1),
) -> list[BangumiHitOut]:
    """Mikan 搜尋頁上的番組。英文、羅馬字、日文、繁中都搜得到（brief §20.12）。"""
    try:
        # `mikan.BangumiHit`：api 不 import adapters，`BangumiHitOut` 照屬性讀。
        hits: tuple[object, ...] = await run(term=q)
    except CommandRefusedError as refusal:
        raise rss_refusal(refusal) from refusal
    return [BangumiHitOut.model_validate(hit) for hit in hits]


@router.get(
    "/mikan/bangumi/{bangumi_id}",
    responses=_responses(RssRefusal.FEED_UNREACHABLE),
)
async def get_mikan_bangumi(
    run: Annotated[Run, Depends(Command("bangumi.read_bangumi"))], bangumi_id: int
) -> BangumiOut:
    """一個番組的字幕組，每一組說出是不是已經綁在某部作品上。"""
    try:
        view: BangumiView = await run(bangumi_id=bangumi_id)
    except CommandRefusedError as refusal:
        raise rss_refusal(refusal) from refusal
    return BangumiOut.model_validate(view)


@router.get(
    "/search/subgroups",
    responses=_responses(RssRefusal.FEED_UNSUPPORTED, RssRefusal.FEED_UNREACHABLE),
)
async def get_search_subgroups(
    run: Annotated[Run, Depends(Command("rss.search_subgroups"))],
    kind: FeedKind,
    q: str = Query(min_length=1),
) -> list[SearchSubgroupOut]:
    """讀一次 Nyaa / acg.rip 的搜尋 feed，列出裡面的字幕組，筆數多的在前（M5 票 26）。只讀。"""
    try:
        found: tuple[object, ...] = await run(kind=kind, term=q)
    except CommandRefusedError as refusal:
        raise rss_refusal(refusal) from refusal
    return [SearchSubgroupOut.model_validate(group) for group in found]


@router.post(
    "/subscriptions/mikan",
    status_code=status.HTTP_201_CREATED,
    responses=_responses(
        RssRefusal.SERIES_BOUND,
        RssRefusal.FEED_DUPLICATE,
        RssRefusal.FEED_UNREACHABLE,
        *_BINDING_REFUSALS,
    ),
)
async def post_mikan_subscription(
    run: Annotated[Run, Depends(Command("rss.subscribe_mikan"))], body: MikanSubscriptionIn
) -> SubscriptionOut:
    """建單一 feed、綁上它的 RSS Series、送出整季（或只追之後的）。那個 Series 已經在待綁定時
    就地綁它，不多開 Feed。讀不到單一 feed 是 502，什麼都沒加。"""
    try:
        done: Subscription = await run(
            bangumi_id=body.bangumi,
            subgroup_id=body.subgroup,
            media_id=body.media,
            route_id=body.route,
            name=body.name,
            subgroup_name=body.subgroup_name,
        )
    except CommandRefusedError as refusal:
        raise rss_refusal(refusal) from refusal
    return SubscriptionOut.model_validate(done)


@router.post(
    "/subscriptions/search",
    status_code=status.HTTP_201_CREATED,
    responses=_responses(
        RssRefusal.FEED_UNSUPPORTED, RssRefusal.FEED_DUPLICATE, *_BINDING_REFUSALS
    ),
)
async def post_search_subscription(
    run: Annotated[Run, Depends(Command("rss.subscribe_search"))], body: SearchSubscriptionIn
) -> FeedOut:
    """建只收一個字幕組的搜尋 feed、當場讀一輪並送出那一組的第一批（M5 票 26：人在作品頁看過了，
    不再到 RSS 頁選第一輪）。讀不到就不建，是 502（`feed_unreachable`）。"""
    try:
        feed: FeedView = await run(
            kind=body.kind,
            term=body.term,
            subgroup=body.subgroup,
            first_batch=body.first_batch,
            media_id=body.media,
            route_id=body.route,
        )
    except CommandRefusedError as refusal:
        raise rss_refusal(refusal) from refusal
    return FeedOut.model_validate(feed)
