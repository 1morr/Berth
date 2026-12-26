"""用 Fake adapter 起一台 Berth，讓精靈的 UI 不必真的有四個容器也能實跑驗證。

真的 API、真的資料庫、真的前端 build——只有三個外部服務換成 `adapters/*/fake.py`。
Fake 是**有狀態**的，而且每個情境只有一份，所以精靈的第 3 步（plan §9.4 的七步）真的會把
那台假 Jellyfin 一步一步改掉，重按也真的會標成「已經是這樣」。

指令與情境見 `docs/development/fake-backend.md`。
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from html import escape
from pathlib import Path, PurePosixPath
from typing import Any, cast
from urllib.parse import quote, urlsplit
from zoneinfo import ZoneInfo

import time_machine
import uvicorn
from fastapi import FastAPI, Request, Response
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    NativeToolCallPart,
    NativeToolReturnPart,
    RetryPromptPart,
    TextPart,
    ThinkingPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.routing import Route as StarletteRoute

from berth.adapters import mediainfo
from berth.adapters.ai import AiEndpoint
from berth.adapters.ai.catalog import ModelCatalog
from berth.adapters.ai.fake import FakeAi, Pause, Script
from berth.adapters.anilist import Airing, AniList
from berth.adapters.anilist.fake import FakeAniList
from berth.adapters.bgm import Bgm, CalendarItem
from berth.adapters.bgm.fake import FakeBgm
from berth.adapters.http import (
    AuthFailedError,
    ProtocolMismatchError,
    ServiceBusyError,
    ServiceNotDeployedError,
    ServiceUnavailableError,
)
from berth.adapters.indexer import IndexerResult, IndexerSearch
from berth.adapters.indexer.fake import FakeIndexerSearch
from berth.adapters.indexer.prowlarr import ProwlarrSearch
from berth.adapters.jellyfin import (
    ITEM_EPISODE,
    ITEM_MOVIE,
    ITEM_SEASON,
    ITEM_SERIES,
    JellyfinClient,
    JellyfinImage,
    JellyfinItem,
    JellyfinLibrary,
    JellyfinPublicInfo,
    JellyfinSource,
    ParentImage,
    TypeOption,
)
from berth.adapters.jellyfin.fake import FakeJellyfinClient, ItemMetadata
from berth.adapters.notify import BotIdentity, DiscordBot
from berth.adapters.notify.fake import FakeDiscordBot
from berth.adapters.prowlarr import IndexerDefinition, ProwlarrClient, ProwlarrIndexer
from berth.adapters.prowlarr.fake import FakeProwlarrClient
from berth.adapters.qbittorrent import (
    QbittorrentClient,
    QbittorrentVersion,
    TorrentAdd,
    TorrentFile,
    TorrentStatus,
)
from berth.adapters.qbittorrent.client import HttpQbittorrentClient
from berth.adapters.qbittorrent.fake import FakeQbittorrentClient
from berth.adapters.rss import FeedFetcher, acgrip
from berth.adapters.rss.client import HttpFeedFetcher
from berth.adapters.rss.fake import FakeFeedFetcher
from berth.adapters.rss.mikan import PAGE_RELEASE_LIMIT, bangumi_feed_url, bangumi_url, parse_feed
from berth.adapters.rss.mikan import bangumi_feed_url as mikan_feed_url
from berth.adapters.rss.mikan import search_url as mikan_search_url
from berth.adapters.tmdb import (
    TmdbClient,
    TmdbDetail,
    TmdbEntry,
    TmdbEpisode,
    TmdbSeason,
    TmdbSeasonEntry,
)
from berth.adapters.tmdb.client import HttpTmdbClient
from berth.adapters.tmdb.fake import FakeTmdbClient
from berth.adapters.torrent import (
    HttpTorrentFetcher,
    TorrentFetcher,
    TorrentSource,
    info_hash_of,
    magnet_info_hash,
)
from berth.adapters.torrent_fake import FakeTorrentFetcher
from berth.adapters.websearch import WebPage, WebSearch
from berth.adapters.websearch.fake import FakeWebSearch
from berth.api.deps import get_bundled_services, get_client_factory, get_host_resolver
from berth.config import Config, load_config
from berth.db import create_engine, create_session_factory, upgrade_to_head
from berth.domain import (
    SYSTEM,
    AiProvider,
    CollectionType,
    Confidence,
    ConnectionReason,
    ConnectionState,
    EpisodeSnapshot,
    EventType,
    FeedItemStatus,
    FeedKind,
    FileEntry,
    HealthStatus,
    IssueStatus,
    IssueType,
    JobState,
    JobTrigger,
    MediaInfoSummary,
    MediaKind,
    MediaSnapshot,
    ParseContext,
    PlanAction,
    PlanStatus,
    PlanSummary,
    PrimeMode,
    ReasonCode,
    SeasonSnapshot,
    ServiceKind,
    ServiceOrigin,
    Source,
    Tags,
    WhyNot,
    episode_label,
    why,
)
from berth.main import create_app
from berth.models import (
    AiEndpointSettings,
    AiSettings,
    Event,
    IndexerSettings,
    Issue,
    JellyfinSettings,
    Job,
    JobFile,
    LedgerEntry,
    Media,
    PathSettings,
    Plan,
    PlanItem,
    QbittorrentSettings,
    Route,
    RssFeed,
    RssItem,
    RssSeries,
    ServiceChoice,
    ServiceTest,
    SetupLibrary,
    SetupOwner,
    SetupSettings,
    TmdbSettings,
    media_id,
)
from berth.models.types import utcnow
from berth.parser import plan as decide
from berth.services.clients import (
    BUNDLED_JELLYFIN_URL,
    BUNDLED_PROWLARR_URL,
    BundledServices,
    HttpServiceClientFactory,
)
from berth.services.compaction import SUMMARY_INSTRUCTIONS
from berth.services.health import check_health
from berth.services.health_issues import watch_conditions
from berth.services.indexer import DEFAULT_INDEXERS
from berth.services.media import read_media
from berth.services.routes import build_routes
from berth.services.settings import read_settings, write_settings
from berth.services.sweep import sweep_once
from berth.services.weekly import WEEK, compose_weekly, week_ending

# `poll` 情境要現生一份 `.torrent`。bencode 與 pieces 的計算已經在實驗腳本的共用工具裡，
# 而它只用標準庫——為了一個演練情境在產品程式碼裡加一個編碼器不值得。
sys.path.insert(0, str(Path(__file__).parent / "experiments"))
from lib import Torrent, make_torrent

# `long-lists` 情境把 benchmark 語料的發佈名當成資料夾名寫出來，而「換掉檔案系統不收的字元」
# 這條規則 e2e 已經有一份（它只用標準庫）。repo 根目錄進 `sys.path` 才 import 得到 `tests.`。
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests.e2e.payload import info_name

# 替身 TMDB 的 SPY×FAMILY（詳情、季、絕對編號）與整合測試同一份：`issues` 情境的認領與反解
# 要的正是測試裡那一部，另抄一份的話兩邊的季集遲早對不上（M2 票 10）。
from tests.integration.test_media import MOANA, SPY
from tests.integration.test_media import SEASONS as SPY_SEASONS
from tests.integration.test_media import tmdb as demo_tmdb
from tests.integration.test_rss import FEED as RSS_FEED
from tests.integration.test_rss import FEED_URL as RSS_FEED_URL
from tests.integration.test_rss import KIMI_ID as RSS_KIMI_ID
from tests.integration.test_rss import MIKAN as RSS_MIKAN
from tests.integration.test_rss import NOW as RSS_NOW
from tests.integration.test_rss import episode_pages as rss_episode_pages
from tests.integration.test_rss_preview import KAMIINA as RSS_KAMIINA
from tests.integration.test_rss_preview import KAMIINA_URL as RSS_KAMIINA_URL
from tests.integration.test_rss_screen import SINGLE as RSS_SINGLE
from tests.integration.test_rss_screen import SINGLE_URL as RSS_SINGLE_URL

#: 這台 demo server 自己聽在哪個 port。索引站給的下載連結指回它自己（送單時 Berth 真的會去抓），
#: 所以 `--port` 一改這一份要跟著改——寫死的話換 port 就只會拿到 `source_unavailable`。
#: `main()` 在建情境之前設定它。
DEMO_PORT = 8484


def demo_url(path: str) -> str:
    """指回這台 demo server 自己的網址（`--port` 生效）。"""
    return f"http://127.0.0.1:{DEMO_PORT}{path}"


#: 這台假 Prowlarr 連不上的站。訊息是 2026-09-08 對真的 Prowlarr 錄到的原文（brief §20.7）——
#: 十個公開站裡有幾個連不上是常態，畫面必須撐得住這個組合。
BLOCKED_SITES = {
    "nyaasi": (
        "Query successful, but no results were returned from your indexer. "
        "This may be an issue with the indexer, your indexer category settings, "
        "or other indexer settings such as search freeleech only etc."
    ),
    "1337x": "Unable to access 1337x.to, blocked by CloudFlare Protection.",
    "eztv": "Unable to access eztvx.to, blocked by CloudFlare Protection.",
    "animetosho-xyz": "Unable to connect to indexer, check the log above the ValidationFailure.",
}

#: 測試通過、加入時卻被拒的站（M4 票 44；審計實測 Internet Archive：Prowlarr 加之前自己再連一次，
#: 那一次連不上）。頁 4 的主鍵要把它和「測試就沒過」分開說。
FLAKY_SITES = {
    "acgrip": "Unable to connect to indexer, check the log above the ValidationFailure.",
}

#: 使用者那台 NAS 上既有媒體庫的根目錄。`main()` 換成暫存目錄底下真的存在的一層：Route 的
#: 第三條纜繩會 `stat()` 媒體庫的每一條路徑，寫死 `/volume1` 的話 `mixed` 的第 5 步在這台
#: 機器上永遠紅，既有服務那條路就走不完（票 06h）。
NAS_ROOT = "/volume1/media"


def nas_libraries() -> tuple[JellyfinLibrary, ...]:
    """使用者自己那台 Jellyfin 的媒體庫。Anime 那個掛了 TVDB，用來看警告長什麼樣。"""
    return (
        JellyfinLibrary(
            name="電影",
            item_id="a1",
            collection_type="movies",
            locations=(f"{NAS_ROOT}/movies",),
            type_options=(
                TypeOption(
                    type="Movie", metadata_fetchers=("TheMovieDb",), image_fetchers=("TheMovieDb",)
                ),
            ),
        ),
        JellyfinLibrary(
            name="Anime",
            item_id="a2",
            collection_type="tvshows",
            locations=(f"{NAS_ROOT}/anime",),
            type_options=(
                TypeOption(
                    type="Series",
                    metadata_fetchers=("TheTVDB", "TheMovieDb"),
                    image_fetchers=("TheTVDB",),
                ),
            ),
        ),
    )


def nas_jellyfin(**overrides: object) -> FakeJellyfinClient:
    defaults: dict[str, object] = {
        "base_url": "http://nas:8096",
        "server_name": "nas",
        "version": "12.0.0",
        "startup_wizard_completed": True,
        "admin": ("owner", "s3cret"),
        "libraries": nas_libraries(),
    }
    return FakeJellyfinClient(**{**defaults, **overrides})  # type: ignore[arg-type]


@dataclass
class Scenario:
    """一個情境的三台假服務。測試與「代為設定」用的是同一份實例，狀態才留得住。"""

    jellyfin: FakeJellyfinClient
    qbittorrent: FakeQbittorrentClient
    prowlarr: FakeProwlarrClient
    prowlarr_api_key: str
    #: 「測試連線」時 Prowlarr 要回報的索引站（貼上 key 之後判套件內還是既有）。
    connect_indexers: list[ProwlarrIndexer] = field(default_factory=list)
    #: 使用者自己那台 Prowlarr 的 API key：設了的話，帶別的 key 一律 401（頁 4 的 key 錯，
    #: M4 票 39）。空字串是什麼 key 都收。
    connect_api_key: str = ""
    #: 這套 compose 沒有起的服務：它們的主機名解不到（`GET /setup/compose`，M4 票 30）。
    undeployed: frozenset[ServiceKind] = frozenset()
    #: 精靈已經跑完：整個 API 進門禁，畫面從登入頁開始（票 07）。
    setup_completed: bool = False
    #: 連三條 Route 與第一輪健康檢查都跑過：健康頁與設定頁的起點（票 10、06i）。
    moored: bool = False
    #: 第一輪檢查跑完之後才把索引站弄掉。這樣畫面上「最後成功」有值，看得出「剛剛還好好的」。
    indexer_down: bool = False
    #: 使用者在套件內 qBittorrent 把全域預設儲存路徑改成這裡（審計 S5、M4 票 32）。空字串是不改。
    #: Berth 不看它，Route 照樣綠、送單照常。
    global_save_path: str = ""
    #: TMDB 只有一台，位址寫死，所以情境裡就一份。
    tmdb: FakeTmdbClient = field(default_factory=FakeTmdbClient)
    #: 存進 `settings.services.tmdb` 的憑證。空的話探索頁走「憑證缺失」那條路。
    tmdb_credential: str = ""
    #: 打**真的** `api.themoviedb.org`。探索頁的驗收要看真的海報與真的 zh-TW 標題，
    #: 而那是替身演不出來的東西——它沒有 20 部作品的封面。
    real_tmdb: bool = False
    #: 打**真的**索引站。空字串時搜尋走替身（一筆結果都沒有）。與 TMDB 同一個道理：
    #: 結果表的驗收要看真的發佈名——中日英混排、100 字以上、字幕組各寫各的（票 08）。
    indexer_url: str = ""
    indexer_key: str = ""
    #: 替身索引站要回的那幾筆。真的那一台沒接上時走這裡（票 09 的送單演練）。
    indexer_results: tuple[IndexerResult, ...] = ()
    #: 打**真的** qBittorrent（票 10 的 poller 演練）。空字串時走替身。
    #: 狀態機的驗收是「送單到完成的狀態自己走完」，而替身不會下載、不會做種、
    #: 也不會在 `sync/maindata` 上換 state——那正是這一票要驗的東西。
    qbittorrent_url: str = ""
    #: 三層路徑改用**容器裡的**那一組（`/downloads/...`）。真的 qBittorrent 只用得了它
    #: 自己看得到的路徑，而 category 的 save path 是送單當下算出來的。
    container_paths: bool = False
    #: 直接把 Route 標成綠燈，不跑第 7 步那五條纜繩。
    #: **只有 `poll` 用它**：Berth 在 Windows 上看不到容器的 `/downloads`，所以
    #: `download_path` 與 `hardlink` 兩條一定紅——而紅的 Route 會擋下送單（brief §4.4），
    #: 於是這一票要驗的東西一步都跑不到。那兩條纜繩本來就有自己的驗收（票 10 的健康頁）。
    assume_routes_healthy: bool = False
    #: 這個情境要送的那幾份 torrent 的發佈名。demo server 自己生 `.torrent` 掛在
    #: `/demo/torrent?release=<發佈名>`（沒帶查詢字串就是第一份），索引站的那幾筆指向它。
    demo_releases: tuple[str, ...] = ()
    #: Route 設定頁的三種樣子（票 14）：一庫多條、紅燈建立、刪不得。見 `_seed_route_settings`。
    route_settings_demo: bool = False
    #: 媒體庫頁的整庫瀏覽與受限使用者（M1.5 票 03）。見 `_seed_library`。
    library_demo: bool = False
    #: Jellyfin 上有、帳本沒有的（票 28，`_seed_jellyfin_holding`）：SPY×FAMILY 第一季的哪幾集
    #: （播出日照 `spy_aired`，Berth 照它對 TMDB），與複製進去、沒有 TMDB id 的資料夾。
    jellyfin_holding: tuple[int, ...] = ()
    jellyfin_copied: tuple[str, ...] = ()
    #: 待處理頁與對帳（M2 票 05）。見 `_seed_issues`：真的入庫一包、真的刪掉其中一個
    #: 媒體庫檔案，所以按下「立刻對帳」真的會偵測到，按下「重新鏈接」真的會把它接回來。
    issues_demo: bool = False
    #: 審核佇列（M2 票 06）。見 `_seed_review`：兩個 medium 自動入庫的檔案真的硬鏈接在媒體庫裡，
    #: 帳本與 Plan Item 都掛著 audit——按「確認」清旗標，按「撤銷」真的把鏈接拆掉。
    review_demo: bool = False
    #: 作品頁的「下載」段（M4 票 12）。見 `_seed_downloads`。
    downloads_demo: bool = False
    #: 每日巡檢的 RSS 三項（M4 票 130）。見 `_seed_rss_sweep`。
    rss_sweep_demo: bool = False
    #: 追更頁（M5.5 票 12）。見 `_seed_tracking`。
    tracking_demo: bool = False
    #: 週報頁（M4 票 131）。見 `_seed_weekly`：最近兩週的週報由產品自己的 `compose_weekly` 產生。
    weekly_demo: bool = False
    #: 票 105 之前加的 Mikan 聚合 feed（M4 票 105）：劇集 Route 不只一條，migration 推不出來，劇集
    #: 那一格是空的。見 `_seed_legacy_feed`。
    legacy_feed: bool = False
    #: 重裝之後（M4 票 60）：Berth 的資料庫是新的，三個服務與磁碟上的東西還是上一次的樣子。
    #: 見 `_restore_services`。
    reinstalled: bool = False
    #: RSS 演練（M3 票 08）：`FeedFetcher` 替身查的「網址 → 原文」。空的話走真的那一支。
    feed_pages: dict[str, bytes] = field(default_factory=dict)
    #: 送單時「下載連結 → torrent」的查表。RSS 的 `.torrent` 網址是 Mikan 的，演練不出網，
    #: 所以換成這台自己生的那幾份。空的話走真的那一支。
    torrent_sources: dict[str, TorrentSource] = field(default_factory=dict)
    #: mediainfo 的替身（M3 票 15）：檔名含 ` - <集號> ` 的影片量到幾秒。演練寫到磁碟上的不是真的
    #: 影片，真的 libmediainfo 一律說不出片長；空的話走真的那一支。
    measured: dict[str, int] = field(default_factory=dict)
    #: 這台 server 的時鐘從這一刻起走（M5 票 01）。演練用錄下來的資料、又有拿牆上時間跟它比的
    #: 規則（RSS Series 安靜 30 天算完結）時設；`None` 是真的時間。只固定 server，瀏覽器照真的時間，
    #: 所以畫面上的「幾天前」會比錄下的那天多算一段。
    clock: datetime | None = None
    #: 側面板的假模型（M5 票 12）：給了就把 AI 打開，每一次模型呼叫由它回答。`None` 是 AI 關著。
    ai_script: Script | None = None
    #: 假模型每一次回答之前等它（`FakeAi.pause`，M5 票 25：演一輪要跑一陣子）。
    ai_pause: Pause | None = None
    #: 模型、網路搜尋與動漫資料（AniList、Bangumi）打**真的**（`agent-live`，M5 票 23）。
    #: AI 不在這裡打開：驅動腳本照使用者的路徑 `PUT /settings/ai` 填 key。
    live_ai: bool = False
    #: 時間表第二層的放送時刻與評分（M5.5 票 14）。沒給就答空的（演練不連外）。
    anilist: FakeAniList = field(default_factory=FakeAniList)
    bgm: FakeBgm = field(default_factory=FakeBgm)

    def bundled(self) -> BundledServices:
        """選了「套件內」時連的三個 compose 位址（與正式的預設 port 相同）與掛載讀到的 key。"""
        return BundledServices(
            targets={
                ServiceKind.JELLYFIN: BUNDLED_JELLYFIN_URL,
                ServiceKind.QBITTORRENT: "http://qbittorrent:8080",
                ServiceKind.PROWLARR: BUNDLED_PROWLARR_URL,
            },
            prowlarr_api_key=self.prowlarr_api_key,
        )


#: 精靈試搜（票 06e）的演練：加進來的站逐站回幾筆假的最新發佈，這一站演「搜尋時連不上」——
#: 加得進來不等於每次都搜得到，畫面要撐得住一站紅、其餘照常。
TRIAL_FAILING_SITE = "mikan"


def trial_search(prowlarr: FakeProwlarrClient, base_url: str) -> FakeIndexerSearch:
    """照這台假 Prowlarr 現在有的站，逐站造出試搜的回答。"""
    by_indexer: dict[int, tuple[IndexerResult, ...]] = {}
    errors: dict[int, Exception] = {}
    for site in prowlarr.present():
        if site.definition_name == TRIAL_FAILING_SITE:
            errors[site.id] = ServiceUnavailableError(
                "GET /api/v1/search: 502 Bad Gateway (Mikan did not answer)"
            )
            continue
        by_indexer[site.id] = tuple(
            IndexerResult(title=f"[{site.name}] Sousou no Frieren - {episode:02d} [1080p]")
            for episode in range(28, 28 - (site.id * 7) % 23, -1)
        )
    return FakeIndexerSearch(base_url=base_url, by_indexer=by_indexer, indexer_errors=errors)


def bundled() -> Scenario:
    """乾淨的 compose：三個服務都還沒被設定過。"""
    return Scenario(
        jellyfin=FakeJellyfinClient(),
        qbittorrent=FakeQbittorrentClient(),
        prowlarr=FakeProwlarrClient(rejects=BLOCKED_SITES, add_rejects=FLAKY_SITES),
        prowlarr_api_key="00000000000000000000000000000001",
    )


def outdated() -> Scenario:
    """qBittorrent 太舊：Web API 低於 2.8.4，第 4 步拒絕接入並要求升級（brief §16.4）。"""
    scenario = bundled()
    scenario.qbittorrent = FakeQbittorrentClient(
        version=QbittorrentVersion(app="v4.3.9", webapi="2.8.2")
    )
    return scenario


#: 使用者自己那台 Prowlarr 上的站（`mixed`）：一個公開站、一個帶帳號的私站
#: （M4 票 09 的「既有」列表）。
NAS_INDEXERS = (
    ProwlarrIndexer(
        1, "Nyaa.si", True, "nyaasi", privacy="public", language="en-US", protocol="torrent"
    ),
    ProwlarrIndexer(2, "AnimeBytes", True, "AnimeBytes", privacy="private", language="en-US"),
)


def mixed() -> Scenario:
    """NAS 的常見組合：既有 Jellyfin（跑過自己的精靈、兩個媒體庫）、qBittorrent 已設密碼。"""
    return Scenario(
        jellyfin=nas_jellyfin(),
        qbittorrent=FakeQbittorrentClient(error=AuthFailedError("403")),
        # 試搜照這一份造回答（`trial_search`），所以與既有那一台列的站是同一份。
        prowlarr=FakeProwlarrClient(indexers=list(NAS_INDEXERS)),
        prowlarr_api_key="00000000000000000000000000000001",
        connect_indexers=list(NAS_INDEXERS),
        connect_api_key="0123456789abcdef0123456789abcdef",
    )


def mixed_no_sites() -> Scenario:
    """同 `mixed`，但使用者自己那台 Prowlarr 一個站都沒有：頁 4 是待處理，
    主鍵「測試推薦站，加入通過的」加進它（M4 票 67，審計 C3）。"""
    scenario = mixed()
    scenario.connect_indexers = []
    return scenario


#: 既有 qBittorrent 收的那一組 WebUI 帳密（`web/e2e/existing.spec.ts`）。
NAS_QBITTORRENT_LOGIN = ("admin", "adminadmin")


class NasQbittorrent(FakeQbittorrentClient):
    """使用者自己那一台 qBittorrent：只收 `NAS_QBITTORRENT_LOGIN`。e2e 先填錯的一組，看錯誤
    標在帳密欄（M4 票 45）；原本的替身什麼帳密都收，表單那條路徑只走得到綠燈。"""

    async def login(self, username: str, password: str) -> None:
        if (username, password) != NAS_QBITTORRENT_LOGIN:
            self.logins.append((username, password))
            raise AuthFailedError("POST /api/v2/auth/login: Fails.")
        await super().login(username, password)


def nas_qbittorrent(base_url: str) -> FakeQbittorrentClient:
    """使用者填的 qBittorrent 位址（M4 票 45 的三種錯誤）：主機名帶 `typo` 的連不上（標在位址欄）、
    帶 `old` 的是 4.3.9（版本太舊，不屬於哪一格，留在表單裡），其餘是 `NasQbittorrent`。"""
    host = urlsplit(base_url).hostname or ""
    if "typo" in host:
        return FakeQbittorrentClient(
            base_url=base_url, error=ServiceUnavailableError(f"{base_url}: connection refused")
        )
    if "old" in host:
        return NasQbittorrent(
            base_url=base_url, version=QbittorrentVersion(app="v4.3.9", webapi="2.8.2")
        )
    return NasQbittorrent(base_url=base_url)


class StartingJellyfin(FakeJellyfinClient):
    """還在啟動的 Jellyfin：前幾次 `public_info` 丟 `startup` 裡的錯，之後照常回答。"""

    def __init__(self, *startup: Exception) -> None:
        super().__init__()
        self.startup = list(startup)

    async def public_info(self) -> JellyfinPublicInfo:
        if self.startup:
            raise self.startup.pop(0)
        return await super().public_info()


class StartingQbittorrent(FakeQbittorrentClient):
    """還在啟動的 qBittorrent：前幾次 `version` 丟 `startup` 裡的錯。"""

    def __init__(self, *startup: Exception) -> None:
        super().__init__()
        self.startup = list(startup)

    async def version(self) -> QbittorrentVersion:
        if self.startup:
            raise self.startup.pop(0)
        return await super().version()


class StartingProwlarr(FakeProwlarrClient):
    """還在啟動的 Prowlarr：前幾次 `ping` 丟 `startup` 裡的錯。"""

    def __init__(self, *startup: Exception, rejects: dict[str, str]) -> None:
        super().__init__(rejects=rejects)
        self.startup = list(startup)

    async def ping(self) -> None:
        if self.startup:
            raise self.startup.pop(0)
        await super().ping()


def starting() -> Scenario:
    """四個容器同時起來（票 06g 量到的時間線，票 06h 的冷啟動演練）。

    照探測的次數演，不照秒數：前端每 3 秒探一次，所以 Jellyfin 約 9 秒、Prowlarr 約 15 秒
    才起來。Jellyfin 先回不像它自己的東西、再回兩次 503「還在載入」；qBittorrent 第一次連不上；
    Prowlarr 連不上五次。之後三個都是乾淨的套件內，與 `bundled` 一樣走得完——不必按重新探測。
    """
    refused = ServiceUnavailableError("connection refused")
    loading = ServiceBusyError("GET /System/Info/Public: 503 still loading")
    return Scenario(
        jellyfin=StartingJellyfin(
            ProtocolMismatchError("/System/Info/Public: not a Jellyfin public info payload"),
            loading,
            loading,
        ),
        qbittorrent=StartingQbittorrent(refused),
        prowlarr=StartingProwlarr(*[refused] * 5, rejects=BLOCKED_SITES),
        prowlarr_api_key="00000000000000000000000000000001",
    )


def key_missing() -> Scenario:
    """Prowlarr 的設定目錄沒有唯讀掛進 Berth：讀不到 API key，選了套件內要使用者貼上。"""
    scenario = bundled()
    scenario.prowlarr_api_key = ""
    return scenario


class UnlistedProwlarr(FakeProwlarrClient):
    """連不上 `indexers.prowlarr.com` 的套件內 Prowlarr（M4 票 73，票 42 實跑）：
    `indexer/schema` 只剩磁碟上的定義，推薦清單上的一個都不在。`POST /demo/prowlarr/online` 演網路
    通了——Prowlarr 每次讀 schema 都現場再拿一次（brief §20.14），所以下一次讀就有。"""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.offline = True

    async def definitions(self) -> tuple[IndexerDefinition, ...]:
        every = await super().definitions()
        if not self.offline:
            return every
        return tuple(row for row in every if row.definition_name not in DEFAULT_INDEXERS)


def unlisted() -> Scenario:
    """同 `bundled`，但 Prowlarr 拿不到站定義：頁 4 推薦站一個都不在，要說出原因與下一步。"""
    scenario = bundled()
    scenario.prowlarr = UnlistedProwlarr(rejects=BLOCKED_SITES, add_rejects=FLAKY_SITES)
    return scenario


def absent() -> Scenario:
    """Jellyfin 從 COMPOSE_PROFILES 拿掉了：選套件內是「主機名解不到」，要改選既有、填位址。"""
    scenario = mixed()
    scenario.jellyfin = FakeJellyfinClient(error=ServiceNotDeployedError("no such host"))
    scenario.undeployed = frozenset({ServiceKind.JELLYFIN})
    return scenario


def berth_only() -> Scenario:
    """只有 Berth（`COMPOSE_PROFILES=`）：三張「套件內」卡片進頁就說沒有起（M4 票 30）。

    其餘照 `absent`：頁 1 選套件內是「主機名解不到」，選既有、填任何位址就接得上。
    """
    scenario = absent()
    scenario.undeployed = frozenset(ServiceKind)
    return scenario


def old_jellyfin() -> Scenario:
    """既有 Jellyfin 還停在 10.11：泊位 1 紅燈，說得出目前版本與升級注意（brief §16.4、§20.9）。

    這是「只支援 Jellyfin 12 以上」唯一看得到的畫面（票 14b）。健康頁上同一台也是紅的。

    **其餘兩個服務照 `bundled`**，不是 `mixed`：那一份的 qBittorrent 永遠回 403，第 2 步過不去，
    而這個情境要看的是泊位 1。擋路的東西只留一個。
    """
    scenario = bundled()
    scenario.jellyfin = nas_jellyfin(version="10.11.11")
    return scenario


def signed_out() -> Scenario:
    """精靈已經跑完，剩下登入（票 07）。

    `skipper` / `harbour` 是管理員，`deckhand` / `rope` 是普通使用者——後者登入後
    看不到設定入口，直接打 `/api/setup/*` 也會被回 403。
    """
    scenario = mixed()
    scenario.jellyfin = nas_jellyfin(admin=("skipper", "harbour"), users={"deckhand": "rope"})
    scenario.setup_completed = True
    return scenario


def unmounted() -> Scenario:
    """Jellyfin 少了媒體庫目錄的掛載：泊位 4 的檢查三失敗（brief §16.4）。

    這是「哪個容器少了哪個掛載」那條訊息唯一看得到的地方——`visible_roots` 指到一條
    Berth 不會寫的路徑，所以 `Environment/ValidatePath` 對探測檔一律回看不到。
    """
    scenario = bundled()
    scenario.jellyfin = FakeJellyfinClient(visible_roots=("/somewhere-else",))
    return scenario


def healthy() -> Scenario:
    """精靈跑完、三條 Route 綠燈、四項健康檢查全綠（票 10）。

    `skipper` / `harbour` 是管理員，`deckhand` / `rope` 是普通使用者——後者看得到健康頁，
    但看不到設定的入口，直接打 `/api/settings/*` 也會被回 403。
    """
    scenario = bundled()
    scenario.jellyfin = FakeJellyfinClient(
        startup_wizard_completed=True,
        admin=("skipper", "harbour"),
        users={"deckhand": "rope"},
    )
    scenario.prowlarr = FakeProwlarrClient(
        indexers=[ProwlarrIndexer(id=1, name="Nyaa.si", enabled=True, definition_name="nyaasi")]
    )
    scenario.setup_completed = True
    scenario.moored = True
    return scenario


def issues_scenario() -> Scenario:
    """待處理頁 `/issues` 與對帳（M2 票 05）。

    同 `healthy`，加上 `_seed_issues`：一包真的入庫完的檔案，其中一個媒體庫檔案被刪掉了
    ——使用者在 Jellyfin 按刪除之後就是這個樣子（brief §9.5）。按下「立刻對帳」會真的比
    四方、真的寫下一件 Issue；按下「重新鏈接」會真的 `os.link` 把它接回來。
    """
    scenario = healthy()
    scenario.qbittorrent = RecoveringQbittorrent()
    scenario.issues_demo = True
    # 認領類的兩顆要選作品、「認領進帳本」要 SPY×FAMILY 的季集（M2 票 10）：替身 TMDB 答得出
    # 搜尋與詳情，憑證是一串不打外面的假值。
    scenario.tmdb_credential = "00000000000000000000000000000010"
    scenario.tmdb = demo_tmdb(search={"spy": [SPY_ENTRY], "SPY": [SPY_ENTRY]})
    return scenario


class RecoveringQbittorrent(FakeQbittorrentClient):
    """`issues` 情境的 qBittorrent（M2 票 09c）：按下管線那三顆之後，它照真的那一台回應。

    - 重新送單的那一筆**真的回到清單上**（磁力連結的 hash 就是 Job 的 hash），否則下一輪 poller
      又會把它判成被移除。
    - 重新開始之後是 `downloading`：資料不在的那一包在真的那一台上是 `stalledDL`
      （2026-09-23 實測），演練裡讓它往前走，畫面上看得到它離開了壞掉的狀態。
    """

    async def add_torrent(self, request: TorrentAdd) -> None:
        await super().add_torrent(request)
        info_hash = magnet_info_hash(request.magnet)
        if info_hash:
            self.torrents = (*self.torrents, _pipeline_torrent(info_hash, "downloading"))

    async def start(self, info_hash: str) -> None:
        await super().start(info_hash)
        self.torrents = tuple(
            replace(row, state="downloading") if row.hash == info_hash else row
            for row in self.torrents
        )


#: SPY×FAMILY 第一季的第 1 集播出日；`SPY_WEEKLY_SEASONS` 之後每週一集。
SPY_FIRST_AIRED = date(2022, 4, 9)


def spy_aired(episode: int) -> date:
    return SPY_FIRST_AIRED + timedelta(weeks=episode - 1)


#: 替身 TMDB 的 SPY×FAMILY，第一季 12 集每週一集（其他季照 `SPY_SEASONS`）。
SPY_WEEKLY_SEASONS = {
    120089: [
        *(row for row in SPY_SEASONS[120089] if row.season_number != 1),
        TmdbSeason(
            season_number=1,
            name="Season 1",
            air_date=SPY_FIRST_AIRED,
            episodes=tuple(
                TmdbEpisode(
                    season_number=1,
                    episode_number=number,
                    name=f"MISSION:{number}",
                    air_date=spy_aired(number),
                    runtime=24,
                )
                for number in range(1, 13)
            ),
        ),
    ]
}


def rss_sweep_scenario() -> Scenario:
    """每日巡檢的 RSS 三項（M4 票 130）：`/rss` 的 Feed 列分開說輪詢與補漏的失敗，`/issues` 上
    一直失敗的 Feed（兩種）、缺集、同一集多份各一件。

    同 `healthy`，加上 `_seed_rss_sweep`，最後由產品自己的 `sweep_once` 跑一輪開出 Issue。替身 TMDB
    答得出 SPY×FAMILY（作品頁的連結開得到）；Feed 的替身一個網址都不認，按「立即輪詢」是讀不到。
    """
    scenario = healthy()
    scenario.tmdb_credential = "00000000000000000000000000000010"
    # 第一季每一集都在（其他情境的替身只有第 1、25 集）：缺集看的是作品頁的「缺」，快照裡沒有的
    # 那一集說不上缺。
    scenario.tmdb = demo_tmdb(
        search={"spy": [SPY_ENTRY], "SPY": [SPY_ENTRY]}, seasons=SPY_WEEKLY_SEASONS
    )
    scenario.feed_pages = {"https://demo.invalid/unused": b""}
    scenario.rss_sweep_demo = True
    return scenario


def tracking_scenario() -> Scenario:
    """追更頁 `/schedule/tracking`（M5.5 票 12）：同 `healthy`，加上 `_seed_tracking` 的四部
    訂閱作品——一部晚了而且下載停滯（要你動手）、一部預先綁定而字幕組一集都還沒發、晚了
    （要你動手，票 12b）、一部跟上了（準時）、一部最後一集缺集播出滿 60 天（斷更很久，預設
    收起）。播出日照真的今天往回算，時鐘不固定。沒有人接 Discord，管理員
    打開時頁首說遲到只會顯示在這裡。起來時由產品的 `sweep_once` 跑一輪，`/issues` 上是
    要你動手那兩部的 `episodes_overdue`（M5.5 票 19）。

    停滯的那一包在替身 qBittorrent 上是 `stalledDL`、一小時沒動：poller 不會把它改回下載中，
    也不會判成被移除。
    """
    scenario = healthy()
    scenario.tracking_demo = True
    scenario.qbittorrent = FakeQbittorrentClient(torrents=(_tracking_stalled_torrent(),))
    return scenario


def weekly_scenario() -> Scenario:
    """週報頁 `/weekly`（M4 票 131）：同 `healthy`，加上 `_seed_weekly`，最後由產品自己的
    `compose_weekly` 產生最近兩週的週報（週一 05:00 結束的那兩週）。"""
    scenario = healthy()
    scenario.weekly_demo = True
    return scenario


def review_scenario() -> Scenario:
    """審核佇列 `/review`（M2 票 06）。

    同 `issues`（一件 `library_link_missing` 要先按「立刻對帳」才出現），加上 `_seed_review`：
    SPY×FAMILY 第二季的兩集只寫了絕對集號，累計換算成 S02E01、S02E02，信心 medium，
    所以自動入庫並掛 audit。兩個鏈接都是真的，撤銷真的會把它從媒體庫拿掉。另外一筆 `- 05`
    下載完成、由規劃器算成低信心而停在 review（`_seed_held_plan`，票 07）：逐列改、核准、拒絕。
    再一筆 S01E03 + OVA（`_seed_twin`，票 08）：S01E03 與媒體庫裡已有的一份一模一樣（重複），
    OVA 對不到任何一集——規劃器略過前者、後者留在原位，兩個都在佇列上等人。
    """
    scenario = issues_scenario()
    scenario.review_demo = True
    return scenario


def routes_scenario() -> Scenario:
    """Route 設定頁 `/settings/routes`（票 14）。

    同 `healthy`，加上 `_seed_route_settings` 的三種樣子：一庫多條、紅燈建立、刪不得。
    """
    scenario = healthy()
    scenario.route_settings_demo = True
    return scenario


def degraded() -> Scenario:
    """索引站掛了：那一項紅、另外三項綠（票 10 驗收的第二種狀態）。

    紅的是索引站而不是 Jellyfin 或 qBittorrent，因為 Route 的檢查要問那兩台——它們掛掉時
    Route 一起紅是事實。索引站沒有人依賴它，所以它是「一項紅、其餘不受影響」最乾淨的樣子。
    """
    scenario = healthy()
    scenario.indexer_down = True
    return scenario


def global_path() -> Scenario:
    """`import`，但使用者在套件內 qBittorrent 把全域預設儲存路徑改成 `/data/my-downloads`（Berth
    的容器裡沒有這個目錄）。審計 S5 的 repro：票 32 之前三條 Route 轉紅、送單被擋。"""
    scenario = import_scenario()
    scenario.global_save_path = "/data/my-downloads"
    return scenario


def discover() -> Scenario:
    """探索頁的正常樣子：打**真的** TMDB。

    憑證從環境變數 `TMDB_API_KEY` 讀（v3 key 或 v4 read access token 都行），與實驗腳本
    同一個名字——它們要的是同一把 key。沒設就退回「憑證缺失」那條路徑，那本身也是要驗的
    畫面之一，所以不必特別處理。

    **這不是產品拿憑證的方式**：Berth 自己只從 `settings.services.tmdb.api_key` 讀，
    由精靈第 6 步寫入（票 02b）。這個環境變數只是替演練情境省下手動跑一次精靈。
    """
    scenario = healthy()
    scenario.tmdb_credential = os.environ.get("TMDB_API_KEY", "")
    scenario.real_tmdb = bool(scenario.tmdb_credential)
    return scenario


def search() -> Scenario:
    """Media 詳情頁的搜尋區塊：真的 TMDB + 真的索引站（票 08）。

    索引站位址從 `BERTH_INDEXER_URL` / `BERTH_INDEXER_KEY` 讀。沒設就退回替身，那時結果表
    是空的——那本身也是要驗的畫面之一。

    **這不是產品拿連線資訊的方式**：Berth 自己只從 `settings.services.indexer` 讀，
    由精靈第 5 步寫入。這兩個環境變數只是替演練情境省下手動跑一次精靈。
    """
    scenario = discover()
    scenario.indexer_url = os.environ.get("BERTH_INDEXER_URL", "")
    scenario.indexer_key = os.environ.get("BERTH_INDEXER_KEY", "")
    return scenario


#: 送單演練用的三筆結果。發佈名與磁力連結的形狀取自 2026-09-10 對真索引站錄下來的回應
#: （`tests/fixtures/http/prowlarr/search.spy-x-family.json`）；hash 是形狀對的假值。dmhy 那一筆
#: 沒有發佈時間，結果表的「發佈」欄顯示 `—`（M3 票 14）。
#:
#: **download_url 是磁力連結**，因為公開中文站（dmhy、TPB）給的就是它（brief §20.7）。
#: 那條路徑在 `adapters/torrent.py` 裡連請求都不必發——hash 就寫在連結裡——所以這個情境
#: 走的是真的產品程式碼，只是沒有網路。
SUBMIT_RESULTS = (
    IndexerResult(
        title="[ANi] SPY×FAMILY 間諜家家酒 - 26 [1080P][Baha][WEB-DL][AAC AVC][CHT][MP4]",
        indexer="ACG.RIP",
        size=524_288_000,
        seeders=42,
        info_url="https://acg.rip/t/344604",
        download_url="magnet:?xt=urn:btih:4bd0f6ef1d3b1e3cbb1e1b6b6c2a9c7d8e5f0a1b&dn=ANi.SPY",
        info_hash="4bd0f6ef1d3b1e3cbb1e1b6b6c2a9c7d8e5f0a1b",
        published_at=datetime(2026, 9, 4, 13, 1, tzinfo=UTC),
    ),
    IndexerResult(
        title="SPY X FAMILY S02E01 1080p WEB H264-SKYANiME",
        indexer="The Pirate Bay",
        size=1_073_741_824,
        seeders=9,
        download_url="magnet:?xt=urn:btih:aa11bb22cc33dd44ee55ff66aa77bb88cc99dd00&dn=SKYANiME",
        info_hash="aa11bb22cc33dd44ee55ff66aa77bb88cc99dd00",
        published_at=datetime(2025, 10, 11, 2, 30, tzinfo=UTC),
    ),
    IndexerResult(
        title="[Lilith-Raws] SPY x FAMILY - 25 [Baha][WEB-DL][1080p][AVC AAC][CHT][MKV]",
        indexer="dmhy",
        size=612_368_384,
        seeders=None,
        download_url="magnet:?xt=urn:btih:JPIPN3Y5HMPDZOY6DNVWYKU4PWHF6CQ4&dn=Lilith",
        info_hash="JPIPN3Y5HMPDZOY6DNVWYKU4PWHF6CQ4",
    ),
)


def submit() -> Scenario:
    """送單與下載列表（票 09）：真的 TMDB + 一組替身的搜尋結果。

    索引站走替身而不是真的那一台，是因為這個情境要驗的是**送單之後**的事，而真的搜尋
    要 35–85 秒、每次回來的發佈也不一樣——那會讓「按這一列」變成一個不可重現的步驟。
    結果本身仍然是真的形狀（見 `SUBMIT_RESULTS`），而解析、送單、Job 與時間線全部是產品
    自己的程式碼。

    qBittorrent 是替身：它會照實收下 `torrents/add` 並記住 category 與 tag。
    真的那一台由 `scripts/experiments/` 那條路驗（M0 票 04 的參數矩陣）。
    """
    scenario = discover()
    scenario.indexer_results = SUBMIT_RESULTS
    return scenario


def submit_failing() -> Scenario:
    """qBittorrent 收不下：送單失敗那一列與它的重試（plan §3.1）。"""
    scenario = submit()
    scenario.qbittorrent.add_error = ServiceUnavailableError(
        "POST /api/v2/torrents/add: connection refused"
    )
    return scenario


#: `poll` 情境送的那一包。檔名照真實發佈的樣子，因為 `job_files.rel_path` 存的就是這一串。
POLL_RELEASE = "Berth.Poller.Demo.S01.1080p.WEB-DL"
POLL_FILES: tuple[tuple[str, int], ...] = (
    (f"{POLL_RELEASE}.E01.mkv", 40000),
    (f"Subs/{POLL_RELEASE}.E01.zh-Hant.srt", 120),
)

#: `發佈名 → 檔案清單`。`demo_torrent()` 與 `PlanningQbittorrent` 讀同一張表——那份
#: `.torrent` 裡寫的檔案與「下載完成之後磁碟上有什麼」必須是同一件事。
DEMO_PACKS: dict[str, tuple[tuple[str, int], ...]] = {}

#: 容器裡的三層路徑（brief §4.1）。真的 qBittorrent 只用得了它自己看得到的路徑。
POLL_COMPLETE_ROOT = "/downloads/complete"
POLL_INCOMPLETE_ROOT = "/downloads/incomplete"


DEMO_PACKS[POLL_RELEASE] = POLL_FILES


def poll() -> Scenario:
    """**真的** qBittorrent + 真的 poller：送單到完成的狀態自己走完（票 10）。

    與 `submit` 的差別只有一個，而那個差別就是這一票：qBittorrent 不是替身。替身收下
    `torrents/add` 之後什麼都不會發生，而這裡那一份 torrent 的資料已經先放進容器的
    save path，所以 qBittorrent 校驗完就是完成——`sync/maindata` 會真的換 state，
    poller 會真的走完 `submitted → metadata_ready → downloading → completed`。

    位址從 `BERTH_QBITTORRENT_URL` 讀。準備步驟（起容器、把資料放進去）見
    `docs/development/fake-backend.md`。
    """
    scenario = discover()
    scenario.qbittorrent_url = os.environ.get("BERTH_QBITTORRENT_URL", "http://127.0.0.1:18081")
    scenario.container_paths = True
    scenario.assume_routes_healthy = True
    scenario.demo_releases = (POLL_RELEASE,)
    scenario.indexer_results = (
        IndexerResult(
            title=POLL_RELEASE,
            indexer="berth-demo",
            size=sum(size for _, size in POLL_FILES),
            seeders=1,
            # demo server 自己掛的那一支。送單走的是真的 `adapters/torrent.py`：
            # 它抓下來、算 info hash、把位元組交給 qBittorrent（票 09）。
            download_url=demo_url("/demo/torrent"),
            info_hash="",
        ),
    )
    return scenario


#: `plan` 情境送的那一包：三集正片 + 一個 NCOP + 一條外掛字幕 + 一個沒人要的 readme。
#: 形狀取自真實的字幕組批次發佈（`tests/fixtures/parser/anime/`），因為 Plan 的每一列
#: 說的就是「這個檔名被讀成什麼」。
PLAN_RELEASE = "[Berth-Demo] SPY×FAMILY S01 [01-03][1080p][CHT]"
PLAN_FILES: tuple[tuple[str, int], ...] = (
    (f"{PLAN_RELEASE}/[Berth-Demo] SPY×FAMILY S01E01 [1080p][CHT].mkv", 40000),
    (f"{PLAN_RELEASE}/[Berth-Demo] SPY×FAMILY S01E02 [1080p][CHT].mkv", 40000),
    (f"{PLAN_RELEASE}/[Berth-Demo] SPY×FAMILY S01E03 [1080p][CHT].mkv", 40000),
    (f"{PLAN_RELEASE}/[Berth-Demo] SPY×FAMILY NCOP [1080p].mkv", 8000),
    (f"{PLAN_RELEASE}/Subs/[Berth-Demo] SPY×FAMILY S01E01 [1080p].cht.ass", 400),
    (f"{PLAN_RELEASE}/readme.txt", 120),
)

#: 停在 review 的那一包：對不到任何一集，所以整份 Plan 等人（brief §6.5 的 low）。
STRAY_RELEASE = "SPY×FAMILY OST Collection [FLAC]"
STRAY_FILES: tuple[tuple[str, int], ...] = (
    (f"{STRAY_RELEASE}/Disc 1/theme.mkv", 20000),
    (f"{STRAY_RELEASE}/cover.jpg", 300),
)


DEMO_PACKS.update({PLAN_RELEASE: PLAN_FILES, STRAY_RELEASE: STRAY_FILES})


class PlanningQbittorrent(FakeQbittorrentClient):
    """收下的 torrent **當場就是完成的**（`plan` 情境，票 11）。

    這一票要驗的是完成之後那一段，而替身不會下載、不會做種。所以它做兩件真的事：把那幾個
    檔案照 category 的 save path 寫出來（完成判定的第四條要 `stat` 得到它們，brief §5.1），
    再把自己報成一筆 100% 的 torrent。poller 因此在同一輪裡走完
    `submitted → metadata_ready → downloading → completed`（plan §3.1 的「一輪可以走好幾步」），
    `planner_runner` 接著算出一份真的 Plan——解析器、命名、mediainfo 全是產品自己的程式碼。
    """

    def __init__(
        self,
        packs: dict[str, tuple[tuple[str, int], ...]],
        *,
        version: QbittorrentVersion | None = None,
    ) -> None:
        super().__init__(version=version)
        #: **以那一份 torrent 的位元組認包**，不猜檔名：送單交給 `torrents/add` 的就是
        #: `adapters/torrent.py` 剛剛抓下來的那一份原文（票 09），而檔名是 HTTP 那一層
        #: 的產物，不同來源寫法不同。
        self._packs = {
            demo_torrent(release).raw: (release, files) for release, files in packs.items()
        }

    async def add_torrent(self, request: TorrentAdd) -> None:
        await super().add_torrent(request)
        found = self._packs.get(request.content)
        if found is None:
            return
        release, files = found
        info_hash = demo_torrent(release).info_hash
        save_path = next(
            (row.save_path for row in await self.categories() if row.name == request.category), ""
        )
        _write_pack(Path(save_path), files)
        now = int(datetime.now(UTC).timestamp())
        self.torrents = (
            *self.torrents,
            TorrentStatus(
                hash=info_hash,
                name=release,
                state="stalledUP",
                category=request.category,
                tags=("berth",),
                progress=1.0,
                completion_on=now,
                last_activity=now,
                added_on=now,
                save_path=save_path,
                content_path=f"{save_path}/{release}",
                total_size=sum(size for _, size in files),
            ),
        )
        self.files_by_hash[info_hash] = tuple(
            TorrentFile(index=index, name=path, size=size, priority=1, progress=1.0)
            for index, (path, size) in enumerate(files)
        )


def _write_pack(save_path: Path, files: tuple[tuple[str, int], ...]) -> None:
    """把那幾個檔案真的寫出來。內容是確定的位元組（與 `make_torrent` 算 pieces 的同一份）。

    **真的寫**而不是假裝：完成判定的第四條會逐個 `stat`（brief §5.1），而 planning 會逐個
    問 mediainfo——兩件事都要那條路徑上真的有東西。這幾個檔案不是影片，所以 mediainfo 會
    誠實地回「沒有答案」，Plan 只少一個訊號（plan §8.7）。
    """
    for path, size in files:
        target = save_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(bytes((i % 251) for i in range(size)))


def plan_scenario() -> Scenario:
    """下載完成 → Import Plan（票 11）：qBittorrent 是替身，其餘全是真的。

    索引站給兩筆：一包對得上的批次（自動入庫），與一包對不到任何一集的 OST（停在待審核）。
    兩條路徑都要看得到——M1 沒有審核佇列，所以「為什麼停在這裡」只有 Plan 那一塊說得出口。
    """
    return _planning(discover(), {PLAN_RELEASE: PLAN_FILES, STRAY_RELEASE: STRAY_FILES})


def import_scenario() -> Scenario:
    """送單到入庫整條走完、**一個請求都不出網**（M2 票 15 的前端 e2e）。

    同 `plan` 那一包對得上的批次，但 TMDB 是替身（與 `issues` 同一部 SPY×FAMILY）：CI 上沒有
    憑證、也不該去打真的 TMDB。索引站與 qBittorrent 本來就是替身，下載連結指回這台 server。
    """
    scenario = _planning(healthy(), {PLAN_RELEASE: PLAN_FILES})
    scenario.tmdb_credential = "00000000000000000000000000000010"
    scenario.tmdb = demo_tmdb()
    return scenario


def _planning(scenario: Scenario, packs: dict[str, tuple[tuple[str, int], ...]]) -> Scenario:
    """索引站給這幾包、qBittorrent 收下就當場完成（`PlanningQbittorrent`）。"""
    scenario.qbittorrent = PlanningQbittorrent(
        packs, version=QbittorrentVersion(app="v5.2.3", webapi="2.15.1")
    )
    scenario.demo_releases = tuple(packs)
    scenario.indexer_results = tuple(
        IndexerResult(
            title=release,
            indexer="berth-demo",
            size=sum(size for _, size in files),
            seeders=1,
            # 送單走的是真的那條路徑：抓下來、算 info hash、把位元組交給 qBittorrent（票 09）。
            download_url=demo_url(f"/demo/torrent?release={quote(release)}"),
            info_hash="",
        )
        for release, files in packs.items()
    )
    return scenario


#: 替身 Jellyfin 認得的影片副檔名。字幕與其他檔案不會自己成為一個 item（brief §20.1）。
VIDEO_SUFFIXES = frozenset({".mkv", ".mp4"})

#: 作品資料夾名裡的 TMDB id（plan §5 的命名模板）。Jellyfin 靠它把 Series 認成那一部作品。
TMDB_TAG = re.compile(r"\[tmdbid-(\d+)\]")

#: 檔名裡的 `S01E03` / `S01E03-E04`：Jellyfin 從它讀季號與集號（brief §20.6 實測）。讀出來的與
#: 帳本一致，回驗不開 Issue（票 17）。
EPISODE_TAG = re.compile(r"S(\d+)E(\d+)(?:-E(\d+))?")


class ScanningJellyfin(FakeJellyfinClient):
    """被通知過的路徑，下一次 `items()` 就「掃到了」（`inventory` 情境，票 13）。

    一般的替身什麼都不會掃，於是反查永遠找不到東西、媒體庫的卡片永遠是「Jellyfin 還在掃描」。
    這一台照 Jellyfin 真的回的形狀長出 item（2026-09-15 對 12.0.0 實測）：劇集媒體庫裡作品資料夾
    是一個 Series、每個影片檔一個帶 `SeriesId` 的 Episode；電影媒體庫裡每個影片檔一個 Movie。
    resolver 跑的是產品自己的兩段查詢與比對，所以 Series id 是一路真的寫進帳本的。
    """

    async def items(self, library_id: str, item_types: Sequence[str]) -> tuple[JellyfinItem, ...]:
        self.items_ = [item for library in self.libraries_ for item in self._scanned(library)]
        return await super().items(library_id, item_types)

    def _seen(self) -> list[str]:
        """掃到了的路徑：被通知過的都算。"""
        return self.notified

    def _scanned(self, library: JellyfinLibrary) -> list[JellyfinItem]:
        grown: dict[str, JellyfinItem] = {}
        for path in dict.fromkeys(self._seen()):
            if PurePosixPath(path).suffix not in VIDEO_SUFFIXES:
                continue
            location = next((row for row in library.locations if path.startswith(f"{row}/")), None)
            if location is None:
                continue
            folder = f"{location}/{PurePosixPath(path).relative_to(location).parts[0]}"
            found = TMDB_TAG.search(folder)
            tmdb_id = found.group(1) if found else ""
            name = PurePosixPath(path).stem
            if library.collection_type == "movies":
                grown[path] = JellyfinItem(
                    id=_scanned_id(path),
                    type=ITEM_MOVIE,
                    name=name,
                    path=path,
                    tmdb_id=tmdb_id,
                    sources=(JellyfinSource(path=path, name=name),),
                )
                continue
            grown[folder] = JellyfinItem(
                id=_scanned_id(folder),
                type=ITEM_SERIES,
                name=PurePosixPath(folder).name,
                path=folder,
                tmdb_id=tmdb_id,
            )
            numbers = EPISODE_TAG.search(name)
            grown[path] = JellyfinItem(
                id=_scanned_id(path),
                type=ITEM_EPISODE,
                name=name,
                path=path,
                tmdb_id="",
                # 單一版本時 Jellyfin 的版本名就是整個檔名主幹（12.0.0 / 12.1.0 實測）。
                sources=(JellyfinSource(path=path, name=name),),
                series_id=_scanned_id(folder),
                season=int(numbers.group(1)) if numbers else None,
                episode_start=int(numbers.group(2)) if numbers else None,
                episode_end=int(numbers.group(3)) if numbers and numbers.group(3) else None,
            )
        return list(grown.values())


#: `late-scan` 的 Jellyfin 第一次被通知之後多久才列出那個檔案。比 resolver 第二次反查晚一點
#: （入庫後 2 分 30 秒，迴圈 15 秒醒一次所以最晚 2 分 45 秒）：第二次也沒找到，下一次在 10 分鐘後。
LATE_SCAN = timedelta(seconds=170)


class LateScanningJellyfin(ScanningJellyfin):
    """晚一步才「掃到」的 Jellyfin（`late-scan` 情境，M4 票 51）。

    2026-10-06 審計 S6 的時間線：入庫後約 2 分鐘 Jellyfin 才有這部，那時 resolver 已經退避到
    10 分鐘，作品頁的檔案清單一直說「還在掃描」。被通知滿 `LATE_SCAN` 的路徑才列出。
    """

    # 原樣交給 `FakeJellyfinClient`，它的參數很多，在這裡逐一重抄只會跟著它改。
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._first_notified: dict[str, datetime] = {}

    async def notify_paths(self, paths: Sequence[str]) -> None:
        await super().notify_paths(paths)
        moment = datetime.now(UTC)
        for path in paths:
            self._first_notified.setdefault(path, moment)

    def _seen(self) -> list[str]:
        cutoff = datetime.now(UTC) - LATE_SCAN
        return [path for path in self.notified if self._first_notified[path] <= cutoff]


def _scanned_id(path: str) -> str:
    """Jellyfin 的 item id 是 32 個十六進位字元。由路徑導出，重掃時同一個檔案拿到同一個 id。"""
    return hashlib.md5(path.encode(), usedforsecurity=False).hexdigest()


def inventory_scenario() -> Scenario:
    """媒體庫頁 `/library` 與 Media 詳情的檔案、版本（票 13）。

    與 `plan` 同樣兩包，只多一台會「掃到」入庫檔案的 Jellyfin：送單之後約 30 秒，resolver 第一次
    反查就找得到那一包的 Series，卡片從「Jellyfin 還在掃描」換成「在 Jellyfin 開啟」；OST 那一包
    停在待審，是「待審」篩選要找得到的那一格。

    深連結開在瀏覽器的主機名 + 8096（套件內的 Jellyfin），而那台 Jellyfin 不存在——這個情境驗的
    是 Berth 這一頁，Jellyfin 那一端由真的那一套驗（票 12 的驗收環境）。
    """
    scenario = plan_scenario()
    scenario.jellyfin = ScanningJellyfin(
        startup_wizard_completed=True,
        admin=("skipper", "harbour"),
        users={"deckhand": "rope"},
    )
    return scenario


def late_scan_scenario() -> Scenario:
    """作品頁的 Jellyfin 狀態與媒體庫頁一致（M4 票 51）：同 `import`，但 Jellyfin 晚一步才掃到。

    resolver 前兩次（30 秒、2 分 30 秒）都沒找到，下一次排在 10 分鐘後；入庫約 3 分鐘之後打開
    作品頁，「檔案與版本」先問一次就說已收錄，不必等那 10 分鐘。
    """
    scenario = import_scenario()
    scenario.jellyfin = LateScanningJellyfin(
        startup_wizard_completed=True,
        admin=("skipper", "harbour"),
        users={"deckhand": "rope"},
    )
    return scenario


def reinstall_before_scenario() -> Scenario:
    """重裝之前（M4 票 60）：同 `import`，Jellyfin 換成被通知就「掃到」的那一台。

    與 `reinstall` 用**同一個 `--config-root`**：在這裡送單入庫一部，停掉 server、搬走 `berth.db`，
    再以 `reinstall` 起來重跑精靈——磁碟上的鏈接與 complete 裡的來源都還在。
    """
    scenario = import_scenario()
    scenario.jellyfin = ScanningJellyfin(
        startup_wizard_completed=True,
        admin=("skipper", "harbour"),
        users={"deckhand": "rope"},
    )
    return scenario


class LibraryJellyfin(ScanningJellyfin):
    """重裝之後的 Jellyfin（`reinstall` 情境）：它自己的資料留著，媒體庫裡的檔案早就掃過了。

    Berth 的資料庫是新的，沒有人通知過它任何路徑；這一台改列媒體庫目錄底下真的有的檔案。帳本空時
    resolver 不會來問 `items()`，所以作品頁找作品（`tmdb_index`、`item`）時也照磁碟長一次。
    """

    async def tmdb_index(self, *, user_id: str, item_type: str) -> tuple[JellyfinItem, ...]:
        self.items_ = [item for library in self.libraries_ for item in self._scanned(library)]
        return await super().tmdb_index(user_id=user_id, item_type=item_type)

    def _seen(self) -> list[str]:
        return [
            path.as_posix()
            for library in self.libraries_
            for location in library.locations
            for path in sorted(Path(location).rglob("*"))
            if path.is_file()
        ]


def reinstall_scenario() -> Scenario:
    """搬走 Berth 的資料庫、服務的設定留著，重跑精靈（M4 票 60，審計 S4 的「重裝」）。

    先用 `reinstall-before` 入庫一部；這一台從精靈第 1 步開始，而三個服務是上一次的樣子：Jellyfin
    已經初始化過（頁 1 用管理員登入）、三個媒體庫還在，qBittorrent 上掛著那一包（它的 Job 跟著
    資料庫一起沒了，所以是一件「無主 torrent」），Prowlarr 有站。TMDB 的 key 要重貼（替身收任何
    key）。
    """
    scenario = _planning(healthy(), {PLAN_RELEASE: PLAN_FILES})
    scenario.setup_completed = False
    scenario.moored = False
    # 搜得到 SPY：認領那一件無主 torrent 時要選作品（同 `issues` 情境）。
    scenario.tmdb = demo_tmdb(search={"spy": [SPY_ENTRY], "SPY": [SPY_ENTRY]})
    scenario.jellyfin = LibraryJellyfin(
        startup_wizard_completed=True,
        admin=("skipper", "harbour"),
        users={"deckhand": "rope"},
    )
    scenario.reinstalled = True
    return scenario


def _restore_services(scenario: Scenario, paths: PathSettings) -> None:
    """把三個服務回到上一次的樣子（`reinstall`）：這一份記憶在替身裡，server 重啟就沒了。

    Jellyfin 的三個媒體庫指著 `library_root` 底下（套件內的預設清單，同 `_moor`）；complete 底下
    還在的那幾包照 Route 子目錄掛回 qBittorrent，分類是 `berth-<子目錄>`、帶著 `berth` tag。
    """
    scenario.jellyfin.libraries_ = [
        JellyfinLibrary(
            name=name,
            item_id=f"item-{slug}",
            collection_type=collection_type,
            locations=(f"{paths.library_root}/{slug}",),
            type_options=(),
        )
        for slug, name, collection_type in (
            ("movies", "Movies", "movies"),
            ("tv", "TV", "tvshows"),
            ("anime", "Anime", "tvshows"),
        )
    ]
    now = int(datetime.now(UTC).timestamp())
    for release in scenario.demo_releases:
        files = DEMO_PACKS[release]
        for slug in ("movies", "tv", "anime"):
            save_path = f"{paths.complete_root}/{slug}"
            if not Path(save_path, release).is_dir():
                continue
            info_hash = demo_torrent(release).info_hash
            scenario.qbittorrent.torrents = (
                *scenario.qbittorrent.torrents,
                TorrentStatus(
                    hash=info_hash,
                    name=release,
                    state="stalledUP",
                    category=f"berth-{slug}",
                    tags=("berth",),
                    progress=1.0,
                    completion_on=now,
                    last_activity=now,
                    added_on=now,
                    save_path=save_path,
                    content_path=f"{save_path}/{release}",
                    total_size=sum(size for _, size in files),
                ),
            )
            scenario.qbittorrent.files_by_hash[info_hash] = tuple(
                TorrentFile(index=index, name=path, size=size, priority=1, progress=1.0)
                for index, (path, size) in enumerate(files)
            )


def _corpus_pack(fixture: str) -> tuple[str, tuple[tuple[str, int], ...]]:
    """benchmark 語料的一筆（`tests/fixtures/parser/`）→ 一包演練用的發佈。

    發佈名換掉檔案系統不收的字元（`/`、`|`）**走 e2e 的 `info_name`**：替身會把它當成 save path
    底下的資料夾真的寫出來，而那一支就是為了「兩邊不各算一份」而存在的（`tests/e2e/payload.py`）。
    影片是 4 KB 的確定位元組，其他檔案 120 B。
    """
    spec = json.loads((CORPUS_ROOT / fixture).read_text(encoding="utf-8"))
    release = info_name(spec["torrent_name"])
    files = tuple(
        (
            f"{release}/{row['path']}",
            4000 if PurePosixPath(row["path"]).suffix in VIDEO_SUFFIXES else 120,
        )
        for row in spec["files"]
    )
    return release, files


#: benchmark 語料的位置。`long-lists` 情境送的是語料裡真的那一包檔案清單。
CORPUS_ROOT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "parser"

#: 葬送的芙莉蓮 `[7³ACG]` BD 合集：39 個檔案（S01 28 集 + S00 11 集），票 15 critique 量到
#: 計劃展開 9,000 px 以上的就是這一包（M1.5 票 09）。
FRIEREN_RELEASE, FRIEREN_FILES = _corpus_pack("anime/frieren-7acg-bd-batch.json")
DEMO_PACKS[FRIEREN_RELEASE] = FRIEREN_FILES


def long_lists_scenario() -> Scenario:
    """長清單（M1.5 票 09）：季表、檔案與版本、下載列的計劃撐得住真實的長度。

    同 `inventory`（會「掃到」入庫檔案的替身 Jellyfin、真的 TMDB），索引站只給芙莉蓮那一包。
    送到 Anime 那條 Route 之後，planner 算出 39 列的計劃、importer 入庫 39 個檔案、resolver
    讓替身「掃到」它們。名偵探柯南（`/media/tv:30983`）不必送單：TMDB 把它併成一季 1213 集，
    打開詳情頁就是那張季表。
    """
    scenario = inventory_scenario()
    return _planning(scenario, {FRIEREN_RELEASE: FRIEREN_FILES})


def library_scenario() -> Scenario:
    """媒體庫頁 `/library`（M1.5 票 03）：一個 Jellyfin 媒體庫一頁，整庫瀏覽加上權限。

    同 `discover`（有 `TMDB_API_KEY` 時詳情頁打真的 TMDB），Jellyfin 上另外擺好三個媒體庫的作品，
    資料庫裡擺好 Berth 經手的那幾部（`_seed_library`）。`deckhand` / `rope` 只開放 Movies 與 TV——
    Anime 在他的切換列上不存在，直接開 `/library/item-anime` 是「找不到或沒有權限」。
    `POST /demo/jellyfin/disable?user=deckhand` 在 Jellyfin 停用他（`enable` 復原），允許清單的快取
    過了之後（至多 60 秒）他的 session 結束。`bosun` / `knot` 與 `deckhand` 同樣的權限，但什麼都
    沒看過：首頁與媒體庫頁上方沒有繼續觀看與下一集（票 07）。
    """
    scenario = discover()
    scenario.jellyfin = FakeJellyfinClient(
        startup_wizard_completed=True,
        admin=("skipper", "harbour"),
        users={"deckhand": "rope", "bosun": "knot"},
        folders={"deckhand": ("item-movies", "item-tv"), "bosun": ("item-movies", "item-tv")},
    )
    scenario.library_demo = True
    return scenario


def tmdb_down() -> Scenario:
    """憑證有、TMDB 連不上：探索頁要給原文與重試，而不是一片空白。"""
    scenario = healthy()
    scenario.tmdb_credential = "00000000000000000000000000000003"
    scenario.tmdb = FakeTmdbClient(
        error=ServiceUnavailableError("GET /trending/tv/week: connection refused")
    )
    return scenario


#: `issues` 情境那一包的 info hash。是一串合法的十六進位，不是真的 torrent。
ISSUES_HASH = "5c1f0a7b2d3e4f60718293a4b5c6d7e8f9a0b1c2"

#: `review` 情境那兩集 medium 自動入庫的下載。
REVIEW_HASH = "6d2e1b8c3e4f5061728394b5c6d7e8f9a0b1c2d3"

#: `review` 情境那一筆停在 review 的低信心下載（M2 票 07）。
HELD_HASH = "7e3f2c9d4f5061728394a5b6c7d8e9f0a1b2c3d4"

#: `review` 情境那一筆帶著一個重複版本與一個對不到的 OVA 的下載（M2 票 08）。
TWIN_HASH = "8f403d0e5061728394a5b6c7d8e9f0a1b2c3d4e5"

#: `rss` 情境的那一部：喵萌奶茶屋&LoliHouse 的《与你相恋到生命尽头》，聚合 feed 裡有它的 11、12 集。
KIMI_DETAIL = TmdbDetail(
    tmdb_id=int(RSS_KIMI_ID.removeprefix("tv:")),
    kind=MediaKind.TV,
    title="Kimi ga Shinu made Koi wo Shitai",
    original_title="君が死ぬまで恋をしたい",
    year=2026,
    first_air_date=date(2026, 7, 2),
    overview="A girl who trains assassins falls for one of them.",
    poster_path="",
    titles=("Kimi ga Shinu made Koi wo Shitai", "与你相恋到生命尽头", "與妳相戀到生命盡頭"),
    seasons=(
        TmdbSeasonEntry(
            season_number=1, name="Season 1", episode_count=12, air_date=date(2026, 7, 2)
        ),
    ),
)

KIMI_SEASON = TmdbSeason(
    season_number=1,
    name="Season 1",
    air_date=date(2026, 7, 2),
    episodes=tuple(
        TmdbEpisode(
            season_number=1,
            episode_number=number,
            name=f"Episode {number}",
            air_date=date(2026, 7, 2) + timedelta(days=7 * (number - 1)),
            runtime=24,
        )
        for number in range(1, 13)
    ),
)


def _rss_pack(title: str) -> tuple[str, tuple[tuple[str, int], ...]]:
    """聚合 feed 的一筆 → 一包演練用的發佈：一個資料夾、一集影片。發佈名是檔名那一種英文寫法。"""
    episode = title.split(" - ")[1].split(" ")[0]
    release = f"[LoliHouse] Kimi ga Shinu made Koi wo Shitai - {episode} [1080p]"
    return release, ((f"{release}/{release}.mkv", 4000),)


#: 單一 feed 的 01–12（11、12 與聚合 feed 同一個 hash、同一個 `.torrent` 網址）：票 12 綁定時
#: 補舊集，每一集都要送得出去、收得下。
RSS_SEASON = parse_feed(RSS_SINGLE)
RSS_PACKS = dict(_rss_pack(item.title) for item in RSS_SEASON)
DEMO_PACKS.update(RSS_PACKS)


#: 只出了合集的字幕組（M4 票 112）：番組頁上的 Nix-Raws（1256），單一 feed 只有一筆 01–12 合集。
#: 訂閱它時全域的「不自動下載合集」擋下那一筆；作品頁的「只下載現有的」照樣勾得了。
RSS_BATCH_SUBGROUP = 1256
RSS_BATCH_URL = mikan_feed_url(4009, RSS_BATCH_SUBGROUP)
RSS_BATCH_RELEASE = "[Nix-Raws] Kimi ga Shinu made Koi wo Shitai [01-12] [1080p]"
RSS_BATCH_PACKS = {
    RSS_BATCH_RELEASE: tuple(
        (f"{RSS_BATCH_RELEASE}/Kimi ga Shinu made Koi wo Shitai - {number:02d} [1080p].mkv", 4000)
        for number in range(1, 13)
    )
}
DEMO_PACKS.update(RSS_BATCH_PACKS)


def _batch_feed(info_hash: str) -> bytes:
    """Mikan 單一 feed 的形狀（同 `test_rss_screen.mikan_feed`），只有一筆合集。"""
    title = escape(
        "[Nix-Raws] 与你相恋到生命尽头 / Kimi ga Shinu made Koi wo Shitai "
        "[01-12 合集][CR WEB-DL 1080p AVC AAC]"
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
        "<title>Mikan Project - 与你相恋到生命尽头</title>"
        f'<item><guid isPermaLink="false">{title}</guid>'
        f"<link>https://mikanani.me/Home/Episode/{info_hash}</link><title>{title}</title>"
        '<torrent xmlns="https://mikanani.me/0.1/"><contentLength>6000000000</contentLength>'
        "<pubDate>2026-09-24T16:08:01</pubDate></torrent>"
        '<enclosure type="application/x-bittorrent" length="6000000000" '
        f'url="https://mikanani.me/Download/20260924/{info_hash}.torrent" /></item>'
        "</channel></rss>"
    ).encode()


#: Mikan 搜尋頁裡搜尋結果那一格（票 19）：真的一頁上 MB，演練只要那一格（形狀照 fixture
#: `home-search.frieren.html`）。
KIMI_MIKAN_SEARCH = (
    "<title>Mikan Project - 搜索结果</title>"
    '<ul class="list-inline an-ul"><li><a href="/Home/Bangumi/4009" target="_blank">'
    '<div class="an-info"><div class="an-info-group">'
    '<div class="an-text" title="与你相恋到生命尽头">与你相恋到生命尽头</div>'
    "</div></div></a></li></ul>"
).encode()

#: 錄下來的 acg.rip 搜尋 feed（《与你相恋》，票 07）。
KIMI_ACGRIP = (RSS_MIKAN.parent / "acgrip" / "rss-search.kimi-ga-shinu.xml").read_bytes()


def rss_scenario(
    detail: TmdbDetail = KIMI_DETAIL, seasons: tuple[TmdbSeason, ...] = (KIMI_SEASON,)
) -> Scenario:
    """`/rss`（M3 票 08）：Mikan 聚合 feed → 待綁定 → 綁定 → 送單 → 入庫，**一個請求都不出網**。

    同 `healthy`（三條 Route 綠燈），加上：Mikan 是替身（票 07 錄下來的聚合 feed，單集頁照
    `tests/integration/test_rss.py` 合成，12 筆長出 11 個 RSS Series）；TMDB 是替身，搜
    「Kimi ga Shinu made Koi wo Shitai」或「与你相恋到生命尽头」找得到那一部；那兩集的 `.torrent`
    換成這台自己生的，qBittorrent 收下就當場完成（`PlanningQbittorrent`），所以綁定之後幾秒
    `/jobs` 上就有兩筆、接著規劃與入庫。

    票 09 起輪詢會自動綁定：這一部的番組頁在、TMDB 認得出它，但 TV 與 Anime 兩條 Route 都收劇集，
    所以留在待綁定、作品預填成候選——畫面走的是「一鍵選定」那一條。

    票 10 起多一份錄下來的單一 feed（喵萌奶茶屋&LoliHouse 的《与你相恋》1–12 集，11、12 與聚合 feed
    同一個 hash）：排除條件那一條流程加它，看得到重複與 RSS Series 那一層擋下的。它的單集頁都指向
    同一個 RSS Series（4009 × 370）；那一條流程綁定時取消補舊集，再用規則擋下 1–10 集。

    票 12 起綁定《与你相恋》會讀這一份單一 feed 補舊集：12 集都有這台自己生的 `.torrent`，預設全補時
    `/jobs` 上是 12 筆。

    票 11 起多一份錄下來的 acg.rip 搜尋 feed（《上伊那牡丹》30 筆，夾著 8 筆合集）：第一輪預覽那一條
    流程加它，看得到合集被排除、選「只追之後的」之後整份歷史略過。

    票 18 的一次性 RSS 連結讀同兩份（單一 feed 勾三集送單、acg.rip 那一份標出合集），不另加頁面。

    票 19 從詳情頁（`/media/tv:262000`）訂閱：以這部作品的任何一個名字搜 Mikan 都是《与你相恋》
    那一個番組（搜尋頁是合成的，只有結果那一格），番組頁與單一 feed 同上——訂閱喵萌奶茶屋&LoliHouse
    就是整季 12 筆；以任何一個名字建 acg.rip 搜尋 feed 讀到的都是錄下來的《与你相恋》那一份。

    M4 票 112：Nix-Raws 的單一 feed 只有一筆 01–12 合集——作品頁的「只下載現有的」勾它送出。
    """
    batch = demo_torrent(RSS_BATCH_RELEASE)
    scenario = _planning(healthy(), {**RSS_PACKS, **RSS_BATCH_PACKS})
    scenario.clock = RSS_NOW
    scenario.indexer_results = ()
    scenario.tmdb_credential = "00000000000000000000000000000010"
    scenario.tmdb = FakeTmdbClient(
        details=[detail],
        seasons={detail.tmdb_id: seasons},
        search={
            query: (
                TmdbEntry(
                    tmdb_id=KIMI_DETAIL.tmdb_id,
                    kind=MediaKind.TV,
                    title=KIMI_DETAIL.title,
                    original_title=KIMI_DETAIL.original_title,
                    year=2026,
                    poster_path="",
                ),
            )
            for query in ("kimi ga shinu made koi wo shitai", "与你相恋到生命尽头")
        },
        translations={KIMI_DETAIL.tmdb_id: "與妳相戀到生命盡頭"},
    )
    scenario.feed_pages = {
        RSS_FEED_URL: RSS_FEED,
        **rss_episode_pages(),
        # 番組頁（票 09 的自動綁定讀它）：只有這一部的在，其餘十個查不到、留在待綁定。
        bangumi_url(4009): (RSS_MIKAN / "home-bangumi.4009.html").read_bytes(),
        RSS_SINGLE_URL: RSS_SINGLE,
        RSS_KAMIINA_URL: RSS_KAMIINA,
        RSS_BATCH_URL: _batch_feed(batch.info_hash),
    }
    for item in parse_feed(RSS_SINGLE):
        scenario.feed_pages.setdefault(
            item.link, b'<a href="/RSS/Bangumi?bangumiId=4009&subgroupid=370" class="mikan-rss">'
        )
    for term in (detail.original_title, *detail.titles):
        scenario.feed_pages[mikan_search_url(term)] = KIMI_MIKAN_SEARCH
        scenario.feed_pages[acgrip.search_url(term)] = KIMI_ACGRIP
    scenario.torrent_sources = {
        item.torrent_url: TorrentSource(
            info_hash=demo_torrent(release).info_hash, content=demo_torrent(release).raw
        )
        for item, release in zip(RSS_SEASON, RSS_PACKS, strict=True)
    }
    scenario.torrent_sources[f"https://mikanani.me/Download/20260924/{batch.info_hash}.torrent"] = (
        TorrentSource(info_hash=batch.info_hash, content=batch.raw)
    )
    return scenario


#: split-cour（M3 票 13）：TMDB 把兩個 cour 併成一季 24 集——第一 cour 一月起、第二 cour 七月起。
#: 字幕組的第二 cour 從 01 重數，所以 feed 上的 01–12 其實是 S01E13–E24。
#:
#: **播完一年之後 feed 才帶到它**（feed 的發佈時間是 2026 年）：連載中的話，播出日比對的規則二會把
#: 整批擋在審核裡（M3 票 14）——那是 `rss-split-cour-airing`（票 14b）。這一份演的是票 13 的
#: 「已入庫、改一集整季跟著搬」。
def _split_cour(first: date, second: date) -> TmdbSeason:
    return TmdbSeason(
        season_number=1,
        name="Season 1",
        air_date=first,
        episodes=tuple(
            TmdbEpisode(
                season_number=1,
                episode_number=number,
                name=f"Episode {number}",
                air_date=(
                    first + timedelta(days=7 * (number - 1))
                    if number <= 12
                    else second + timedelta(days=7 * (number - 13))
                ),
                runtime=24,
            )
            for number in range(1, 25)
        ),
    )


KIMI_SPLIT_COUR = _split_cour(date(2025, 1, 9), date(2025, 7, 3))
#: 連載中的那一份（M3 票 14b）：第二 cour 2026-07-02 開播，正是 feed 發佈的那幾週。
KIMI_SPLIT_COUR_AIRING = _split_cour(date(2026, 1, 8), date(2026, 7, 2))


#: 時間表（M5.5 票 09）那一週另外播的幾部：
#: `(TMDB id, 英文名, 原文名, zh-TW 名, 季, 集, 這一週的第幾天)`。名字取自票 08 錄下的那一週
#: discover（`tests/fixtures/http/tmdb/discover-tv.airing.json`），集數是演練用的。
SCHEDULE_OTHERS = (
    (220542, "The Apothecary Diaries", "薬屋のひとりごと", "藥師少女的獨語", 2, 17, 1),
    (110181, "Lord of all Lords", "武神主宰", "武神主宰", 1, 512, 1),
    (45790, "JoJo's Bizarre Adventure", "ジョジョの奇妙な冒険", "JOJO的奇妙冒險", 6, 4, 3),
    (312359, "Dragon Ball DAIMA", "ドラゴンボールDAIMA", "七龍珠DAIMA", 1, 9, 4),
    (30983, "Case Closed", "名探偵コナン", "名偵探柯南", 1, 1180, 5),
    (57775, "Chibi Maruko-chan", "ちびまる子ちゃん", "櫻桃小丸子", 2, 1460, 6),
)

#: 這一季的開播日（`tv/{id}` 的 `seasons[]`）：Bangumi 評分的季別守衛照它對（只給有評分的兩部）。
SCHEDULE_SEASON_STARTS = {220542: date(2026, 7, 6), 30983: date(1996, 1, 8)}

#: 時間表第二層（M5.5 票 14）的假資料，時鐘停在 09-25（五）。柯南（週六）對得上 AniList 與
#: Bangumi：有時刻也有評分；藥師少女（週一，已播）只有評分；小丸子（週日）兩邊都對不上：兩格都沒有。
_JST = ZoneInfo("Asia/Tokyo")
SCHEDULE_AIRINGS = (
    Airing(
        media_id=235,
        episode=1180,
        airs_at=datetime(2026, 9, 26, 18, 0, tzinfo=_JST),
        native_title="名探偵コナン",
    ),
    Airing(
        media_id=161645,
        episode=41,
        airs_at=datetime(2026, 9, 21, 23, 40, tzinfo=_JST),
        native_title="薬屋のひとりごと",
    ),
)
SCHEDULE_RATINGS = (
    CalendarItem(
        id=899,
        name="名探偵コナン",
        name_cn="名侦探柯南",
        air_date="1996-01-08",
        weekday=6,
        score=8.0,
        votes=12873,
        rank=None,
    ),
    CalendarItem(
        id=465955,
        name="薬屋のひとりごと",
        name_cn="药屋少女的呢喃",
        air_date="2026-07-06",
        weekday=1,
        score=7.6,
        votes=2104,
        rank=None,
    ),
)


def schedule_scenario() -> Scenario:
    """`/schedule`（M5.5 票 09）：同 `rss`（時鐘停在 2026-09-25 週五），加上這一週 TMDB 上播的幾部。

    《与你相恋》整季往後挪一週，第 12 集落在這一週的週四（09-24）：時間表上點它進作品頁，用 acg.rip
    的「只追之後的」訂閱（一筆都不送，所以不會被入庫搶先變成「已入庫」），回到時間表那張卡就是「已訂閱」。
    其餘幾部（`SCHEDULE_OTHERS`）分在週一到週日，沒有 Berth 的紀錄；週一那一天有兩部。海報都是空的：
    演練不連外。時刻與評分（票 14）見 `SCHEDULE_AIRINGS`、`SCHEDULE_RATINGS`。
    """
    shift = timedelta(days=7)
    season = replace(
        KIMI_SEASON,
        air_date=date(2026, 7, 9),
        episodes=tuple(
            replace(episode, air_date=episode.air_date + shift)
            for episode in KIMI_SEASON.episodes
            if episode.air_date is not None
        ),
    )
    detail = replace(
        KIMI_DETAIL,
        first_air_date=season.air_date,
        seasons=(replace(KIMI_DETAIL.seasons[0], air_date=season.air_date),),
        last_episode=season.episodes[-1],
    )
    scenario = rss_scenario(detail, (season,))
    monday = date(2026, 9, 21)
    others = [
        (
            TmdbEntry(
                tmdb_id=tmdb_id,
                kind=MediaKind.TV,
                title=title,
                original_title=original,
                year=2026,
                poster_path="",
                animation=True,
            ),
            TmdbDetail(
                tmdb_id=tmdb_id,
                kind=MediaKind.TV,
                title=title,
                original_title=original,
                year=2026,
                first_air_date=None,
                overview="",
                poster_path="",
                last_episode=TmdbEpisode(
                    season_number=season_number,
                    episode_number=number,
                    name="",
                    air_date=monday + timedelta(days=offset),
                    runtime=24,
                ),
                seasons=(
                    TmdbSeasonEntry(
                        season_number=season_number,
                        name="",
                        episode_count=number,
                        air_date=SCHEDULE_SEASON_STARTS.get(tmdb_id),
                    ),
                ),
            ),
            translation,
        )
        for tmdb_id, title, original, translation, season_number, number, offset in (
            SCHEDULE_OTHERS
        )
    ]
    kimi = TmdbEntry(
        tmdb_id=detail.tmdb_id,
        kind=MediaKind.TV,
        title=detail.title,
        original_title=detail.original_title,
        year=2026,
        poster_path="",
        animation=True,
    )
    scenario.tmdb = FakeTmdbClient(
        details=[detail, *(row for _, row, _ in others)],
        seasons={detail.tmdb_id: (season,)},
        search=scenario.tmdb.search_results,
        translations={
            detail.tmdb_id: "與妳相戀到生命盡頭",
            **{entry.tmdb_id: name for entry, _, name in others},
        },
        airing=[kimi, *(entry for entry, _, _ in others)],
    )
    scenario.anilist = FakeAniList(airings=list(SCHEDULE_AIRINGS))
    scenario.bgm = FakeBgm(items=list(SCHEDULE_RATINGS))
    return scenario


def rss_legacy_feed_scenario() -> Scenario:
    """舊 Feed 選 Route（M4 票 105）：同 `rss`，但聚合 feed 已經在了，是票 105 之前加的那種——TV 與
    Anime 兩條都收劇集，migration 推不出劇集那一格（電影只有 Movies，補上了）。Feed 列標「要選
    Route」；輪詢之後《与你相恋》停在待綁定（`route_ambiguous`），按「改 Route」選 Anime，當場綁上並
    補齊整季。
    """
    scenario = rss_scenario()
    scenario.legacy_feed = True
    return scenario


def rss_split_cour_scenario() -> Scenario:
    """改正並套用到 RSS Series（M3 票 13）：同 `rss`，但 TMDB 把《与你相恋》的兩個 cour 併成一季。

    綁定時補舊集，12 集全部以「只有集號、TMDB 一季」落在 S01E01–E12（medium，錯的——字幕組的第二
    cour 從 01 重數，正解是 S01E13–E24）。它們是這個 RSS Series 的第一批，在 `/review` 是一組；在
    審核裡把第 1 集改成 S01E13 並「套用到這個 RSS Series」，其餘 11 集跟著搬到 14–24。
    """
    return _split_cour_scenario(KIMI_SPLIT_COUR)


def rss_split_cour_airing_scenario() -> Scenario:
    """從審核裡套用到 RSS Series（M3 票 14b）：同 `rss-split-cour`，但第二 cour 正在播。

    綁定時補舊集，12 集照字面對到一月播出的 S01E01–E12，而發佈當時這部作品在播的是七月之後的
    那幾集——播出日比對的規則二把 12 份計劃**整批擋在審核**、一集都沒入庫。在其中一份把第 1 集
    改成 S01E13 並「套用到這個 RSS Series」，其餘 11 份重新規劃、通過比對、自動入庫（第一批）；
    改的那一份等人核准。
    """
    return _split_cour_scenario(KIMI_SPLIT_COUR_AIRING)


#: 播出日比 feed 晚（M5.5 票 04b）：TMDB 把《与你相恋》整季往後挪三週，單一 feed 的 12 集
#: 發佈比播出早 7–15 天：E08、E09、E11 在先行的九天內，E01、E05 早 15 天，其餘早 13–14 天。
KIMI_LATE_FIRST_AIR_DATE = date(2026, 7, 23)


def rss_simulcast_scenario() -> Scenario:
    """「平台先行的核准就好」只給照字面、早得像先行的列（M5.5 票 04b）。

    同 `rss`，但 TMDB 的播出日晚三週。首播日與 Mikan 寫的對不上，所以不自動綁定：在待綁定按「選」
    再「綁定並送出」，補舊集的 12 集照字面讀成 S01E01–E12。早 7–9 天的三集照先行放行（第一批）；
    其餘停在 `/review`：早 13–14 天的七份說「照字面讀的，平台先行的核准就好」，早 15 天的 E01、E05
    說不像先行、先查作品與 TMDB 的日期。在 E02 那一份把它改成下一集並「套用到這個 RSS Series」
    （offset +1），其餘停著的重新規劃：有換算了，照樣被擋，理由改叫人查季號與 offset。
    """
    season = replace(
        KIMI_SEASON,
        air_date=KIMI_LATE_FIRST_AIR_DATE,
        episodes=tuple(
            replace(episode, air_date=KIMI_LATE_FIRST_AIR_DATE + timedelta(days=7 * index))
            for index, episode in enumerate(KIMI_SEASON.episodes)
        ),
    )
    detail = replace(
        KIMI_DETAIL,
        first_air_date=KIMI_LATE_FIRST_AIR_DATE,
        seasons=(replace(KIMI_DETAIL.seasons[0], air_date=KIMI_LATE_FIRST_AIR_DATE),),
    )
    return rss_scenario(detail=detail, seasons=(season,))


def rss_runtime_scenario() -> Scenario:
    """片長驗證（M3 票 15）：同 `rss`，但 mediainfo 是替身——第 11 集量到 12:05，其餘 24 分鐘。

    TMDB 上每一集都是 24 分鐘，所以綁定之後第 11 集那一份停在 `/review`（像一支 SP 被當成了
    正片），理由說出兩個片長；其餘 11 集照常入庫（第一批）。
    """
    scenario = rss_scenario()
    scenario.measured = {"11": 12 * 60 + 5}
    return scenario


def _split_cour_scenario(season: TmdbSeason) -> Scenario:
    assert season.air_date is not None
    detail = replace(
        KIMI_DETAIL,
        first_air_date=season.air_date,
        seasons=(
            TmdbSeasonEntry(
                season_number=1, name="Season 1", episode_count=24, air_date=season.air_date
            ),
        ),
    )
    return rss_scenario(detail=detail, seasons=(season,))


def downloads_scenario() -> Scenario:
    """作品頁的「下載」段（M4 票 12）：SPY×FAMILY 已經有五筆下載，四種樣子都在。

    同 `import`（TMDB、索引站、qBittorrent 都是替身，一個請求都不出網），加上 `_seed_downloads`：
    一筆在 qBittorrent 排隊、一筆**下載中而且進度每一輪都往上走**（`TricklingQbittorrent`，
    驗即時更新）、一筆停在待審核、一筆已入庫還有一個檔案待確認、一筆已入庫確認過（只在「全部」）。
    """
    scenario = import_scenario()
    scenario.qbittorrent = TricklingQbittorrent(
        {PLAN_RELEASE: PLAN_FILES}, version=QbittorrentVersion(app="v5.2.3", webapi="2.15.1")
    )
    scenario.downloads_demo = True
    return scenario


@dataclass(frozen=True, slots=True)
class _SeededDownload:
    """`downloads` 情境的一筆。`episode` 是已經有計劃的那三筆對到的第一季集號；`reported` 是還在
    qBittorrent 上的那兩筆它報的狀態。"""

    hash: str
    name: str
    state: JobState
    episode: int | None = None
    held: bool = False
    audit: bool = False
    reported: str = ""
    progress: float = 0.0


#: `downloads` 情境的五筆，最舊的在前。替身 TMDB 的第一季只列 E01 與 E25（`demo_tmdb`；`agent`
#: 情境換成每週一集的 12 集，`SPY_WEEKLY_SEASONS`），所以下載中的是 25、待審核的是 01——季表上那兩集
#: 的標籤連得到它們。
DOWNLOADS: tuple[_SeededDownload, ...] = (
    _SeededDownload(
        "d5" * 20, "[ANi] SPY×FAMILY - 04 [1080P][WEB-DL][AAC AVC][CHT]", JobState.IMPORTED, 4
    ),
    _SeededDownload(
        "d4" * 20,
        "[ANi] SPY×FAMILY - 05 [1080P][WEB-DL][AAC AVC][CHT]",
        JobState.IMPORTED,
        5,
        audit=True,
    ),
    _SeededDownload(
        "d3" * 20,
        "[ANi] SPY×FAMILY - 01 [1080P][WEB-DL][AAC AVC][CHT]",
        JobState.REVIEW,
        1,
        held=True,
    ),
    # 送出去而已：poller 自己走 `metadata_ready`（建檔案清單）→ `downloading`。
    _SeededDownload(
        "d2" * 20,
        "[ANi] SPY×FAMILY - 25 [1080P][WEB-DL][AAC AVC][CHT]",
        JobState.SUBMITTED,
        reported="downloading",
        progress=0.1,
    ),
    # 排隊中、還沒有檔案清單。
    _SeededDownload(
        "d1" * 20,
        "[ANi] SPY×FAMILY - 08 [1080P][WEB-DL][AAC AVC][CHT]",
        JobState.SUBMITTED,
        reported="queuedDL",
    ),
)


class TricklingQbittorrent(PlanningQbittorrent):
    """下載中的 torrent 每被問一次就多下一點（`downloads` 情境，M4 票 12）。

    `PlanningQbittorrent` 收下就是 100%，畫面上看不到進度在動；這一台讓 `downloading` 的那幾筆
    每一輪（poller 每 5 秒問一次 `sync`）多 7%，過了 95% 回到 5%——不讓它完成，畫面上那一筆一直在
    下載。**循環而不是停住**：整套前端 e2e 一起跑時，server 起來到輪到這一條可能隔好幾分鐘，停住的話
    那時候已經不動了（實跑踩到）。
    """

    async def sync(self) -> tuple[TorrentStatus, ...]:
        self.torrents = tuple(
            replace(row, progress=_trickle(row.progress)) if row.state == "downloading" else row
            for row in self.torrents
        )
        return await super().sync()


def agent_scenario() -> Scenario:
    """側面板（M5 票 12、13）：同 `downloads`，另外 AI 開著，模型是照腳本回答的替身。

    替身是 `why_not_script`。問「SPY×FAMILY 為什麼沒入庫」（或英文的
    `Why isn't SPY×FAMILY in the library?`），它先搜尋作品、再叫「為什麼沒入庫」，
    用工具結果的結論分類回答；問到「圖片」時回一張外部圖片的 markdown（側面板不該去載它）。
    說「下載 SPY×FAMILY」（`Download SPY×FAMILY`）時它搜作品、搜發佈、問 Route，再出一張
    三列的送單卡（票 13）；按了之後照逐列結果說送了幾筆。索引站多三筆單集（`AGENT_RELEASES`），
    qBittorrent 收下就留著。「下載整季 SPY×FAMILY」出一張 **13 列同一部作品**的卡（數量閘的上限，
    `AGENT_SEASON_RELEASES`）；「下載 SPY×FAMILY 和芙莉蓮」出一張 **兩部作品**的卡，兩部都放得進
    兩條電視 Route，所以有「全部套用」（M5.6 票 10，`AGENT_FRIEREN_RELEASES`）。
    說「一直查」（`keep checking`）時同一個呼叫一直叫，第 4 次被防護中止
    （票 21 的步驟頁）。說「慢慢查」（`take your time`）時翻三頁 Job、每一次模型呼叫先等
    `SLOW_SECONDS`，最後說翻完了（票 25：重新整理之後那一輪接著跑完）。
    「加這個 RSS：<網址>」出一張加 Feed 的卡，
    「上網找網址直接加」拿一個不是使用者打的網址去加、被擋下（票 14）。說「provider 壞了」
    （`provider down`）時替身回 HTTP 503，連續 5 次就讓斷路器暫停 15 分鐘（票 22）。
    「訂閱 SPY×FAMILY」出一張以作品訂閱的卡：先選是哪一季的番組，再選字幕組，或改用 acg.rip 的關鍵字
    搜尋（`SPY_BANGUMI`、`SPY_ACGRIP`）。
    問「評價」（`reviews`）時用伺服器端的 `web_search` 搜一次再答（M5.5 票 03，
    `WEB_SEARCH_RESULTS`）。說「想一想」（`think it over`）時先回一段多行的推理再答（M5.5 票 16，
    `THOUGHT_ZH`、`THOUGHT_EN`）。說「推理被拒」（`reasoning refused`）時替身回服務拒絕
    `output_config.effort` 的 400（M5.5 票 17）。其餘一律說它只演這幾件事。
    一個請求都不出網，不需要金鑰。
    """
    scenario = downloads_scenario()
    # 第一季每週一集，Jellyfin 有第 4、5 集（帳本沒有）：送單卡上那兩列由伺服器標「含已有」
    # （票 28）。第二部作品是芙莉蓮（M5.6 票 10）：兩部作品的卡可以一次套用 Route。
    scenario.tmdb = demo_tmdb(
        details=[SPY, MOANA, FRIEREN],
        search={
            **{query: [SPY_ENTRY] for query in SPY_QUERIES},
            **{query: [FRIEREN_ENTRY] for query in FRIEREN_QUERIES},
        },
        seasons={**SPY_WEEKLY_SEASONS, **FRIEREN_SEASONS},
        translations={
            120089: "SPY×FAMILY 間諜家家酒",
            # `demo_tmdb` 的預設值：這裡一覆寫就整份換掉，海洋奇緣那一部也要留著。
            1241982: "海洋奇緣2",
            FRIEREN_TMDB_ID: "葬送的芙莉蓮",
        },
    )
    scenario.jellyfin_holding = (4, 5)
    scenario.ai_script = why_not_script
    scenario.ai_pause = slow_pause
    packs = {PLAN_RELEASE: PLAN_FILES, **AGENT_RELEASES}
    scenario.qbittorrent = TricklingQbittorrent(
        packs, version=QbittorrentVersion(app="v5.2.3", webapi="2.15.1")
    )
    # `/demo/torrent` 只發這裡列的那幾份（`_mount_demo_torrent`）。
    scenario.demo_releases = (
        *scenario.demo_releases,
        *AGENT_RELEASES,
        *AGENT_SEASON_RELEASES,
        *AGENT_FRIEREN_RELEASES,
    )
    # 訂閱卡讀的頁：三季的番組頁、各字幕組的單一 feed、acg.rip 的搜尋。
    scenario.feed_pages = {
        # `match_bangumi` 用作品的名字搜 Mikan：兩個名字都回同樣三頁番組，每季一頁。
        # 每個名字都要有回應，核對第幾季才算數（票 324）。
        **{mikan_search_url(name): SPY_SEARCH_PAGE for name in SPY_NAMES},
        # 退回關鍵字站時 acg.rip 試的前兩個名字（`subscriptions.keyword_terms` 的 CJK 優先順序）。
        acgrip.search_url("SPY×FAMILY 間諜家家酒"): SPY_ACGRIP,
        acgrip.search_url("SPY×FAMILY"): SPY_ACGRIP,
        acgrip.search_url("SPY x FAMILY"): SPY_ACGRIP,
        **{bangumi_url(bangumi): _spy_bangumi_page(bangumi) for bangumi in SPY_BANGUMI},
        **{
            bangumi_feed_url(bangumi, group): _spy_feed(
                [_spy_release(name, episode, bangumi) for episode in range(releases, 0, -1)],
                mikan=True,
            )
            for bangumi, (_, _, groups) in SPY_BANGUMI.items()
            for group, (name, releases) in groups.items()
        },
        acgrip.search_url("SPY×FAMILY"): SPY_ACGRIP,
    }
    scenario.indexer_results = (
        *scenario.indexer_results,
        *(
            IndexerResult(
                title=release,
                indexer="berth-demo",
                size=sum(size for _, size in files),
                seeders=1,
                download_url=demo_url(f"/demo/torrent?release={quote(release)}"),
                info_hash="",
                # 沒有 hash 時搜尋以 `guid` 去重（`IndexerResult.key`）：空的話三筆會併成一筆。
                guid=release,
            )
            for release, files in {
                **AGENT_RELEASES,
                **AGENT_SEASON_RELEASES,
                **AGENT_FRIEREN_RELEASES,
            }.items()
        ),
    )
    return scenario


class KeepingQbittorrent(FakeQbittorrentClient):
    """收下的 torrent 就一直在下載、進度 0（`agent-live`，M5 票 23）。

    基底的替身收下只記在 `added`、不放進 `sync`，poller 下一輪就說它「被移除」
    （`client_removed`）——prototype 的模型照那個結論推成「qBittorrent 拒收」
    （`docs/research/m5-prototype-2026-10-27.md`〈實跑才抓到的問題〉第 7 點）。
    這一台不下載也不完成，「為什麼沒入庫」問到的是「還在路上」。
    """

    async def add_torrent(self, request: TorrentAdd) -> None:
        await super().add_torrent(request)
        info_hash = (
            magnet_info_hash(request.magnet) if request.magnet else info_hash_of(request.content)
        )
        now = int(datetime.now(UTC).timestamp())
        self.torrents = (
            *self.torrents,
            TorrentStatus(
                hash=info_hash,
                name=info_hash,
                state="stalledDL",
                category=request.category,
                tags=("berth",),
                progress=0.0,
                completion_on=-1,
                last_activity=now,
                added_on=now,
                save_path="",
                content_path="",
                total_size=0,
            ),
        )


def agent_live_scenario() -> Scenario:
    """側面板對真模型跑情境（M5 票 23）：同 `search`（真 TMDB、真索引站），另外模型、網路搜尋、
    AniList、Bangumi 都打真的；qBittorrent 是收下就留著的替身（`KeepingQbittorrent`），
    確認卡可以放心按。

    AI 一開始關著：驅動腳本 `scripts/experiments/m5_acceptance_scenarios.py` 照使用者的路徑
    `PUT /settings/ai` 填 `.env` 的 key 再打開。**每種接口一台全新的**（prototype 的教訓：共用
    一台時前一個接口的訂閱與送單會干擾後一個）。
    """
    scenario = search()
    scenario.live_ai = True
    scenario.qbittorrent = KeepingQbittorrent()
    return scenario


def agent_live_missing_scenario() -> Scenario:
    """補缺集對真模型（M5 票 23d）：替身 TMDB 的 SPY×FAMILY 第一季 12 集都播過、一集都還沒有
    （同 `rss-sweep` 的那一季），替身索引站只有單集發佈：Slow 每一集一個，Fast 只做了前 6 集、
    做種更多，排在前面。模型與網路搜尋打真的、qBittorrent 收下就留著（同 `agent-live`）。驅動是
    `scripts/experiments/agent_sources_ab.py --set missing --groups missing`。**會花模型的錢**
    """
    scenario = rss_sweep_scenario()
    scenario.feed_pages = {}
    scenario.rss_sweep_demo = False
    scenario.live_ai = True
    scenario.qbittorrent = KeepingQbittorrent()
    scenario.indexer_results = MISSING_RELEASES
    return scenario


def agent_live_jellyfin_scenario() -> Scenario:
    """Jellyfin 已經有、帳本沒有（M5 票 28）：同 `agent-live-missing`（替身 TMDB 的 SPY×FAMILY
    第一季 12 集都播過、帳本一集都沒有、替身索引站只有單集發佈），但動漫資料（AniList、Bangumi）
    也打真的，推薦新番才走得通。替身 Jellyfin 的 Anime 媒體庫（`skipper` 看得到）裡有人手動
    複製進去的三部（`_seed_jellyfin_holding`）：

    - SPY×FAMILY：有 TMDB id（120089）的 Series，S01E01-E04；Berth 一列紀錄都沒有。
    - 兩部這一季（2026 秋）最熱門的新番，**沒有** TMDB id、資料夾名是複製進來時的羅馬字或英文名。
      2026-10-30 對 AniList 公開 GraphQL 查一次：`season: FALL, seasonYear: 2026,
      sort: POPULARITY_DESC`，取前兩名（Cyberpunk: Edgerunners 2、Kusuriya no Hitorigoto 3rd
      Season；資料夾名沒有冒號）。

    驅動：`scripts/experiments/agent_sources_ab.py --set jellyfin --groups jellyfin`。
    **會花模型的錢**
    """
    scenario = agent_live_missing_scenario()
    scenario.jellyfin_holding = (1, 2, 3, 4)
    scenario.jellyfin_copied = ("Cyberpunk Edgerunners 2", "Kusuriya no Hitorigoto 3rd Season")
    # 另有一個整季合集（做種最多）：模型挑它時，那一列蓋到已有的第 1–4 集（`preview.held`）。
    scenario.indexer_results = (*MISSING_RELEASES, SEASON_PACK)
    return scenario


def _seed_jellyfin_holding(scenario: Scenario, paths: PathSettings) -> None:
    """Jellyfin 上有、帳本沒有的（`agent`、`agent-live-jellyfin`）：放在 `_moor` 建的 Anime
    媒體庫底下。集帶播出日（Jellyfin 從 metadata 拿到的 `PremiereDate`）：Berth 照它對 TMDB
    的集。"""
    anime = f"{paths.library_root}/anime"
    spy = f"{anime}/SPY x FAMILY (2022) [tmdbid-120089]"
    spy_id = _scanned_id(spy)
    season_id = _scanned_id(f"{spy}/Season 01")
    items = [
        JellyfinItem(spy_id, ITEM_SERIES, "SPY x FAMILY", spy, "120089", year=2022),
        JellyfinItem(
            season_id, ITEM_SEASON, "Season 1", f"{spy}/Season 01", "", series_id=spy_id, season=1
        ),
        *(
            JellyfinItem(
                _scanned_id(f"{spy}/Season 01/S01E{n:02d}.mkv"),
                ITEM_EPISODE,
                f"MISSION:{n}",
                f"{spy}/Season 01/S01E{n:02d}.mkv",
                "",
                series_id=spy_id,
                season_id=season_id,
                season=1,
                episode_start=n,
                series_name="SPY x FAMILY",
                premiere_date=spy_aired(n),
            )
            for n in scenario.jellyfin_holding
        ),
    ]
    for folder in scenario.jellyfin_copied:
        path = f"{anime}/{folder}"
        items.append(JellyfinItem(_scanned_id(path), ITEM_SERIES, folder, path, ""))
    scenario.jellyfin.items_ = items


def _single_episode(group: str, episode: int, seeders: int) -> IndexerResult:
    title = f"[{group}] SPY×FAMILY - {episode:02d} [1080p][CHT]"
    info_hash = hashlib.sha1(title.encode()).hexdigest()
    return IndexerResult(
        title=title,
        indexer="berth-demo",
        size=600_000_000,
        seeders=seeders,
        download_url=f"magnet:?xt=urn:btih:{info_hash}",
        info_hash=info_hash,
    )


MISSING_RELEASES = (
    *(_single_episode("Fast", n, 300 - n) for n in range(1, 7)),
    *(_single_episode("Slow", n, 100 - n) for n in range(1, 13)),
)

#: 只有 `agent-live-jellyfin` 有的整季合集（票 28 第 4 輪）：第 1–12 集一包、做種比單集多。
_PACK_TITLE = "[Pack] SPY×FAMILY S01 01-12 [1080p][CHT]"
_PACK_HASH = hashlib.sha1(_PACK_TITLE.encode()).hexdigest()
SEASON_PACK = IndexerResult(
    title=_PACK_TITLE,
    indexer="berth-demo",
    size=7_200_000_000,
    seeders=500,
    download_url=f"magnet:?xt=urn:btih:{_PACK_HASH}",
    info_hash=_PACK_HASH,
)


#: `agent` 情境的送單卡要送的三集（票 13）。每一包一個正片檔。
AGENT_RELEASES: dict[str, tuple[tuple[str, int], ...]] = {
    f"[Berth-Demo] SPY×FAMILY - {episode:02d} [1080p][CHT]": (
        (f"[Berth-Demo] SPY×FAMILY - {episode:02d} [1080p][CHT].mkv", 40000),
    )
    for episode in (4, 5, 6)
}
DEMO_PACKS.update(AGENT_RELEASES)

#: 「下載整季 SPY×FAMILY」（M5.6 票 10）：13 列同一部作品，正好是數量閘的預設上限
#: （`AiSettings.card_downloads`）。第 1 集有兩個字幕組各發一份，其餘每集一份。
AGENT_SEASON_RELEASES: dict[str, tuple[tuple[str, int], ...]] = {
    **{
        f"[Berth-Demo] SPY×FAMILY - {episode:02d} [1080p][CHT]": (
            (f"[Berth-Demo] SPY×FAMILY - {episode:02d} [1080p][CHT].mkv", 40000),
        )
        for episode in range(1, 13)
    },
    "[LoliHouse] SPY×FAMILY - 01 [1080p][CHT]": (
        ("[LoliHouse] SPY×FAMILY - 01 [1080p][CHT].mkv", 42000),
    ),
}
DEMO_PACKS.update(AGENT_SEASON_RELEASES)

#: 第二部作品（M5.6 票 10）：兩部作品的卡要一次套用 Route，所以第二部也得放得進同樣的那幾條
#: （電視）。`芙莉蓮`、`Sousou no Frieren` 都是模型可能拿來搜的名字。
FRIEREN_TMDB_ID = 209867
FRIEREN_ENTRY = TmdbEntry(
    tmdb_id=FRIEREN_TMDB_ID,
    kind=MediaKind.TV,
    title="Frieren: Beyond Journey's End",
    original_title="葬送のフリーレン",
    year=2023,
    poster_path="",
)
FRIEREN = TmdbDetail(
    tmdb_id=FRIEREN_TMDB_ID,
    kind=MediaKind.TV,
    title="Frieren: Beyond Journey's End",
    original_title="葬送のフリーレン",
    year=2023,
    first_air_date=date(2023, 9, 29),
    overview="The elf mage walks on after the hero's party is gone.",
    poster_path="/frieren.jpg",
    titles=(
        "Frieren: Beyond Journey's End",
        "葬送のフリーレン",
        "葬送的芙莉莲",
        "Sousou no Frieren",
    ),
    title_zh_cn="葬送的芙莉莲",
    seasons=(
        TmdbSeasonEntry(
            season_number=1, name="Season 1", episode_count=3, air_date=date(2023, 9, 29)
        ),
    ),
)
FRIEREN_SEASONS = {
    FRIEREN_TMDB_ID: [
        TmdbSeason(
            season_number=1,
            name="Season 1",
            air_date=date(2023, 9, 29),
            episodes=tuple(
                TmdbEpisode(
                    season_number=1,
                    episode_number=number,
                    name=f"Episode {number}",
                    air_date=date(2023, 9, 29) + timedelta(weeks=number - 1),
                    runtime=24,
                )
                for number in (1, 2, 3)
            ),
        )
    ]
}
#: 第二部作品的發佈：兩部作品的卡每部挑兩列（`_two_work_step`）。
AGENT_FRIEREN_RELEASES: dict[str, tuple[tuple[str, int], ...]] = {
    f"[Berth-Demo] Sousou no Frieren - {episode:02d} [1080p][CHT]": (
        (f"[Berth-Demo] Sousou no Frieren - {episode:02d} [1080p][CHT].mkv", 38000),
    )
    for episode in (1, 2, 3)
}
DEMO_PACKS.update(AGENT_FRIEREN_RELEASES)

#: `agent` 情境訂閱卡的 SPY×FAMILY：Mikan 每一季一頁（番組 id → 番組名、放送开始、字幕組 id → 名字與
#: 集數），TMDB 只有一個條目、三季。卡片要先問是哪一季。
SPY_BANGUMI: dict[int, tuple[str, str, dict[int, tuple[str, int]]]] = {
    3310: (
        "SPY×FAMILY",
        "4/9/2022",
        {583: ("Berth-Demo", 3), 584: ("LoliHouse", 12), 611: ("北宇治字幕组", 25)},
    ),
    3420: ("SPY×FAMILY 第二季", "10/7/2023", {584: ("LoliHouse", 12), 611: ("北宇治字幕组", 12)}),
    3712: ("SPY×FAMILY 第三季", "10/4/2025", {583: ("Berth-Demo", 4), 584: ("LoliHouse", 5)}),
}


def _spy_release(group: str, episode: int, bangumi: int = 3310) -> str:
    season = {3310: "", 3420: " S2", 3712: " S3"}[bangumi]
    return f"[{group}] SPY×FAMILY{season} - {episode:02d} [1080p][CHT]"


def _spy_feed(titles: list[str], *, mikan: bool) -> bytes:
    """合成的 feed：Mikan 單一 feed 或 acg.rip 搜尋（兩站的 parser 都讀 RSS 2.0 的 `enclosure`）。
    下載連結是 magnet（替身 qBittorrent 收下就留著，不必另外發 `.torrent`）。"""
    items = []
    for index, title in enumerate(titles):
        info_hash = hashlib.sha1(title.encode()).hexdigest()
        moment = datetime(2026, 10, 25, 12, tzinfo=UTC) - timedelta(days=7 * index)
        published = (
            f'<torrent xmlns="https://mikanani.me/0.1/"><pubDate>{moment:%Y-%m-%dT%H:%M:%S}'
            "</pubDate></torrent>"
            if mikan
            else f"<pubDate>{moment:%a, %d %b %Y %H:%M:%S} +0000</pubDate>"
        )
        link = (
            f"https://mikanani.me/Home/Episode/{info_hash}"
            if mikan
            else f"https://acg.rip/t/{900000 + index}"
        )
        items.append(
            f"<item><title>{escape(title)}</title><guid>{link}</guid><link>{link}</link>"
            f"{published}"
            f'<enclosure type="application/x-bittorrent" length="1" '
            f'url="{escape(f"magnet:?xt=urn:btih:{info_hash}")}" /></item>'
        )
    head = '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>demo</title>'
    return f"{head}{''.join(items)}</channel></rss>".encode()


#: Mikan 搜尋頁上的番組（`mikan.search_page` 讀的結果格子）：標題拆掉季名是作品的某個名字
#: （`parser.bangumi.same_work` 比的就是它）。
#: `parser.bangumi.names` 從作品快照拿去搜的前四個名字。
SPY_NAMES = ("间谍过家家", "SPY×FAMILY 間諜家家酒", "SPY×FAMILY", "SPY x FAMILY")

SPY_SEARCH_PAGE = (
    '<title>Mikan Project - 搜索结果</title><ul class="an-ul">'
    + "".join(
        f'<a href="/Home/Bangumi/{bangumi}"><div class="an-text" title="{title}"></div></a>'
        for bangumi, title in (
            *((bangumi, title) for bangumi, (title, _, _) in SPY_BANGUMI.items()),
            # 搜尋列著、番組頁打不開的一季（真的 Mikan 有）：卡片照樣列出來，選不了。
            (3999, "SPY×FAMILY 第四季"),
        )
    )
    + "</ul>"
).encode()


def _spy_bangumi_page(bangumi: int) -> bytes:
    """SPY×FAMILY 一季的番組頁：番組名、放送开始、左欄字幕組名與最近更新，右邊每一組一張發佈表
    （`mikan.subgroups` 讀的形狀）。"""
    title, premiere, groups = SPY_BANGUMI[bangumi]
    return (
        f'<p class="bangumi-title">{title}</p>放送开始：{premiere}'
        + "".join(
            f'<a class="subgroup-name subgroup-{group}">{escape(name)}</a>'
            '<span class="date">10/25/2026 12:00</span>'
            for group, (name, _) in groups.items()
        )
        + "".join(
            f'<div class="subgroup-text" id="{group}">'
            + "".join(
                f'<a class="magnet-link-wrap">{escape(_spy_release(name, episode, bangumi))}</a>'
                # 第二季播完了：頁上要有季末那一集的發佈日，核對才認它（票 324）。演練的 TMDB 快照
                # 第二季只留了第 1 集，所以季末就是它。
                + ("<td>2023/10/08 12:00</td>" if (bangumi, episode) == (3420, 1) else "")
                # 真的番組頁一組最多列這麼多筆，整季在單一 feed。
                for episode in range(releases, max(releases - PAGE_RELEASE_LIMIT, 0), -1)
            )
            + "</div>"
            for group, (name, releases) in groups.items()
        )
    ).encode()


#: acg.rip 搜「SPY×FAMILY」：三個字幕組，新的在前。
SPY_ACGRIP = _spy_feed(
    [
        *(_spy_release("Berth-Demo", episode) for episode in (3, 2, 1)),
        *(_spy_release("ToonsHub", episode) for episode in (3, 2)),
        _spy_release("黒ネズミたち", 3),
    ],
    mikan=False,
)

#: 「訂閱 SPY×FAMILY」（`subscribe SPY×FAMILY`）：以作品訂閱，模型只說作品與推薦的字幕組
#: （M5.6 票 09）。推薦的那一組（ToonsHub）只有 acg.rip 有，卡片上兩條路的字幕組都列出來。
_SUBSCRIBE_WORK = re.compile(r"^(?:再\s*)?(?:訂閱|subscribe)\s*(.+?)[。.!！]?$", re.I)


#: 「訂閱 SPY×FAMILY 第二季」（票 324）：說了第幾季，伺服器核對得上就先選好。
_NAMED_SEASON = re.compile(r"\s*(?:第二季|season 2)", re.I)


def _subscribed(text: str) -> re.Match[str] | None:
    return _SUBSCRIBE_WORK.search(text.strip())


_DOWNLOAD_ASKED = re.compile(r"^(?:下載|download)\s*(.+?)[。.!！]?$", re.I)

#: 「下載整季 SPY×FAMILY」（M5.6 票 10）：13 列同一部作品。要在 `_DOWNLOAD_ASKED` 之前比對。
_WHOLE_SEASON_ASKED = re.compile(
    r"^(?:下載|download)\s*(?:整季|the whole season(?: of)?)\s*(.+?)[。.!！]?$", re.I
)
#: 「下載 SPY×FAMILY 和芙莉蓮」（M5.6 票 10）：一部作品一張卡、兩部作品就要一次套用 Route。
_TWO_WORKS_ASKED = re.compile(r"^(?:下載|download)\s*(.+?)\s*(?:和|and)\s*(.+?)[。.!！]?$", re.I)


def _download_intent(text: str) -> tuple[str, str, str] | None:
    """這句話要下載什麼：`(kind, 第一個名字, 第二個名字)`，kind 是 `season`／`two`／`single`。

    判斷只寫一份：請求那一步與後面的步驟都要知道同一件事，各判一次的話多一種問法要改兩處、
    兩處的優先序還可能走樣（M5.6 票 10 的 code-review）。
    """
    stripped = text.strip()
    season = _WHOLE_SEASON_ASKED.search(stripped)
    if season is not None:
        return ("season", season.group(1).strip(), "")
    two = _TWO_WORKS_ASKED.search(stripped)
    if two is not None:
        return ("two", two.group(1).strip(), two.group(2).strip())
    single = _DOWNLOAD_ASKED.search(stripped)
    if single is not None:
        return ("single", single.group(1).strip(), "")
    return None


#: 「加這個 RSS：<網址>」（票 14）：網址是使用者貼的，出卡。
_FEED_GIVEN = re.compile(r"(?:加這個\s*RSS|add this RSS)[^h]*(https?://\S+)", re.I)
#: 「上網找網址直接加」：假模型拿一個它「找到」的網址去加，被守法擋下。
_FEED_SEARCHED = re.compile(r"上網找|find .*on the web", re.I)
#: 假模型「在網頁上找到」的那一個。
FOUND_FEED_URL = "https://mikanani.me/RSS/Bangumi?bangumiId=3310&subgroupid=583"


#: 替身 TMDB 認得的 SPY×FAMILY 查詢（`discover.normalise_query` 之後的樣子）。
SPY_QUERIES = ("spy", "spy×family", "spy x family", "spy family", "間諜家家酒")

#: 第二部作品（M5.6 票 10）認得的查詢：模型拿使用者打的名字或幾種常見寫法去搜。
FRIEREN_QUERIES = (
    "frieren",
    "frieren: beyond journey's end",
    "葬送のフリーレン",
    "葬送的芙莉莲",
    "sousou no frieren",
    "芙莉蓮",
)

#: 假模型回答時的結論說法。真的模型自己會說；這裡只要看得出它用的是工具結果的分類。
WHY_NOT_WORDS: dict[WhyNot, tuple[str, str]] = {
    WhyNot.IMPORT_FAILED: ("入庫失敗，要人看那一筆", "the import failed and needs a look"),
    WhyNot.DOWNLOAD_FAILED: ("沒下載成", "the download failed"),
    WhyNot.AWAITING_REVIEW: (
        "下載完了，停在審核等管理員",
        "it is downloaded and waiting for review",
    ),
    WhyNot.UNBOUND: ("RSS 有它，但還在待綁定", "RSS has it, but the series is not bound yet"),
    WhyNot.EXCLUDED: ("被排除條件擋下", "an exclusion rule blocked it"),
    WhyNot.NO_SOURCE: ("播了，但哪裡都沒有它", "it aired, but nothing has fetched it"),
    WhyNot.DOWNLOADING: ("還在路上", "it is still on its way"),
    WhyNot.JELLYFIN_PENDING: (
        "已入庫，Jellyfin 還沒認到",
        "it is imported; Jellyfin has not seen it yet",
    ),
    WhyNot.UNAIRED: ("還沒播", "it has not aired yet"),
    WhyNot.IMPORTED: ("已經入庫了", "it is already in the library"),
}

_WHY_NOT_ASKED = re.compile(
    r"^(.*?)\s*為什麼|^why (?:isn't|is not|hasn't|has not) (.+?)(?: in| been|\?|$)", re.I
)


#: 「慢慢查」那一輪每一次模型呼叫先等幾秒（M5 票 25）：四次呼叫，重新整理來得及。
SLOW_SECONDS = 1.5
#: 「慢慢查」翻幾頁。
SLOW_PAGES = 3


#: 「Frieren 第二季評價如何」：假模型用伺服器端的 `web_search` 搜一次（M5.5 票 03）。
_REVIEWS_ASKED = re.compile(r"評價|reviews?\b", re.I)
#: 那一次搜到的網頁，形狀照 Anthropic 的 `web_search_result`（brief §20.26）；`encrypted_content`
#: 照真的一樣長，面板上不該出現（API 拿掉）。
WEB_SEARCH_RESULTS: tuple[dict[str, str], ...] = (
    {
        "type": "web_search_result",
        "title": "Frieren: Beyond Journey's End season 2 – Wikipedia",
        "url": "https://en.wikipedia.org/wiki/Frieren",
        "page_age": "October 3, 2026",
        "encrypted_content": "Eq" + "x" * 4000,
    },
    {
        "type": "web_search_result",
        "title": "Frieren Season 2 Episode 1 Review",
        "url": "https://www.animenewsnetwork.com/review/frieren-beyond-journeys-end/season-2/episode-1",
        "page_age": "October 10, 2026",
        "encrypted_content": "Eq" + "y" * 4000,
    },
    {
        "type": "web_search_result",
        "title": "葬送的芙莉蓮 第二季",
        "url": "https://zh.wikipedia.org/wiki/葬送的芙莉蓮",
        "encrypted_content": "Eq" + "z" * 4000,
    },
)


def _web_searched(text: str, *, chinese: bool) -> ModelResponse:
    """伺服器端搜了一次、接著答完（同一則回應：Anthropic 的 `server_tool_use` 與結果）。"""
    return ModelResponse(
        parts=[
            NativeToolCallPart("web_search", {"query": text}, tool_call_id="srv-demo"),
            NativeToolReturnPart(
                "web_search", [dict(row) for row in WEB_SEARCH_RESULTS], tool_call_id="srv-demo"
            ),
            TextPart(
                "評價普遍很好（https://en.wikipedia.org/wiki/Frieren）。"
                if chinese
                else "Reviews are warm (https://en.wikipedia.org/wiki/Frieren)."
            ),
        ]
    )


#: 「推理被拒」：舊模型收到 `output_config.effort` 時那一類 400（M5.5 票 17）。
_EFFORT_REFUSED = "output_config.effort: This model does not support the effort parameter."

#: 「想一想」：假模型先回一段推理再答（M5.5 票 16）。`deepseek-flash` 不送 `thinking` 也會回推理
#: （brief §20.26），面板把它收在預設收起的區塊。
_THINK_ASKED = re.compile(r"想一想|think it over", re.I)
#: 推理的全文：好幾行，面板展開才看得到後面那幾行。
THOUGHT_ZH = (
    "使用者想知道下載為什麼還沒完成。\n"
    "先看 Job 清單比較快，但這是演練用的替身，不叫工具。\n"
    "最後一行：直接回答，說明這段推理預設收起。"
)
THOUGHT_EN = (
    "The user wants to know why the download is not done yet.\n"
    "Listing the jobs would be quicker, but this is the demo model, so no tool call.\n"
    "Last line: answer directly and say this reasoning starts folded."
)


def _thought(*, chinese: bool) -> ModelResponse:
    """先一段推理（`ThinkingPart`），再一句回答，同一則回應。"""
    return ModelResponse(
        parts=[
            ThinkingPart(THOUGHT_ZH if chinese else THOUGHT_EN),
            TextPart(
                "想好了：推理收在上面那一格，展開看得到全文。"
                if chinese
                else "Thought it over: the reasoning is folded above; expand it to read it all."
            ),
        ]
    )


def _slow_asked(text: str) -> bool:
    return "慢慢查" in text or "take your time" in text.lower()


def _question(messages: list[ModelMessage]) -> str:
    """這一輪的問題：歷史裡最後一則使用者的話。"""
    return [
        part.content
        for message in messages
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, UserPromptPart) and isinstance(part.content, str)
    ][-1]


async def slow_pause(messages: list[ModelMessage]) -> None:
    """`agent` 情境：「慢慢查」那一輪的每一次模型呼叫先等一下，其餘照常。"""
    if messages and _slow_asked(_question(messages)):
        await asyncio.sleep(SLOW_SECONDS)


def _slow_step(messages: list[ModelMessage], *, chinese: bool) -> ModelResponse:
    """「慢慢查」：一頁一頁翻（每頁的參數不同，不算重複呼叫），翻完說一句。翻到第幾頁看這一輪拿到幾筆
    `jobs_list_jobs` 的結果（最後一則使用者的話之後）。"""
    asked = max(
        index
        for index, message in enumerate(messages)
        if isinstance(message, ModelRequest)
        and any(isinstance(part, UserPromptPart) for part in message.parts)
    )
    done = sum(
        isinstance(part, ToolReturnPart) and part.tool_name == "jobs_list_jobs"
        for message in messages[asked:]
        for part in message.parts
    )
    if done >= SLOW_PAGES:
        return _say(
            f"查完了：{SLOW_PAGES} 頁 Job 都翻過了。"
            if chinese
            else f"Done: I went through all {SLOW_PAGES} pages of jobs."
        )
    return ModelResponse(parts=[ToolCallPart("jobs_list_jobs", {"page": done + 1})])


def why_not_script(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """`agent` 情境的假模型：看最後一則請求是使用者的話還是哪一個工具的結果，決定下一步。"""
    if (info.instructions or "").strip() == SUMMARY_INSTRUCTIONS.strip():
        return _summary(messages)
    # 這一輪的問題：歷史裡最後一則使用者的話。回答用它的語言（假模型看不到介面語言）。
    question = [
        part.content
        for message in messages
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, UserPromptPart) and isinstance(part.content, str)
    ][-1]
    chinese = re.search(r"[\u4e00-\u9fff]", question) is not None
    last = messages[-1].parts[-1] if isinstance(messages[-1], ModelRequest) else None
    if isinstance(last, UserPromptPart) and isinstance(last.content, str):
        text = last.content
        if "圖片" in text or "image" in text.lower():
            return _say(
                "這是一張外部圖片：\n\n![追蹤用的圖](https://tracker.example/pixel.png)"
                if chinese
                else "Here is an outside image:\n\n![tracking pixel](https://tracker.example/pixel.png)"
            )
        if _FEED_GIVEN.search(text) or _FEED_SEARCHED.search(text):
            return ModelResponse(parts=[ToolCallPart("routes_list_routes", {})])
        if "provider 壞了" in text or "provider down" in text.lower():
            # 演 provider 斷路器（M5 票 22）：每一次都是 provider 那一側的失敗。
            raise ModelHTTPError(503, "demo", {"error": {"message": "overloaded"}})
        if "推理被拒" in text or "reasoning refused" in text.lower():
            # 演服務拒絕推理參數（M5.5 票 17）：停下的說明連到 AI 設定的推理程度。
            raise ModelHTTPError(400, "demo", {"error": {"message": _EFFORT_REFUSED}})
        if _slow_asked(text):
            return ModelResponse(parts=[ToolCallPart("jobs_list_jobs", {"page": 1})])
        if _REVIEWS_ASKED.search(text):
            return _web_searched(text, chinese=chinese)
        if _THINK_ASKED.search(text):
            return _thought(chinese=chinese)
        if "一直查" in text or "keep checking" in text.lower():
            # 演防護（M5 票 21 的步驟頁）：同一個呼叫一直叫，第 4 次整輪中止。
            return ModelResponse(parts=[ToolCallPart("jobs_list_jobs", {"page": 1})])
        # 「整季 X」「X 和 Y」都先於一般的 `_DOWNLOAD_ASKED`（M5.6 票 10）。
        intent = _download_intent(text)
        if intent is not None:
            return ModelResponse(
                parts=[ToolCallPart("discover_search_media", {"query": intent[1]})]
            )
        wanted = _subscribed(text)
        if wanted is not None:
            title = _NAMED_SEASON.sub("", wanted.group(1)).strip()
            return ModelResponse(parts=[ToolCallPart("discover_search_media", {"query": title})])
        found = _WHY_NOT_ASKED.search(text.strip())
        if found is None:
            return _say(
                "這是演練用的假模型，只演這幾件事：問「SPY×FAMILY 為什麼沒入庫」、"
                "說「下載 SPY×FAMILY」、「加這個 RSS：<網址>」、「上網找 RSS 網址直接加」，"
                "問「Frieren 第二季評價如何」，或說「想一想」。"
                if chinese
                else "This is the demo model. It only acts out: “Why isn't SPY×FAMILY in the "
                "library?”, “Download SPY×FAMILY”, “Add this RSS: <address>” and “Find an RSS "
                "address on the web and add it”, “How are the reviews of Frieren season 2?” and "
                "“Think it over”."
            )
        title = (found.group(1) or found.group(2) or "").strip()
        return ModelResponse(parts=[ToolCallPart("discover_search_media", {"query": title})])
    if isinstance(last, ToolReturnPart) and (
        _FEED_GIVEN.search(question) or _FEED_SEARCHED.search(question)
    ):
        return _feed_step(question, last, chinese=chinese)
    if (
        isinstance(last, ToolReturnPart)
        and last.tool_name == "jobs_list_jobs"
        and _slow_asked(question)
    ):
        return _slow_step(messages, chinese=chinese)
    if isinstance(last, ToolReturnPart) and last.tool_name == "jobs_list_jobs":
        # 被警告、被擋下也照叫：防護要看到第 4 次。
        return ModelResponse(parts=[ToolCallPart("jobs_list_jobs", {"page": 1})])
    if isinstance(last, ToolReturnPart) and _subscribed(question):
        return _subscribe_step(question, messages, last, chinese=chinese)
    if isinstance(last, ToolReturnPart) and _download_intent(question) is not None:
        return _download_step(question, messages, last, chinese=chinese)
    if isinstance(last, ToolReturnPart) and isinstance(last.content, dict):
        # 工具結果是執行器回的 JSON（`Turn.run_tool` 的 `to_jsonable_python`）。
        result: dict[str, Any] = cast(dict[str, Any], last.content)
        if last.tool_name == "discover_search_media":
            items = result.get("items") or []
            if not items:
                return _say("找不到這部作品。" if chinese else "I could not find that title.")
            return ModelResponse(
                parts=[ToolCallPart("why_not_explain", {"media_id": items[0]["id"]})]
            )
        if last.tool_name == "why_not_explain":
            return _say(_why_not_answer(result, chinese=chinese))
    if isinstance(last, RetryPromptPart):
        return _say(
            f"工具沒成功：`{last.model_response()}`"
            if chinese
            else f"The tool did not work: `{last.model_response()}`"
        )
    return _say("（沒有下一步）" if chinese else "(nothing more to do)")


def _download_step(
    question: str, messages: list[ModelMessage], last: ToolReturnPart, *, chinese: bool
) -> ModelResponse:
    """「下載 SPY×FAMILY」的下一步：搜作品 → 搜發佈 → 出卡 → 照卡片的結果回答。
    Route 由伺服器在提出時定（M5.6 票 04），模型不查也不給。

    「整季」挑 `AGENT_SEASON_RELEASES` 的 13 列；「兩部作品」每部挑兩列
    （`_two_work_step`，M5.6 票 10）。
    """
    intent = _download_intent(question)
    assert intent is not None  # 呼叫端比對過
    kind, _, second = intent
    if kind == "two":
        return _two_work_step(second, messages, last, chinese=chinese)
    season = kind == "season"
    result: Any = last.content
    if last.outcome == "denied":
        return _say("好，那就不送。" if chinese else "All right, nothing was sent.")
    if last.tool_name == "discover_search_media":
        items = result.get("items") or []
        if not items:
            return _say("找不到這部作品。" if chinese else "I could not find that title.")
        # 整季一次要看一個字幕組的每一集：帶 `contains`，模型拿得到更多列（M5.6 票 05）。
        args: dict[str, Any] = {"media_id": items[0]["id"]}
        if season:
            args["contains"] = ["CHT"]
        return ModelResponse(parts=[ToolCallPart("search_search_torrents", args)])
    if last.tool_name == "search_search_torrents":
        media_id = _last_call_of(messages, "search_search_torrents")["media_id"]
        wanted = AGENT_SEASON_RELEASES if season else AGENT_RELEASES
        rows = [
            {"source_id": row["source_id"], "media_id": media_id}
            for row in result.get("rows") or []
            if row["title"] in wanted
        ]
        if not rows:
            return _say("沒有可以送的發佈。" if chinese else "There is nothing to send.")
        return ModelResponse(
            parts=[ToolCallPart("downloading_add_manual_download", {"rows": rows})]
        )
    if last.tool_name == "downloading_add_manual_download" and isinstance(result, dict):
        if "refused" in result:
            return _say(
                f"送不出去：`{result['refused']}`。"
                if chinese
                else f"It cannot be sent: `{result['refused']}`."
            )
        outcomes = [row["outcome"] for row in result.get("rows") or []]
        done = outcomes.count("done")
        skipped = outcomes.count("skipped")
        return _say(
            f"你確認了，已經送出 {done} 筆，{skipped} 筆你取消了勾選。"
            if chinese
            else f"You confirmed: {done} sent, {skipped} unticked by you."
        )
    return _say("（沒有下一步）" if chinese else "(nothing more to do)")


def _two_work_step(
    second: str, messages: list[ModelMessage], last: ToolReturnPart, *, chinese: bool
) -> ModelResponse:
    """「下載 A 和 B」（M5.6 票 10）：一部作品搜一次、各挑兩列，一張卡兩部作品。

    依序搜第一部、搜第二部、每部再搜發佈；卡片要在兩部作品的可選 Route 有交集時才畫得出
    「全部套用」，所以第二部也是電視動畫。挑名字照 `_last_call_of`：每一步問的是這一輪最後一次叫的。
    """
    if last.outcome == "denied":
        return _say("好，那就不送。" if chinese else "All right, nothing was sent.")
    result: Any = last.content
    if last.tool_name == "discover_search_media":
        items = result.get("items") or []
        if not items:
            return _say("找不到這部作品。" if chinese else "I could not find that title.")
        return ModelResponse(
            parts=[ToolCallPart("search_search_torrents", {"media_id": items[0]["id"]})]
        )
    if last.tool_name == "search_search_torrents":
        searched = _searched(messages)
        if len(searched) == 1:
            return ModelResponse(parts=[ToolCallPart("discover_search_media", {"query": second})])
        rows: list[dict[str, str]] = []
        for media_id, found in searched[:2]:
            picks = [
                row
                for row in found
                if row["title"] in AGENT_RELEASES or row["title"] in AGENT_FRIEREN_RELEASES
            ][:2]
            rows.extend({"source_id": row["source_id"], "media_id": media_id} for row in picks)
        if not rows:
            return _say("沒有可以送的發佈。" if chinese else "There is nothing to send.")
        return ModelResponse(
            parts=[ToolCallPart("downloading_add_manual_download", {"rows": rows})]
        )
    if last.tool_name == "downloading_add_manual_download" and isinstance(result, dict):
        if "refused" in result:
            return _say(
                f"送不出去：`{result['refused']}`。"
                if chinese
                else f"It cannot be sent: `{result['refused']}`."
            )
        outcomes = [row["outcome"] for row in result.get("rows") or []]
        done = outcomes.count("done")
        skipped = outcomes.count("skipped")
        return _say(
            f"你確認了，已經送出 {done} 筆，{skipped} 筆你取消了勾選。"
            if chinese
            else f"You confirmed: {done} sent, {skipped} unticked by you."
        )
    return _say("（沒有下一步）" if chinese else "(nothing more to do)")


def _searched(messages: list[ModelMessage]) -> list[tuple[str, list[dict[str, Any]]]]:
    """這一輪每一次搜發佈的 `(media_id, rows)`，照呼叫順序。"""
    calls = [
        str(call.get("media_id", "")) for call in _calls_of(messages, "search_search_torrents")
    ]
    returns = [
        cast(dict[str, Any], part.content)
        for message in messages
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, ToolReturnPart) and part.tool_name == "search_search_torrents"
    ]
    return [
        (media_id, list(found.get("rows") or []))
        for media_id, found in zip(calls, returns, strict=False)
    ]


def _subscribe_step(
    question: str, messages: list[ModelMessage], last: ToolReturnPart, *, chinese: bool
) -> ModelResponse:
    """以作品訂閱的下一步（M5.6 票 08、09）：搜作品 → `rss_subscribe` → 出卡 → 照卡片的結果回答。
    Route 由伺服器在提出時定（票 04）；番組與來源也由伺服器找（票 09），模型只給作品與推薦的字幕組
    （ToonsHub 只有 acg.rip 有，所以卡片上兩條路的字幕組都列出來）。"""
    # `Any`：工具結果是執行器回的 JSON（`Turn.run_tool`），形狀隨工具，這裡照名字讀。
    result: Any = last.content
    if last.outcome == "denied":
        return _say("好，那就不訂。" if chinese else "All right, nothing was subscribed.")
    if last.tool_name == "discover_search_media":
        items = result.get("items") or []
        if not items:
            return _say("找不到這部作品。" if chinese else "I could not find that title.")
        row = {"subgroup": "ToonsHub", "media_id": items[0]["id"]}
        if _NAMED_SEASON.search(question):
            # 說了第二季：照實帶上，推薦那一頁上有的字幕組（票 324）。
            row |= {"subgroup": "LoliHouse", "season": 2}
        return ModelResponse(parts=[ToolCallPart("rss_subscribe", {"rows": [row]})])
    if isinstance(result, dict) and "refused" in result:
        refused = result["refused"]
        return _say(f"訂不了：`{refused}`。" if chinese else f"Not subscribed: `{refused}`.")
    if isinstance(result, dict):
        rows = result.get("rows") or [{}]
        picked = rows[0].get("subgroup_chosen_on_card") or "Berth-Demo"
        return _say(
            f"訂好了，字幕組是你在卡上選的 {picked}。"
            if chinese
            else f"Subscribed, with the subgroup you chose on the card: {picked}."
        )
    return _say("（沒有下一步）" if chinese else "(nothing more to do)")


def _calls_of(messages: list[ModelMessage], tool: str) -> list[dict[str, Any]]:
    """這一輪叫過 `tool` 的每一次參數，照呼叫順序。"""
    return [
        dict(call.args_as_dict())
        for message in messages
        if isinstance(message, ModelResponse)
        for call in message.tool_calls
        if call.tool_name == tool
    ]


def _last_call_of(messages: list[ModelMessage], tool: str) -> dict[str, Any]:
    """這一輪最後一次叫 `tool` 的參數。"""
    return _calls_of(messages, tool)[-1]


def _feed_step(question: str, last: ToolReturnPart, *, chinese: bool) -> ModelResponse:
    """加 Feed 的下一步（票 14）：列 Route → 加 Feed（出卡或被擋）→ 照結果回答。"""
    # `Any`：工具結果是執行器回的 JSON（`Turn.run_tool`），形狀隨工具，這裡照名字讀。
    result: Any = last.content
    if last.outcome == "denied":
        return _say("好，那就不加。" if chinese else "All right, nothing was added.")
    if last.tool_name == "routes_list_routes":
        by_kind = {row["route"]["collection_type"]: row["route"]["id"] for row in result}
        given = _FEED_GIVEN.search(question)
        url = given.group(1) if given is not None else FOUND_FEED_URL
        row = {
            "url": url,
            "tv_route_id": by_kind.get("tvshows"),
            "movie_route_id": by_kind.get("movies"),
        }
        return ModelResponse(parts=[ToolCallPart("rss_add_feed", {"rows": [row]})])
    if last.tool_name == "rss_add_feed" and isinstance(result, dict):
        if result.get("refused") == "address_not_from_user":
            return _say(
                f"我在網頁上找到 {FOUND_FEED_URL}，但 Berth 只連使用者自己貼的網址，加不進去。"
                "要加的話請你自己把網址貼給我，或改用 Mikan 番組訂閱。"
                if chinese
                else f"I found {FOUND_FEED_URL} on the web, but Berth only connects to addresses "
                "you paste yourself. Paste it to me, or subscribe through Mikan instead."
            )
        if "refused" in result:
            return _say(
                f"加不進去：`{result['refused']}`。"
                if chinese
                else f"It cannot be added: `{result['refused']}`."
            )
        return _say("Feed 加好了。" if chinese else "The feed is added.")
    return _say("（沒有下一步）" if chinese else "(nothing more to do)")


def _last_call(messages: list[ModelMessage]) -> dict[str, Any]:
    """上一則模型回應裡最後一個工具呼叫的參數。"""
    response = next(m for m in reversed(messages) if isinstance(m, ModelResponse))
    return dict(response.tool_calls[-1].args_as_dict())


def _last_result(messages: list[ModelMessage], tool: str) -> dict[str, Any]:
    part = next(
        part
        for message in reversed(messages)
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, ToolReturnPart) and part.tool_name == tool
    )
    return cast(dict[str, Any], part.content)


def _why_not_answer(result: dict[str, Any], *, chinese: bool) -> str:
    conclusion = str(result["conclusion"])
    words = WHY_NOT_WORDS[WhyNot(conclusion)][0 if chinese else 1]
    lines = [
        f"**{result['title']}**：{words}（結論 `{conclusion}`）。"
        if chinese
        else f"**{result['title']}**: {words} (conclusion `{conclusion}`).",
        "",
    ]
    for episode in result.get("episodes") or []:
        label = (
            f"S{episode['season']:02d}E{episode['episode']:02d}"
            if episode.get("season") is not None
            else ("整部" if chinese else "The film")
        )
        said = WHY_NOT_WORDS[WhyNot(episode["conclusion"])]
        lines.append(f"- {label}：{said[0]}" if chinese else f"- {label}: {said[1]}")
    return "\n".join(lines)


def _summary(messages: list[ModelMessage]) -> ModelResponse:
    """壓縮（`/compact`、自動壓縮，M5 票 18）的摘要：列出被換掉的那幾句使用者的話。"""
    [request] = messages
    assert isinstance(request, ModelRequest)
    transcript = "".join(
        part.content
        for part in request.parts
        if isinstance(part, UserPromptPart) and isinstance(part.content, str)
    )
    asked = [
        line.removeprefix("User: ") for line in transcript.splitlines() if line.startswith("User: ")
    ]
    chinese = re.search(r"[\u4e00-\u9fff]", transcript) is not None
    lead = "- 使用者問過：" if chinese else "- The user asked: "
    return _say(lead + "；".join(asked) if chinese else lead + "; ".join(asked))


def _say(text: str) -> ModelResponse:
    return ModelResponse(parts=[TextPart(text)])


def _trickle(progress: float) -> float:
    after = round(progress + 0.07, 2)
    return after if after <= 0.95 else 0.05


async def _seed_downloads(
    session: AsyncSession, scenario: Scenario, factory: FakeClientFactory
) -> None:
    """五筆 SPY×FAMILY 的下載（M4 票 12，`DOWNLOADS`）。

    作品那一列由產品自己的 `read_media` 建（替身 TMDB 答得出）。還在 qBittorrent 上的兩筆
    真的掛在替身上（poller 照它們報的狀態走），下載中那一筆有檔案清單，展開看得到的預估季集
    要等規劃器算出 pre-plan。
    其餘三筆已經過了 qBittorrent 那一段，直接寫成最後的樣子。
    """
    tv = media_id(MediaKind.TV, 120089)
    await read_media(session, factory, tv)
    route = await session.scalar(select(Route).where(Route.slug == "anime"))
    assert route is not None
    now = datetime.now(UTC)
    size = 1_400_000_000
    save_path = "/data/torrent/incomplete/anime"
    for offset, row in enumerate(DOWNLOADS):
        finished = row.state in {JobState.IMPORTED, JobState.REVIEW}
        session.add(
            Job(
                hash=row.hash,
                name=row.name,
                source_url="",
                trigger=JobTrigger.MANUAL,
                media_id=tv,
                route_id=route.id,
                state=row.state,
                save_path=save_path,
                total_size=size,
                progress=1.0 if finished else 0.0,
                added_at=now - timedelta(hours=len(DOWNLOADS) - offset),
                completed_at=now if finished else None,
                imported_at=now if row.state is JobState.IMPORTED else None,
            )
        )
        await session.flush()
        if row.episode is not None:
            file = JobFile(job_hash=row.hash, rel_path=f"{row.name}.mkv", size=size, priority=1)
            plan = Plan(
                job_hash=row.hash,
                status=PlanStatus.PENDING_REVIEW if row.held else PlanStatus.APPLIED,
            )
            session.add_all([file, plan])
            await session.flush()
            session.add(
                PlanItem(
                    plan_id=plan.id,
                    job_file_id=file.id,
                    rel_path=file.rel_path,
                    action=PlanAction.REVIEW if row.held else PlanAction.IMPORT,
                    media_id=tv,
                    season=1,
                    episode_start=row.episode,
                    confidence=Confidence.LOW if row.held else Confidence.MEDIUM,
                    audit=row.audit,
                )
            )
        if row.reported:
            scenario.qbittorrent.torrents = (
                *scenario.qbittorrent.torrents,
                TorrentStatus(
                    hash=row.hash,
                    name=row.name,
                    state=row.reported,
                    category="berth-anime",
                    tags=("berth",),
                    progress=row.progress,
                    completion_on=-1,
                    last_activity=int(now.timestamp()),
                    added_on=int(now.timestamp()),
                    save_path=save_path,
                    content_path=f"{save_path}/{row.name}.mkv",
                    total_size=size,
                ),
            )
        if row.reported == "downloading":
            scenario.qbittorrent.files_by_hash[row.hash] = (
                TorrentFile(
                    index=0, name=f"{row.name}.mkv", size=size, priority=1, progress=row.progress
                ),
            )
    await session.commit()


SCENARIOS = {
    "bundled": bundled,
    "discover": discover,
    "search": search,
    "plan": plan_scenario,
    "import": import_scenario,
    "inventory": inventory_scenario,
    "late-scan": late_scan_scenario,
    "reinstall-before": reinstall_before_scenario,
    "reinstall": reinstall_scenario,
    "long-lists": long_lists_scenario,
    "library": library_scenario,
    "poll": poll,
    "submit": submit,
    "submit-failing": submit_failing,
    "tmdb-down": tmdb_down,
    "healthy": healthy,
    "rss": rss_scenario,
    "schedule": schedule_scenario,
    "rss-legacy-feed": rss_legacy_feed_scenario,
    "rss-split-cour": rss_split_cour_scenario,
    "rss-split-cour-airing": rss_split_cour_airing_scenario,
    "rss-runtime": rss_runtime_scenario,
    "rss-simulcast": rss_simulcast_scenario,
    "issues": issues_scenario,
    "review": review_scenario,
    "downloads": downloads_scenario,
    "agent": agent_scenario,
    "agent-live": agent_live_scenario,
    "agent-live-missing": agent_live_missing_scenario,
    "agent-live-jellyfin": agent_live_jellyfin_scenario,
    "rss-sweep": rss_sweep_scenario,
    "tracking": tracking_scenario,
    "weekly": weekly_scenario,
    "routes": routes_scenario,
    "degraded": degraded,
    "global-path": global_path,
    "outdated": outdated,
    "signed-out": signed_out,
    "mixed": mixed,
    "mixed-no-sites": mixed_no_sites,
    "starting": starting,
    "key-missing": key_missing,
    "unlisted": unlisted,
    "absent": absent,
    "berth-only": berth_only,
    "old-jellyfin": old_jellyfin,
    "unmounted": unmounted,
}


class ScenarioHosts:
    """套件內主機名解不解得到：情境說沒起的那幾個解不到。compose 的主機名就是服務的名字。"""

    def __init__(self, scenario: Scenario) -> None:
        self._undeployed = {kind.value for kind in scenario.undeployed}

    async def resolves(self, host: str) -> bool:
        return host not in self._undeployed


class FakeClientFactory:
    """回情境裡那**同一份**實例。每次造新的，第 3 步的九步就永遠從零開始。

    既有服務的「測試連線」永遠連得上，用來走通表單那條路徑。
    """

    def __init__(self, scenario: Scenario) -> None:
        self._scenario = scenario
        #: `live_ai` 時模型、搜尋與動漫資料走正式的那一份。
        self._live = HttpServiceClientFactory() if scenario.live_ai else None
        #: 使用者自己那台 Prowlarr，一個位址一台：加進去的站之後再讀要看得到
        #: （M4 票 67 的一鍵加站）。
        self._existing_prowlarr: dict[str, FakeProwlarrClient] = {}
        #: 通知的 Discord（M4 票 123）：token `rejected` 不被接受、收件人 `1000000000000000404`
        #: 到不了，畫面上演得出兩種失敗；其餘一律送到，記在 `sent`。
        self._discord = FakeDiscordBot(
            identity=BotIdentity(application_id="1000000000000000001", name="berth-demo"),
            rejected_tokens={"rejected"},
            unreachable={"1000000000000000404"},
        )
        #: AI provider（M5 票 09）：key `rejected` 被拒、模型 `missing-model` 不存在，畫面上演得出
        #: 兩種失敗；其餘一律回 OK。
        self._ai = FakeAi(
            rejected_keys=frozenset({"rejected"}),
            unknown_models=frozenset({"missing-model"}),
            script=scenario.ai_script,
        )
        self._ai.pause = scenario.ai_pause
        #: 網路搜尋（M5 票 17）：不打網路，回一頁固定的。
        self._web_search = FakeWebSearch(
            pages=[
                WebPage(
                    title="Frieren: Beyond Journey's End - Wikipedia",
                    url="https://en.wikipedia.org/wiki/Frieren",
                    content="Frieren is a Japanese manga series written by Kanehito Yamada.",
                )
            ]
        )

    def jellyfin(self, base_url: str, token: str = "") -> JellyfinClient:
        if self._scenario.jellyfin.error is not None and base_url != BUNDLED_JELLYFIN_URL:
            # 套件內那一台壞了（不在 compose 裡）；使用者填了自己那一台的位址就該連得上。
            self._scenario.jellyfin = nas_jellyfin(base_url=base_url)
        client = self._scenario.jellyfin
        client.base_url = base_url
        if token:
            client.use_token(token)
        return client

    def qbittorrent(self, base_url: str) -> QbittorrentClient:
        if self._scenario.qbittorrent_url:
            # **每次造一個新的**：`sync/maindata` 的 rid 掛在那條連線的 session 上，而
            # `Downloader` 自己會把它握著（票 10）。共用一份反而會讓兩個呼叫端搶同一個 rid。
            return HttpQbittorrentClient(self._scenario.qbittorrent_url)
        current = self._scenario.qbittorrent
        moved = isinstance(current, NasQbittorrent) and current.base_url != base_url
        if "qbittorrent:" not in base_url and (current.error is not None or moved):
            # 要帳密的那一台（`mixed`）：使用者填的位址照 `nas_qbittorrent` 回答，換位址就換一台。
            self._scenario.qbittorrent = nas_qbittorrent(base_url)
        client = self._scenario.qbittorrent
        client.base_url = base_url
        return client

    def prowlarr(self, base_url: str, api_key: str) -> ProwlarrClient:
        if base_url == self._scenario.prowlarr.base_url:
            # 套件內的那一台要回同一份實例：索引站加進去之後再讀要看得到。
            return self._scenario.prowlarr
        client = self._existing_prowlarr.get(base_url)
        if client is None:
            client = FakeProwlarrClient(
                base_url=base_url, indexers=list(self._scenario.connect_indexers)
            )
            self._existing_prowlarr[base_url] = client
        expected = self._scenario.connect_api_key
        client.key_rejected = bool(expected) and api_key != expected
        return client

    def tmdb(self, credential: str) -> TmdbClient:
        if self._scenario.real_tmdb:
            return HttpTmdbClient(credential)
        return self._scenario.tmdb

    def discord(self, token: str) -> DiscordBot:
        self._discord.token = token
        return self._discord

    def ai(self, endpoint: AiEndpoint) -> Model:
        if self._live is not None:
            return self._live.ai(endpoint)
        return self._ai.model(endpoint)

    def ai_models(self, provider: AiProvider, base_url: str, api_key: str) -> ModelCatalog:
        if self._live is not None:
            return self._live.ai_models(provider, base_url, api_key)
        return self._ai.catalog(provider, base_url, api_key)

    def tavily(self, api_key: str) -> WebSearch:
        if self._live is not None:
            return self._live.tavily(api_key)
        return self._web_search

    # 動漫資料（票 16）：除了 `agent-live`，演練伺服器答空的、不連外。
    def anilist(self) -> AniList:
        if self._live is not None:
            return self._live.anilist()
        return self._scenario.anilist

    def bgm(self) -> Bgm:
        if self._live is not None:
            return self._live.bgm()
        return self._scenario.bgm

    def indexer_search(self, base_url: str, api_key: str) -> IndexerSearch:
        if self._scenario.prowlarr.ping_error is not None:
            # Prowlarr 停了（`degraded`、`/demo/prowlarr/stop`）：搜尋與健康檢查看到的是同一件事。
            return FakeIndexerSearch(base_url=base_url, error=self._scenario.prowlarr.ping_error)
        if self._scenario.indexer_url:
            return ProwlarrSearch(self._scenario.indexer_url, self._scenario.indexer_key)
        if not self._scenario.indexer_results:
            return trial_search(self._scenario.prowlarr, base_url)
        return FakeIndexerSearch(
            base_url=base_url,
            results=self._scenario.indexer_results,
        )

    def torrent(self) -> TorrentFetcher:
        """送單前把下載連結換成 info hash 與要交出去的那一份（票 09）。

        **走真的那一支**：演練用的結果給的是磁力連結，而磁力那條路徑連請求都不必發
        （hash 就寫在連結裡）。所以這裡跑的是產品自己的程式碼，只是沒有網路。
        """
        if self._scenario.torrent_sources:
            return FakeTorrentFetcher(sources=self._scenario.torrent_sources)
        return HttpTorrentFetcher()

    def rss(self) -> FeedFetcher:
        """RSS 演練讀錄下來的 Mikan feed 與合成的單集頁（`rss` 情境）；其餘情境打真的。"""
        if self._scenario.feed_pages:
            return FakeFeedFetcher(self._scenario.feed_pages)
        return HttpFeedFetcher()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=sorted(SCENARIOS), default="bundled")
    parser.add_argument("--port", type=int, default=8484)
    parser.add_argument(
        "--config-root",
        type=Path,
        default=None,
        help="預設是一個新的暫存目錄，所以每次啟動都是乾淨環境。",
    )
    args = parser.parse_args(argv)

    config_root = args.config_root or Path(tempfile.mkdtemp(prefix="berth-fake-"))
    config = load_config({"CONFIG_ROOT": str(config_root)})

    # 情境裡的下載連結指回這台 server 自己，所以 port 要在建情境之前就定下來。
    global DEMO_PORT, NAS_ROOT
    DEMO_PORT = args.port
    # 既有 Jellyfin 的媒體庫路徑也是：要真的存在，Route 的檢查才看得到它。
    NAS_ROOT = (config_root / "nas").as_posix()
    for folder in ("movies", "anime"):
        (config_root / "nas" / folder).mkdir(parents=True, exist_ok=True)

    scenario = SCENARIOS[args.scenario]()
    if scenario.clock is not None:
        # 建 app 與種資料之前：資料庫裡的每一個時間都要出自同一個時鐘。`tick=True` 讓它照常往前走，
        # 背景迴圈的排程才跑得動；time-machine 3 不碰 `monotonic`，asyncio 不受影響。
        time_machine.travel(scenario.clock, tick=True).start()
    if scenario.measured:
        # 換掉模組上的函式：`services/plan.py` 以 `mediainfo.probe` 呼叫它，它不在 client 工廠裡。
        # mypy 不讓函式被賦值；替身的簽名與它相同。
        mediainfo.probe = _measuring(scenario.measured)  # type: ignore[assignment]
    factory = FakeClientFactory(scenario)
    # 背景迴圈不經過 FastAPI 的相依，所以它要用的 client 從 `create_app` 換掉（票 10）。
    app = create_app(config, clients=factory)
    asyncio.run(_seed(config, scenario, factory))
    bundled_services = scenario.bundled()
    app.dependency_overrides[get_bundled_services] = lambda: bundled_services
    app.dependency_overrides[get_client_factory] = lambda: factory
    # 真的解析器在宿主上問 `jellyfin` 這種名字要等好幾秒、而且一定解不到：照情境回答。
    app.dependency_overrides[get_host_resolver] = lambda: ScenarioHosts(scenario)
    if scenario.demo_releases:
        _mount_demo_torrent(app, scenario.demo_releases)
    if scenario.library_demo:
        _mount_demo_accounts(app, scenario.jellyfin)
    _mount_demo_qbittorrent(app, scenario.qbittorrent)
    _mount_demo_prowlarr(app, scenario.prowlarr)

    print(f"scenario={args.scenario} config_root={config_root}", file=sys.stderr)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


def _measuring(measured: dict[str, int]) -> Callable[[Path], MediaInfoSummary | None]:
    """`mediainfo.probe` 的替身：照檔名裡的集號回答，其餘 24 分鐘（`Scenario.measured`）。"""

    def probe(path: Path) -> MediaInfoSummary | None:
        episode = next((key for key in measured if f" - {key} " in path.name), None)
        return MediaInfoSummary(duration_s=measured[episode] if episode else 24 * 60, width=1920)

    return probe


def _mount_demo_torrent(app: FastAPI, releases: tuple[str, ...]) -> None:
    """把這個情境要送的那幾份 `.torrent` 掛出來（`poll` 與 `plan` 用）。

    送單走的是真的那條路徑（`adapters/torrent.py` 抓下來、算 hash、交位元組給
    qBittorrent），所以它需要一條真的 URL。**磁力連結不行**：那條路徑要 qBittorrent
    自己去 DHT 要 metadata，而演練環境裡沒有任何一個 peer。

    `?release=` 挑哪一份；沒帶就是第一份（`poll` 的那一條網址沒有查詢字串）。
    """
    payloads = {release: demo_torrent(release).raw for release in releases}

    async def endpoint(request: Request) -> Response:
        wanted = request.query_params.get("release", releases[0])
        payload = payloads.get(wanted)
        if payload is None:
            return Response(status_code=404)
        return Response(payload, media_type="application/x-bittorrent")

    # **插在最前面**：`create_app` 已經把 SPA 掛在 `/` 上，而那個 mount 會接住所有
    # 沒被更早的路由比對到的路徑——照順序 `app.get(...)` 加進去的話，這一支永遠拿到
    # `index.html`（實測：`adapters/torrent.py` 收到一頁 HTML 並正確地說「這不是 torrent」）。
    app.router.routes.insert(0, StarletteRoute("/demo/torrent", endpoint, methods=["GET"]))


def _mount_demo_accounts(app: FastAPI, jellyfin: FakeJellyfinClient) -> None:
    """`POST /demo/jellyfin/{disable,enable}?user=`：在替身 Jellyfin 上停用 / 復原一個帳號。

    演「帳號在 Jellyfin 被停用之後，Berth 的 session 結束」（M1.5 票 03）。插在最前面的理由同
    `_mount_demo_torrent`。
    """

    async def endpoint(request: Request) -> Response:
        user = request.query_params.get("user", "")
        if user not in jellyfin.users:
            return Response(status_code=404)
        if request.path_params["action"] == "disable":
            jellyfin.disabled.add(user)
        else:
            jellyfin.disabled.discard(user)
        return Response(status_code=204)

    app.router.routes.insert(
        0, StarletteRoute("/demo/jellyfin/{action:str}", endpoint, methods=["POST"])
    )


def _mount_demo_prowlarr(app: FastAPI, prowlarr: FakeProwlarrClient) -> None:
    """`POST /demo/prowlarr/{stop,start}`：把套件內的 Prowlarr 停掉 / 起回來（M4 票 61，審計 S4 的
    `docker compose stop prowlarr`）。停掉時主機名解不到，健康檢查、站的清單與作品頁的搜尋都連不上。
    `unlisted` 情境另有 `online`：Prowlarr 連得上 `indexers.prowlarr.com` 了（M4 票 73）。
    插在最前面的理由同 `_mount_demo_torrent`。
    """

    async def endpoint(request: Request) -> Response:
        action = request.path_params["action"]
        if action == "online" and isinstance(prowlarr, UnlistedProwlarr):
            prowlarr.offline = False
            return Response(status_code=204)
        if action not in ("stop", "start"):
            return Response(status_code=404)
        prowlarr.ping_error = (
            ServiceUnavailableError("GET /api/v1/indexer: host does not resolve")
            if action == "stop"
            else None
        )
        return Response(status_code=204)

    app.router.routes.insert(
        0, StarletteRoute("/demo/prowlarr/{action:str}", endpoint, methods=["POST"])
    )


def _mount_demo_qbittorrent(app: FastAPI, qbittorrent: FakeQbittorrentClient) -> None:
    """`POST /demo/qbittorrent/fix?hash=`：使用者在 qBittorrent 裡自己把那一筆修好（M3 票 02）。

    替身上的那一筆回到 `downloading`；不在替身上的（`issues` 情境裡 `client_removed` 那一筆）
    照原樣加回去。之後的事全是產品自己的：poller 下一輪把 Job 接回主幹、系統收掉那一件 Issue。
    插在最前面的理由同 `_mount_demo_torrent`。
    """

    async def endpoint(request: Request) -> Response:
        info_hash = request.query_params.get("hash", "")
        known = {row.hash for row in qbittorrent.torrents}
        if info_hash in known:
            qbittorrent.torrents = tuple(
                replace(row, state="downloading") if row.hash == info_hash else row
                for row in qbittorrent.torrents
            )
        elif info_hash in PIPELINE_BROKEN:
            qbittorrent.torrents = (
                *qbittorrent.torrents,
                _pipeline_torrent(info_hash, "downloading"),
            )
        else:
            return Response(status_code=404)
        return Response(status_code=204)

    app.router.routes.insert(0, StarletteRoute("/demo/qbittorrent/fix", endpoint, methods=["POST"]))


def demo_torrent(release: str) -> Torrent:
    """一份情境用的 torrent。pieces 是對確定的位元組算的真 SHA-1，所以只要把同一份位元組
    放進 save path，qBittorrent 校驗完就是完成。

    檔案清單照發佈名挑：`plan` 的兩包各有自己的結構，而 `job_files.rel_path` 存的就是
    這一份裡寫的那些路徑。
    """
    files = DEMO_PACKS[release]
    # torrent 裡的路徑相對**內容根**，而 `PLAN_FILES` 寫的是 qBittorrent 報回來的樣子
    # （含根目錄那一層，brief §20.7）。多帶一層的話這一份 torrent 自己就說了謊。
    return make_torrent(release, [(path.removeprefix(f"{release}/"), size) for path, size in files])


async def _seed(config: Config, scenario: Scenario, factory: FakeClientFactory) -> None:
    """精靈第 7 步會**真的**建目錄、寫探測檔、呼叫 `link()`，所以三層路徑要落在這一輪的
    暫存目錄的 `data/` 底下，而不是容器裡的 `/data`（brief §4.1）。

    `completed=True` 的情境（`signed-out`）另外把精靈標成跑完：那條路徑要的是登入頁，
    不是再走一次八步，所以不經過 `POST /setup/complete`（它要每個 Route 都綠燈）。

    `moored=True` 的情境（`healthy` / `degraded`）再往前推一步：把精靈跑完後的設定寫進去、
    真的建三條 Route、真的跑一輪健康檢查。跑的是與正式環境同一組 services 命令，所以畫面上
    的 inode、可用空間、版本號全都是這一輪量到的，不是寫死的假資料。
    """
    config.config_root.mkdir(parents=True, exist_ok=True)
    # 容器裡的路徑一律是 POSIX 形狀，畫面上顯示的也就是那個形狀。Windows 上開發時把
    # 反斜線換掉，看到的才與正式部署一致（`os` 兩種分隔符都吃）。
    data = str(config.config_root / "data").replace("\\", "/").rstrip("/")
    paths = PathSettings(
        # `poll` 用容器裡的那一組：真的 qBittorrent 只用得了它自己看得到的路徑，而
        # category 的 save path 是送單當下由 `complete_root` 算出來的。library 仍然落在
        # 這一輪的暫存目錄——那一半是 Berth 自己寫的。
        incomplete_root=(
            POLL_INCOMPLETE_ROOT if scenario.container_paths else f"{data}/torrent/incomplete"
        ),
        complete_root=(
            POLL_COMPLETE_ROOT if scenario.container_paths else f"{data}/torrent/complete"
        ),
        library_root=f"{data}/library",
    )
    engine = create_engine(config)
    try:
        await upgrade_to_head(engine)
        async with create_session_factory(engine)() as session:
            await write_settings(session, paths)
            if scenario.setup_completed:
                setup = await read_settings(session, SetupSettings)
                setup.completed = True
                await write_settings(session, setup)
                await write_settings(
                    session, JellyfinSettings(base_url="http://jellyfin:8096", api_key="fake-key")
                )
            if scenario.tmdb_credential:
                await write_settings(session, TmdbSettings(api_key=scenario.tmdb_credential))
            if scenario.ai_script is not None:
                demo = AiEndpointSettings(api_key="demo-ai-key", model="demo-model")
                await write_settings(session, AiSettings(enabled=True, anthropic=demo))
            await session.commit()
            if scenario.moored:
                await _moor(session, scenario, factory, paths)
            if scenario.reinstalled:
                _restore_services(scenario, paths)
    finally:
        await engine.dispose()


async def _moor(
    session: AsyncSession,
    scenario: Scenario,
    factory: FakeClientFactory,
    paths: PathSettings,
) -> None:
    """把資料庫推到「精靈跑完的隔天」：三條 Route 都在，健康檢查跑過一輪。"""
    for slug in ("movies", "tv", "anime"):
        Path(f"{paths.library_root}/{slug}").mkdir(parents=True, exist_ok=True)
    scenario.jellyfin.libraries_ = [
        JellyfinLibrary(
            name=name,
            item_id=f"item-{slug}",
            collection_type=collection_type,
            locations=(f"{paths.library_root}/{slug}",),
            type_options=(),
        )
        for slug, name, collection_type in (
            ("movies", "Movies", "movies"),
            ("tv", "TV", "tvshows"),
            ("anime", "Anime", "tvshows"),
        )
    ]
    if scenario.global_save_path:
        # 建 Route 與第一輪健康檢查之前就改：它們看到的就是使用者改過的那一台。
        await scenario.qbittorrent.set_preferences({"save_path": scenario.global_save_path})

    setup = await read_settings(session, SetupSettings)
    # 擁有者（M4 票 06）：替身 Jellyfin 的管理員 skipper。帳密不存，只記他是誰。
    setup.owner = SetupOwner(jellyfin_user_id="moored-owner", name="skipper")
    # 精靈的測試會把 Jellyfin 的版本記下來：設定頁的連線摘要讀它（M4 票 78）。
    setup.choices = {
        kind: ServiceChoice(
            origin=ServiceOrigin.BUNDLED,
            base_url=base_url,
            test=ServiceTest(
                state=ConnectionState.OK,
                reason=reason,
                detail=detail,
                checked_at=datetime.now(UTC),
            ),
        )
        for kind, reason, base_url, detail in (
            (
                ServiceKind.JELLYFIN,
                ConnectionReason.SETUP_COMPLETED,
                BUNDLED_JELLYFIN_URL,
                scenario.jellyfin.version,
            ),
            (ServiceKind.QBITTORRENT, ConnectionReason.CONNECTED, "http://qbittorrent:8080", ""),
            (ServiceKind.PROWLARR, ConnectionReason.CONNECTED, BUNDLED_PROWLARR_URL, ""),
        )
    }
    setup.jellyfin.libraries = [
        SetupLibrary(
            name=library.name,
            item_id=library.item_id,
            collection_type=library.collection_type,
            locations=list(library.locations),
        )
        for library in scenario.jellyfin.libraries_
    ]
    await write_settings(session, setup)
    await write_settings(
        session,
        IndexerSettings(
            base_url=scenario.indexer_url or "http://prowlarr:9696",
            api_key=scenario.indexer_key or "fake-key",
        ),
    )
    await write_settings(
        session,
        QbittorrentSettings(base_url=scenario.qbittorrent_url or "http://qbittorrent:8080"),
    )
    await session.commit()

    await build_routes(session, factory, ())
    if scenario.assume_routes_healthy:
        # 理由見 `Scenario.assume_routes_healthy`：Windows 上的 Berth 看不到容器的
        # `/downloads`，而紅的 Route 會擋下送單。
        for route in await session.scalars(select(Route)):
            route.health_status = HealthStatus.OK
        await session.commit()
    await check_health(session, factory)
    if scenario.indexer_down:
        # 第一輪之後才掛掉，畫面上「最後成功」才有值——「剛剛還好好的」與「從來沒通過」
        # 是兩件不同的事（brief §16.2）。
        scenario.prowlarr.ping_error = ServiceUnavailableError("GET /ping: connection refused")
    if scenario.route_settings_demo:
        await _seed_route_settings(session, scenario, paths)
    if scenario.library_demo:
        await _seed_library(session, scenario, paths)
    if scenario.jellyfin_holding or scenario.jellyfin_copied:
        _seed_jellyfin_holding(scenario, paths)
    if scenario.issues_demo:
        await _seed_issues(session, paths)
        await _seed_jellyfin_mismatch(session, scenario)
        await _seed_pipeline_issues(session, scenario, factory)
        await _seed_claims(session, scenario, paths)
    if scenario.review_demo:
        await _seed_review(session, paths)
    if scenario.downloads_demo:
        await _seed_downloads(session, scenario, factory)
    if scenario.legacy_feed:
        await _seed_legacy_feed(session)
    if scenario.rss_sweep_demo:
        await _seed_rss_sweep(session, factory)
    if scenario.tracking_demo:
        await _seed_tracking(session)
    if scenario.weekly_demo:
        await _seed_weekly(session)


#: `rss-sweep` 情境的兩個 Feed 壞了多久：過了巡檢的 24 小時。
_FAILING_FOR = timedelta(days=2)


async def _seed_rss_sweep(session: AsyncSession, factory: FakeClientFactory) -> None:
    """每日巡檢的 RSS 三項（M4 票 130）的材料，最後跑一輪 `sweep_once`。

    - Mikan 聚合 feed 讀得到、但每日補漏讀不到一個字幕組的整季清單；Nyaa 的搜尋 feed 整個讀不到。
      兩個都壞了兩天，`last_polled_at` 是現在、間隔 24 小時，poller 不會當場去輪而蓋掉它們。
    - 一個綁在 SPY×FAMILY 的 RSS Series：第 1、2、4、5 集十天前入庫（第 3 集是洞），第 5 集另有一個
      寫著 `- 06` 的發佈也被對到這一集（同一集多份）。帳本只是列，媒體庫裡沒有檔案——這一情境看的是
      巡檢寫出的 Issue，不是對帳。
    - 第 7 集有一筆入庫失敗（M5.5 票 10）：第 5 集之後都播過了，巡檢開一件遲到，第 6 集以後說字幕組
      還沒發、第 7 集說入庫失敗並連到那一筆。不用下載停滯：替身 qBittorrent 沒有那一包，poller
      會把它判成被移除。
    """
    now = utcnow()
    anime = await session.scalar(select(Route).where(Route.slug == "anime"))
    movies = await session.scalar(select(Route).where(Route.slug == "movies"))
    assert anime is not None and movies is not None
    for name, url, kind, poll, backfill in (
        (
            "Mikan",
            "https://mikanani.me/RSS/MyBangumi?token=demo",
            FeedKind.MIKAN,
            "",
            "backfill mikan:2353:583: GET https://mikanani.me/RSS/Bangumi?bangumiId=2353"
            "&subgroupid=583: 404 Not Found",
        ),
        (
            "nyaa.si · SPY×FAMILY",
            "https://nyaa.si/?page=rss&q=SPY+FAMILY",
            FeedKind.NYAA,
            "GET https://nyaa.si/?page=rss&q=SPY+FAMILY: connection refused",
            "",
        ),
    ):
        session.add(
            RssFeed(
                name=name,
                url=url,
                kind=kind,
                interval_sec=24 * 60 * 60,
                last_polled_at=now,
                primed_at=now - timedelta(days=30),
                first_round=PrimeMode.ALL,
                poll_error=poll,
                poll_failing_since=now - _FAILING_FOR if poll else None,
                backfill_error=backfill,
                backfill_failing_since=now - _FAILING_FOR if backfill else None,
                tv_route_id=anime.id,
                movie_route_id=movies.id,
            )
        )

    tv = media_id(MediaKind.TV, 120089)
    await read_media(session, factory, tv)
    route = anime
    series = RssSeries(
        key="mikan:2353:583",
        title_raw="[喵萌奶茶屋&LoliHouse] SPY×FAMILY - 01 [WebRip 1080p][简繁内封字幕]",
        mikan_bangumi_id=2353,
        mikan_subgroup_id=583,
        mikan_bangumi_name="SPY×FAMILY",
        mikan_subgroup_name="喵萌奶茶屋&LoliHouse",
        reasons_json=[],
        media_id=tv,
        route_id=route.id,
        confirmed=True,
        bound_by="system",
    )
    session.add(series)
    await session.flush()
    # 它是 Mikan 聚合 feed 帶來的：遲到只看還訂著的作品
    # （`subscriptions.subscribed_media`，M5.5 票 11）。
    mikan = await session.scalar(select(RssFeed).where(RssFeed.kind == FeedKind.MIKAN))
    assert mikan is not None
    session.add(
        RssItem(
            feed_id=mikan.id,
            guid="demo-spy-01",
            title=series.title_raw,
            series_id=series.id,
            status=FeedItemStatus.PASSED,
        )
    )
    folder = f"{route.target_path}/SPY x FAMILY (2022) [tmdbid-120089]/Season 01"
    landed = now - timedelta(days=10)
    for written, episode in ((1, 1), (2, 2), (4, 4), (5, 5), (6, 5)):
        release = (
            f"[喵萌奶茶屋&LoliHouse] SPY×FAMILY - {written:02d} "
            "[WebRip 1080p HEVC-10bit AAC][简繁内封字幕]"
        )
        job_hash = hashlib.sha1(release.encode()).hexdigest()
        session.add(
            Job(
                hash=job_hash,
                name=release,
                source_url="",
                trigger=JobTrigger.RSS,
                trigger_ref=str(series.id),
                media_id=tv,
                route_id=route.id,
                state=JobState.IMPORTED,
                added_at=landed,
            )
        )
        session.add(
            LedgerEntry(
                job_hash=job_hash,
                source_rel_path=f"{release}.mkv",
                source_abs_path=f"/data/torrent/complete/anime/{release}.mkv",
                source_dev="1",
                target_path=f"{folder}/SPY x FAMILY (2022) - S01E{episode:02d} [{written}].mkv",
                target_inode="1",
                media_id=tv,
                season=1,
                episode_start=episode,
                episode_end=episode,
                tags_json={},
                action=PlanAction.IMPORT,
                created_at=landed,
            )
        )
    failed = "[喵萌奶茶屋&LoliHouse] SPY×FAMILY - 07 [WebRip 1080p HEVC-10bit AAC][简繁内封字幕]"
    session.add(
        Job(
            hash=hashlib.sha1(failed.encode()).hexdigest(),
            name=failed,
            source_url="",
            trigger=JobTrigger.RSS,
            trigger_ref=str(series.id),
            media_id=tv,
            route_id=route.id,
            state=JobState.IMPORT_FAILED,
            added_at=landed,
        )
    )
    await session.commit()
    await sweep_once(session)


#: `tracking` 情境停滯的那一包（藥師少女第 5 集）。
_TRACKING_STALLED = "[LoliHouse] Kusuriya no Hitorigoto - 05 [WebRip 1080p HEVC-10bit AAC]"


def _tracking_stalled_torrent() -> TorrentStatus:
    """替身 qBittorrent 上停滯的那一包：`stalledDL`、一小時沒動（過了 `STALL_AFTER`）。"""
    hour_ago = int((datetime.now(UTC) - timedelta(hours=1)).timestamp())
    return TorrentStatus(
        hash=hashlib.sha1(_TRACKING_STALLED.encode()).hexdigest(),
        name=_TRACKING_STALLED,
        state="stalledDL",
        category="berth-anime",
        tags=("berth",),
        progress=0.4,
        completion_on=-1,
        last_activity=hour_ago,
        added_on=hour_ago,
        save_path="",
        content_path="",
        total_size=1,
    )


#: `tracking` 情境的三部：(tmdb id, 中文名, 英文名, 字幕組, 最後一集是幾天前播的, 播到第幾集,
#: 入庫到第幾集)。
_TRACKING_WORKS = (
    (220542, "藥師少女的獨語", "The Apothecary Diaries", "LoliHouse", 4, 5, 4),
    (209867, "葬送的芙莉蓮", "Frieren: Beyond Journey's End", "ANi", 2, 6, 6),
    (90002, "斷了很久的番", "The Long Pause", "Baha", 75, 8, 6),
)


async def _seed_tracking(session: AsyncSession) -> None:
    """追更頁的材料（M5.5 票 12）。

    三部訂閱的作品，每部一條綁好的 RSS Series 掛在同一個 Mikan 聚合 feed 的一筆「略過」上
    （還訂著），每週一集、最後一集照 `_TRACKING_WORKS` 的天數往回算。入庫的集只有帳本列，媒體庫
    裡沒有檔案（這一頁看的是帳本）。藥師少女第 5 集是一筆停滯的下載（計劃說的季集）。最後加一部
    預先綁定、一集都還沒收到的（`_seed_tracking_prebound`）。最後跑一輪 `sweep_once` 開出遲到的
    Issue。
    """
    now = utcnow()
    today = datetime.now().astimezone().date()
    anime = await session.scalar(select(Route).where(Route.slug == "anime"))
    assert anime is not None
    feed = RssFeed(
        name="Mikan",
        url="https://mikanani.me/RSS/MyBangumi?token=demo",
        kind=FeedKind.MIKAN,
        interval_sec=24 * 60 * 60,
        last_polled_at=now,
        primed_at=now - timedelta(days=90),
        first_round=PrimeMode.ALL,
        tv_route_id=anime.id,
    )
    session.add(feed)
    await session.flush()
    for tmdb_id, title, title_en, group, days_ago, episodes, held in _TRACKING_WORKS:
        last = today - timedelta(days=days_ago)
        aired = {number: last - timedelta(weeks=episodes - number) for number in range(1, 13)}
        tv = media_id(MediaKind.TV, tmdb_id)
        session.add(
            Media(
                id=tv,
                tmdb_id=tmdb_id,
                kind=MediaKind.TV,
                title_en=title_en,
                title_original=title_en,
                year=2026,
                folder_name=f"{title_en} (2026)",
                tmdb_snapshot_json=MediaSnapshot(
                    tmdb_id=tmdb_id,
                    kind=MediaKind.TV,
                    title=title,
                    title_en=title_en,
                    title_original=title_en,
                    year=2026,
                    seasons=(
                        SeasonSnapshot(
                            season_number=1,
                            episode_count=12,
                            episodes=tuple(
                                EpisodeSnapshot(
                                    episode_number=number,
                                    # 還沒播的集 TMDB 也有日期；最後一集之後的照每週往後排。
                                    air_date=day if number <= episodes else None,
                                )
                                for number, day in aired.items()
                            ),
                        ),
                    ),
                ).model_dump(mode="json"),
                tmdb_fetched_at=now,
            )
        )
        series = RssSeries(
            key=f"mikan:{tmdb_id}:1",
            title_raw=f"[{group}] {title_en} - 01 [1080p]",
            mikan_subgroup_name=group,
            reasons_json=[],
            media_id=tv,
            route_id=anime.id,
            confirmed=True,
            bound_by="system",
            created_at=now - timedelta(weeks=episodes + 1),
        )
        session.add(series)
        await session.flush()
        session.add(
            RssItem(
                feed_id=feed.id,
                guid=f"demo-tracking-{tmdb_id}",
                title=series.title_raw,
                series_id=series.id,
                status=FeedItemStatus.PASSED,
            )
        )
        for number in range(1, held + 1):
            release = f"[{group}] {title_en} - {number:02d} [1080p]"
            job_hash = hashlib.sha1(release.encode()).hexdigest()
            session.add(
                Job(
                    hash=job_hash,
                    name=release,
                    source_url="",
                    trigger=JobTrigger.RSS,
                    trigger_ref=str(series.id),
                    media_id=tv,
                    route_id=anime.id,
                    state=JobState.IMPORTED,
                    added_at=now - timedelta(weeks=episodes - number),
                )
            )
            session.add(
                LedgerEntry(
                    job_hash=job_hash,
                    source_rel_path=f"{release}.mkv",
                    source_abs_path=f"/data/torrent/complete/anime/{release}.mkv",
                    source_dev="1",
                    target_path=f"{anime.target_path}/{title_en} (2026)/Season 01/{number:02d}.mkv",
                    target_inode="1",
                    media_id=tv,
                    season=1,
                    episode_start=number,
                    episode_end=number,
                    tags_json={},
                    action=PlanAction.IMPORT,
                )
            )
        if tmdb_id == 220542:
            stalled = _tracking_stalled_torrent()
            session.add(
                Job(
                    hash=stalled.hash,
                    name=_TRACKING_STALLED,
                    source_url="",
                    trigger=JobTrigger.RSS,
                    trigger_ref=str(series.id),
                    media_id=tv,
                    route_id=anime.id,
                    state=JobState.STALLED,
                    added_at=now - timedelta(days=days_ago),
                )
            )
            plan = Plan(job_hash=stalled.hash, status=PlanStatus.PENDING_REVIEW)
            session.add(plan)
            await session.flush()
            session.add(
                PlanItem(
                    plan_id=plan.id,
                    rel_path=f"{_TRACKING_STALLED}.mkv",
                    action=PlanAction.IMPORT,
                    media_id=tv,
                    season=1,
                    episode_start=5,
                    episode_end=5,
                    confidence="high",
                )
            )
    await _seed_tracking_prebound(session, anime.id)
    await session.commit()
    await sweep_once(session)


async def _seed_tracking_prebound(session: AsyncSession, route_id: int) -> None:
    """預先綁定、字幕組一集都還沒發的訂閱（M5.5 票 12b）：五天前從作品頁訂了 Sakurato 的 Nyaa 搜尋
    feed（沒有 Item、也沒有 RSS Series），第 3 集三天前播出 → 「要你動手」、晚 3 天、字幕組還沒發。
    第 1、2 集在訂之前播出，不算。"""
    now = utcnow()
    today = datetime.now().astimezone().date()
    tmdb_id, title, title_en = 127532, "我獨自升級", "Solo Leveling"
    tv = media_id(MediaKind.TV, tmdb_id)
    aired = {
        number: today - timedelta(days=3) - timedelta(weeks=3 - number) for number in (1, 2, 3)
    }
    session.add(
        Media(
            id=tv,
            tmdb_id=tmdb_id,
            kind=MediaKind.TV,
            title_en=title_en,
            title_original=title_en,
            year=2026,
            folder_name=f"{title_en} (2026)",
            tmdb_snapshot_json=MediaSnapshot(
                tmdb_id=tmdb_id,
                kind=MediaKind.TV,
                title=title,
                title_en=title_en,
                title_original=title_en,
                year=2026,
                seasons=(
                    SeasonSnapshot(
                        season_number=1,
                        episode_count=12,
                        episodes=tuple(
                            EpisodeSnapshot(episode_number=number, air_date=aired.get(number))
                            for number in range(1, 13)
                        ),
                    ),
                ),
            ).model_dump(mode="json"),
            tmdb_fetched_at=now,
        )
    )
    await session.flush()
    session.add(
        RssFeed(
            name="Nyaa · Solo Leveling · Sakurato",
            url="https://nyaa.si/?page=rss&q=Solo+Leveling+Sakurato",
            kind=FeedKind.NYAA,
            interval_sec=24 * 60 * 60,
            last_polled_at=now,
            primed_at=now - timedelta(days=5),
            first_round=PrimeMode.ALL,
            media_id=tv,
            subgroup="Sakurato",
            tv_route_id=route_id,
            created_at=now - timedelta(days=5),
        )
    )


#: `weekly` 情境的三部作品：一部有季集、一部作品名很長、一部電影。
_WEEKLY_WORKS = (
    (MediaKind.TV, 209867, "葬送的芙莉蓮", "Frieren: Beyond Journey's End"),
    (
        MediaKind.TV,
        90001,
        "不太可能成為一部作品名這麼長的動畫：超長副標題用來驗證版面在窄螢幕上換行而不橫向捲動",
        "The Unreasonably Long Title of a Series That Keeps Going: Subtitle Without Any Spaces"
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    ),
    (MediaKind.MOVIE, 372058, "你的名字。", "Your Name."),
)


async def _seed_weekly(session: AsyncSession) -> None:
    """週報的材料（M4 票 131），最後跑兩次 `compose_weekly`。

    - 三部作品的帳本列（沒有檔案：這一情境看的是週報，不是對帳）：最新一週入庫芙莉蓮
      S01E01–E03、E05 與 S02E01、那部名字很長的 S01E01–E02、一部電影；
      上一週入庫長名字那部的 S01E01–E04。
    - 最新一週的修正：三次核准、兩次 rematch，人解決三件 Issue、系統收掉一件。
    - 產生當下還在等的：兩筆待審核（audit）、四件開著的 Issue（兩件缺集與一件第一批卡住
      是巡檢開的）、一個待綁定的 RSS Series。**上一週先產生**，那時這些都還沒有，
      歷史清單才看得出兩週不同。
    """
    ends_at = week_ending(datetime.now().astimezone(), time(5, 0))
    previous_ends = ends_at - WEEK
    anime = await session.scalar(select(Route).where(Route.slug == "anime"))
    assert anime is not None

    ids: list[str] = []
    for kind, tmdb_id, title, title_en in _WEEKLY_WORKS:
        media = media_id(kind, tmdb_id)
        ids.append(media)
        snapshot = MediaSnapshot(
            tmdb_id=tmdb_id, kind=kind, title=title, title_en=title_en, title_original=title_en
        )
        session.add(
            Media(
                id=media,
                tmdb_id=tmdb_id,
                kind=kind,
                title_en=title_en,
                title_original=title_en,
                folder_name=f"{title_en} [tmdbid-{tmdb_id}]",
                tmdb_snapshot_json=snapshot.model_dump(mode="json"),
            )
        )
    await session.flush()
    frieren, long_named, movie = ids

    counter = 0

    async def landed(media: str, season: int | None, episode: int | None, at: datetime) -> str:
        """一筆入庫完的 Job 與它的一列帳本；回 Job 的 hash。"""
        nonlocal counter
        counter += 1
        job_hash = hashlib.sha1(f"weekly-{counter}".encode()).hexdigest()
        session.add(
            Job(
                hash=job_hash,
                name=f"[Demo] weekly {counter}",
                source_url="",
                trigger=JobTrigger.MANUAL,
                media_id=media,
                route_id=anime.id,
                state=JobState.IMPORTED,
                added_at=at,
            )
        )
        await session.flush()
        session.add(
            LedgerEntry(
                job_hash=job_hash,
                source_rel_path=f"weekly/{counter}.mkv",
                source_abs_path=f"/data/torrent/complete/weekly/{counter}.mkv",
                source_dev="1",
                target_path=f"{anime.target_path}/weekly/{counter}.mkv",
                target_inode=str(counter),
                media_id=media,
                season=season,
                episode_start=episode,
                episode_end=episode,
                tags_json={},
                action=PlanAction.IMPORT,
                created_at=at,
            )
        )
        return job_hash

    # 上一週：長名字那部入庫四集。
    for episode in (1, 2, 3, 4):
        await landed(long_named, 1, episode, previous_ends - timedelta(days=4, hours=episode))
    await session.commit()
    await compose_weekly(session, ends_at=previous_ends, now=previous_ends)

    # 最新一週。
    latest = ends_at - timedelta(days=5)
    hashes = []
    for season, episode in ((1, 1), (1, 2), (1, 3), (1, 5), (2, 1)):
        hashes.append(await landed(frieren, season, episode, latest + timedelta(hours=episode)))
    for episode in (1, 2):
        await landed(long_named, 1, episode, latest + timedelta(days=1, hours=episode))
    await landed(movie, None, None, latest + timedelta(days=2))

    for hours in (30, 31, 32):
        session.add(
            Event(
                job_hash=hashes[0],
                type=EventType.REVIEW_DECIDED.value,
                actor="1",
                payload_json={"decision": PlanStatus.APPROVED.value},
                created_at=latest + timedelta(hours=hours),
            )
        )
    for hours in (40, 41):
        session.add(
            Event(
                job_hash=hashes[0],
                type=EventType.REMATCHED.value,
                actor="1",
                created_at=latest + timedelta(hours=hours),
            )
        )

    resolved = (
        (IssueType.MISSING_FILES, "1"),
        (IssueType.MISSING_FILES, "1"),
        (IssueType.LIBRARY_LINK_MISSING, "1"),
        (IssueType.CLIENT_REMOVED, SYSTEM),
    )
    for number, (issue_type, by) in enumerate(resolved):
        session.add(
            Issue(
                type=issue_type,
                subject=f"weekly-resolved-{number}",
                status=IssueStatus.RESOLVED,
                detected_at=latest,
                resolved_at=latest + timedelta(days=1, hours=number),
                resolved_by=by,
            )
        )
    await session.flush()

    # 產生那一刻還在等的。
    for number, open_type in enumerate(
        (
            IssueType.SERIES_EPISODES_MISSING,
            IssueType.SERIES_EPISODES_MISSING,
            IssueType.FIRST_BATCH_STUCK,
            IssueType.ORPHAN_COMPLETE,
        )
    ):
        session.add(
            Issue(
                type=open_type,
                subject=f"weekly-open-{number}",
                status=IssueStatus.OPEN,
                detected_at=ends_at - timedelta(hours=number + 1),
            )
        )
    for number in (1, 2):
        session.add(
            LedgerEntry(
                job_hash=hashes[number],
                source_rel_path=f"weekly/audit-{number}.mkv",
                source_abs_path=f"/data/torrent/complete/weekly/audit-{number}.mkv",
                source_dev="1",
                target_path=f"{anime.target_path}/weekly/audit-{number}.mkv",
                target_inode=f"9{number}",
                media_id=frieren,
                season=1,
                episode_start=number,
                episode_end=number,
                tags_json={},
                action=PlanAction.IMPORT,
                audit=True,
                # 在這一週之外：待審核算在「還在等」，不算入庫。
                created_at=latest - timedelta(days=20),
            )
        )
    session.add(
        RssSeries(
            key="title:weekly-demo:group",
            title_raw="[Demo] Unbound Series - 01 [1080p]",
            media_id=None,
            route_id=None,
        )
    )
    await session.commit()
    await compose_weekly(session, ends_at=ends_at, now=ends_at)


async def _seed_legacy_feed(session: AsyncSession) -> None:
    """票 105 之前加的聚合 feed：劇集那一格空著，電影那一格是唯一的那一條（migration 補的）。"""
    movies = await session.scalar(
        select(Route.id).where(Route.collection_type == CollectionType.MOVIES)
    )
    session.add(
        RssFeed(
            name="mikanani.me",
            url=RSS_FEED_URL,
            kind=FeedKind.MIKAN,
            primed_at=utcnow(),
            first_round=PrimeMode.ALL,
            movie_route_id=movies,
        )
    )
    await session.commit()


async def _seed_issues(session: AsyncSession, paths: PathSettings) -> None:
    """一包真的入庫完的檔案，其中一個媒體庫檔案被刪掉了（M2 票 05）。

    **每一個檔案都是真的**：來源真的寫在 complete 底下，媒體庫那一份真的是 `os.link` 出來的
    硬鏈接，帳本記的 inode 是真的量到的。所以「立刻對帳」真的比得出差異，而「重新鏈接」真的
    把檔案接回來——畫面上那幾個數字沒有一個是寫死的。

    刪掉的是第二集：留著前後兩集才看得出對帳只挑出那一個，而不是把整包都報成失蹤。
    """
    route = await session.scalar(select(Route).where(Route.slug == "anime"))
    assert route is not None
    show = "SPY x FAMILY (2022) [tmdbid-120089]"
    source_dir = Path(f"{paths.complete_root}/anime/{show}")
    target_dir = Path(f"{route.target_path}/{show}/Season 01")
    source_dir.mkdir(parents=True, exist_ok=True)
    target_dir.mkdir(parents=True, exist_ok=True)

    session.add(
        Media(
            id=media_id(MediaKind.TV, 120089),
            tmdb_id=120089,
            kind=MediaKind.TV,
            title_en="SPY x FAMILY",
            title_original="SPY×FAMILY",
            folder_name=show,
        )
    )
    # 先落地：`jobs.media_id` 是外鍵，同一個 flush 裡的順序不保證。
    await session.flush()
    session.add(
        Job(
            hash=ISSUES_HASH,
            name="[ANi] SPY×FAMILY - 01~03 [1080P][WEB-DL][AAC AVC][CHT]",
            source_url="",
            trigger=JobTrigger.MANUAL,
            media_id=media_id(MediaKind.TV, 120089),
            route_id=route.id,
            state=JobState.IMPORTED,
            save_path=str(source_dir.parent).replace("\\", "/"),
            content_path=str(source_dir).replace("\\", "/"),
            # 入庫過的一包一定下載完成過（poller 在那一站寫下它）；重新入庫問的就是這一格。
            completed_at=datetime.now(UTC),
            imported_at=datetime.now(UTC),
        )
    )
    await session.flush()

    for episode in (1, 2, 3):
        name = f"SPY x FAMILY (2022) - S01E{episode:02d} [1080p][CHT][ANi].mkv"
        source = source_dir / f"[ANi] SPY×FAMILY - {episode:02d}.mkv"
        target = target_dir / name
        source.write_bytes(f"episode {episode}".encode())
        target.unlink(missing_ok=True)
        os.link(source, target)
        facts = target.stat()
        session.add(
            LedgerEntry(
                job_hash=ISSUES_HASH,
                source_rel_path=f"{show}/{source.name}",
                source_abs_path=str(source).replace("\\", "/"),
                source_dev=str(facts.st_dev),
                target_path=str(target).replace("\\", "/"),
                target_inode=str(facts.st_ino),
                media_id=media_id(MediaKind.TV, 120089),
                season=1,
                episode_start=episode,
                action=PlanAction.IMPORT,
            )
        )
    await session.commit()

    # **在 Jellyfin 裡刪掉第二集**（brief §9.5）：帳本上還有它，磁碟上沒有了。
    (target_dir / "SPY x FAMILY (2022) - S01E02 [1080p][CHT][ANi].mkv").unlink()

    # 票 09 的另外三種破壞，都在同一包旁邊，好讓一輪對帳在一頁上攤出每一種按鈕：
    # - 第三集被「複製品」取代了（大小一樣）：`inode_mismatch`，按「以硬鏈接取代」。
    third = target_dir / "SPY x FAMILY (2022) - S01E03 [1080p][CHT][ANi].mkv"
    data = third.read_bytes()
    third.unlink()
    third.write_bytes(data)
    # - qBittorrent 刪了 torrent、檔案留在 complete：`orphan_complete`，按「刪除這個目錄」。
    orphan = Path(f"{paths.complete_root}/anime/[Old] Forgotten Batch")
    orphan.mkdir(parents=True, exist_ok=True)
    (orphan / "Forgotten - 01.mkv").write_bytes(b"left behind")
    # - 有人手動放進媒體庫的檔案：`unmanaged_library_file`，只列出、沒有會刪的按鈕。
    stray = Path(f"{route.target_path}/Hand Placed (2020)/Hand Placed (2020).mkv")
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(b"put here by hand")


async def _seed_jellyfin_mismatch(session: AsyncSession, scenario: Scenario) -> None:
    """Jellyfin 回驗不符（M3 票 17）：第一集反查過了，Jellyfin 卻把它認成 `S01E01-E02`。

    兩份涵蓋範圍不同的正片被併成一集就是這個樣子（brief §7.8、§20.9）。帳本那一列帶著 item id，
    所以「立刻對帳」的 Jellyfin 那一方會比到它、開出一件 `jellyfin_item_mismatch`——比對與寫下
    都是產品自己的，這裡只擺 Jellyfin「認成了什麼」。
    """
    first = await session.scalar(
        select(LedgerEntry).where(
            LedgerEntry.job_hash == ISSUES_HASH, LedgerEntry.episode_start == 1
        )
    )
    assert first is not None
    first.jellyfin_item_id = "demo-mismatch-episode"
    first.jellyfin_series_id = "demo-mismatch-series"
    await session.commit()
    folder = str(PurePosixPath(first.target_path).parent.parent)
    scenario.jellyfin.items_ = [
        *scenario.jellyfin.items_,
        JellyfinItem(
            id="demo-mismatch-series",
            type=ITEM_SERIES,
            name="SPY x FAMILY",
            path=folder,
            tmdb_id="120089",
        ),
        JellyfinItem(
            id="demo-mismatch-episode",
            type=ITEM_EPISODE,
            name="Operation Strix",
            path=first.target_path,
            tmdb_id="",
            sources=(JellyfinSource(path=first.target_path, name="S01E01 [1080p][CHT][ANi]"),),
            series_id="demo-mismatch-series",
            season=1,
            episode_start=1,
            episode_end=2,
        ),
    ]


#: `issues` 情境裡壞掉的三筆下載（M2 票 09c）：hash → (名字, qBittorrent 報的 state)。
#: state 是空字串的那一筆不在 qBittorrent 上（`client_removed`）。
PIPELINE_BROKEN = {
    "9a514e1f6172839405b6c7d8e9f0a1b2c3d4e5f6": ("[ANi] SPY×FAMILY - 04 [1080P]", "missingFiles"),
    "ab625f207283940516c7d8e9f0a1b2c3d4e5f607": ("[ANi] SPY×FAMILY - 05 [1080P]", "error"),
    "bc73602183940516a7d8e9f0a1b2c3d4e5f60718": ("[ANi] SPY×FAMILY - 06 [1080P]", ""),
}


def _pipeline_torrent(info_hash: str, state: str) -> TorrentStatus:
    name = PIPELINE_BROKEN[info_hash][0]
    now = int(datetime.now(UTC).timestamp())
    return TorrentStatus(
        hash=info_hash,
        name=name,
        state=state,
        category="berth-anime",
        tags=("berth",),
        progress=0.4,
        completion_on=-1,
        last_activity=now,
        added_on=now,
        save_path="/data/torrent/complete/anime",
        content_path=f"/data/torrent/complete/anime/{name}",
        total_size=1_400_000_000,
    )


async def _seed_pipeline_issues(
    session: AsyncSession, scenario: Scenario, factory: FakeClientFactory
) -> None:
    """管線那三種與健康檢查那兩種之一（M2 票 09c），都由產品自己的迴圈偵測：

    - 三筆下載到一半的 Job，qBittorrent 替身說一筆 `missingFiles`、一筆 `error`、一筆已經不在。
      啟動之後 `qbit_poller` 的第一輪就把它們寫成三件 Issue，按鈕照 Job 的狀態給。
    - Anime 媒體庫掛上 TVDB 的 metadata fetcher，然後照 `health_checker` 那一步量一次。

    磁碟空間那一種不預先造：這台機器剩多少不是演練決定的。到設定的 qBittorrent 那一頁
    把門檻調到比它大，`/issues` 當場就多一件（改了立刻重量）。
    """
    route = await session.scalar(select(Route).where(Route.slug == "anime"))
    assert route is not None
    for info_hash, (name, state) in PIPELINE_BROKEN.items():
        session.add(
            Job(
                hash=info_hash,
                name=name,
                source_url=f"magnet:?xt=urn:btih:{info_hash}",
                trigger=JobTrigger.MANUAL,
                media_id=media_id(MediaKind.TV, 120089),
                route_id=route.id,
                state=JobState.DOWNLOADING,
            )
        )
        await session.flush()
        session.add(JobFile(job_hash=info_hash, rel_path=f"{name}/{name}.mkv", size=1_400_000_000))
        if state:
            scenario.qbittorrent.torrents = (
                *scenario.qbittorrent.torrents,
                _pipeline_torrent(info_hash, state),
            )
    await session.commit()

    scenario.jellyfin.libraries_ = [
        replace(
            row,
            type_options=(
                TypeOption(
                    type="Series",
                    metadata_fetchers=("TheMovieDb", "TheTVDB"),
                    image_fetchers=("TheMovieDb",),
                ),
            ),
        )
        if row.name == "Anime"
        else row
        for row in scenario.jellyfin.libraries_
    ]
    await watch_conditions(session, factory)


#: `issues` 情境裡那一筆無主 torrent（M2 票 10）：掛著 Anime 的 category，Berth 沒有它的 Job。
STRAY_HASH = "cd84713294051627b8e9f0a1b2c3d4e5f6071829"

#: 替身 TMDB 搜尋 SPY×FAMILY 時回的那一筆。
SPY_ENTRY = TmdbEntry(
    tmdb_id=120089,
    kind=MediaKind.TV,
    title="SPY x FAMILY",
    original_title="SPY×FAMILY",
    year=2022,
    poster_path="",
)


async def _seed_claims(session: AsyncSession, scenario: Scenario, paths: PathSettings) -> None:
    """認領類三顆的材料（M2 票 10）。與 `_seed_issues` 同一包、同一個作品。

    - 第四集：來源在 complete、媒體庫那一份是真的硬鏈接、名字照命名模板寫的，**帳本上沒有它**
      ——`unmanaged_library_file`，按「認領進帳本」真的長回一列（`Hand Placed` 那一件配不上，
      按下去說出為什麼）。
    - qBittorrent 上一筆掛著 Anime category、沒有 Job 的 torrent：`unknown_torrent`，按「認領並
      建立下載」選 SPY×FAMILY，下載列表多一筆。
    - complete 裡那個 `[Old] Forgotten Batch`（`_seed_issues` 造的）按「重新入庫」選作品，
      下載列表多一筆 `重新入庫` 的 Job，規劃器接手。
    """
    route = await session.scalar(select(Route).where(Route.slug == "anime"))
    assert route is not None
    show = "SPY x FAMILY (2022) [tmdbid-120089]"
    source = Path(f"{paths.complete_root}/anime/{show}/[ANi] SPY×FAMILY - 04.mkv")
    source.write_bytes(b"episode 4")
    target = Path(
        f"{route.target_path}/{show}/Season 01/SPY x FAMILY (2022) - S01E04 [1080p][CHT][ANi].mkv"
    )
    target.unlink(missing_ok=True)
    os.link(source, target)
    now = int(datetime.now(UTC).timestamp())
    scenario.qbittorrent.torrents = (
        *scenario.qbittorrent.torrents,
        TorrentStatus(
            hash=STRAY_HASH,
            name="[Sub] SPY×FAMILY - 07 [1080P]",
            state="stalledUP",
            category=route.category,
            tags=("berth",),
            progress=1.0,
            completion_on=now,
            last_activity=now,
            added_on=now,
            save_path=f"{paths.complete_root}/anime",
            content_path=f"{paths.complete_root}/anime/[Sub] SPY×FAMILY - 07 [1080P]",
            total_size=1_400_000_000,
        ),
    )


async def _seed_review(session: AsyncSession, paths: PathSettings) -> None:
    """兩個 medium 自動入庫、等人確認的檔案（M2 票 06）。接在 `_seed_issues` 後面，作品是同一部。

    **每一個檔案都是真的**，與 `_seed_issues` 同一個理由：撤銷要真的把媒體庫裡那個硬鏈接拆掉，
    畫面上說「撤銷了」而磁碟上還在，是這一票最糟的結果。Plan 也是真的一份（`applied`、兩列
    medium 掛 audit），撤銷之後它回 `pending_review`、Job 回 `review`，下載列表看得到。
    """
    route = await session.scalar(select(Route).where(Route.slug == "anime"))
    assert route is not None
    show = "SPY x FAMILY (2022) [tmdbid-120089]"
    release = "[ANi] SPY×FAMILY - 26-27 [1080P][WEB-DL][AAC AVC][CHT]"
    source_dir = Path(f"{paths.complete_root}/anime/{release}")
    target_dir = Path(f"{route.target_path}/{show}/Season 02")
    source_dir.mkdir(parents=True, exist_ok=True)
    target_dir.mkdir(parents=True, exist_ok=True)
    tv = media_id(MediaKind.TV, 120089)
    # 給作品一份快照：沒有它的話 Media 詳情整頁只剩「沒有 TMDB 憑證」，看不到 `user` 那一句
    # 「等管理員審核」（這個情境沒有 TMDB 憑證，而新鮮的快照不會去問 TMDB）。
    spy = await session.get(Media, tv)
    assert spy is not None
    aired = datetime(2022, 4, 9, tzinfo=UTC).date()
    spy.year = 2022
    spy.tmdb_snapshot_json = MediaSnapshot(
        tmdb_id=120089,
        kind=MediaKind.TV,
        title="SPY×FAMILY 間諜家家酒",
        title_en="SPY x FAMILY",
        title_original="SPY×FAMILY",
        year=2022,
        seasons=tuple(
            SeasonSnapshot(
                season_number=number,
                name=f"Season {number}",
                episode_count=count,
                air_date=aired,
                episodes=tuple(
                    EpisodeSnapshot(episode_number=episode, air_date=aired)
                    for episode in range(1, count + 1)
                ),
            )
            for number, count in ((1, 25), (2, 12))
        ),
    ).model_dump(mode="json")
    spy.tmdb_fetched_at = datetime.now(UTC)

    session.add(
        Job(
            hash=REVIEW_HASH,
            name=release,
            source_url="",
            trigger=JobTrigger.MANUAL,
            media_id=tv,
            route_id=route.id,
            state=JobState.IMPORTED,
            save_path=str(source_dir.parent).replace("\\", "/"),
            content_path=str(source_dir).replace("\\", "/"),
            # 入庫過的一包一定下載完成過（poller 在那一站寫下它）；重新入庫問的就是這一格。
            completed_at=datetime.now(UTC),
            imported_at=datetime.now(UTC),
        )
    )
    await session.flush()
    plan = Plan(
        job_hash=REVIEW_HASH,
        status=PlanStatus.APPLIED,
        summary_json=PlanSummary(files=2, medium=2, actions={"import": 2}).model_dump(mode="json"),
    )
    session.add(plan)
    await session.flush()

    for absolute, episode in ((26, 1), (27, 2)):
        source = source_dir / f"[ANi] SPY×FAMILY - {absolute}.mkv"
        target = target_dir / f"SPY x FAMILY (2022) - S02E{episode:02d} [1080p][CHT][ANi].mkv"
        source.write_bytes(f"absolute {absolute}".encode())
        target.unlink(missing_ok=True)
        os.link(source, target)
        facts = target.stat()
        item = PlanItem(
            plan_id=plan.id,
            rel_path=f"{release}/{source.name}",
            action=PlanAction.IMPORT,
            media_id=tv,
            season=2,
            episode_start=episode,
            target_path=f"{show}/Season 02/{target.name}",
            confidence=Confidence.MEDIUM,
            reasons_json=[
                why(
                    ReasonCode.ABSOLUTE_CUMULATIVE,
                    number=absolute,
                    episode=episode_label(2, episode),
                ).model_dump(mode="json")
            ],
            audit=True,
            applied_at=datetime.now(UTC),
        )
        session.add(item)
        await session.flush()
        session.add(
            LedgerEntry(
                job_hash=REVIEW_HASH,
                source_rel_path=f"{release}/{source.name}",
                source_abs_path=str(source).replace("\\", "/"),
                source_dev=str(facts.st_dev),
                target_path=str(target).replace("\\", "/"),
                target_inode=str(facts.st_ino),
                media_id=tv,
                season=2,
                episode_start=episode,
                plan_item_id=item.id,
                action=PlanAction.IMPORT,
                audit=True,
            )
        )
    await session.commit()
    await _seed_held_plan(session, route, source_dir.parent)
    await _seed_twin(session, route, source_dir.parent)


async def _seed_held_plan(session: AsyncSession, route: Route, save_path: Path) -> None:
    """一筆下載完成、還沒規劃的 SPY×FAMILY `- 05`（M2 票 07）。

    **只放檔案與 `completed`，Plan 由產品自己的規劃器算**：伺服器起來之後 `planner_runner` 第一輪
    就掃到它。`- 05` 只寫了集號、沒超過第一季的 25 集，讀得成 S01E05，也讀得成後面某季重新從
    01 數的第 5 集——所以是 low，整份停在 review，提案 S01E05。同名的外掛字幕跟著影片走，字型略過。
    在 `/review` 改那一列的季集、看路徑當場換掉，再核准，檔案真的硬鏈接進媒體庫。
    """
    release = "[ANi] SPY×FAMILY - 05 [1080P][WEB-DL][AAC AVC][CHT]"
    folder = save_path / release
    (folder / "fonts").mkdir(parents=True, exist_ok=True)
    files = (f"{release}.mkv", f"{release}.cht.ass", "fonts/SourceHanSans.ttf")
    for name in files:
        (folder / name).write_bytes(name.encode())
    session.add(
        Job(
            hash=HELD_HASH,
            name=release,
            source_url="",
            trigger=JobTrigger.MANUAL,
            media_id=media_id(MediaKind.TV, 120089),
            route_id=route.id,
            state=JobState.COMPLETED,
            save_path=str(save_path).replace("\\", "/"),
            content_path=str(folder).replace("\\", "/"),
            progress=1.0,
            completed_at=datetime.now(UTC),
        )
    )
    session.add_all(
        [
            JobFile(job_hash=HELD_HASH, rel_path=f"{release}/{name}", size=len(name), priority=1)
            for name in files
        ]
    )
    await session.commit()


async def _seed_twin(session: AsyncSession, route: Route, save_path: Path) -> None:
    """一筆下載完成、還沒規劃的 S01E03 + OVA（M2 票 08）。**Plan 由產品自己的規劃器算**。

    媒體庫裡先放一份 S01E03：路徑與 Tags 用**解析器自己算的那一份**（對這個發佈名跑一次
    `berth.parser.plan`），來源是另一個資料夾裡的另一個檔案——所以規劃器比帳本時它是同一集、
    同一組 Tags 的重複，自動模式略過，佇列上一列 `duplicate`（取代 / 保留兩者 / 跳過）。
    OVA 2 是字幕組自己編號的特典，對不到任何一集，留在原位，佇列上一列 `unmatched`。
    兩個鏈接與來源都是真的：取代真的換掉媒體庫裡那個名字，指派真的建一條硬鏈接。
    """
    release = "[Group] SPY×FAMILY S01E03 + OVA [1080p][CHT]"
    names = ("[Group] SPY×FAMILY S01E03 [1080p][CHT].mkv", "[Group] SPY×FAMILY OVA 2 [1080p].mkv")
    folder = save_path / release
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(f"new {name}".encode())

    tv = media_id(MediaKind.TV, 120089)
    spy = await session.get(Media, tv)
    assert spy is not None
    snapshot = spy.stored_snapshot()
    assert snapshot is not None
    entries = tuple(FileEntry(rel_path=name, size=1_000_000_000) for name in names)
    context = ParseContext(media=snapshot)
    third = next(item for item in decide(release, entries, context) if item.episode_start == 3)
    old = save_path / "[Old] SPY×FAMILY S01E03" / names[0]
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_bytes(b"old copy of S01E03")
    target = Path(route.target_path) / third.target_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    os.link(old, target)
    facts = target.stat()
    session.add(
        LedgerEntry(
            job_hash=None,
            source_rel_path=f"{old.parent.name}/{old.name}",
            source_abs_path=str(old).replace("\\", "/"),
            source_dev=str(facts.st_dev),
            target_path=str(target).replace("\\", "/"),
            target_inode=str(facts.st_ino),
            media_id=tv,
            season=1,
            episode_start=3,
            tags_json=third.tags.model_dump(mode="json"),
            action=PlanAction.IMPORT,
        )
    )
    session.add(
        Job(
            hash=TWIN_HASH,
            name=release,
            source_url="",
            trigger=JobTrigger.MANUAL,
            media_id=tv,
            route_id=route.id,
            state=JobState.COMPLETED,
            save_path=str(save_path).replace("\\", "/"),
            content_path=str(folder).replace("\\", "/"),
            progress=1.0,
            completed_at=datetime.now(UTC),
        )
    )
    session.add_all(
        [
            JobFile(job_hash=TWIN_HASH, rel_path=f"{release}/{name}", size=len(name), priority=1)
            for name in names
        ]
    )
    await session.commit()


async def _seed_route_settings(
    session: AsyncSession, scenario: Scenario, paths: PathSettings
) -> None:
    """Route 設定頁的三種樣子（票 14）。第一輪健康檢查之後才改，精靈那三條 Route 維持綠燈。

    - TV 在 Jellyfin 上多掛一顆碟，目錄真的在、與 library 同一個檔案系統：新增第二條 Route 會全綠。
    - Movies 多一條沒掛進 Berth 的路徑（目錄不存在）：在那裡建 Route，`library_path` 會紅、
      維持停用。Movies 那條既有 Route 下一次重新檢查也會紅——那是事實：Jellyfin 回報的路徑
      Berth 看不到。
    - TV 那條 Route 有一筆已經入庫的下載：刪除鍵換成「刪不得」與出路。
    """
    disk = f"{paths.library_root}-disk2/tv"
    Path(disk).mkdir(parents=True, exist_ok=True)
    unmounted = f"{paths.library_root}-unmounted/movies"
    extra = {"TV": disk, "Movies": unmounted}
    scenario.jellyfin.libraries_ = [
        replace(library, locations=(*library.locations, extra[library.name]))
        if library.name in extra
        else library
        for library in scenario.jellyfin.libraries_
    ]
    tv = await session.scalar(select(Route).where(Route.slug == "tv"))
    if tv is None:
        raise RuntimeError("the moored scenario should have built a tv route")
    # 已經入庫：poller 不會去碰一筆終態的 Job，畫面上只剩「有東西指著這條 Route」這件事。
    session.add(
        Job(
            hash="5" * 40,
            name="The.Bear.S03.1080p.WEB-DL",
            trigger=JobTrigger.MANUAL,
            route_id=tv.id,
            state=JobState.IMPORTED,
        )
    )
    await session.commit()


#: `library` 情境擺在 Jellyfin 上的作品：`(媒體庫 slug, 名稱, 年份, TMDB id)`。TMDB id 是 0 的沒有
#: provider id——牆上照樣有它，只是連不到 Berth 的詳情頁。
LIBRARY_TITLES: tuple[tuple[str, str, int, int], ...] = (
    ("tv", "The Bear", 2022, 136315),
    ("tv", "Slow Horses", 2022, 95480),
    ("tv", "Breaking Bad", 2008, 1396),
    ("tv", "Game of Thrones", 2011, 1399),
    ("tv", "Shōgun", 2024, 126308),
    ("tv", "The Office", 2005, 2316),
    ("tv", "Home Videos 2019", 2019, 0),
    ("movies", "Oppenheimer", 2023, 872585),
    ("anime", "SPY×FAMILY", 2022, 120089),
)

#: 電影媒體庫多擺這麼多部沒有 TMDB id 的片，牆才翻得到第二頁（一頁 100 部）。
FILLER_FILMS = 130

#: 類型與排序用的值（M1.5 票 06）：換排序、篩類型或年份看得出差別。`War & Politics` 帶 `&`，
#: 網址編碼走一遍。沒列的（Home Videos 2019）沒有類型、沒有評分，排序時落在升冪最前。
DEMO_METADATA: dict[str, ItemMetadata] = {
    "The Bear": ItemMetadata(("Comedy", "Drama"), {"CommunityRating": 8.2}),
    "Slow Horses": ItemMetadata(("Drama", "Thriller"), {"CommunityRating": 8.1}),
    "Breaking Bad": ItemMetadata(("Crime", "Drama"), {"CommunityRating": 8.9}),
    "Game of Thrones": ItemMetadata(("Drama", "Fantasy"), {"CommunityRating": 8.5}),
    "Shōgun": ItemMetadata(("Drama", "War & Politics"), {"CommunityRating": 8.6}),
    "The Office": ItemMetadata(("Comedy",), {"CommunityRating": 8.6}),
    "Oppenheimer": ItemMetadata(
        ("Drama", "History"), {"CommunityRating": 8.1, "CriticRating": 93, "Runtime": 180}
    ),
    "SPY×FAMILY": ItemMetadata(("Animation", "Comedy"), {"CommunityRating": 8.6}),
}


def filler_metadata(index: int) -> ItemMetadata:
    """填充片輪流是 Drama 與 Documentary，評分與片長照編號變，排序之後不是名稱順序。"""
    return ItemMetadata(
        ("Documentary",) if index % 3 == 0 else ("Drama",),
        {"CommunityRating": 5 + (index * 7 % 40) / 10, "Runtime": 80 + index * 13 % 50},
    )


#: 替身 Jellyfin 上沒有 Primary 圖的作品：牆上印「無海報」（M1.5 票 04）。
NO_POSTER = frozenset({"Home Videos 2019"})
#: DTO 帶著 tag、圖卻不見了（掃描之後被刪）：代理回 404，卡片在瀏覽器裡換成佔位。
LOST_POSTER = frozenset({"Harbour Film 007"})

#: 每部劇在替身 Jellyfin 上擺幾集（M1.5 票 05）：劇集的「剩幾集沒看」由它們算出來。
DEMO_EPISODES = 6

#: 不只一季的劇（M1.5 票 08，Media 詳情的季切換）：季號 → 集數，其餘的劇只有第 1 季六集。The Office
#: 多一季與 Specials（S00 排在最後、不算進「看過前幾集」）。
DEMO_SEASONS: dict[str, dict[int, int]] = {"The Office": {1: DEMO_EPISODES, 2: 4, 0: 1}}

#: 集有自己劇照（`Primary`）的劇（M1.5 票 08）：選季選集的橫卡畫得出劇照；其餘的劇印「無圖」。
DEMO_STILLS = frozenset({"The Bear"})

#: 誰看過什麼（M1.5 票 05），四張表各是一種紀錄。這一張是劇集看過的集數（從第一集起）；
#: 下面三張是看過的電影、看到一半的電影與看到一半的集。
#: - `deckhand`：The Bear 看到第三集、第四集看到 18%；Breaking Bad 看完；Slow Horses、Shōgun 各看
#:   一集；Game of Thrones 兩集；The Office 四集；Oppenheimer 看到 42%；Harbour Film 002 看到 65%；
#:   Harbour Film 001 看過。
#: - `skipper`：Slow Horses 看完、The Bear 看過第一集。`bosun` 什麼都沒看過。
#: 繼續觀看與下一集（票 07）由它們算出來：`deckhand` 的下一集是四部劇：The Bear 不在（第四集看到
#: 一半，只在繼續觀看）、Breaking Bad 看完了。窄版收起時看得到「全部 4 項」。
DEMO_WATCHED: dict[str, dict[str, int]] = {
    "deckhand": {
        "The Bear": 3,
        "Breaking Bad": DEMO_EPISODES,
        "Slow Horses": 1,
        "Game of Thrones": 2,
        "Shōgun": 1,
        "The Office": 4,
    },
    "skipper": {"Slow Horses": DEMO_EPISODES, "The Bear": 1},
}
DEMO_FILMS_WATCHED: dict[str, set[str]] = {"deckhand": {"Harbour Film 001"}}
DEMO_UNDER_WAY: dict[str, dict[str, float]] = {
    "deckhand": {"Harbour Film 002": 65.0, "Oppenheimer": 42.0}
}
DEMO_EPISODES_UNDER_WAY: dict[str, dict[tuple[str, int], float]] = {
    "deckhand": {("The Bear", 4): 18.0}
}
#: 橫卡的圖（票 07）：劇有 Backdrop、其中幾部另有 Thumb，集借劇的；Oppenheimer 有自己的 Thumb。
#: 沒列的（Home Videos 2019、填充片）沒有橫圖，卡片印「無圖」。
DEMO_THUMBS = frozenset({"The Bear", "Shōgun", "Oppenheimer"})
DEMO_BACKDROPS = frozenset(
    {"The Bear", "Slow Horses", "Breaking Bad", "Game of Thrones", "Shōgun", "The Office"}
)


def _demo_tag(item_id: str, image_type: str) -> str:
    """替身的 `ImageTags`：32 個十六進位字元，換圖時才會變（這裡永遠不換）。"""
    return hashlib.md5(f"{item_id}/{image_type}".encode(), usedforsecurity=False).hexdigest()


def demo_wide(name: str, image_type: str) -> JellyfinImage:
    """一張 16:9 的 SVG：與同名海報同一個色相，Thumb 亮、Backdrop 暗，看得出取的是哪一種。"""
    digest = hashlib.md5(name.encode(), usedforsecurity=False).digest()
    hue = digest[0] * 360 // 256
    light = 42 if image_type == "Thumb" else 24
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="342" height="192" viewBox="0 0 342 192">'
        f'<rect width="342" height="192" fill="hsl({hue} 45% {light}%)"/>'
        f'<rect y="140" width="342" height="8" fill="hsl({hue} 60% 62%)"/>'
        '<text x="20" y="176" font-family="ui-monospace, monospace" font-size="18" '
        f'font-weight="700" fill="#f4f1e8">{escape(name)} · {image_type}</text></svg>'
    )
    return JellyfinImage(content=svg.encode(), content_type="image/svg+xml")


def demo_still(series: str, code: str) -> JellyfinImage:
    """一張 16:9 的集劇照：與劇同一個色相、每一集換亮度，看得出每一格是自己的圖。"""
    digest = hashlib.md5(series.encode(), usedforsecurity=False).digest()
    hue = digest[0] * 360 // 256
    light = 28 + int(hashlib.md5(code.encode(), usedforsecurity=False).digest()[0]) % 24
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="342" height="192" viewBox="0 0 342 192">'
        f'<rect width="342" height="192" fill="hsl({hue} 35% {light}%)"/>'
        f'<circle cx="270" cy="70" r="44" fill="hsl({hue} 55% {light + 20}%)"/>'
        '<text x="20" y="176" font-family="ui-monospace, monospace" font-size="18" '
        f'font-weight="700" fill="#f4f1e8">{escape(series)} {escape(code)}</text></svg>'
    )
    return JellyfinImage(content=svg.encode(), content_type="image/svg+xml")


def demo_poster(name: str) -> JellyfinImage:
    """一張 2:3 的 SVG 海報：底色由名稱導出，名稱一個詞一行。

    真的 Jellyfin 回的是 WebP（研究 §6）；替身只要瀏覽器畫得出來。
    """
    digest = hashlib.md5(name.encode(), usedforsecurity=False).digest()
    hue = digest[0] * 360 // 256
    words = name.split() or [name]
    lines = "".join(
        f'<tspan x="24" dy="{0 if index == 0 else 40}">{escape(word)}</tspan>'
        for index, word in enumerate(words)
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="342" height="513" viewBox="0 0 342 513">'
        f'<rect width="342" height="513" fill="hsl({hue} 45% 32%)"/>'
        f'<rect y="360" width="342" height="12" fill="hsl({hue} 60% 62%)"/>'
        '<text y="400" font-family="ui-monospace, monospace" font-size="32" font-weight="700" '
        f'fill="#f4f1e8">{lines}</text></svg>'
    )
    return JellyfinImage(content=svg.encode(), content_type="image/svg+xml")


async def _seed_library(session: AsyncSession, scenario: Scenario, paths: PathSettings) -> None:
    """媒體庫頁的樣子（M1.5 票 03）。Jellyfin 那一端與 Berth 那一端各擺一份，彼此對得上：

    - **TV**：七部 Jellyfin 作品。The Bear 是 Berth 入庫的（S01 八集，計劃裡另有一個對不到的檔案）；
      Slow Horses 在 Jellyfin 裡、Berth 又送了一包停在待審；Severance 還在下載，Jellyfin 裡沒有它。
    - **Movies**：Oppenheimer 兩個版本；Moana 2 入庫失敗、Jellyfin 裡沒有；另有 130 部填充片
      撐出第二頁。
    - **Anime**（`deckhand` 看不到）：SPY×FAMILY 入庫了一集；葬送的芙莉蓮停在待審、Jellyfin 裡沒有。
    - **觀看狀態**（M1.5 票 05）：每部劇 `DEMO_EPISODES` 集，誰看過什麼見 `DEMO_WATCHED`。
    - **類型與評分**（M1.5 票 06）：`DEMO_METADATA` 與 `filler_metadata`。
    - **季與劇照**（M1.5 票 08）：The Office 有兩季與 Specials（`DEMO_SEASONS`），The Bear 的集有
      劇照（`DEMO_STILLS`）。
    """
    routes = {row.slug: row for row in await session.scalars(select(Route))}
    root = paths.library_root
    items: list[JellyfinItem] = []
    for slug, name, year, tmdb_id in LIBRARY_TITLES:
        folder = f"{root}/{slug}/{name} ({year})" + (f" [tmdbid-{tmdb_id}]" if tmdb_id else "")
        items.append(
            JellyfinItem(
                id=_scanned_id(folder),
                type=ITEM_MOVIE if slug == "movies" else ITEM_SERIES,
                name=name,
                path=folder,
                tmdb_id=str(tmdb_id) if tmdb_id else "",
                year=year,
            )
        )
    for index in range(1, FILLER_FILMS + 1):
        folder = f"{root}/movies/Harbour Film {index:03d} (2020)"
        items.append(
            JellyfinItem(
                id=_scanned_id(folder),
                type=ITEM_MOVIE,
                name=f"Harbour Film {index:03d}",
                path=folder,
                tmdb_id="",
                year=2020,
            )
        )
        scenario.jellyfin.metadata[items[-1].id] = filler_metadata(index)
    for item in items:
        if item.name in DEMO_METADATA:
            scenario.jellyfin.metadata[item.id] = DEMO_METADATA[item.name]
    for index, item in enumerate(items):
        thumb = _demo_tag(item.id, "Thumb") if item.name in DEMO_THUMBS else ""
        backdrop = _demo_tag(item.id, "Backdrop") if item.name in DEMO_BACKDROPS else ""
        items[index] = item = replace(item, thumb_tag=thumb, backdrop_tag=backdrop)
        for image_type, wide_tag in (("Thumb", thumb), ("Backdrop", backdrop)):
            if wide_tag:
                scenario.jellyfin.images[(item.id, image_type)] = demo_wide(item.name, image_type)
        if item.name in NO_POSTER:
            continue
        items[index] = replace(item, primary_tag=_demo_tag(item.id, "Primary"))
        if item.name not in LOST_POSTER:
            scenario.jellyfin.images[(item.id, "Primary")] = demo_poster(item.name)
    seasons: list[JellyfinItem] = []
    episodes: dict[str, list[JellyfinItem]] = {}
    for item in items:
        if item.type != ITEM_SERIES:
            continue
        episodes[item.name] = []
        for number, count in DEMO_SEASONS.get(item.name, {1: DEMO_EPISODES}).items():
            folder = f"{item.path}/" + ("Specials" if number == 0 else f"Season {number:02d}")
            season = JellyfinItem(
                id=_scanned_id(folder),
                type=ITEM_SEASON,
                name="Specials" if number == 0 else f"Season {number}",
                path=folder,
                tmdb_id="",
                series_id=item.id,
                season=number,
            )
            seasons.append(season)
            for episode in range(1, count + 1):
                code = f"S{number:02d}E{episode:02d}"
                row = JellyfinItem(
                    id=_scanned_id(file := f"{folder}/{item.name} - {code}.mkv"),
                    type=ITEM_EPISODE,
                    name=f"Episode {episode}",
                    path=file,
                    tmdb_id="",
                    series_id=item.id,
                    season_id=season.id,
                    series_name=item.name,
                    season=number,
                    episode_start=episode,
                    # 集沒有自己的橫圖：借劇的（jellyfin-web 的順序，
                    # `services/watching.landscape`）。
                    parent_thumb=ParentImage(item.id, item.thumb_tag) if item.thumb_tag else None,
                    parent_backdrop=(
                        ParentImage(item.id, item.backdrop_tag) if item.backdrop_tag else None
                    ),
                )
                if item.name in DEMO_STILLS:
                    row = replace(row, primary_tag=_demo_tag(row.id, "Primary"))
                    scenario.jellyfin.images[(row.id, "Primary")] = demo_still(item.name, code)
                episodes[item.name].append(row)
        # 「看過前幾集」照播出順序算：正片在前，Specials 排最後。
        episodes[item.name].sort(
            key=lambda row: (row.season == 0, row.season or 0, row.episode_start or 0)
        )
    found = {item.name: item for item in items}
    for user, watched in DEMO_WATCHED.items():
        scenario.jellyfin.played[user] = {
            episode.id for name, count in watched.items() for episode in episodes[name][:count]
        } | {found[name].id for name in DEMO_FILMS_WATCHED.get(user, set())}
    for user, under_way in DEMO_UNDER_WAY.items():
        scenario.jellyfin.positions[user] = {
            found[name].id: percentage for name, percentage in under_way.items()
        } | {
            episodes[name][number - 1].id: percentage
            for (name, number), percentage in DEMO_EPISODES_UNDER_WAY.get(user, {}).items()
        }
    scenario.jellyfin.items_ = [
        *items,
        *seasons,
        *(row for rows in episodes.values() for row in rows),
    ]

    bear = _demo_media(session, MediaKind.TV, 136315, "The Bear", "大熊餐廳", 2022, seasons=3)
    slow = _demo_media(session, MediaKind.TV, 95480, "Slow Horses", "流人", 2022, seasons=4)
    severance = _demo_media(
        session, MediaKind.TV, 95396, "Severance", "人生切割術", 2022, seasons=2
    )
    oppenheimer = _demo_media(session, MediaKind.MOVIE, 872585, "Oppenheimer", "奧本海默", 2023)
    moana = _demo_media(session, MediaKind.MOVIE, 1241982, "Moana 2", "海洋奇緣2", 2024)
    spy = _demo_media(
        session, MediaKind.TV, 120089, "SPY x FAMILY", "SPY×FAMILY 間諜家家酒", 2022, seasons=2
    )
    frieren = _demo_media(
        session,
        MediaKind.TV,
        209867,
        "Frieren: Beyond Journey's End",
        "葬送的芙莉蓮",
        2023,
        seasons=1,
    )
    await session.flush()

    bear_job = _demo_job(session, bear, routes["tv"], JobState.IMPORTED, "1")
    slow_job = _demo_job(session, slow, routes["tv"], JobState.REVIEW, "2")
    severance_job = _demo_job(session, severance, routes["tv"], JobState.DOWNLOADING, "3")
    _demo_job(session, oppenheimer, routes["movies"], JobState.IMPORTED, "4")
    _demo_job(session, moana, routes["movies"], JobState.IMPORT_FAILED, "5")
    _demo_job(session, spy, routes["anime"], JobState.IMPORTED, "6")
    frieren_job = _demo_job(session, frieren, routes["anime"], JobState.REVIEW, "7")
    await session.flush()

    unmatched = Plan(job_hash=bear_job.hash, status=PlanStatus.APPLIED)
    held = Plan(job_hash=frieren_job.hash, status=PlanStatus.PENDING_REVIEW)
    # 媒體庫頁的「待審」「對不到」是審核佇列的子集（M2 票 14）：TV 媒體庫上一份等審核的計劃、兩個
    # 對不到的檔案。對不到那一類以 `job_files` 為單位，所以檔案要真的有一列。
    slow_held = Plan(job_hash=slow_job.hash, status=PlanStatus.PENDING_REVIEW)
    extras = [
        JobFile(job_hash=bear_job.hash, rel_path=f"The.Bear.S01.1080p/Extras/{name}.mkv", size=1)
        for name in ("behind the scenes", "cast interview")
    ]
    session.add_all([unmatched, held, slow_held, *extras])
    await session.flush()
    session.add_all(
        [
            *(
                PlanItem(
                    plan_id=unmatched.id,
                    rel_path=extra.rel_path,
                    job_file_id=extra.id,
                    action=PlanAction.UNMATCHED,
                    media_id=bear.id,
                    confidence=Confidence.LOW,
                )
                for extra in extras
            ),
            PlanItem(
                plan_id=slow_held.id,
                rel_path="Slow.Horses.S01.1080p.WEB-DL/Slow.Horses.05.mkv",
                action=PlanAction.REVIEW,
                media_id=slow.id,
                season=1,
                episode_start=5,
                confidence=Confidence.LOW,
            ),
            PlanItem(
                plan_id=held.id,
                rel_path="[Demo] Frieren - 01-28 [1080p]/Frieren 01.mkv",
                action=PlanAction.REVIEW,
                media_id=frieren.id,
                season=1,
                episode_start=1,
                confidence=Confidence.LOW,
            ),
        ]
    )

    for episode in range(1, 9):
        _demo_link(session, bear, routes["tv"], found["The Bear"].id, season=1, episode=episode)
    for resolution in ("1080p", "2160p"):
        _demo_link(
            session, oppenheimer, routes["movies"], found["Oppenheimer"].id, resolution=resolution
        )
    _demo_link(session, spy, routes["anime"], found["SPY×FAMILY"].id, season=1, episode=1)

    # 下載中的那一筆要真的在替身 qBittorrent 裡，poller 才不會把它當成被移除（plan §3.1）。
    now = int(datetime.now(UTC).timestamp())
    save_path = f"{paths.complete_root}/tv"
    scenario.qbittorrent.torrents = (
        *scenario.qbittorrent.torrents,
        TorrentStatus(
            hash=severance_job.hash,
            name=severance_job.name,
            state="downloading",
            category="berth-tv",
            tags=("berth",),
            progress=0.42,
            completion_on=-1,
            last_activity=now,
            added_on=now,
            save_path=save_path,
            content_path=f"{save_path}/{severance_job.name}",
            total_size=24_000_000_000,
        ),
    )
    await session.commit()


def _demo_media(
    session: AsyncSession,
    kind: MediaKind,
    tmdb_id: int,
    title_en: str,
    title: str,
    year: int,
    *,
    seasons: int = 0,
) -> Media:
    """一部快照擺好的作品：每季十集、全都播過（牆上的「N / M 集」有分母可算）。"""
    aired = datetime(year, 6, 1, tzinfo=UTC).date()
    snapshot = MediaSnapshot(
        tmdb_id=tmdb_id,
        kind=kind,
        title=title,
        title_en=title_en,
        title_original=title_en,
        year=year,
        seasons=tuple(
            SeasonSnapshot(
                season_number=number,
                name=f"Season {number}",
                episode_count=10,
                air_date=aired,
                episodes=tuple(
                    EpisodeSnapshot(episode_number=episode, air_date=aired)
                    for episode in range(1, 11)
                ),
            )
            for number in range(1, seasons + 1)
        ),
    )
    row = Media(
        id=media_id(kind, tmdb_id),
        tmdb_id=tmdb_id,
        kind=kind,
        title_en=title_en,
        title_original=title_en,
        year=year,
        folder_name=f"{title_en} ({year}) [tmdbid-{tmdb_id}]",
        folder_frozen=True,
        tmdb_snapshot_json=snapshot.model_dump(mode="json"),
        tmdb_fetched_at=datetime.now(UTC),
    )
    session.add(row)
    return row


def _demo_job(
    session: AsyncSession, media: Media, route: Route, state: JobState, digit: str
) -> Job:
    row = Job(
        hash=digit * 40,
        name=f"{media.title_en.replace(' ', '.')}.1080p.WEB-DL",
        trigger=JobTrigger.MANUAL,
        media_id=media.id,
        route_id=route.id,
        state=state,
    )
    session.add(row)
    return row


def _demo_link(
    session: AsyncSession,
    media: Media,
    route: Route,
    jellyfin_id: str,
    *,
    season: int | None = None,
    episode: int | None = None,
    resolution: str = "1080p",
) -> None:
    """一筆已經反查到的帳本。劇集記下 Series id、電影記下 Movie id（`services/resolver.py`）。"""
    tags = Tags(source=Source.WEB, resolution=resolution)
    where = (
        f"Season {season:02d}/{media.title_en} - S{season:02d}E{episode:02d} {tags.render()}"
        if season is not None and episode is not None
        else f"{media.folder_name} - {tags.render()}"
    )
    session.add(
        LedgerEntry(
            source_rel_path=f"release/{where}.mkv",
            source_abs_path=f"/data/torrent/complete/{route.slug}/release/{where}.mkv",
            source_dev="1",
            target_path=f"{route.target_path}/{media.folder_name}/{where}.mkv",
            target_inode="1",
            media_id=media.id,
            season=season,
            episode_start=episode,
            tags_json=tags.model_dump(mode="json"),
            action=PlanAction.IMPORT,
            jellyfin_item_id=f"{jellyfin_id}-{season}-{episode}" if season else jellyfin_id,
            jellyfin_series_id=jellyfin_id if season else "",
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
