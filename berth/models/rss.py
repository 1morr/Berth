"""RSS：Feed、RSS Series、Feed Item（plan §2.4、brief §15、`GLOSSARY.md` 的 RSS 一節）。

三張表的關係是 **Feed 長出 Item、Item 長出（或找到）Series**，而 Series 不屬於任何一個 Feed：
它是「一部作品 × 一個來源」（Mikan 的番組 × 字幕組），同一個組合出現在兩個 Feed 裡是同一個
Series。所以刪 Feed 連它的 Item 一起刪（`CASCADE`），Series 與它的綁定留著
（`docs/specs/m3/rss-shape.md` §4）。

欄位只建用得到的（M3 票 08 起）：排除條件（`exclude_json`）與跳過理由（`skip_json`）在票 10；
第一輪預覽（`primed_at`）與大小（`size`）在票 11；補舊集（`backfilled_at`）在票 12；第一批確認
（`confirmed`）在票 13；Feed 預先綁定的作品（`rss_feeds.media_id` 等）在票 19；劇集、電影各一條
自動綁定的 Route（`tv_route_id`、`movie_route_id`）在 M4 票 105。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, Text, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from berth.domain import FeedItemStatus, FeedKind, PrimeMode
from berth.models.base import Base
from berth.models.types import JsonText, UtcDateTime, enum_column, utcnow

#: 一個 Feed 預設多久輪詢一次（plan §3.2）。
DEFAULT_INTERVAL_SEC = 15 * 60

#: 輪詢間隔只收這幾個檔位（M4 票 109）：15 分、30 分、1、3、6、12、24 小時。照 FreshRSS，單一 Feed
#: 的下限是 15 分鐘，免得把來源站打到封 IP；不開放自由輸入，也沒有「停用」。
FEED_INTERVALS: tuple[int, ...] = (
    DEFAULT_INTERVAL_SEC,
    30 * 60,
    60 * 60,
    3 * 60 * 60,
    6 * 60 * 60,
    12 * 60 * 60,
    24 * 60 * 60,
)


class RssFeed(Base):
    """一個 RSS 來源（`GLOSSARY.md` 的 Feed）。"""

    __tablename__ = "rss_feeds"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    #: 使用者貼上的整條網址，原樣。Mikan 的聚合 feed 帶著 token——它就是憑證，
    #: 所以 `/rss/*` 只有 admin。
    url: Mapped[str] = mapped_column(Text, unique=True)
    kind: Mapped[FeedKind] = mapped_column(enum_column(FeedKind))
    interval_sec: Mapped[int] = mapped_column(default=DEFAULT_INTERVAL_SEC)
    last_polled_at: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)
    #: 上一輪輪詢失敗的原文（英文）。成功的那一輪清空；有幾筆認不出 Series 而略過也寫在這裡。
    poll_error: Mapped[str] = mapped_column(Text, default="")
    #: 輪詢從什麼時候開始一直失敗（`poll_error` 由空變成不空的那一輪）；成功的那一輪清掉。巡檢的
    #: 「一直失敗的 Feed」看它（M4 票 130）。
    poll_failing_since: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)
    #: 上一次每日補漏讀不到的那幾個 RSS Series 與原文（`backfill <key>: <原文>`，以 `; ` 接）。
    #: 該補的那幾個都讀到了就清空；輪詢抓不到 Feed 的那幾輪補漏沒跑，這一欄不動（M4 票 130 拆欄）。
    backfill_error: Mapped[str] = mapped_column(Text, default="", server_default="")
    #: 補漏從什麼時候開始一直失敗；同 `poll_failing_since`。
    backfill_failing_since: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)
    #: 這一層的排除條件（`parser.exclusion` 的格式），與全域、RSS Series 那兩層取聯集（brief §15）。
    exclude_json: Mapped[list[str]] = mapped_column(JsonText, default=list, server_default="[]")
    #: 第一輪選過的那一刻（brief §15）。`None` 是還沒選：這個 Feed 的 Item 一筆都不送。
    #: Mikan 加的那一刻就寫（聚合 feed 只有最近的集數，沒有歷史要選）；從作品訂閱的在第一次讀站
    #: 之前寫。
    primed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)
    #: 那一刻選了哪一個（票 324），與 `primed_at` 一起寫。送單的那道門（`rss.submit_waiting`）
    #: 只看它，所以重啟後、RSS Series 晚出現時都還成立。Mikan 一律 `all`。
    first_round: Mapped[PrimeMode | None] = mapped_column(enum_column(PrimeMode), default=None)
    #: 第一次讀到站上清單的那一刻，與那份清單的 Item 同一筆 commit；空清單也算。`None` 是還沒讀到過
    #: （票 324）。不能從 Item 數或 `poll_error` 推：讀過空清單之後失敗一次就分不出來了。
    first_listed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)
    #: 從 Media 頁建的搜尋 feed（票 19）預先綁定的作品：它長出的每一個 RSS Series 直接以 `user_id`
    #: 的身分綁上它那一種的 Route，不去認作品。一般的 Feed 是 `None`。
    media_id: Mapped[str | None] = mapped_column(
        ForeignKey("media.id", ondelete="SET NULL"), default=None
    )
    #: 只收這個字幕組的發佈（M5 票 26）：關鍵字搜尋 feed 訂閱的是「這部作品 × 這個字幕組」，發佈名
    #: 裡的字幕組（`parser.binding.of_group`）對不上的不寫成 Item、也不長 RSS Series。空字串是
    #: 每一個字幕組都收（一般的 Feed、票 26 之前的關鍵字訂閱）；`rss.subscribe_search` 一定給。
    subgroup: Mapped[str] = mapped_column(Text, default="", server_default="")
    #: 下面兩欄是自動綁定送進的 Route，劇集與電影各一條（M4 票 105，照 Sonarr Import List 的
    #: Root Folder）。那一種有啟用中的 Route 時加 Feed 就要給；`None` 是那一種沒有 Route、票 105
    #: 之前留下的、或那條 Route 被刪了，自動綁定退回「只有一條」。
    tv_route_id: Mapped[int | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), default=None
    )
    movie_route_id: Mapped[int | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), default=None
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class RssSeries(Base):
    """一部作品 × 一個來源（`GLOSSARY.md` 的 RSS Series）。`media_id` 是 `NULL` 就是待綁定。"""

    __tablename__ = "rss_series"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: Mikan 是 `mikan:<番組 id>:<字幕組 id>`，其他是 `title:<骨幹>:<字幕組>`（plan §2.4、
    #: `parser.binding.title_key`）。
    key: Mapped[str] = mapped_column(Text, unique=True)
    mikan_bangumi_id: Mapped[int | None] = mapped_column(default=None)
    mikan_subgroup_id: Mapped[int | None] = mapped_column(default=None)
    #: Mikan 的番組名與字幕組名（M4 票 13）：RSS 頁的來源那一格說名字、不說 id。取自已經抓過的番組頁
    #: （自動綁定、從 Media 頁訂閱），不為了顯示多打 Mikan；沒讀到是空字串。
    mikan_bangumi_name: Mapped[str] = mapped_column(Text, default="", server_default="")
    mikan_subgroup_name: Mapped[str] = mapped_column(Text, default="", server_default="")
    #: 長出它的那一筆 Item 的標題，原樣。待綁定清單上認得出這是哪一部、哪一組的就是它。
    title_raw: Mapped[str] = mapped_column(Text)
    media_id: Mapped[str | None] = mapped_column(
        ForeignKey("media.id", ondelete="SET NULL"), default=None
    )
    route_id: Mapped[int | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), default=None
    )
    #: 規劃時交給解析器的季號與集號偏移（brief §15、plan §4.3）。在審核裡改正一集並「套用到這個
    #: RSS Series」時寫回（`services/series_review.correct_series`，票 13）。
    season: Mapped[int | None] = mapped_column(default=None)
    episode_offset: Mapped[int | None] = mapped_column(default=None)
    #: 第一批確認過了沒（brief §15，票 13）。`False` 的期間它送的每一集入庫之後都等人看一眼（high 也
    #: 掛 audit）；確認過之後 medium 入庫也不再進 audit 清單，改由播出日比對、片長驗證與回驗守著。
    confirmed: Mapped[bool] = mapped_column(default=False, server_default=false())
    #: 誰綁的：`system`（票 09 的自動綁定）或使用者 id（`events.actor` 的形狀）。沒綁是空字串。
    bound_by: Mapped[str] = mapped_column(Text, default="")
    #: 第一次見到它時自動綁定查到的結果（票 09）：`domain.BindReason` 的 JSON。綁上了是依據，
    #: 留在待綁定是為什麼。`None` 是沒查過（票 09 之前長出來的）。
    reasons_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JsonText, default=None)
    #: 給人一鍵選的作品 id（`tv:<tmdb>`），照搜尋結果的順序。
    candidates_json: Mapped[list[str] | None] = mapped_column(JsonText, default=None)
    #: 這一層的排除條件（與 Feed 那一欄同一個格式）。
    exclude_json: Mapped[list[str]] = mapped_column(JsonText, default=list, server_default="[]")
    #: 上一次讀 Mikan 單一 feed 補舊集或補漏的那一刻（票 12）。`None` 是還沒補過：綁好的 Mikan
    #: RSS Series 下一輪輪詢就補；之後滿一天再補一次（plan §3.2）。
    backfilled_at: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)
    #: 這個字幕組的遲到門檻（天，M5.5 票 11）；`None` 用全域的 `RssSettings.overdue_days`。一部作品
    #: 多條訂閱時巡檢取最大值（`services.sweep`）。
    overdue_days: Mapped[int | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class RssItem(Base):
    """Feed 裡的一筆（`GLOSSARY.md` 的 Feed Item）。"""

    __tablename__ = "rss_items"
    __table_args__ = (
        UniqueConstraint("feed_id", "guid", name="uq_rss_items_feed_id_guid"),
        Index("ix_rss_items_series_id", "series_id"),
        Index("ix_rss_items_seen_at", "seen_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    feed_id: Mapped[int] = mapped_column(ForeignKey("rss_feeds.id", ondelete="CASCADE"))
    #: 同一個 Feed 裡的去重鍵（plan §8.5）。Mikan 是 info hash——它的 `<guid>` 是標題，改標題就變。
    guid: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    #: 單集頁。
    link: Mapped[str] = mapped_column(Text, default="")
    #: `.torrent` 的網址，或來源只給 magnet 時的 magnet（Nyaa 的 `&m`）：送單兩種都收。
    torrent_url: Mapped[str] = mapped_column(Text, default="")
    #: 小寫十六進位；來源不報時空字串（acg.rip，票 11）。
    info_hash: Mapped[str] = mapped_column(Text, default="")
    #: 近似的位元組數，只供預覽顯示（`FeedItem.size`）。來源不報時 `None`。
    size: Mapped[int | None] = mapped_column(default=None)
    published_at: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)
    seen_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    series_id: Mapped[int | None] = mapped_column(
        ForeignKey("rss_series.id", ondelete="SET NULL"), default=None
    )
    #: 送出去之後的那一筆。弱引用：刪 Job 不回頭改這一列（與帳本的 `job_hash` 同一個理由）。
    job_hash: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[FeedItemStatus] = mapped_column(
        enum_column(FeedItemStatus), default=FeedItemStatus.UNBOUND
    )
    #: 上一次送單被拒的原文（`reason: detail`）。送成了清空。
    error: Mapped[str] = mapped_column(Text, default="")
    #: `excluded` / `duplicate` 的那一條理由（`domain.SkipReason` 的 JSON）；其他狀態是 `None`。
    skip_json: Mapped[dict[str, Any] | None] = mapped_column(JsonText, default=None)
