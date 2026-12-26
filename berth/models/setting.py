"""設定：一列一個分組，值是對應的 pydantic model（plan §2.1）。

分組模型是設定的唯一結構來源；DB 只存它們序列化後的 JSON，未設定時回模型的預設值。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from berth.domain import (
    AiProvider,
    AiReasoning,
    BerthPathFailure,
    CollectionType,
    ConnectionReason,
    ConnectionState,
    HealthStatus,
    NameKind,
    QbittorrentStep,
    ServiceKind,
    ServiceOrigin,
    StepFailure,
    StepStatus,
)
from berth.models.base import Base
from berth.models.types import JsonText, UtcDateTime, utcnow


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value_json: Mapped[dict[str, Any]] = mapped_column(JsonText)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow, onupdate=utcnow)


class SettingsGroup(BaseModel):
    """一個設定分組。`KEY` 是它在 `settings` 表的鍵。"""

    #: 舊版本寫下的欄位被移除後仍要讀得回來，所以多餘的鍵忽略而不是報錯。
    model_config = ConfigDict(extra="ignore")

    KEY: ClassVar[str]


class JellyfinSettings(SettingsGroup):
    KEY = "services.jellyfin"

    base_url: str = ""
    api_key: str = ""
    #: 瀏覽器到得了的 Jellyfin 網址（Seerr 的 `externalHostname` 慣例，票 13）。選填：
    #: 空的時候由 `services/deeplink.py` 推導。`base_url` 是 Berth 自己連過去的那一條，
    #: 套件內是 compose 內網的 `http://jellyfin:8096`——瀏覽器解不到那個名字。
    public_url: str = ""

    #: 建立媒體庫時寫進 `LibraryOptions.TypeOptions[].MetadataFetchers` 的名字（plan §9.4）。
    #: 鍵是套件內媒體庫的資料夾名（`BundledLibrary.folder`，不是 Route 的 slug），順序即優先序；
    #: 名字是 Jellyfin 自己報的 fetcher 名（`GET /Libraries/AvailableOptions`）。沒寫的媒體庫
    #: 依內容類型落回 `services.jellyfin.DEFAULT_METADATA_FETCHERS`（票 06f）。**`anime` 單獨
    #: 寫一列就是那個切換點**：brief §10 的 TVDB【研究】定案時改這裡的值，不改程式。
    #: `ImageFetchers` 不在這裡——它跟著伺服器自己的可用清單走，寫死會讓沒對到 TMDB 的作品
    #: 連縮圖都沒有（實測，brief §20.7）。
    metadata_fetchers: dict[str, list[str]] = {}


class RssSettings(SettingsGroup):
    """RSS 的全域那一層（brief §15「全部接受，只排除」、M3 票 10）。"""

    KEY = "rss"

    #: 預設只排合集：不是單集的（`release_kind != single`）不自動下載。一次性連結與搜尋仍可手動送。
    exclude_not_single: bool = True
    #: 全域的排除條件（`parser.exclusion` 的格式），與 Feed、RSS Series 那兩層取聯集。
    exclude: list[str] = []
    #: 遲到門檻（M5.5 票 10）：訂閱的作品一集從播出日隔天 00:00 起算滿這幾天還沒入庫，每日巡檢開
    #: `episodes_overdue`（`parser.overdue`）。預設 2 天：字幕組多半播出當天到隔天發。
    overdue_days: int = 2


#: 搜尋面板記住的名字種類與它們的出廠值（`SearchSettings`）。
FACTORY_NAMES: dict[NameKind, bool] = {
    NameKind.ENGLISH: True,
    NameKind.ORIGINAL: True,
    NameKind.CHINESE: False,
    NameKind.SIMPLIFIED: False,
}


class SearchSettings(SettingsGroup):
    """作品搜尋面板記住的名字種類（M4 票 84，`docs/specs/m4/search-choose-shape.md`）。

    **全域、在伺服器上**：換裝置、換一部作品都一樣，在一部作品開了中文名之後每一部都預設開著。
    別名（`NameKind.ALIAS`）不在這裡——快照的別名沒有語言，記住「別名」等於下一部作品三十幾個全開。
    """

    KEY = "search"

    #: 出廠值是英文名與原名開、兩種中文名關（使用者 2026-10-10）。
    names: dict[NameKind, bool] = Field(default_factory=lambda: dict(FACTORY_NAMES))

    @field_validator("names")
    @classmethod
    def _every_kind(cls, value: dict[NameKind, bool]) -> dict[NameKind, bool]:
        """存下來的那一份缺的種類補出廠值（之後多一種名字時舊資料讀得回來），別名丟掉。"""
        return {kind: value.get(kind, default) for kind, default in FACTORY_NAMES.items()}


class NotifySettings(SettingsGroup):
    """通知管道（plan §11.5〈通知〉、M4 票 123）。M4 唯一的管道是 Discord bot 私訊。

    **token 只寫不讀**：API 只回「已設定」，原文不回到瀏覽器、不進 log（Berth 不記標頭）。
    application id 與名字是存 token 那一刻向 Discord 問來的（`GET /applications/@me`），邀請連結
    與「已設定 · <名字>」照它組，不必每次打開頁面都問一次 Discord。
    """

    KEY = "notify"

    discord_bot_token: str = ""
    discord_application_id: str = ""
    discord_bot_name: str = ""


class AiEndpointSettings(BaseModel):
    """一種接口的連線資訊（`AiSettings.anthropic` / `.openai`）。"""

    #: 空的是官方端點。存的是 `adapters.ai.normalize_base_url` 之後的樣子。
    base_url: str = ""
    #: **只進不出**：API 只回 `has_key`，原文不回到瀏覽器（同 Discord bot token）。
    api_key: str = ""
    model: str = ""
    #: 推理程度（M5.5 票 17）。舊資料沒有這一格就是 `medium`，不用 migration。
    reasoning: AiReasoning = AiReasoning.MEDIUM


class AiSettings(SettingsGroup):
    """AI provider（brief §14〈provider〉、ADR-0016，M5 票 09）。

    兩種接口**各自**記 base URL、key、模型：切換接口不會丟掉另一邊填好的那一組。`provider` 是現在
    用的那一種；`enabled` 關著就是沒有 AI，其餘功能與 M4 相同（plan §11.6）。存在資料庫，跟 TMDB
    key 一樣，**不從環境變數讀**。
    """

    KEY = "ai"

    enabled: bool = False
    provider: AiProvider = AiProvider.ANTHROPIC
    anthropic: AiEndpointSettings = AiEndpointSettings()
    openai: AiEndpointSettings = AiEndpointSettings()
    #: 選填，網路搜尋工具用（票 17）。只進不出。
    tavily_api_key: str = ""
    #: 一張卡送出的 torrent 總數上限（M5 票 14、研究 R5 / C3 的數量閘）；多的留給下一張，單獨就超過
    #: （或集數不知道）的一列自己一張（`services.agent.Turn._previews`）。
    #: 13 是一季一個 cour 的集數：情境 4「補這一季缺的集」逐集挑也放得進一張卡，整個系列一定拆開
    #: （2026-09-26 一次送 144 個的那一次）。設定頁還沒有這一格。
    card_downloads: int = 13
    #: 每日花費提醒值（美元，M5 票 21）；`None` 是不提醒。只提醒，不停用 AI（brief §6.10）。
    daily_alert_usd: float | None = None

    def endpoint(self, provider: AiProvider) -> AiEndpointSettings:
        return self.anthropic if provider is AiProvider.ANTHROPIC else self.openai


class BerthSettings(SettingsGroup):
    """Berth 自己（M4 票 124）。"""

    KEY = "berth"

    #: Berth 從外面看的網址：通知裡的連結照它組（`services/deeplink.berth_link`）。容器裡猜不出來
    #: （反向代理、Tailscale、NAS 的網域），所以由管理員在通知設定頁存一次；空的是不附連結。
    #: 存的時候拿掉結尾的 `/`，同 `JellyfinSettings.public_url`。
    public_url: str = ""


class NotifySenderSettings(SettingsGroup):
    """`notify_sender` 記下的管道狀態（plan §3.2、§11.5〈通知〉的「故障」、M4 票 128）。

    **自己一列，不寫進 `settings.notify`**：那一列是管理員的設定，這一列是送出迴圈每一輪的結果
    （與 `PollerSettings` 不寫進 `settings.health` 同一個理由）。健康頁的「通知」卡讀它。
    """

    KEY = "notify_sender"

    #: Discord 回 `401` 的那一把 token 的指紋（`services.notify._fingerprint`），空字串是沒有。
    #: **存指紋不存旗標**：現在的 token 指紋相同才算被拒，所以換了 token 就自己恢復，送的那幾秒裡
    #: 管理員換了新的也不會被舊的那一次 `401` 蓋成被拒。
    rejected_token: str = ""
    #: 連續幾輪 Discord 連不上（逾時、5xx）。送到一則就歸零，退避的長度由它決定。
    failures: int = 0
    #: 管道在這之前不送（連不上的退避、整個管道的限速）；`None` 是不等。
    resume_at: datetime | None = None
    #: 最後一次管道層級失敗的原文（英文）。送到一則就清空。
    error: str = ""
    failed_at: datetime | None = None
    last_sent_at: datetime | None = None


class NotifyWatchSettings(SettingsGroup):
    """「有 N 件等你處理」上一輪看到的那幾件（M4 票 127，`services.notify.watch_waiting`）。

    **存身分不存數字**：同一輪裡處理掉一件、又進來一件，總數不變，可是有一件是新的。鍵的形狀在
    `services.waiting`（`review:audit:12`、`issue:5`、`rss:7`）。自己一列，理由同
    `NotifySenderSettings`：這是送出迴圈的紀錄，不是誰的設定。
    """

    KEY = "notify_waiting"

    #: `None` 是還沒看過：第一次看到的那幾件當底，不算新的（升級那一刻已經在等的不一次湧出來）。
    seen: list[str] | None = None
    #: 現在等著的每一件從什麼時候開始等：看守第一次看到它的那一刻（M4 票 129，巡檢的「放太久」
    #: 讀它）。一件處理掉又回到清單上重新算；升級之前就在的從升級後第一次看起算。
    since: dict[str, datetime] = {}


class SweepSettings(SettingsGroup):
    """每日巡檢自己的紀錄（M4 票 129，`services.sweep`）。

    自己一列，理由同 `NotifyWatchSettings`：這是巡檢的紀錄，不是誰的設定。
    """

    KEY = "sweep"

    #: 「放太久」提醒過的那幾件與提醒的時刻：同一件 `sweep.REMIND_EVERY` 內不再提醒。
    #: 只留現在還等著的。
    reminded: dict[str, datetime] = {}


class QbittorrentSettings(SettingsGroup):
    KEY = "services.qbittorrent"

    base_url: str = ""
    username: str = ""
    password: str = ""


class IndexerSettings(SettingsGroup):
    KEY = "services.indexer"

    #: 一台 Prowlarr 的位址與 key（plan §9.3 第 6 步）。
    base_url: str = ""
    api_key: str = ""


class TmdbSettings(SettingsGroup):
    KEY = "services.tmdb"

    api_key: str = ""
    #: `configuration` 回的圖片基底（`https://image.tmdb.org/t/p/`）。對同一把憑證是常數，
    #: 所以驗憑證那一次就順手存下來，探索頁組海報網址時不必再問一次（plan §8.3、票 03）。
    image_base_url: str = ""


class PathSettings(SettingsGroup):
    KEY = "paths"

    #: Berth 分類的未完成目錄與 save path 的根（brief §4.1）：每個 Route 的分類是 `<根>/<slug>`
    #: （`routes.incomplete_path_of` / `save_path_of`）。固定值，沒有 API 或 UI 改它（M4 票 22）。
    incomplete_root: str = "/data/torrent/incomplete"
    complete_root: str = "/data/torrent/complete"
    #: 套件內 Jellyfin 媒體庫資料夾的父目錄（plan §9.1）。既有 Jellyfin 的「加入 Berth 路徑」
    #: 也落在它底下。Berth 與 Jellyfin 把同一個宿主目錄掛在同一個容器路徑，所以這一個字串
    #: 對兩邊都成立（brief §16.4 的硬規則）。
    library_root: str = "/data/library"


class SetupOwner(BaseModel):
    """精靈第 1 步成立的擁有者：一個 Jellyfin 管理員（brief §11、ADR-0012，M4 票 06）。

    **只記是誰，不記密碼**：Berth 沒有自己的帳號，登入一律交給 Jellyfin。擁有者的帳密在第 1 步
    只用來建立（套件內）或登入（既有）Jellyfin、換 Berth 的 API key，用完就丟。
    這一列在，精靈的其餘端點就要登入（`api/gate.py`）。
    """

    model_config = ConfigDict(extra="ignore")

    #: Jellyfin 的 user id（`users.jellyfin_user_id` 同一個值）。空字串就是還沒有擁有者。
    jellyfin_user_id: str = ""
    #: Jellyfin 回的名字，畫面的前置列說「擁有者 · <name>」。
    name: str = ""
    #: 擁有者所在的那一台 Jellyfin 的 ServerId（`/System/Info/Public` 的 `Id`，brief §20.15）。
    #: 之後換位址只接受同一台（M4 票 18）。空字串是票 18 之前成立的擁有者：下一次測到的那一台
    #: 就記成它（`services.setup`）。
    jellyfin_server_id: str = ""


class ServiceTest(BaseModel):
    """選完之後那一次測試（plan §9.3〈服務頁的共同形狀〉）。"""

    model_config = ConfigDict(extra="ignore")

    state: ConnectionState
    reason: ConnectionReason
    #: 實測值：版本號或索引站數量。沒有就是空字串。
    detail: str = ""
    #: Jellyfin 答的它是哪一台（`/System/Info/Public` 的 `Id`，brief §20.15）。頁 1 的表單送出時
    #: 帶回來比對，換過目標就不送帳密（M4 票 28）。別的服務、沒問到是空字串。
    server_id: str = ""
    #: 沒連上時服務回的原文（英文）。UI 收進「技術細節」（M4 票 21）。
    error: str = ""
    checked_at: datetime
    #: 套件內那一台還在啟動時，這一輪 2 分鐘輪詢的起點。有結論就清掉。
    waiting_since: datetime | None = None


class ServiceChoice(BaseModel):
    """使用者在精靈替一個服務選的來源（M4 票 15）。從此「套件內 / 既有」由它決定。"""

    model_config = ConfigDict(extra="ignore")

    origin: ServiceOrigin
    #: Berth 連的那一條：套件內是 compose 主機名，既有是使用者填的。
    base_url: str = ""
    #: 最後一次測試；還沒測過是 `None`。
    test: ServiceTest | None = None

    def is_at(self, origin: ServiceOrigin, base_url: str) -> bool:
        """還是同一台：來源與位址都沒變。變了的話，上一次的結果說的是原本那一台。"""
        return (self.origin, self.base_url) == (origin, base_url)


#: 拿掉的 `StepFailure` 值。存下的步驟裡還可能有它們，讀的時候換成 `unexpected`（`SetupStep`）。
RETIRED_FAILURES = frozenset({"save_path_missing"})  # M4 票 32：Route 檢查不再看全域 save path


class SetupStep(BaseModel):
    """精靈裡一個步驟的最後結果（plan §9.4）。

    `key` 是字串而不是列舉：這個型別給每個泊位共用，而各泊位的步驟集合各不相同；
    存下來的舊值也不該因為某一步被改名就讓整份設定讀不回來。
    """

    model_config = ConfigDict(extra="ignore")

    key: str
    status: StepStatus
    #: 實測值：版本號、建了哪幾個媒體庫、任務 id。UI 放進「技術細節」，不翻譯。
    detail: str = ""
    #: 失敗時為什麼（M4 票 21）。UI 照它說人話；沒失敗是 `None`。票 21 之前存下的失敗沒有它，
    #: 畫面當 `unexpected`，下一次檢查就換成新的。
    failure: StepFailure | None = None
    #: 那句人話要的少量參數：路徑、版本、媒體庫名。鍵見 `StepFailure` 各值的註解。
    params: dict[str, str] = {}
    #: 失敗時服務回的原文（英文）。UI 收進「技術細節」，不當標題。
    error: str = ""

    @field_validator("failure", mode="before")
    @classmethod
    def _retired_failure(cls, value: object) -> object:
        """已經拿掉的代碼讀成 `unexpected`：存下的那一列不該讓整份設定或 Route 讀不回來，下一次
        檢查就換成新的。只認列在 `RETIRED_FAILURES` 的——其餘不認得的值照樣讀不進來，打錯字不會
        靜靜降級。"""
        if value in RETIRED_FAILURES:
            return StepFailure.UNEXPECTED
        return value


class SetupLibrary(BaseModel):
    """Jellyfin 回報的一個媒體庫（plan §8.2）。第 5 步從這裡建 Route。"""

    model_config = ConfigDict(extra="ignore")

    name: str
    #: 這個 virtual folder 的 `ItemId`。Route 記它而不是只記名字——使用者在 Jellyfin 那邊
    #: 改名之後，靠名字認的 Route 會變成另一個 Route。舊資料沒有這個欄位，所以是選填。
    item_id: str = ""
    collection_type: str = ""
    locations: list[str] = []
    #: 攤平後的 `LibraryOptions.TypeOptions[].MetadataFetchers`，用來偵測 TVDB 插件並警告。
    metadata_fetchers: list[str] = []


class SetupStartup(BaseModel):
    """頁 1 替還沒初始化的 Jellyfin 選的語言與遠端存取（`jellyfin.JellyfinStartup`，M4 票 29）。

    記下來是為了**重試**：管理員建好之後某一步失敗，那一台的初始精靈還沒跑完，重新整理後的表單
    照這一份重填，不拿預設值蓋掉使用者原本選的（實測 E12）。
    """

    model_config = ConfigDict(extra="ignore")

    ui_culture: str
    metadata_language: str
    metadata_country: str
    remote_access: bool


class BundledLibrary(BaseModel):
    """套件內 Jellyfin 要建的一個媒體庫（plan §9.4 第 4 步、M3 票 06f）。

    精靈第 3 步的剖面上一列：內容類型 + 顯示名稱 + 資料夾，照 Jellyfin 自己啟動精靈的
    「新增媒體庫」。資料夾是 `library_root` 底下的一層，也是 `JellyfinSettings.metadata_fetchers`
    的鍵（Route 的 slug 照舊由名稱算，兩者不必相同）。規則在
    `services.jellyfin.check_bundled_libraries`。
    """

    model_config = ConfigDict(extra="ignore")

    name: str
    collection_type: CollectionType
    folder: str


#: 沒有人動過清單時的那三列（brief §16.3）。資料夾就是原本的三個 slug。
DEFAULT_BUNDLED_LIBRARIES: tuple[BundledLibrary, ...] = (
    BundledLibrary(name="Movies", collection_type=CollectionType.MOVIES, folder="movies"),
    BundledLibrary(name="TV", collection_type=CollectionType.TVSHOWS, folder="tv"),
    BundledLibrary(name="Anime", collection_type=CollectionType.TVSHOWS, folder="anime"),
)


class BerthPathResult(BaseModel):
    """上一次「加入 Berth 路徑」裡一個媒體庫的結果（M4 票 19）：一個一個試、一個一個回報。"""

    model_config = ConfigDict(extra="ignore")

    library: str
    path: str
    status: StepStatus
    reason: BerthPathFailure | None = None
    #: 服務或檔案系統回的原文（英文）。
    error: str = ""


class SetupJellyfin(BaseModel):
    """精靈第 3 步的狀態（plan §9.4、§9.5）。兩條路徑共用同一份形狀。

    票 14b 拿掉了 `merge_versions_installed`，`JellyfinSettings` 拿掉了那兩個任務 id。
    **舊資料庫存下來的 JSON 還帶著那幾個鍵**，`extra="ignore"` 讓它們照樣讀得回來，
    所以不需要 migration，model 上也不留相容欄位。
    """

    model_config = ConfigDict(extra="ignore")

    steps: list[SetupStep] = []
    libraries: list[SetupLibrary] = []
    #: 上一次「加入 Berth 路徑」逐個媒體庫的結果（M4 票 19）。每按一次整份換掉。
    berth_paths: list[BerthPathResult] = []
    #: 頁 1 送給還沒初始化的那一台的選擇（M4 票 29）。那一台已經初始化過就沒有；換一台時清掉。
    startup: SetupStartup | None = None
    #: 套件內路徑按「開始靠泊」之前使用者列的媒體庫（票 06f）。按之前就存在這裡，關掉瀏覽器
    #: 回來還在；`bootstrap_jellyfin` 讀它。既有路徑用不到它。
    bundled: list[BundledLibrary] = Field(
        default_factory=lambda: [row.model_copy() for row in DEFAULT_BUNDLED_LIBRARIES]
    )


class SetupQbittorrent(BaseModel):
    """精靈頁 2（qBittorrent）的狀態（plan §9.3、§8.1）。"""

    model_config = ConfigDict(extra="ignore")

    #: 頁 2 的纜繩；`key` 是 `QbittorrentStep`，現在只有介面登入那一條。
    steps: list[SetupStep] = []
    #: Berth 替套件內那一台設下的介面登入（M4 票 07、15）。**只記帳號與加鹽雜湊**
    #: （`services.steps.hash_password`）：勾了「沿用 Jellyfin 帳密」時那就是擁有者的密碼。
    #: Berth 自己連它靠免密白名單，用不到這組。帳號在、雜湊空的是「那一台自己就設過了」。
    web_ui_username: str = ""
    web_ui_password_hash: str = ""
    #: 那一組是勾「沿用 Jellyfin 帳密」寫進去的（M4 票 68）：完成頁說「與 Jellyfin
    #: 同一組」。Berth 不存擁有者的密碼，事後比不出來，所以寫進去的那一刻記下。
    web_ui_login_reuses_owner: bool = False
    #: Berth 對這個位址連續幾次帳密不被接受（鍵是位址；歸零就拿掉那一列）。qBittorrent
    #: 預設連錯 5 次封 IP（brief §20.2），畫面第 3 次起預警。**跟著位址、不跟著選擇**
    #: （M4 票 45）：測不過的那一次不存，次數照樣要記。票 45 之前記在
    #: `ServiceTest.auth_failures`，讀的時候丟掉（從 0 重數）。
    auth_failures: dict[str, int] = {}

    @field_validator("steps", mode="after")
    @classmethod
    def _current_steps(cls, steps: list[SetupStep]) -> list[SetupStep]:
        """票 32 之前的三個全域鍵（`save_path` 等）讀的時候丟掉：Berth 不再寫它們，留著會在頁 2
        畫出沒有標題的纜繩。寬鬆讀取而不寫 migration：下一次套用整份換掉，舊列自然消失。"""
        known = set(QbittorrentStep)
        return [row for row in steps if row.key in known]


class SetupIndexer(BaseModel):
    """精靈第 6 步的狀態（plan §9.3 第 6 步、§8.4）。"""

    model_config = ConfigDict(extra="ignore")

    #: 逐站結果。套件內路徑的 `key` 是 Prowlarr 的 `definitionName`；既有路徑多一條連線，
    #: `key` 是 `PROWLARR_STEP`。兩條路徑共用同一份形狀，畫面也就是同一組纜繩。
    steps: list[SetupStep] = []
    #: 「之後再說」。可跳過的只有這一步，完成頁列出跳過了什麼（plan §9.3、票 02b）。
    skipped: bool = False
    #: Berth 上一次寫進套件內 Prowlarr `config/host` 的介面登入（Forms 驗證，M4 票 07、15）。
    #: 空的是還沒設過。只記帳號與加鹽雜湊，理由同 `SetupQbittorrent`；重按時靠它比出
    #: 「密碼改過了」（票 06c）。
    web_ui_username: str = ""
    web_ui_password_hash: str = ""
    #: 那一組是沿用 Jellyfin 帳密寫進去的（M4 票 68），理由同 `SetupQbittorrent`。
    web_ui_login_reuses_owner: bool = False
    #: Berth 加進現在這一台 Prowlarr 的站：`definitionName` → 站名（M4 票 47）。換台的確認框靠它列出
    #: 「Berth 在舊那台加的站」：纜繩每次加站整份換掉，記不住前一批；連不到那一台時站名也從這裡來。
    #: 在 Berth 移除的站拿掉，換一台整份清掉（`setup._start_over`）。票 47 之前加的站沒有記到。
    added_sites: dict[str, str] = {}


class SetupTmdb(BaseModel):
    """精靈第 7 步的狀態（plan §9.3 第 7 步、§8.3）。

    **沒有 `skipped`**：憑證由使用者自備而且必填，這一步是閘門不是「之後再說」（票 02b）。
    """

    model_config = ConfigDict(extra="ignore")

    #: 只有一條纜繩（`configuration`），形狀與其他泊位一致。
    steps: list[SetupStep] = []


class ServiceHealth(BaseModel):
    """一個服務最後一次健康檢查的結果（plan §3.2、票 10）。

    `status` 是這一次的判定，`last_ok_at` 是**最後一次成功**的時間——兩者要並存，因為
    「現在紅著，但十分鐘前還好好的」與「從來沒通過」對維運是完全不同的兩件事（brief §16.2）。
    """

    model_config = ConfigDict(extra="ignore")

    status: HealthStatus = HealthStatus.UNKNOWN
    #: 實測值：版本號、索引站數量。UI 直接顯示，不翻譯。
    detail: str = ""
    #: 失敗時服務回的原文（英文）。
    error: str = ""
    checked_at: datetime | None = None
    last_ok_at: datetime | None = None
    #: 連續失敗次數（plan §3.2）。成功就歸零。
    failures: int = 0
    #: 這個服務有連線資訊可以拿去檢查。索引站那一步可跳過，所以它可能是 False。
    configured: bool = False
    #: qBittorrent 把 Berth 這台的 IP 封了（brief §20.2、票 10）。與「帳密不對」分開存，
    #: 因為畫面上的下一步不同——改帳密只會再失敗五次，把封鎖時間重新算一輪。
    banned: bool = False
    #: 這台 Jellyfin 低於支援下限 12.0（brief §16.4、§20.9、票 14b）。與「連不上」分開存，
    #: 理由同上：下一步是升級，而升級不可逆，畫面要說出那幾件先做的事。
    unsupported: bool = False
    #: Jellyfin 的媒體庫數量（票 21）。數字給前端組句子用 i18n 複數，不是寫死進 `detail`
    #: 的英文句子——其餘服務沒有這個數字，一律是 `None`。
    library_count: int | None = None


class DiskSettings(SettingsGroup):
    """磁碟空間門檻（M2 票 09c，2026-09-23 使用者拍板）。

    **形狀照 Sonarr 的 Minimum Free Space**（一個全域數字，servarr wiki 的 Media Management），
    **單位與預設不同**：Sonarr 擋的是入庫時複製檔案，預設 100 MB；Berth 用硬鏈接入庫不佔空間，
    會把磁碟吃滿的是下載，一集就是好幾 GB，所以單位是 GB、預設 10。

    量的是 incomplete 與 complete 兩個根目錄（同一個檔案系統只量一次，`services/health_issues`）；
    送單前另外看 incomplete 那一側，低於門檻就不送（M3 票 04，`services/jobs`）。`0` 是不量。
    """

    KEY = "disk"

    min_free_gb: int = 10

    @property
    def min_free_bytes(self) -> int:
        """門檻換成位元組：健康檢查與送單前（`services/jobs`）比的是同一個數字。"""
        return self.min_free_gb * 1024**3


class HealthSettings(SettingsGroup):
    """`health_checker` 上一輪的結果（plan §3.2）。

    **不寫進各自的 `settings.services.*`**（plan §3.2 原本的說法）：那幾組是使用者設定的
    連線資訊，整組覆寫是它們的常態（`write_settings`），把迴圈每 5 分鐘改一次的狀態混進去，
    兩邊會互相蓋掉。分成自己一列之後，迴圈只寫這一列，設定頁只寫那幾列。
    """

    KEY = "health"

    #: 逐服務的最後結果；鍵是 `ServiceKind`。Route 的總結不存（`routes.routes_health` 現算，
    #: M4 票 59）：換一台 qBittorrent 之後存著的那一份還說「已繫上」。舊版寫下的 `routes` 鍵
    #: 讀的時候忽略。
    services: dict[ServiceKind, ServiceHealth] = {}
    checked_at: datetime | None = None


class UnknownTorrent(BaseModel):
    """qBittorrent 上一個掛著 Berth 記號、但 Berth 沒有 Job 的 torrent（plan §3.2）。

    使用者自己在 qBittorrent 介面上把 torrent 丟進 Berth 的 category，或 Berth 的資料庫
    被還原到某個 torrent 送出去之前，都會長出這種東西。它不是錯誤，是一個**要人決定**
    的狀況——所以畫面上要看得見，而不是只躺在 log 裡。
    """

    model_config = ConfigDict(extra="ignore")

    hash: str = ""
    name: str = ""
    category: str = ""
    state: str = ""


class PollerSettings(SettingsGroup):
    """`qbit_poller` 上一輪的結果（plan §3.2、票 10）。

    **自己一列，不寫進 `settings.health`**（plan §3.2 原文寫的是後者）：`HealthSettings`
    每 5 分鐘被 `health_checker` 整組覆寫一次，而 poller 每 5 秒寫一次——兩個迴圈寫同一列
    會互相蓋掉。理由與當初把健康結果從 `settings.services.*` 分出來時一模一樣。

    `unknown_torrents` 是**這一輪的完整清單**而不是累積：使用者在 qBittorrent 上把那一筆
    清掉之後，下一輪它就從畫面上消失了。M2 的 `issues` 表有 open / resolved 才做得到
    「留著直到有人處理」，在那之前「現在還在不在」比「曾經看過」有用。
    """

    KEY = "poller"

    checked_at: datetime | None = None
    #: 連續失敗次數（plan §3.2）。成功就歸零，退避的長度由它決定。
    failures: int = 0
    #: 最後一次失敗時服務回的原文（英文）。成功就清空。
    error: str = ""
    unknown_torrents: list[UnknownTorrent] = []


class SetupSettings(SettingsGroup):
    KEY = "setup"

    completed: bool = False
    owner: SetupOwner = SetupOwner()
    #: 逐服務的來源選擇；鍵是 `ServiceKind`。沒有那一列就是還沒選，寫入它的命令一律拒絕。
    choices: dict[ServiceKind, ServiceChoice] = {}
    jellyfin: SetupJellyfin = SetupJellyfin()
    qbittorrent: SetupQbittorrent = SetupQbittorrent()
    indexer: SetupIndexer = SetupIndexer()
    tmdb: SetupTmdb = SetupTmdb()

    def origin_of(self, kind: ServiceKind) -> ServiceOrigin | None:
        """使用者替這個服務選的來源；還沒選是 `None`。"""
        choice = self.choices.get(kind)
        return choice.origin if choice is not None else None

    def owner_established(self) -> bool:
        """精靈的門關上了沒：有擁有者，或精靈已經跑完（擁有者出現之前就跑完的舊資料庫）。

        門禁（`api/gate.py`）、登入（`services/auth.sign_in`）與頁序（`setup._current_step`）讀同一條。
        """
        return bool(self.owner.jellyfin_user_id) or self.completed


#: 所有分組的清單，用來確認每一組都有預設值。
SETTINGS_GROUPS: tuple[type[SettingsGroup], ...] = (
    JellyfinSettings,
    QbittorrentSettings,
    IndexerSettings,
    TmdbSettings,
    PathSettings,
    SetupSettings,
    HealthSettings,
    PollerSettings,
    DiskSettings,
    SearchSettings,
    NotifySettings,
    BerthSettings,
    NotifyWatchSettings,
    SweepSettings,
    AiSettings,
)
