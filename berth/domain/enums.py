"""跨層共用的封閉值集合。純資料，不依賴任何東西（plan §1.3）。"""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    """使用者角色。由 Jellyfin 的 `Policy.IsAdministrator` 決定（plan §11.1 T0.5）。"""

    ADMIN = "admin"
    USER = "user"


class MediaKind(StrEnum):
    """一個作品是劇集還是電影（plan §2.2）。

    字串同時是三個東西：`media.id` 的前綴（`tv:1234`）、TMDB `search/multi` 回的
    `media_type`，以及 TMDB 那兩組端點的路徑段（`trending/tv/week`、`movie/popular`）。
    三者一致不是巧合——沿用 provider 的字串就不必維護一張對照表。
    """

    TV = "tv"
    MOVIE = "movie"


class TmdbProblem(StrEnum):
    """向 TMDB 要東西沒要到的四種樣子（票 03 的探索頁、票 04 的 Media 詳情）。

    分成四種而不是一句錯誤訊息，是因為**下一步不同**：前兩種要使用者去精靈第 7 步處理憑證，
    `unreachable` 只能等或查網路，`not_found` 則是那個 id 本身不存在——重試一百次也一樣。
    封閉集合讓 UI 說得出那一步，而不是丟一個空畫面。

    一個 enum 而不是每頁一個：兩頁問的是同一台服務，理由與下一步都一樣，
    各寫一份的話「憑證缺失要連到泊位 3」這條規則遲早會在其中一份裡走樣。
    """

    #: `settings.services.tmdb.api_key` 是空的。連線都不必發（brief §16.3）。
    CREDENTIAL_MISSING = "credential_missing"
    #: TMDB 回 401 / 403：key 有值但它不接受。
    CREDENTIAL_REJECTED = "credential_rejected"
    #: 連不上、逾時，或回的東西不是 TMDB。
    UNREACHABLE = "unreachable"
    #: TMDB 回 404：這個 id 上面沒有作品。只有詳情頁到得了這一種（票 04）。
    NOT_FOUND = "not_found"


class JobState(StrEnum):
    """一個 Job 的生命週期位置（plan §3.1、brief §5.1）。

    宣告順序就是狀態機的主幹，分支緊接在它離開的那一站之後。**這一票只走得到前三個**：
    `requested` 是 `add_download` 建出來的，qBittorrent 收下就是 `submitted`，收不下是
    `submit_failed`。其餘由票 10 起的迴圈驅動——先一次定義完是因為它們是同一個封閉集合，
    分兩批加的話畫面上的狀態字典會有兩份，而其中一份遲早會漏掉一個狀態。
    """

    #: 已經建了 job，但 qBittorrent 還沒收下。
    REQUESTED = "requested"
    #: qBittorrent 收下了。
    SUBMITTED = "submitted"
    #: qBittorrent 拒絕，或根本連不上。可手動重試回 `requested`。
    SUBMIT_FAILED = "submit_failed"
    METADATA_READY = "metadata_ready"
    DOWNLOADING = "downloading"
    STALLED = "stalled"
    MISSING_FILES = "missing_files"
    CLIENT_ERROR = "client_error"
    CLIENT_REMOVED = "client_removed"
    COMPLETED = "completed"
    PLANNING = "planning"
    REVIEW = "review"
    IMPORTING = "importing"
    IMPORTED = "imported"
    IMPORT_FAILED = "import_failed"
    REMOVED = "removed"


#: 還在路上：送單到入庫之間的每一站。`stalled` 也算——做種的人回來它就會自己動。
UNDER_WAY_STATES: frozenset[JobState] = frozenset(
    {
        JobState.REQUESTED,
        JobState.SUBMITTED,
        JobState.METADATA_READY,
        JobState.DOWNLOADING,
        JobState.STALLED,
        JobState.COMPLETED,
        JobState.PLANNING,
        JobState.IMPORTING,
    }
)

#: 停下來等人的 Job：它的計劃蓋到的集數算「卡住」。送單失敗不在裡面——那一包連檔案清單
#: 都還沒有，蓋不到任何一集。
STUCK_STATES: frozenset[JobState] = frozenset({JobState.REVIEW, JobState.IMPORT_FAILED})


class WhyNotRefusal(StrEnum):
    """`services/why_not.explain` 在讀任何東西之前就停下來的理由（M5 票 10）。"""

    #: Berth 沒有這部作品（沒有人打開過它的作品頁，或 id 根本不對）。
    MEDIA_MISSING = "media_missing"
    #: 季與集只給了一個。
    EPISODE_INCOMPLETE = "episode_incomplete"
    #: 電影沒有季集，卻問了一集。
    NOT_A_SERIES = "not_a_series"


class JobTrigger(StrEnum):
    """這個 Job 是誰要的（`GLOSSARY.md`、plan §2.3）。

    規則 id 與重新入庫的來源目錄放在 `jobs.trigger_ref`，不編進這個字串——畫面要拿它
    分組，而 `rss:12` 那種寫法會讓每一條規則各自成為一種 trigger。
    """

    MANUAL = "manual"
    RSS = "rss"
    REIMPORT = "reimport"


class JobFilter(StrEnum):
    """下載列表的篩選（M4 票 04，`docs/specs/m4/jobs-paging-shape.md`；`open` 是票 12 作品頁的）。

    分組不改排序（最新在前）；每一組各是哪幾個狀態在 `services/jobs.py`。
    """

    #: 在路上：還沒入庫、也沒被移走的——需要人的也在裡面。打開 `/jobs` 預設看這一組。
    ACTIVE = "active"
    #: 需要人：在你動手之前走不下去，或等你看一眼。
    ATTENTION = "attention"
    IMPORTED = "imported"
    #: 包括移走的那兩種（`removed`、`client_removed`），它們只在這裡。
    ALL = "all"
    #: 還沒了結：在路上的，加上已入庫而 audit 還掛著的（還在等人看一眼）。作品頁的「下載」段
    #: 預設看這一組（M4 票 12，`docs/specs/m4/media-downloads-shape.md`）；`/jobs` 的篩選列沒有它。
    OPEN = "open"


class EventType(StrEnum):
    """Job 時間線上一筆事件的型別（brief §5.2）。

    只列**已經有東西會寫它**的那幾種。brief §5.2 那一串是整個管線寫完之後的樣子，
    照抄進來會讓時間線的字典裡有一半是永遠不會出現的詞，而 i18n 要為每一個備一句話。
    每個轉換落地時把自己那一個加進來。
    """

    #: `add_download` 建了 job（trigger、user、media、route）。
    CREATED = "created"
    #: qBittorrent 收下了（client、category、save_path）。
    SUBMITTED = "submitted"
    #: 送單失敗，payload 帶服務回的原文。
    SUBMIT_FAILED = "submit_failed"
    #: 使用者按了重試，回到 `requested`。
    RETRIED = "retried"
    #: 檔案清單到手（file_count、total_size）。票 10 的 poller 寫。
    METADATA_RECEIVED = "metadata_received"
    #: 進度。**每跨 25% 一筆**，不是每一輪一筆（plan §3.1）。
    PROGRESS = "progress"
    #: 沒有資料在動超過一段時間（client_state、idle_minutes）。恢復時寫一筆 `progress`。
    STALLED = "stalled"
    #: 下載完成（brief §5.1 的四條判定全部成立）。
    COMPLETED = "completed"
    #: 出了一件需要人處理的事（brief §5.2 的 `issue_detected(type)`）。
    #: **`issues` 表要到 M2 才有**（plan §11.3），所以 M1 的載體就是這一筆事件；
    #: `type` 是 `IssueType`，不是自由文字。
    ISSUE_DETECTED = "issue_detected"
    #: 檔案清單一到手就先算一份預估的 Plan（brief §5.1）。**不動檔案**，也不改 Job 的狀態
    #: ——它回答的是「還來得及取消嗎」。
    PREPLAN = "preplan"
    #: 下載完成之後算出來的正式 Plan（engine、逐信心的檔案數）。
    PLAN_GENERATED = "plan_generated"
    #: 這一份 Plan 要人看過才動（`reason` 是 `ReviewReason`）。
    REVIEW_REQUIRED = "review_required"
    #: 管理員核准或拒絕了停在 review 的那一份 Plan（plan、`decision` 是 `approved` /
    #: `rejected`、核准時另帶 `files`：要寫進媒體庫的檔案數；M2 票 07）。
    REVIEW_DECIDED = "review_decided"
    #: 一個檔案硬鏈接進媒體庫了（file、target）。**一個檔案一筆**（brief §5.2、plan §3.1 的 ×N）。
    LINKED = "linked"
    #: 一個檔案沒鏈接成（file、target、errno、error）。原文不翻譯：它是「哪個掛載少了」的證據。
    LINK_FAILED = "link_failed"
    #: 入庫完成後通知了 Jellyfin（count、paths）。**請求送到了**，不代表它掃完了。
    JELLYFIN_SCAN_REQUESTED = "jellyfin_scan_requested"
    #: 反查到這一筆 Job 入庫的檔案在 Jellyfin 裡的 item（count）。
    JELLYFIN_ITEM_RESOLVED = "jellyfin_item_resolved"
    #: 刪除範圍跑完了（brief §9.2）。payload 逐旗標說出**真的**做了什麼：`links` 是移掉的
    #: 媒體庫鏈接數、`sources` 是刪掉的來源檔數、`torrent` 是有沒有從 qBittorrent 移除、
    #: `freed` 是真的空出來的位元組。「按了哪幾個勾」與「發生了什麼」不是同一件事——
    #: 帳本上早就不在的那一條勾了也沒得刪，而時間線要說得出實際發生的那一份。
    DELETED = "deleted"
    #: 對 Jellyfin 的一次請求沒成（request 是 `JellyfinRequest`、error）。**只記不擋**：
    #: 檔案已經在媒體庫裡了，Jellyfin 自己的排程掃描遲早會看到它們（plan §3.3）。
    JELLYFIN_REQUEST_FAILED = "jellyfin_request_failed"
    #: 管理員看過一個 medium 自動入庫的檔案，說它是對的（ledger、target；M2 票 06）。
    #: `ledger.audit` 與那一列 Plan Item 的旗標同時清掉。
    AUDIT_CONFIRMED = "audit_confirmed"
    #: 管理員撤銷了一個 medium 自動入庫的檔案（ledger、target、`unlinked`；M2 票 06）：
    #: 硬鏈接與帳本那一列都沒了，這一筆回到 `review`。`unlinked` 是**真的**移掉了沒有——
    #: 撤銷之前有人已經在 Jellyfin 裡刪掉它的話是 `false`。
    AUDIT_UNDONE = "audit_undone"
    #: 管理員改了一個檔案的處置（M2 票 08 的 rematch，brief §9.4）：`plan` 是記下這次修正的那一份
    #: 單列 Plan，`file` 是來源，`from` / `to` 各是 `{action, season, episode_start, episode_end,
    #: target}`——說得出從什麼改成什麼。`target` 空字串是「不在媒體庫裡」。
    REMATCHED = "rematched"
    #: 規劃時有檔案與帳本上既有的一份重複，自動模式略過它們（brief §7.8）：`files` 是這一包裡
    #: 被略過的那幾個（來源路徑）。它們各自在 Review Queue 上是一列 `duplicate`。
    DUPLICATE_SKIPPED = "duplicate_skipped"
    #: 管理員決定了一個重複版本（`decision` 是 `DuplicateDecision`、`file`、`target` 是新的那一份
    #: 落在哪裡、`replaced` 是被取代的那一條；M2 票 08）。
    DUPLICATE_DECIDED = "duplicate_decided"
    #: poller 在客戶端看到這一筆好好的，把它從一個壞掉或失敗的狀態接回主幹（M3 票 02）：
    #: `from` 是原本的狀態（`submit_failed` / `missing_files` / `client_error` /
    #: `client_removed`），`state` 是接回的那一站，`client_state` 是 qBittorrent 當下怎麼說。
    #: 沒有人按按鈕——使用者在 qBittorrent 裡自己修好，或 `torrents/add` 逾時而其實收下了。
    #: `from` 是 `round_failed` 的那一種是背景迴圈上一輪爆掉、這一輪做完了（M4 票 01）：`Job.error`
    #: 清掉，`state` 是它現在的狀態，沒有 `client_state`。
    RECOVERED = "recovered"
    #: 背景迴圈處理這一筆時撞到非預期的例外（`error` 是型別加原文；M3 票 02）。那一輪放棄、
    #: 下一輪再試；同一個錯誤不重寫——`Job.error` 還是它的話就是同一件事。下一次成功的一輪清掉它
    #: 並寫一筆 `recovered`。
    ROUND_FAILED = "round_failed"
    #: 系統替人確認了送出這一筆的 RSS Series 的第一批（M4 票 11）：這一份每一集都照字面、剛播、
    #: 播出日對得上，而那個 Series 沒有別的集數在等人（`services.first_batch.vouch`）。`series` 是
    #: id、`name` 是它的原始標題、`episodes` 是擔保的那幾集（`S01E03`）。
    SERIES_CONFIRMED = "series_confirmed"


class JellyfinRequest(StrEnum):
    """`jellyfin_request_failed` 事件 payload 裡的 `request`：沒成的是哪一次請求。

    **只剩一種，仍然是封閉集合**（票 14b 拿掉了 `merge`）：畫面照它說出那一種失敗的下一步，
    而自由文字翻譯不了。下一種失敗加進來時，舊事件的 payload 不必改。
    """

    #: `POST /Library/Media/Updated`（plan §8.2 的 `notify_paths`）。
    SCAN = "scan"


class IssueType(StrEnum):
    """一件「要有人決定」的事是哪一種（brief §9.1、plan §2.4）。

    **二十種的聯集，一個封閉集合**（2026-09-22 定，M2 票 05；票 09c 加兩種，M3 票 17、M4 票 129
    各加一種，M4 票 130 加四種，M5.5 票 10 加一種）：
    前五種是管線自己在路上發現的（M1 起寫 `issue_detected` 事件，M2 起同時寫一列 `issues`），
    中間六種是對帳比完四方之後才知道的，再兩種是 `health_checker` 每 5 分鐘量出來的，最後一種
    是 Jellyfin 回驗（反查與對帳的 Jellyfin 那一方共用一份比對，只寫 `issues`），再六種是每日巡檢
    （`sweeper`）。各邊共用同一個
    集合，所以加一種型別而沒替它決定 `subject` 取哪一欄、或沒給它動作，紅的會是 `SUBJECT_OF`
    與 `ISSUE_ACTIONS` 那兩條閘門。

    `unknown_torrent` 在 brief §9.1 的表上算對帳的七種，但**今天寫它的是 `qbit_poller`**
    （plan §3.2）——票 09 讓對帳也走到它之後，兩個生產者寫的是同一個 `(type, subject)`，
    而冪等鍵會把它們收成一筆。
    """

    #: 客戶端說檔案不見了（`missingFiles`）。
    MISSING_FILES = "missing_files"
    #: 客戶端自己報錯（state `error`）。
    CLIENT_ERROR = "client_error"
    #: torrent 從客戶端消失了。complete 檔案可能還在，M2 的 `reimport` 撿得回來。
    CLIENT_REMOVED = "client_removed"
    #: qBittorrent 上有一個掛著 Berth category 或 tag、但 Berth 沒有 Job 的 torrent
    #: （plan §3.2 的 `unknown_torrent`）。
    UNKNOWN_TORRENT = "unknown_torrent"
    #: 入庫的檔案重試到最後仍然在 Jellyfin 裡找不到對應的 item（plan §3.2 的
    #: `jellyfin_resolver`）。多半是 Jellyfin 看不到那條路徑，或它把資料夾認成了別的作品。
    JELLYFIN_ITEM_UNRESOLVED = "jellyfin_item_unresolved"
    #: 帳本有、媒體庫裡那個目標檔不在了（使用者在 Jellyfin 或檔案總管刪的，brief §9.5）。
    #: **M2 票 05 唯一做得出來的對帳檢查**，其餘六種在票 09。
    LIBRARY_LINK_MISSING = "library_link_missing"
    #: 帳本有、complete 裡那個來源檔不在了（torrent 被移除且刪檔）。
    SOURCE_MISSING = "source_missing"
    #: 目標與來源不是同一個 inode：有人用複製取代了硬鏈接，或它被轉碼覆蓋了。
    INODE_MISMATCH = "inode_mismatch"
    #: complete 底下的一個目錄既不屬於 qBittorrent 任何 torrent，也不在帳本上。
    ORPHAN_COMPLETE = "orphan_complete"
    #: 媒體庫裡有一個 Berth 不認得的檔案。**只列出，永不自動刪**（brief §9.1）。
    UNMANAGED_LIBRARY_FILE = "unmanaged_library_file"
    #: Job 已經 `imported`，帳本上卻一列都沒有。
    JOB_WITHOUT_FILES = "job_without_files"
    #: 一條 Route 的 Jellyfin 媒體庫掛著 TVDB 的 metadata fetcher（brief §16.4 的警告）。
    #: Berth 照 TMDB 命名，TVDB 的季集編排可能與它不同（brief §10）。**`health_checker` 偵測**，
    #: 修法在 Jellyfin 的媒體庫設定裡，拿掉之後下一輪自己收掉。
    LIBRARY_USES_TVDB = "library_uses_tvdb"
    #: incomplete 或 complete 根目錄所在的檔案系統剩下的空間低於 `DiskSettings.min_free_gb`。
    #: 硬鏈接入庫不佔空間，會把磁碟吃滿的是下載。同上，空出來之後下一輪自己收掉。
    LOW_DISK_SPACE = "low_disk_space"
    #: Jellyfin 回驗（plan §11.4 ③、M3 票 17）：反查到的 item，Jellyfin 認的季號、集號（多集檔是
    #: 範圍）或所屬作品的 `ProviderIds.Tmdb` 與帳本不同。抓的是 **Jellyfin 那邊的意外**——兩份
    #: 涵蓋範圍不同的正片被併成一集（brief §7.8、§20.9）、作品被認成別的；Berth 自己算錯的集數
    #: 它抓不到（檔名就是 Berth 取的，brief §6.10）。下一次比到一致時系統收掉。
    JELLYFIN_ITEM_MISMATCH = "jellyfin_item_mismatch"
    #: 每日巡檢（M4 票 129，plan §11.5〈巡檢〉）：一個還沒確認的 RSS Series 有 Job 停在
    #: `submit_failed` / `client_error` 超過 `sweep.STUCK_AFTER`，而且沒有別的 Issue 管著——第一批
    #: 要整批落地才由系統確認（`services.first_batch`），所以那一批一直等人。一個 Series 一件；
    #: 那幾筆 Job 走開了（重試成功、被刪）或 Series 確認了，下一輪巡檢由系統收掉。
    FIRST_BATCH_STUCK = "first_batch_stuck"
    #: 每日巡檢（M4 票 130）：一個 Feed 的輪詢從由好轉壞的那一輪起一直失敗超過
    #: `sweep.FAILING_AFTER`（`rss_feeds.poll_failing_since`）。一個 Feed 一件，說出最後的原因；
    #: 下一輪輪詢成功、或 Feed 被刪了，下一輪巡檢由系統收掉。
    FEED_POLL_FAILING = "feed_poll_failing"
    #: 同上，換成每日補漏讀不到 Mikan 單一 feed（`rss_feeds.backfill_failing_since`）。與輪詢分開
    #: 兩種：Feed 照樣讀得到、只是某幾個字幕組的整季清單讀不到，是另一件事、另一個修法。
    FEED_BACKFILL_FAILING = "feed_backfill_failing"
    #: 每日巡檢（M4 票 130）：綁好的 RSS Series 已入庫的集數之間有洞（作品頁說「缺」的那幾集：
    #: 播了、沒有下載在處理），而且洞之後那一集入庫已滿 `sweep.GAP_GRACE`——給字幕組晚發的時間。
    #: 一個 Series 一件，列出缺哪幾集；補上、或 Series 解除綁定了，下一輪巡檢由系統收掉。
    SERIES_EPISODES_MISSING = "series_episodes_missing"
    #: 每日巡檢（M4 票 130）：同一集意外多份——同一個 RSS Series 兩筆以上的 Job 入庫成同一集，而
    #: 它們的發佈名寫的集號不同（兩個不同的發佈被對到同一集）。版本並存（brief §7.7、§7.8）不算。
    #: 一個 Series 一件；改正了或刪掉了，下一輪巡檢由系統收掉。
    SERIES_EPISODES_COLLIDE = "series_episodes_collide"
    #: 每日巡檢（M5.5 票 10）：訂閱的作品（有綁好的 RSS Series）最後入庫的一集之後，有集播出滿門檻
    #: （`RssSettings.overdue_days`，從播出日隔天 00:00 起算）還沒入庫，而且沒有下載還在動、沒有已經
    #: 在等人的（審核、管線 Issue）。一部作品一件，列出晚的集與卡在哪（`OverdueStall`）；都入庫了、
    #: 或作品不再有綁好的 Series，下一輪巡檢由系統收掉。判定在 `parser.overdue`。
    EPISODES_OVERDUE = "episodes_overdue"


#: 每日巡檢（`sweeper`）開的那幾種（M4 票 129、130，M5.5 票 10）。週報的「還有什麼等人」另外點出它們
#: （M4 票 131）：別的 Issue 是管線或對帳撞到的，這幾種是巡檢事後量出來的。
SWEPT_ISSUE_TYPES = frozenset(
    {
        IssueType.FIRST_BATCH_STUCK,
        IssueType.FEED_POLL_FAILING,
        IssueType.FEED_BACKFILL_FAILING,
        IssueType.SERIES_EPISODES_MISSING,
        IssueType.SERIES_EPISODES_COLLIDE,
        IssueType.EPISODES_OVERDUE,
    }
)


class OverdueReason(StrEnum):
    """`episodes_overdue` 為什麼開（`detail_json.reason`，M5.5 票 10、11）。"""

    #: 播出滿門檻還沒入庫。
    LATE = "late"
    #: 基準那一集與下一集隔太久，可能是下一個 cour（Mikan 是另一個番組），不是字幕組遲到（票 11）。
    NEXT_RUN = "next_run"


class OverdueStall(StrEnum):
    """晚的那一集卡在哪（`episodes_overdue` 的 `detail_json.episodes[].stall`）。

    宣告順序就是一集同時有好幾筆 Job 時說哪一種：要人動手、離入庫越近的在前。
    """

    #: 入庫那一步失敗（`import_failed`）。
    IMPORT_FAILED = "import_failed"
    #: 下載停滯（`stalled`）：`UNDER_WAY_STATES` 算它在路上，這裡不算。
    STALLED = "stalled"
    #: 下載沒成而且沒有 Issue 管著（`missing_files` / `client_error` / `client_removed`）。
    DOWNLOAD_FAILED = "download_failed"
    #: 送單失敗（`submit_failed`）。
    SUBMIT_FAILED = "submit_failed"
    #: 沒有下載蓋到它：字幕組還沒發，或發了沒送出（入庫過又刪掉的 Job 也算沒有）。
    NOT_RELEASED = "not_released"


class IssueStatus(StrEnum):
    """一件 Issue 還要不要人決定（plan §2.4）。

    只有 `open` 受冪等鍵約束：同一個 `(type, subject)` 最多一筆。決定過的那幾筆留著當
    歷史，同一件事再發生時開的是新的一筆——「上次怎麼處理的」與「現在又來了」是兩件事。
    """

    OPEN = "open"
    RESOLVED = "resolved"
    IGNORED = "ignored"


class IssueSubject(StrEnum):
    """冪等鍵 `(type, subject)` 裡的 `subject` 取哪一欄（plan §2.4）。

    **依型別取**，因為「同一件事」的定義逐型別不同：媒體庫少一個檔案是那條路徑的事，
    torrent 報錯是那一筆下載的事。取哪一欄由 `SUBJECT_OF` 寫死，不由呼叫端各自決定。
    """

    PATH = "path"
    JOB_HASH = "job_hash"
    LEDGER_ID = "ledger_id"
    #: RSS Series 的 id（M4 票 129）。`issues` 沒有 Series 那一欄：id 就是 subject 本身，
    #: `detail_json.series` 另存一份整數。
    RSS_SERIES = "rss_series"
    #: Feed 的 id（M4 票 130），同 `RSS_SERIES`：`detail_json.feed` 另存一份整數。
    RSS_FEED = "rss_feed"
    #: 作品的 id（`tv:1429`，M5.5 票 10），同 `RSS_SERIES`：`detail_json.media` 另存一份。
    MEDIA = "media"


#: 逐型別的冪等鍵來源（plan §2.4 那一段逐型別寫死了取哪一欄）。
#:
#: **要涵蓋整個 `IssueType`**（`tests/unit/test_issue_types.py` 守著）：加一種型別而沒在
#: 這裡決定它的 `subject`，寫進表裡的那一筆就沒有冪等鍵，於是每一輪對帳都開一筆新的。
SUBJECT_OF: dict[IssueType, IssueSubject] = {
    # 有路徑的用路徑：帳本或檔案的那一條。
    IssueType.LIBRARY_LINK_MISSING: IssueSubject.PATH,
    IssueType.SOURCE_MISSING: IssueSubject.PATH,
    IssueType.INODE_MISMATCH: IssueSubject.PATH,
    IssueType.UNMANAGED_LIBRARY_FILE: IssueSubject.PATH,
    # complete 那一側的單位是目錄，不是檔案。
    IssueType.ORPHAN_COMPLETE: IssueSubject.PATH,
    # 客戶端那幾種的單位是一筆下載（info hash 就是 `job_hash`，plan §2.3）。
    IssueType.UNKNOWN_TORRENT: IssueSubject.JOB_HASH,
    IssueType.CLIENT_ERROR: IssueSubject.JOB_HASH,
    IssueType.CLIENT_REMOVED: IssueSubject.JOB_HASH,
    IssueType.JOB_WITHOUT_FILES: IssueSubject.JOB_HASH,
    # **`missing_files` 也是一筆下載**（2026-09-22，票 05 實作時改判；plan §2.4 原本把它
    # 列在「用路徑」那一組）。它有**兩條偵測路徑**：Berth 自己比 complete 底下的檔案時
    # 知道少了哪幾個，而 qBittorrent 報 `missingFiles` 時 Berth 手上一條路徑都沒有——
    # 多半正是因為它看不到那個掛載。同一種型別的 subject 不可以看呼叫端而定，否則
    # 「同一件事」會有兩種定義。而它的下一步（重新 recheck / 承認遺失，brief §9.1）本來
    # 就是整包 torrent 的事，不是逐檔的。少了哪幾個放在 `detail_json.missing`。
    IssueType.MISSING_FILES: IssueSubject.JOB_HASH,
    # 反查用完是**那一列帳本**的事：同一筆 Job 的兩集各自反查，各自放棄。
    IssueType.JELLYFIN_ITEM_UNRESOLVED: IssueSubject.LEDGER_ID,
    # 回驗也是**那一列帳本**的事：同一個 Series 被認成別的作品時，它底下每一集各一件——
    # 使用者在 Jellyfin 修好一集、按那一集的「重新反查」，其餘各自等下一次比對。
    IssueType.JELLYFIN_ITEM_MISMATCH: IssueSubject.LEDGER_ID,
    # **一條 Route 一件**（2026-09-23 使用者拍板）：用它的目標路徑。一個媒體庫掛兩條 Route 時
    # 會有兩件，但 Route 才是 Berth 管的東西，畫面也說得出是哪一條。
    IssueType.LIBRARY_USES_TVDB: IssueSubject.PATH,
    # 量的那個根目錄（incomplete 或 complete）。兩者在同一個檔案系統上時只量一次，只有一件。
    IssueType.LOW_DISK_SPACE: IssueSubject.PATH,
    # **一個 Series 一件**（M4 票 129）：等人的是那一批，不是哪一筆下載；同一批停了三筆也是一件事。
    IssueType.FIRST_BATCH_STUCK: IssueSubject.RSS_SERIES,
    # **一個 Feed 一件**（M4 票 130）：壞的是那一條網址或那一站；輪詢與補漏是兩種型別，各自一件。
    IssueType.FEED_POLL_FAILING: IssueSubject.RSS_FEED,
    IssueType.FEED_BACKFILL_FAILING: IssueSubject.RSS_FEED,
    # 缺集也是**一個 Series 一件**：缺的那幾集列在 `detail_json`，補上一集是同一件變短。
    IssueType.SERIES_EPISODES_MISSING: IssueSubject.RSS_SERIES,
    IssueType.SERIES_EPISODES_COLLIDE: IssueSubject.RSS_SERIES,
    # 遲到是**一部作品一件**（M5.5 票 10）：同一部作品可以有好幾個字幕組的 Series，晚的是那一集，
    # 誰入庫都算數。
    IssueType.EPISODES_OVERDUE: IssueSubject.MEDIA,
}


class IssueAction(StrEnum):
    """resolve 一件 Issue 時按的那一顆（brief §9.1 的「預設建議動作」那一欄）。

    **「忽略」不在這裡**：它對每一種型別都按得了，而且不碰磁碟也不碰帳本（`ignore_issue`）。

    「認領」類的三顆（`adopt` / `claim_torrent` / `claim_file`）是票 10 加的：它們用的正是那一張
    票的原語（目錄版 `reimport` 與 `rebuild-ledger` 的反查），不另開入庫的路。管線那三種
    （`missing_files` / `client_error` / `client_removed`）的動作是票 09c 加的。
    """

    #: 重新鏈接：來源還在 complete，照帳本那一列再硬鏈接一次。
    RELINK = "relink"
    #: 承認刪除並清帳本：那個檔案本來就該不在，把帳本那一列刪掉。
    FORGET = "forget"
    #: 連 complete 一起刪：這一筆下載整個不要了。走 `delete_job` 的四個旗標（票 04），
    #: 不是另一套刪除（plan §11.3 決定 4）。
    DELETE_COMPLETE = "delete_complete"
    #: 標記為「已無來源」：媒體庫那一份保留，帳本那一列改成 `source_missing`——對帳之後就
    #: 不再為它開 Issue（那是使用者的決定，同刪除範圍只勾「刪 complete 檔案」的結果）。
    MARK_SOURCELESS = "mark_sourceless"
    #: 以硬鏈接取代：媒體庫裡那一份（複製品）換成來源的硬鏈接。**只在大小一致時給**
    #: （brief §9.1）：大小不同多半是被轉碼過，換掉等於丟掉別人的成品。
    REPLACE_WITH_LINK = "replace_with_link"
    #: 刪掉 complete 裡那個沒人認領的目錄（整棵）。按下去那一刻再確認一次它仍然沒人認領。
    DELETE_ORPHAN = "delete_orphan"
    #: 重新規劃：Job 退回 `completed`，規劃器照現在的檔案重算一份並入庫（brief §9.1 的
    #: 「重新 planning」）。
    REPLAN = "replan"
    #: 重新反查：那一列帳本重新排進 `jellyfin_resolver`，六次從頭算。
    RELOOK = "relook"
    #: 重新掃描媒體庫：先請 Jellyfin 跑「重新掃描媒體庫」，再重新反查（brief §20.1：路徑通知
    #: 對從沒掃到過內容的媒體庫無效）。
    RESCAN = "rescan"
    #: 重新 recheck：請 qBittorrent 重新開始並重新校驗那一包（`start` 在前、`recheck` 在後，
    #: brief §20.2），Job 回到 metadata 到手之後那一站，由 poller 照常往前推（plan §3.1）。
    RECHECK = "recheck"
    #: 承認遺失：那一包的檔案就是沒了。Job 走刪除範圍四個旗標**全不勾**進 `removed`
    #: （2026-09-23 使用者拍板）——磁碟與 qBittorrent 都不動，時間線一筆 `deleted`。
    ACCEPT_LOSS = "accept_loss"
    #: 重試：請 qBittorrent 重新開始那一包（`torrents/start`，4.x 叫 `resume`），它會清掉錯誤
    #: 狀態。Job 同 `recheck` 回到 metadata 到手之後那一站。
    RETRY = "retry"
    #: 重新送單：照存下來的下載連結再加一次（同 `submit_failed` 的重試，plan §3.1）。
    RESUBMIT = "resubmit"
    #: 承認移除：torrent 是使用者自己在 qBittorrent 上拿掉的。與 `accept_loss` 同一個做法。
    ACCEPT_REMOVAL = "accept_removal"
    #: 重新入庫（adopt）：complete 裡那個沒人認領的目錄當成一筆重新入庫的 Job，走目錄版
    #: `reimport`。**要帶作品**（管理員按下去時選，2026-09-23 拍板）：沒有作品的 Plan 只會停在
    #: review 而且核准不了。
    ADOPT = "adopt"
    #: 認領（建 Job 並解析）：替 qBittorrent 上那一筆建 Job，交給 poller 與規劃器。同樣要帶作品。
    CLAIM_TORRENT = "claim_torrent"
    #: 認領進帳本：單一檔案的 `rebuild-ledger`——配得上的長回一列，配不到的拒絕、那一件照舊開著。
    CLAIM_FILE = "claim_file"


#: 逐型別按得了哪幾顆，**順序就是畫面上的順序**（第一顆是 brief §9.1 的預設建議動作）。
#:
#: **要涵蓋整個 `IssueType`**（`tests/unit/test_issue_types.py` 守著）。空 tuple 是誠實的
#: 答案：那一種只按得了「忽略」——健康檢查那兩種永遠是空的，它們的修法不在 Berth 裡，條件解除時
#: 由系統收掉（票 09c）。
ISSUE_ACTIONS: dict[IssueType, tuple[IssueAction, ...]] = {
    IssueType.LIBRARY_LINK_MISSING: (
        IssueAction.RELINK,
        IssueAction.FORGET,
        IssueAction.DELETE_COMPLETE,
    ),
    IssueType.SOURCE_MISSING: (IssueAction.MARK_SOURCELESS,),
    # 「否則列出等人決定」（brief §9.1）：大小不同時這一顆不給，由 `_actions` 看 `same_size`。
    IssueType.INODE_MISMATCH: (IssueAction.REPLACE_WITH_LINK,),
    # 重新入庫排第二：brief §9.1 那一欄的順序是「刪除 / 重新入庫」。
    IssueType.ORPHAN_COMPLETE: (IssueAction.DELETE_ORPHAN, IssueAction.ADOPT),
    IssueType.UNKNOWN_TORRENT: (IssueAction.CLAIM_TORRENT,),
    # **永不刪**（brief §9.1）。`ACTION_DELETES` 與 `test_issue_types.py` 守著這一格裡沒有
    # 任何一顆會刪東西。
    IssueType.UNMANAGED_LIBRARY_FILE: (IssueAction.CLAIM_FILE,),
    IssueType.JOB_WITHOUT_FILES: (IssueAction.REPLAN,),
    IssueType.MISSING_FILES: (IssueAction.RECHECK, IssueAction.ACCEPT_LOSS),
    IssueType.CLIENT_ERROR: (IssueAction.RETRY,),
    IssueType.CLIENT_REMOVED: (IssueAction.RESUBMIT, IssueAction.ACCEPT_REMOVAL),
    IssueType.JELLYFIN_ITEM_UNRESOLVED: (IssueAction.RELOOK, IssueAction.RESCAN),
    # 修法在 Jellyfin 裡（識別成對的作品、拆開被併的版本），Berth 這邊只有「修好了，再比一次」。
    # 沒有「照帳本 rematch」：帳本是對的那一邊，rematch 改的是 Berth 的命名。也沒有「重新掃描」：
    # 掃描找的是新檔案，不會重認已經認錯的那一個。
    IssueType.JELLYFIN_ITEM_MISMATCH: (IssueAction.RELOOK,),
    IssueType.LIBRARY_USES_TVDB: (),
    IssueType.LOW_DISK_SPACE: (),
    # 出路有三條，都不在這一列上：到 Job 頁重試或刪掉停住的那一筆，或到審核頁確認整個 Series。
    # 哪一條對要看那一筆為什麼停，畫面把三條說出來、連到那一筆（M4 票 129）。
    IssueType.FIRST_BATCH_STUCK: (),
    # 修法在那一站或 Feed 的網址（M4 票 130）：列上說最後的原因，連到 RSS 頁的那一個 Feed。
    IssueType.FEED_POLL_FAILING: (),
    IssueType.FEED_BACKFILL_FAILING: (),
    # 出路在作品頁：缺的那幾集在季表上標著「缺」，旁邊有「搜這部作品缺的集」（M4 票 130）。
    IssueType.SERIES_EPISODES_MISSING: (),
    # 改正在作品頁的檔案與版本（「修正」走 rematch）；哪一份放錯要人看發佈名才知道。
    IssueType.SERIES_EPISODES_COLLIDE: (),
    # 出路是連結（M5.5 票 10）：搜這一集或去訂閱在作品頁，卡住的 Job 在 Job 頁；剩「忽略」。
    IssueType.EPISODES_OVERDUE: (),
}

#: 按下去會不會刪掉磁碟上的東西。**要涵蓋整個 `IssueAction`**（`test_issue_types.py` 守著）：
#: 加一顆新的而沒回答這一題，`unmanaged_library_file`「永不刪」那一條就守不住了。
#:
#: 「以硬鏈接取代」算刪：被換掉的那一份複製品就沒了，只是大小一樣。
ACTION_DELETES: dict[IssueAction, bool] = {
    IssueAction.RELINK: False,
    IssueAction.FORGET: False,
    IssueAction.DELETE_COMPLETE: True,
    IssueAction.MARK_SOURCELESS: False,
    IssueAction.REPLACE_WITH_LINK: True,
    IssueAction.DELETE_ORPHAN: True,
    IssueAction.REPLAN: False,
    IssueAction.RELOOK: False,
    IssueAction.RESCAN: False,
    IssueAction.RECHECK: False,
    # 兩顆「承認」讓那一筆下載結束，但刪除範圍的四個旗標全不勾：一個位元組都不動。
    IssueAction.ACCEPT_LOSS: False,
    IssueAction.RETRY: False,
    IssueAction.RESUBMIT: False,
    IssueAction.ACCEPT_REMOVAL: False,
    # 認領類三顆只加東西：新的 Job、新的鏈接、新的帳本列。
    IssueAction.ADOPT: False,
    IssueAction.CLAIM_TORRENT: False,
    IssueAction.CLAIM_FILE: False,
}

#: 這幾顆要管理員選一部作品才按得下去（`POST /issues/{id}/resolve` 的 `media`，票 10）。
#: 沒有作品的 Job 進規劃器只會整份停在 review（`no_media`），而 Review Queue 核准不了它。
NEEDS_MEDIA: frozenset[IssueAction] = frozenset({IssueAction.ADOPT, IssueAction.CLAIM_TORRENT})


class ClaimMiss(StrEnum):
    """媒體庫裡的一個檔案**配不上**帳本的理由（`rebuild-ledger` 與「認領進帳本」，M2 票 10）。

    配不上的一律不猜（plan §11.3 決定 9）：變成一件 `unmanaged_library_file`，理由寫在
    `detail_json.reason`，畫面照它說下一步。宣告順序就是檢查的順序。
    """

    #: 不在任何一條 Route 的目標底下——Berth 沒有資格說它是誰的。
    OUTSIDE_ROUTES = "outside_routes"
    #: complete 裡沒有一個檔案與它同一個 inode：它是一份複製品，或來源早就刪了。
    NO_SOURCE = "no_source"
    #: 作品資料夾名說不出是 TMDB 上的哪一部（沒有 `[tmdbid-…]`，或 TMDB 問不到）。
    UNKNOWN_WORK = "unknown_work"
    #: 路徑照命名模板讀不回來（`naming.read_target`）：不是 Berth 寫的名字，或那一集的名字改過了。
    NOT_BERTH_NAMING = "not_berth_naming"


class ReconcileSide(StrEnum):
    """對帳比的四方（brief §9.1）。

    **四方各自走完才寫下 Issue**，而任一方問不到就跳過那一方並在這一輪的結果上說出來
    ——不把「問不到」誤判成「不見了」（brief §16.2、plan §3.2）。所以這是一個封閉集合：
    畫面要逐方說「比到哪、幾筆」，而跳過的那一方要說得出為什麼。
    """

    #: Berth 自己的帳本。永遠問得到——它就在同一個資料庫裡。
    LEDGER = "ledger"
    #: qBittorrent 上掛著 Berth 記號的 torrent。
    CLIENT = "client"
    #: complete 目錄。
    COMPLETE = "complete"
    #: 每一條 Route 的媒體庫目錄。**逐 Route 各自問得到**：一條沒掛上不該讓其餘幾條停擺。
    LIBRARY = "library"
    #: Jellyfin 裡反查過的那幾條（M2 票 09 加的第五方）。它不開 Issue，只把帳本記著的 item
    #: 換成 Jellyfin 現在的樣子：票 13 之前反查完的劇集補上 Series id，Jellyfin 12 合併版本
    #: 之後換掉不再是主條目的 item id（brief §20.9）。問不到一樣跳過並說出來。
    JELLYFIN = "jellyfin"


class LedgerStatus(StrEnum):
    """一筆帳本現在與磁碟對不對得起來（plan §2.3 的 `ledger.status`、brief §9.1）。

    importer 寫下的一律是 `ok`。`target_missing` 與 `inode_mismatch` 是 Reconciler 比對之後寫的；
    `source_missing` 與 `unlinked` 是**使用者決定過的現況**（刪除範圍、「標記為已無來源」），
    對帳看到它們就不再為那一列開 Issue——偵測時寫的話，「忽略」之後下一輪就再也不會問了。
    """

    OK = "ok"
    TARGET_MISSING = "target_missing"
    SOURCE_MISSING = "source_missing"
    INODE_MISMATCH = "inode_mismatch"
    #: 刪除範圍的「移除鏈接」拆掉的（M3 票 01）。磁碟上與 `target_missing` 一樣是目標不在，
    #: 差別只在有人決定過：對帳不再為它開 `library_link_missing`。
    UNLINKED = "unlinked"


class InventoryStatus(StrEnum):
    """媒體庫牆上一格的狀態（票 13、`docs/specs/m1/library-shape.md` §5）。

    **宣告順序就是優先序**：一部作品常常同時是好幾件事（第一季入庫了、第二季在下載、
    有一包停在待審），而一格只說一件——需要人的那一件排前面。
    """

    #: 這條 Route 上有一筆 Job 卡在失敗（送單、客戶端、入庫）。在你動手之前不會自己好。
    FAILED = "failed"
    #: 有一份計劃停下來等人。
    REVIEW = "review"
    #: 有東西還在路上：送單到入庫之間的任何一站。
    DOWNLOADING = "downloading"
    #: 電影的正片入庫了；劇集每一集已經播出的正片都入庫了。
    COMPLETE = "complete"
    #: 有入庫，但還有已經播出的集數沒有。
    PARTIAL = "partial"
    #: 媒體庫裡一個正片都沒有（torrent 被移除了、只入庫了特典）。
    EMPTY = "empty"


class EpisodeStatus(StrEnum):
    """Media 詳情集表上一集的入庫狀態（票 13，使用者拍板五種；M5 票 28 加 `in_jellyfin`）。

    **宣告順序就是優先序**：第二個版本在下載的那一集已經看得了，所以是已入庫。
    「卡住」與「下載中」分開、「未播出」與「缺」分開：停在待審的那一集說成下載中是騙人，
    還沒播的集說成缺也是。
    """

    #: 帳本裡有正片蓋到這一集。
    IMPORTED = "imported"
    #: 有一筆停下來的 Job（待審、入庫失敗），它的計劃蓋到這一集。
    STUCK = "stuck"
    #: 有一筆還在路上的 Job，它的計劃（含下載中的預估）蓋到這一集。
    DOWNLOADING = "downloading"
    #: Jellyfin 有這一集（這位使用者看得到的那一份），Berth 的帳本沒有：自己複製進去的、舊安裝入庫的
    #: （M5 票 28）。不算缺：缺集搜尋不搜它，播了沒播都一樣。
    IN_JELLYFIN = "in_jellyfin"
    #: 已經播出，而上面四件都不成立。
    MISSING = "missing"
    #: 還沒播，或 TMDB 還沒有播出日。
    UNAIRED = "unaired"


class InJellyfin(StrEnum):
    """這部作品在這位使用者看得到的 Jellyfin 裡有沒有（M5 票 28，`MediaView.jellyfin`）。

    與 `JellyfinPresence` 不同：那一個問的是 Berth 入庫的檔案 Jellyfin 收錄了沒，這一個不管帳本。
    """

    FOUND = "found"
    #: 不在，或在一個這個人看不到的媒體庫裡（同一個答案，觀看區的規矩）。
    ABSENT = "absent"
    #: 沒能問 Jellyfin（沒設定、連不上、帳號停用）。集的狀態照帳本與 Job 說，沒有 `in_jellyfin`。
    UNKNOWN = "unknown"


class JellyfinPresence(StrEnum):
    """Jellyfin 找到這部作品了沒——媒體庫卡片上那一行（票 13）。

    分四種而不是「有沒有連結」：「還在找」只要等，「找不到」要人去 Jellyfin 看它把資料夾
    認成了什麼（`IssueType.JELLYFIN_ITEM_UNRESOLVED`），兩者的下一步不同。
    """

    #: 有一個正片反查到了（劇集要連 Series 也到手）。畫得出一條深連結。
    FOUND = "found"
    #: 還排著反查，或找到了那一集卻還不知道它屬於哪個 Series。
    SEARCHING = "searching"
    #: 每一個正片的反查都用完了。
    LOST = "lost"
    #: 媒體庫裡還沒有正片，沒有東西可以找。
    NONE = "none"


class CollectionType(StrEnum):
    """Jellyfin 媒體庫的類型；沿用 Jellyfin 的字串（brief §4.3）。"""

    MOVIES = "movies"
    TVSHOWS = "tvshows"


class JellyfinImageType(StrEnum):
    """Berth 代理得了的 Jellyfin 圖片類型（M1.5 票 04）；沿用 Jellyfin 的字串。

    **是白名單**：沒有呼叫端的類型不開。劇照（票 08）用到時再加。
    """

    PRIMARY = "Primary"
    #: 繼續觀看與下一集的橫卡（票 07）：16:9 的劇照或背景圖。
    THUMB = "Thumb"
    BACKDROP = "Backdrop"


class ImageSize(StrEnum):
    """代理圖片的具名尺寸（M1.5 票 04）。實際像素在 `services/jellyfin_images.py`。

    **前端不能指定任意尺寸**：每一種尺寸都要 Jellyfin 重算一次、在它的快取裡多存一份，
    所以只收幾個名字（TMDB `w342` 那種具名尺寸的做法），名字照形狀取。
    """

    #: 2:3 的海報，牆上一格。
    POSTER = "poster"
    #: 同一張海報、兩倍寬：`srcset` 的第二個寬度，給高密度螢幕與手機兩欄的格子（M2 票 13）。
    POSTER_LARGE = "poster_large"
    #: 16:9 的橫圖，繼續觀看與下一集的一格（票 07）。
    WIDE = "wide"
    #: 同一張橫圖、兩倍寬（M2 票 13）。
    WIDE_LARGE = "wide_large"


class LibrarySort(StrEnum):
    """媒體庫牆的排序鍵（M1.5 票 06）；沿用 Jellyfin `ItemSortBy` 的字串。

    **是 jellyfin-web 排序選單上的那幾個**，不是 `ItemSortBy` 的全部。劇集庫與電影庫各開哪幾個、
    順序與後面接什麼鍵在 `services/jellyfin_access.BROWSABLE`（研究 library-browsing.md §7）。
    """

    SORT_NAME = "SortName"
    RANDOM = "Random"
    COMMUNITY_RATING = "CommunityRating"
    CRITIC_RATING = "CriticRating"
    #: 劇集庫是作品加入的時間（Jellyfin 掃到它的那一刻），電影庫是檔案時間（研究 §3.1）。
    DATE_CREATED = "DateCreated"
    #: 劇集：最新那一集加入的時間（「新集加入」）。
    DATE_LAST_CONTENT_ADDED = "DateLastContentAdded"
    #: 劇集：這位使用者最近看過其中一集的時間。
    SERIES_DATE_PLAYED = "SeriesDatePlayed"
    #: 電影：這位使用者最近看的時間。
    DATE_PLAYED = "DatePlayed"
    #: 照分級高低，不是照字串（研究 §3.1）。
    OFFICIAL_RATING = "OfficialRating"
    PLAY_COUNT = "PlayCount"
    PREMIERE_DATE = "PremiereDate"
    RUNTIME = "Runtime"


class SortOrder(StrEnum):
    """排序方向；沿用 Jellyfin `sortOrder` 的字串。沒有值的排在升冪最前、降冪最後（研究 §3.1）。"""

    ASCENDING = "Ascending"
    DESCENDING = "Descending"


def collection_type_for(kind: MediaKind) -> CollectionType:
    """一部作品進得了哪一種媒體庫。

    劇集不能送進 movies 媒體庫：命名模板不同（plan §5），而 Jellyfin 會把它掃成一堆電影。
    這是規則不是巧合，所以住在 `domain/` 而不是兩個呼叫端各判一次。
    """
    return CollectionType.TVSHOWS if kind is MediaKind.TV else CollectionType.MOVIES


class IndexerProblem(StrEnum):
    """索引站那邊沒搜到東西的五種樣子（票 08 的結果表）。

    與 `TmdbProblem` 同一個道理：分成五種而不是一句錯誤訊息，是因為**下一步不同**。
    索引站是精靈裡唯一可以跳過的一步，所以 `not_configured` 不是失敗而是「還沒接」——
    畫面要把人送回精靈第 6 步（「來源」那一格），不是叫他重試。
    """

    #: 精靈第 6 步跳過了，或連線資訊是空的。一個請求都不必發（plan §9.3 第 6 步）。
    NOT_CONFIGURED = "not_configured"
    #: 有位址，但這部作品連一個查得出去的關鍵字都沒有（快照還沒抓到，使用者也沒自己打）。
    NO_QUERY = "no_query"
    #: API key 被拒（401 / 403）。
    CREDENTIAL_REJECTED = "credential_rejected"
    #: 連不上、逾時，或回的東西不像索引站。
    UNREACHABLE = "unreachable"
    #: 開了的名字與季組出來的查詢超過 `MAX_QUERIES`（M4 票 84）。一個都沒問：畫面在按下去之前就
    #: 停用了搜尋鍵，這一條守的是直接打 API 的那一條路。
    TOO_MANY_QUERIES = "too_many_queries"


class NameKind(StrEnum):
    """作品搜尋用的一個名字是哪一種（M4 票 84，`docs/specs/m4/search-choose-shape.md`）。

    搜尋面板上一顆名字 chip 帶它當標記；開關**以種類為單位全域記住**（`SearchSettings`），所以在一部
    作品開了中文名，下一部打開時中文名也開著。別名不記：快照裡的別名沒有語言，記住「別名」等於下一部
    作品的三十幾個別名全開。
    """

    #: `title_en`：檔名用的那一個（brief §7.5）。
    ENGLISH = "english"
    #: `title_original`。
    ORIGINAL = "original"
    #: `title`（`zh-TW` 顯示名）。等於英文名時不算——那是 TMDB 沒翻譯時的退路。
    CHINESE = "chinese"
    #: `title_zh_cn`：Mikan、dmhy 的字幕組寫的多是它。
    SIMPLIFIED = "simplified"
    #: `titles` 其餘的別名與翻譯。
    ALIAS = "alias"


class SearchVerdict(StrEnum):
    """作品搜尋的一筆歸到哪一類（M4 票 83，`docs/specs/m4/search-filter-shape.md`）。

    照 Sonarr 互動搜尋的慣例：被拒的照樣列出、每一筆說得出理由，使用者自己決定抓不抓。一筆只歸
    一類：判斷是排了先後的粗篩（`services/search.py` 的 `_judge`），第一條命中的就是那一筆的歸類——
    證據硬的先（名字、索引站的分類、季集記號、年份），最軟的「只對上部分名字」最後。
    值的順序是畫面上按鈕的順序。自己打關鍵字的搜尋只有最後兩類（M4 票 83b）。
    """

    FITS = "fits"
    #: 發佈名寫的年份對不上這部作品（電影容許差一年，劇集看整段播出期間）。
    YEAR = "year"
    #: 電影搜尋裡讀得出集數記號：季集記號（`S04E02`、`Season 2`、`第2季`、`第05話`）或字幕組的集號
    #: （`- 05`、`[01-12]`、`【12 END】`，多半是同名的動畫）。兩種說的是同一件事，只是證據不同
    #: （使用者 2026-10-10 把 shape 稿的兩類合成這一類），證據在 `evidence`。
    NOT_MOVIE = "not_movie"
    #: 索引站把它分在成人類（Newznab 6000–6999）。
    ADULT = "adult"
    #: 季集記號或年份前面那一段片名包住這部作品的名字、但不等於它：可能是衍生劇
    #: （《Law & Order》搜到 `Law.and.Order.SVU.S28E01`）。
    PARTIAL_TITLE = "partial_title"
    #: 發佈名裡沒有這部作品的任何一個名字。
    UNRELATED = "unrelated"
    #: 自己打的關鍵字（M4 票 83b，`parser.typed_fits`）：發佈名含打的那串字，或含這部作品的
    #: 某個名字。只判「對不對得上使用者問的東西」，不判是不是這部作品（票 08），所以與上面六類
    #: 不會出現在同一次搜尋。
    TYPED_MATCH = "typed_match"
    #: 自己打的關鍵字：兩條都沒有。
    TYPED_MISS = "typed_miss"


class SiteFailure(StrEnum):
    """一個索引站沒通過 Prowlarr 的測試或加不進去時，畫面說得出來的理由（M4 票 09）。

    Prowlarr 只給英文原文，而常見的就那幾種（brief §20.7 實測）：分出來是為了換成 i18n 的一句話，
    原文照樣帶著給人展開看。認不出來的是 `other`。
    """

    #: 「blocked by CloudFlare Protection」：那個站擋自動化的請求，要 FlareSolverr 才過得去。
    CLOUDFLARE = "cloudflare"
    #: 「Query successful, but no results」：連得上，但測試那一次查詢什麼都沒回。
    NO_RESULTS = "no_results"
    #: 「Unable to connect to indexer」：DNS、TLS、站掛了（502）。
    UNREACHABLE = "unreachable"
    OTHER = "other"


class SiteStage(StrEnum):
    """一站的結論來自哪一支（M4 票 44）。

    Prowlarr 加一站之前自己會再連一次，所以測試通過的站加入時照樣可能被拒（審計實測 Internet
    Archive）。頁 4 的主鍵把兩支串成一次，這兩種沒加進去的要分開說：測試就沒過的是那個站不通，
    測過而加不進去的多半是它時好時壞。
    """

    #: `indexer/test`（「測試」），或已經在的站重驗一次。
    TEST = "test"
    #: 新增那一支（「加入」）。
    ADD = "add"


class HealthStatus(StrEnum):
    """Route 或服務的最後檢查結果；`UNKNOWN` 表示尚未檢查過。"""

    UNKNOWN = "unknown"
    OK = "ok"
    FAILED = "failed"


class ServiceKind(StrEnum):
    """精靈與健康檢查認得的三個外部服務。字串同時是 compose 的服務名。"""

    JELLYFIN = "jellyfin"
    QBITTORRENT = "qbittorrent"
    PROWLARR = "prowlarr"


class ServiceOrigin(StrEnum):
    """使用者在精靈替一個服務選的來源（plan §9.3、brief §16.3）。逐服務選，沒有全局模式。

    **是使用者的選擇，不是 Berth 猜的**（2026-09-29 起，M4 票 15）。選完要測試；測試的狀態
    （還在啟動、逾時）是 `ConnectionState`，不是來源。
    """

    #: 套件內：compose 帶來的那一台，Berth 代為設定。
    BUNDLED = "bundled"
    #: 既有：使用者自己的服務。Berth 只用自己的分類，不寫它的帳密與全域偏好（M4 票 05）。
    EXISTING = "existing"


class ConnectionState(StrEnum):
    """選完之後那一次測試的結果（plan §9.3〈服務頁的共同形狀〉）。"""

    OK = "ok"
    FAILED = "failed"
    #: 套件內那一台還在啟動（連不上、503、回的不像它自己，M3 票 06g）：前端每 3 秒重測。
    WAITING = "waiting"
    #: 等超過 2 分鐘還沒起來。使用者按「重新測試」重算。
    TIMEOUT = "timeout"


class StepStatus(StrEnum):
    """精靈裡一個步驟的結果。逐條纜繩顯示，所以是封閉集合。"""

    #: 這一次真的做了它。
    OK = "ok"
    #: 已經是想要的樣子，這一次沒動它。重按精靈時大部分步驟都會是這個。既有服務上 Berth 不該動的
    #: 東西也是它——那裡「想要的樣子」就是使用者自己的值（既有 qBittorrent 的全域偏好，M4 票 05）。
    SKIPPED = "skipped"
    FAILED = "failed"
    #: 正在做。每一步開始前就寫進設定，UI 靠輪詢看得到序列走到哪裡。
    RUNNING = "running"
    #: 前面的步驟失敗或還沒輪到，這一步沒跑到。
    PENDING = "pending"


class StepFailure(StrEnum):
    """一條纜繩為什麼沒繫上（M4 票 21）。封閉集合：前端照它選一句人話，原文另放 `error`，
    收進「技術細節」。

    成熟產品（Home Assistant config flow、*arr）的做法：已知的失敗用代碼，由前端翻譯、掛在造成它的
    那一條上；原始例外只在未知情況出現——那就是 `UNEXPECTED`。參數（路徑、版本、媒體庫名）在
    `SetupStep.params`，不拼進英文句子。
    """

    # --- 服務那一端：adapter 的例外分類（`services.steps.failure_of`） ---
    #: 主機名解不到。
    NOT_DEPLOYED = "not_deployed"
    #: 解得到但連不上、逾時，或它這一次答不出來（5xx）。
    UNREACHABLE = "unreachable"
    #: 連得上，它說自己還在載入（503）。
    STARTING = "starting"
    #: 帳密或 API key 不被接受（401 / 403）。
    AUTH_REJECTED = "auth_rejected"
    #: qBittorrent 把 Berth 這台的 IP 封了（連續登入失敗，brief §20.2）。
    IP_BANNED = "ip_banned"
    #: 回的東西不是這個服務。
    PROTOCOL_MISMATCH = "protocol_mismatch"
    #: 位址寫 `https://`，那個 port 講的是 http / 位址沒寫協定（M4 票 25）。
    SCHEME_MISMATCH = "scheme_mismatch"
    SCHEME_MISSING = "scheme_missing"
    #: 它說沒有這個東西（404）。
    NOT_FOUND = "not_found"
    #: 版本比 Berth 的下限舊。`params.version` 是它的版本。
    VERSION_UNSUPPORTED = "version_unsupported"
    #: qBittorrent 不收這組 WebUI 帳密（5.2.0 起的長度與冒號規則，brief §20.2、M4 票 26）。只掛在
    #: 介面登入那一條上；原文（哪一條規則）在 `error`。
    LOGIN_REJECTED = "login_rejected"

    # --- Berth 自己判斷的 ---
    #: 還沒有憑證可測（TMDB 的 key 沒貼）。
    CREDENTIAL_MISSING = "credential_missing"
    #: 同名分類已存在而路徑不同，Berth 不覆寫。`params.category`、`params.path`。
    CATEGORY_CONFLICT = "category_conflict"
    #: 服務報的路徑在 Berth 的容器裡看不到：它不在 Berth 的共用根目錄底下（`/media/tv`），
    #: 沒掛進來。`params.path`。
    PATH_NOT_VISIBLE = "path_not_visible"
    #: 服務報的路徑在 Berth 的容器裡不存在，而它在 Berth 的共用根目錄底下（`/data/library/tv`）：
    #: 目錄被刪了或改了名，不是少了掛載（M4 票 25，`routes._visible`）。`params.path`。
    DIRECTORY_MISSING = "directory_missing"
    #: Berth 在那裡建不了目錄或寫不進探測檔。`params.path`。
    BERTH_CANNOT_WRITE = "berth_cannot_write"
    #: qBittorrent 校驗 Berth 寫的探測檔：一點都沒看到 / 讀不了 / 時限內沒校驗完（M4 票 19）。
    PROBE_UNSEEN = "probe_unseen"
    PROBE_UNREADABLE = "probe_unreadable"
    PROBE_UNSETTLED = "probe_unsettled"
    #: Jellyfin 已經沒有這個媒體庫了。`params.library`。
    LIBRARY_GONE = "library_gone"
    #: 媒體庫還在，但寫入目標已不是它的路徑。`params.library`、`params.path`。
    LIBRARY_PATH_GONE = "library_path_gone"
    #: Berth 寫的探測檔 Jellyfin 看不到。`params.path`。
    JELLYFIN_CANNOT_SEE = "jellyfin_cannot_see"
    #: 硬鏈接回 `EXDEV`：兩個目錄在 Berth 裡是不同掛載。
    CROSS_DEVICE = "cross_device"
    #: 硬鏈接失敗，不是 `EXDEV`（權限、檔案系統不支援）。
    LINK_FAILED = "link_failed"
    #: Prowlarr 拒絕加這一站：被 CloudFlare 擋 / 測試查詢沒結果 / 連不到站 / 其他（`SiteFailure`）。
    SITE_CLOUDFLARE = "site_cloudflare"
    SITE_NO_RESULTS = "site_no_results"
    SITE_UNREACHABLE = "site_unreachable"
    SITE_REJECTED = "site_rejected"
    #: 這一站不是 Berth 加得了的（不在推薦清單、也不是公開的 torrent 站）。
    SITE_NOT_OFFERED = "site_not_offered"
    #: 認不出來的例外。原文照樣在 `error`。
    UNEXPECTED = "unexpected"


class JellyfinStep(StrEnum):
    """Jellyfin 自動初始化序列的七步（plan §9.4）。順序即宣告順序，也是執行的順序。

    前六步在精靈第 1 步成立擁有者時跑，建媒體庫在泊位 1（M4 票 06，`services/jellyfin.py`
    的 `OWNER_STEPS` / `BERTH_STEPS`）。原本有第 8、9 步（裝 MergeVersions、記下兩個合併任務的
    Id）。12.x 原生合併多版本，插件在上面是空跑，所以整段移除了（票 14b、ADR-0002、§20.9）。
    """

    PUBLIC_INFO = "public_info"
    CONFIGURATION = "configuration"
    ADMIN_USER = "admin_user"
    REMOTE_ACCESS = "remote_access"
    COMPLETE = "complete"
    API_KEY = "api_key"
    LIBRARIES = "libraries"


class RouteCheck(StrEnum):
    """精靈第 5 步對一個 Route 跑的檢查（plan §9.5、brief §4.4）。順序即宣告順序，
    前一條斷了就不跑下一條——後面的檢查測的會是錯的路徑。

    健康頁的 Route 檢查用同一組（`health_checker`，票 10）。
    """

    #: qBittorrent 上這個 Route 的 category，帶自己的未完成目錄（M4 票 22）。已存在但 save path
    #: 或未完成目錄不同 → 衝突，不覆寫。
    CATEGORY = "category"
    #: qBittorrent 報的全域 save path 與這個 category 的路徑，在 Berth 內 `stat` 得到。
    DOWNLOAD_PATH = "download_path"
    #: 反過來：Berth 寫進分類路徑的探測檔，qBittorrent 那台讀得到（探針 torrent，M4 票 19）。
    DOWNLOAD_VISIBLE = "download_visible"
    #: Jellyfin 報的媒體庫路徑，在 Berth 內 `stat` 得到。
    LIBRARY_PATH = "library_path"
    #: Berth 在 Route 目標寫的探測檔，Jellyfin 那台也看得到（`Environment/ValidatePath`）。
    PROBE_VISIBLE = "probe_visible"
    #: complete 目錄與 Route 目標之間真的鏈接得起來，而且是同一個 inode。
    HARDLINK = "hardlink"


class QbittorrentStep(StrEnum):
    """頁 2 的纜繩（plan §9.3、§8.1）。值是 `app/setPreferences` 的鍵名。

    **只剩介面登入**（M4 票 32，ADR-0013）：Berth 不寫任何全域偏好。送單逐個 torrent 帶
    分類與 `autoTMM=true`，路徑與未完成目錄都開在 Berth 的分類上，全域的哪一個鍵都不影響它。
    """

    #: 套件內那一台的介面登入；既有的那一台記成 `skipped`。`web_ui_password` 只寫不讀。
    PASSWORD = "web_ui_password"


#: 頁 4 既有 Prowlarr 那一條纜繩的 key：連得上是站數（plan §9.3 第 6 步）。
PROWLARR_STEP = "prowlarr"

#: 精靈第 6 步「替 Prowlarr 介面設登入」那一條纜繩的 key（plan §9.3 第 6 步）。
#: **與 `PROWLARR_STEP` 分開**：那一條與站接不接得上無關，混在一起會讓「這一步
#: 做完了沒」把一條永遠存在的憑證步驟當成「至少接上了一個站」。
PROWLARR_LOGIN_STEP = "prowlarr_login"


class ConnectionReason(StrEnum):
    """測試結果的理由。UI 逐服務顯示，所以是封閉集合而不是自由文字。"""

    #: 連上了。qBittorrent 與 Prowlarr 的綠燈。
    CONNECTED = "connected"
    #: Jellyfin 連上了，而且還沒跑過自己的初始精靈（`StartupWizardCompleted=false`）：
    #: 擁有者表單是建立。
    SETUP_PENDING = "setup_pending"
    #: Jellyfin 連上了，已經有管理員：擁有者表單是登入。
    SETUP_COMPLETED = "setup_completed"
    #: 需要憑證：Prowlarr 的 API key 不被接受，或 qBittorrent 要帳密（套件內那一台就是
    #: 白名單沒生效）。
    AUTH_REQUIRED = "auth_required"
    #: qBittorrent 把 Berth 這台的 IP 封了（連續 5 次登入失敗，brief §20.2、票 10）。
    #: 與 `AUTH_REQUIRED` 分開的理由是**下一步不同**：帳密不對要去改設定，被封要等封鎖過期
    #: 或去 qBittorrent 的介面解除——改帳密只會再失敗五次，把封鎖時間重新算一輪。
    IP_BANNED = "ip_banned"
    #: Prowlarr 的 API key 拿不到：套件內的唯讀掛載與環境變數都沒有，使用者也還沒貼。
    API_KEY_MISSING = "api_key_missing"
    #: 主機名解不到。套件內的就是那個服務不在 compose 裡（從 `COMPOSE_PROFILES` 拿掉了）。
    NOT_DEPLOYED = "not_deployed"
    #: 主機名解得到但連不上。套件內的通常是容器還在啟動。
    UNREACHABLE = "unreachable"
    #: 連得上、是對的服務，但它說自己還在載入（Jellyfin 啟動中的 503，票 06g）。
    STARTING = "starting"
    #: 連得上但回的東西不是預期的服務。
    PROTOCOL_MISMATCH = "protocol_mismatch"
    #: 位址寫 `https://`，那個 port 講的是 http（M4 票 25）。
    SCHEME_MISMATCH = "scheme_mismatch"
    #: 位址沒寫 `http://` 或 `https://`（M4 票 25）。
    SCHEME_MISSING = "scheme_missing"
    #: 連得上、是對的服務，但版本比 Berth 的下限舊（Prowlarr，M4 票 17；Jellyfin，票 18）。
    #: 等不會好，要升級。`detail` 是它的版本。
    VERSION_UNSUPPORTED = "version_unsupported"
    #: 擁有者成立之後，存下的位址上回答的是另一台 Jellyfin（ServerId 不同，brief §20.15、
    #: M4 票 18）：擁有者、Berth 的 key 與媒體庫都在原本那一台。
    OTHER_SERVER = "other_server"
    #: qBittorrent 連上了，但讀不到 Berth 寫進共用根目錄（`/data`）的探測檔（M4 票 46）：它沒掛
    #: `/data`，或掛在別的宿主目錄。`detail` 是那條路徑。後面兩種同一個探針的另外兩個答案
    #: （`ProbeSight`）：檔在、它讀不了（權限）；期限內一直在校驗或排隊。
    DATA_UNSEEN = "data_unseen"
    DATA_UNREADABLE = "data_unreadable"
    DATA_UNSETTLED = "data_unsettled"


class PlanStatus(StrEnum):
    """一份 Import Plan 現在的位置（plan §2.3 的 `plans.status`）。

    **它與 Job 狀態回答的是不同的問題**：Job 說的是那個 torrent 走到哪一站，Plan 說的是
    「這一份決定被採信到什麼程度」。一筆 `review` 的 Job 一定有一份 `pending_review` 的
    Plan，但一份 `preplan` 的 Plan 底下的 Job 可能還在下載。
    """

    #: `metadata_ready` 時算的預估（brief §5.1）。沒有 mediainfo，也還沒有人採信它。
    PREPLAN = "preplan"
    #: 全部 high / medium 而且 Route 允許：不必問人（brief §6.5）。
    AUTO = "auto"
    PENDING_REVIEW = "pending_review"
    #: 使用者在 Review Queue 按了核准（M2）。
    APPROVED = "approved"
    REJECTED = "rejected"
    #: importer 已經逐檔套用完（票 12）。
    APPLIED = "applied"
    FAILED = "failed"


#: 一份 Plan 的決定**已經定案**的那幾種狀態：自動入庫、核准過、套用完或套用失敗。其餘三種
#: （預估、等審核、被拒絕正要重算）裡的每一列都還會變——那時候改一個檔案是 Plan 編輯的事，
#: 佇列上的 `unmatched` 與 `duplicate`、Media 詳情的修正入口也只給定案了的那些（M2 票 08）。
SETTLED_PLANS: frozenset[PlanStatus] = frozenset(
    {PlanStatus.AUTO, PlanStatus.APPROVED, PlanStatus.APPLIED, PlanStatus.FAILED}
)


class PlanEngine(StrEnum):
    """這一份 Plan 是誰算的（plan §2.3 的 `plans.engine`、brief §5.2）。"""

    RULES = "rules"
    #: AI 解析（M5；介面在 plan §4.5，M1 的實作永遠沒有意見）。
    AI = "ai"
    #: 使用者在 Review Queue 逐列改過（M2）。
    USER = "user"


class ReviewReason(StrEnum):
    """為什麼這一份 Plan 停下來等人（brief §5.2 的 `review_required(reason)`）。

    封閉集合而不是一句話：畫面要照理由說出**下一步**（PRODUCT 原則 4），而三種理由的
    下一步不一樣——低信心要人指定季集，被 Route 擋下的 medium 只要人點頭，
    而「這一包沒有東西可以入庫」多半表示送錯了 torrent。
    """

    #: 有檔案落在 low：季集推不出來、有衝突，或數量與 TMDB 對不上（brief §6.5）。
    LOW_CONFIDENCE = "low_confidence"
    #: 這條 Route 關掉了 medium 自動入庫（`routes.medium_auto_import`，brief §6.5）。
    MEDIUM_NOT_ALLOWED = "medium_not_allowed"
    #: 一個會被寫進媒體庫的檔案都沒有（整包 OST、整包光碟結構、整包對不到）。
    NOTHING_TO_IMPORT = "nothing_to_import"
    #: 目標路徑上已經有一個**別的**檔案（inode 不同，plan §3.3）。Berth 不覆寫媒體庫裡
    #: 不是它鏈接的東西（brief §5.3），所以停下來等人決定。
    TARGET_EXISTS = "target_exists"
    #: 一個 medium 自動入庫的檔案被管理員從 Review Queue 撤銷了（GLOSSARY.md 的 Audit）。
    #: 下一步是改那一列的季集或駁回，不是再點一次頭——這份 Plan 已經被說過一次「不對」。
    AUDIT_UNDONE = "audit_undone"
    #: 發佈時間與換算出的那一集的播出日對不上（M3 票 14，`parser.airing`）：季號、offset 或絕對編號
    #: 多半算錯了。下一步是改季集（從這裡套用到整個 RSS Series 在票 14b）；BD 版晚發這種對的也會
    #: 落在這裡，那時核准就好。
    AIR_DATE_CONFLICT = "air_date_conflict"
    #: mediainfo 量到的片長與 TMDB 那一集的片長差太多（M3 票 15，`parser.runtime`）：多半是 SP、
    #: OVA 或兩集合併的檔案被當成了一集正片。下一步是改那一列的處置或季集；片長其實沒錯的核准就好。
    RUNTIME_CONFLICT = "runtime_conflict"


class ReviewKind(StrEnum):
    """Review Queue 上一列是哪一種事（plan §6 review 群組，2026-09-22 定）。

    M2 開頭定了五種，雖然票 06 只填 `audit` 與 `issue`：佇列的排序與畫面的分組都照這幾種定
    （`REVIEW_PRIORITY`），後面兩票只是把列填進去，不改形狀。**`issue` 在 M3 票 05 拿掉**（
    ADR-0006）：Issue 只在 `/issues`，這一頁是「入庫要人決定」的那幾種。
    """

    #: 低信心的 Plan，逐檔可改（票 07）。
    PLAN = "plan"
    #: medium 自動入庫、等人確認的檔案（GLOSSARY.md 的 Audit）。
    AUDIT = "audit"
    #: 對不到的檔案（票 08）。
    UNMATCHED = "unmatched"
    #: Tags 完全相同的兩個版本（票 08）。
    DUPLICATE = "duplicate"


#: 佇列的排序鍵：**需要人動手的排前面**（plan §6）。`plan` 與 `unmatched` 不處理就卡著一筆
#: 下載；`audit` 與 `duplicate` 已經在媒體庫裡，只是等人看一眼。同一級之內舊的在前。
REVIEW_PRIORITY: dict[ReviewKind, int] = {
    ReviewKind.PLAN: 0,
    ReviewKind.UNMATCHED: 0,
    ReviewKind.AUDIT: 1,
    ReviewKind.DUPLICATE: 1,
}


class AuditReason(StrEnum):
    """`audit` 那一類的理由（`GET /review` 每一列的 `reason.code`）。

    **封閉集合**（同 `JellyfinRequest`）：理由是給畫面挑句子的 code，不是後端
    拼好的一句話（M2 票 06）。解析器那幾句英文的 `reasons` 是原文，放在列上的 `notes`。
    """

    #: 信心是 medium，而這條 Route 允許 medium 自動入庫（brief §6.5）。
    MEDIUM_AUTO_IMPORTED = "medium_auto_imported"
    #: RSS Series 的第一批：信心不論高低都等人看一眼季號與集數（brief §15，M3 票 13）。
    FIRST_BATCH = "first_batch"


class FirstBatchBasis(StrEnum):
    """還在等人的第一批，季集是怎麼讀出來的（M4 票 11，`services.first_batch.asks`）。審核頁那一組與
    作品頁的「第一批待確認」照它挑一句「在問什麼」。"""

    #: 照檔名：寫明的季號，或只寫集號而對到第一季；集號就是檔名寫的。
    LITERAL = "literal"
    #: 照 RSS Series 上設的季號或集號偏移。
    SERIES = "series"
    #: 絕對編號換算成季集。
    ABSOLUTE = "absolute"
    #: 依播出的輪次換算：虛擬季、cour 標記、以發佈時間推測的重數。
    RUNS = "runs"
    #: 季號由篇章名（或「最終季」）讀出。
    ARC = "arc"
    #: 這一批裡不只一種讀法。
    MIXED = "mixed"


class UnmatchedReason(StrEnum):
    """`unmatched` 那一類的理由（`GET /review` 每一列的 `reason.code`，M2 票 08）。

    **只有一種**（同 `AuditReason`）：為什麼對不到是那一列 Plan Item 的理由（`reasons`），這一格只說
    這一列在等什麼——它留在 complete 原位，等人指派、標記或忽略（brief §7.4）。
    """

    #: 對不到任何一集，沒有入庫，留在 complete 原位。
    LEFT_IN_PLACE = "left_in_place"


class DuplicateReason(StrEnum):
    """`duplicate` 那一類為什麼停下來（brief §7.8）。兩種的後果不一樣，畫面各說各的。"""

    #: 同一集、同一組 Tags：與媒體庫裡那一份是同一個版本。
    SAME_VERSION = "same_version"
    #: 同一個起始集、結束集不同（`S01E03-E04` 對 `S01E03`）。Jellyfin 12 的版本分組鍵只有季號與
    #: 集號，會把兩者併成同一集的兩個版本，後面那一集從集列表消失（brief §20.9）。
    SPAN_CLASH = "span_clash"


class DuplicateDecision(StrEnum):
    """`duplicate` 那一類按得了的三顆（brief §7.8）。"""

    #: 新的那一份進媒體庫，舊的那一條鏈接拆掉、帳本那一列改指新的來源。
    REPLACE = "replace"
    #: 兩份都留著。完全相同的那一種，新的檔名多一個序號標籤（`[2]`，2026-09-23 使用者拍板）。
    KEEP_BOTH = "keep_both"
    #: 不要新的那一份：它留在 complete 原位，這一列從佇列上消失。
    SKIP = "skip"


class AuditAction(StrEnum):
    """`audit` 那一類按得了的兩顆（brief §6.5：「一鍵撤銷或確認」）。"""

    #: 它是對的：清掉兩處旗標，檔案留在媒體庫裡。
    CONFIRM = "confirm"
    #: 它是錯的：拆掉硬鏈接、刪掉帳本那一列，這一筆回到 `review`。
    UNDO = "undo"


class PlanDecision(StrEnum):
    """`plan` 那一類按得了的兩顆（plan §3.1 `review` 的兩條出邊，M2 票 07）。"""

    #: 照提案入庫（逐列改過的照改過的）：`review → importing`。
    APPROVE = "approve"
    #: 丟掉這一份、重新規劃：`review → completed`，規劃器整份重算。
    REJECT = "reject"


# 以下三組是 `{reason, detail}` 那一格的 `reason`（plan §6）：理由翻譯、原文不翻譯。
#
# **它們是 enum 而不是字串字面值**，因為前端要照每一種說出自己的下一步（PRODUCT 原則 4），
# 而它從 OpenAPI 取這份集合（`web/src/api/schema.d.ts`）。字串的時候前端只能自己抄一份，
# 後端加一種理由不會有任何東西紅——畫面上就少一句話（M2 票 02）。


class JobRefusal(StrEnum):
    """送單、重試或重新規劃在做出任何改變之前就停下來了（`services/jobs.py`、`services/plan.py`）。

    **qBittorrent 收不下不在這裡**：那時 Job 已經建好了，狀態是 `submit_failed` 加上原文，
    列上有一顆重試（plan §3.1）。這裡的每一種都是「還沒開始就停住」。
    """

    #: `tv:<tmdb>` / `movie:<tmdb>` 在 Berth 手上沒有對應的 Media。
    MEDIA_MISSING = "media_missing"
    #: 送單指定的 Route 不在了、這一筆 Job 記著的那一條被刪了，或這部作品一條放得進的 Route 都沒有
    #: （M5.6 票 04：Route 由伺服器在提出時定）。
    ROUTE_MISSING = "route_missing"
    #: 劇集只進得了 tvshows 媒體庫、電影只進得了 movies（`collection_type_for`）。
    ROUTE_KIND_MISMATCH = "route_kind_mismatch"
    #: Route 停用中。
    ROUTE_DISABLED = "route_disabled"
    #: Route 上一次檢查是紅的——送出去也一定進不了庫。
    ROUTE_UNHEALTHY = "route_unhealthy"
    #: 索引站給不出那一份 torrent（連結過期、站台掛了）。
    SOURCE_UNAVAILABLE = "source_unavailable"
    #: 送單帶的來源 id 不在 Berth 手上：記著它的那段時間過了，或 Berth 重啟過（M4 票 79，
    #: `services/sources.py`）。下一步是再搜一次。
    SOURCE_EXPIRED = "source_expired"
    #: 沒有這個 hash 的 Job。
    JOB_MISSING = "job_missing"
    #: 這個狀態不能重試（plan §3.1 只給 `submit_failed` 與 `import_failed`）。
    NOT_RETRYABLE = "not_retryable"
    #: 正在照著那一份計劃動檔案，重算會讓兩邊指向不同的地方（票 12）。
    NOT_REPLANNABLE = "not_replannable"
    #: 要向 qBittorrent 動手而它問不到。刪除範圍勾了「移除 torrent」時它是**先決條件**：
    #: 檔案刪了而 torrent 還在做種的話，下一次重新檢查就把整包再抓一遍。
    CLIENT_UNREACHABLE = "client_unreachable"
    #: 刪除範圍勾了「刪除 complete 檔案」卻沒勾「從 qBittorrent 移除 torrent」（brief §9.2）。
    #: 檔案在 torrent 底下被抽走時 qBittorrent 會報 `missingFiles`，而它下一次重新檢查就把
    #: 那幾個檔案再抓一遍——刪了等於沒刪，只多繞了一圈流量。
    DELETE_FILES_REQUIRES_REMOVE_TORRENT = "delete_files_requires_remove_torrent"
    #: 這一筆不能重新入庫（`services/jobs.reimportable`）：還在下載、還在規劃或入庫中的那一份不能
    #: 從頭再來，送單都還沒成的那一筆 complete 裡什麼都沒有，沒下載完就被移除的那一筆 complete 裡
    #: 只有殘件（M2 票 10）。
    NOT_REIMPORTABLE = "not_reimportable"
    #: 重新入庫的 Import Source（complete 裡那一包）不在了，或裡面一個檔案都沒有。
    #: 什麼都還沒動：沒有檔案可以規劃，退回 `completed` 只會得到一份空的 Plan（M2 票 10）。
    CONTENT_MISSING = "content_missing"
    #: 按下去之後這一筆被別處改過了（另一個分頁剛刪掉它、背景迴圈剛推進它）：它按下去時看到的
    #: 狀態已經不是現在的狀態，compare-and-set 輸了。什麼都還沒動，重新看一次再決定（M3 票 01）。
    MOVED_ON = "moved_on"
    #: incomplete 根目錄所在的檔案系統剩下的空間低於 `DiskSettings.min_free_gb`（M3 票 04）。
    #: RSS 送單沒有人按確認，所以這個門檻不只開 `low_disk_space` Issue，也擋送單；`0` 是不量。
    LOW_DISK_SPACE = "low_disk_space"
    #: 這個 hash 有一筆刪除過、紀錄還在的 Job（`removed`，M3 票 04）。`detail` 是那一筆的 hash。
    #: 紀錄還在就是還沒決定要不要再下載：重新入庫或連紀錄一起刪掉之後再送，都要管理員。
    JOB_REMOVED = "job_removed"
    #: 這一筆停在審核，而按的人不是管理員（M3 票 04）。在 `review` 重算會丟掉管理員逐列改過、
    #: 撤銷過的那一份，而審核本來就是管理員的事（plan §6）。其他狀態的重算照舊誰都按得了。
    REVIEW_NEEDS_ADMIN = "review_needs_admin"


class RouteRefusal(StrEnum):
    """Route 設定頁與精靈第 5 步的一個命令做不下去（`services/routes.py`、票 14、14a）。

    前六種發生在建立的路上（媒體庫與路徑向 Jellyfin 現查），後四種是對既有的那一條動手時。
    """

    #: Jellyfin 上已經沒有這個媒體庫了。
    LIBRARY_MISSING = "library_missing"
    #: Berth 只寫入電影與劇集類型的媒體庫（`SUPPORTED_TYPES`）。
    LIBRARY_UNSUPPORTED = "library_unsupported"
    #: 目標必須是這個媒體庫回報的路徑之一（brief §4.1）。
    TARGET_NOT_IN_LIBRARY = "target_not_in_library"
    #: 那條路徑已經是另一條 Route 的寫入目標。
    TARGET_TAKEN = "target_taken"
    #: 現查的那一刻問不到 Jellyfin。
    JELLYFIN_UNREACHABLE = "jellyfin_unreachable"
    #: 套件內清單上的媒體庫在 Jellyfin 上沒有任何資料夾（M4 票 31）：重新整理不會好，要去補資料夾。
    LIBRARY_WITHOUT_PATH = "library_without_path"
    #: 沒有這個 id 的 Route，或檢查途中它被刪掉了。
    ROUTE_MISSING = "route_missing"
    #: 還有 Job 或帳本指著它。拒絕另帶 `jobs`、`ledger_entries` 兩個數字。
    ROUTE_IN_USE = "route_in_use"
    #: 從停用改成啟用，而檢查是紅的。
    ROUTE_UNHEALTHY = "route_unhealthy"
    #: 同一時間的建立撞上唯一索引。選擇本身沒錯，再按一次就好。
    ROUTE_CONFLICT = "route_conflict"


class BerthPathFailure(StrEnum):
    """既有 Jellyfin 的一個媒體庫加不上 Berth 路徑（`jellyfin.add_berth_paths`，M4 票 19）。

    Jellyfin 對加不上的路徑只回 404 + `Error processing request.`（brief §20.7），說不出原因；
    這幾種是 Berth 自己分得出來的。
    """

    #: 那台 Jellyfin 已經沒有這個媒體庫了。
    LIBRARY_MISSING = "library_missing"
    #: Berth 在自己的容器裡建不出那個目錄：berth 少了掛載，或那裡寫不進去。
    DIRECTORY = "directory"
    #: Berth 建好目錄、寫了探測檔，Jellyfin 說它看不到：它沒掛同一個父目錄。
    JELLYFIN_CANNOT_SEE = "jellyfin_cannot_see"
    #: Jellyfin 連不上或拒絕了這一支。原文在 `error`。
    JELLYFIN = "jellyfin"
    #: 那條路徑已經是另一個媒體庫的（兩個名字算出同一個 slug，M4 票 64）：同一個資料夾給兩個媒體庫，
    #: 兩邊會掃到同一批檔案。佔著它的媒體庫名在 `error`。
    PATH_TAKEN = "path_taken"


class BundledLibraryRefusal(StrEnum):
    """套件內 Jellyfin 的媒體庫清單存不下來（`services/jellyfin.py`、M3 票 06f）。

    精靈的剖面在送出之前就用同一組規則擋（`web/src/setup/libraryRules.ts`），這裡是後端
    那一份。每一種都指得出是哪一列（`row`），清單本身是空的那一種除外。
    """

    #: 一列都沒有：精靈要建至少一個媒體庫，第 5 步才有 Route 可建。
    EMPTY = "empty"
    NAME_MISSING = "name_missing"
    #: 名稱重複（不分大小寫）。Jellyfin 不拒絕同名，會長出 `Movies2`（brief §20.7）。
    NAME_TAKEN = "name_taken"
    FOLDER_MISSING = "folder_missing"
    #: 資料夾重複（不分大小寫：Windows 與 macOS 的檔案系統不分）。兩個媒體庫會掃同一個目錄。
    FOLDER_TAKEN = "folder_taken"
    #: 資料夾是 `library_root` 底下的一層：有 `/`、`\`、或是 `.`、`..` 就跳出去或往下鑽了。
    FOLDER_OUTSIDE_ROOT = "folder_outside_root"
    #: 資料夾裡有 Windows 不收的字元（`<>:"|?*`、控制字元，brief §4.5）。
    FOLDER_CHARACTERS = "folder_characters"
    #: 已經在 Jellyfin 建好的那一列被改了或刪了。那一列要去 Jellyfin 改（票 06f）。
    BUILT_CHANGED = "built_changed"


class ChoiceRefusal(StrEnum):
    """服務頁的選擇不成立（`services/setup.choose_service`，M4 票 15）。"""

    #: 擁有者成立之後改 Jellyfin 的來源：擁有者是那一台上的帳號，換一台等於換擁有者
    #: （shape 時拍板）。同一個來源換位址可以。
    JELLYFIN_OWNED = "jellyfin_owned"
    #: 擁有者成立之後的新位址上是另一台 Jellyfin（ServerId 不同，brief §20.15、M4 票 18）。
    #: 沒有存。`detail` 是那一台的 `ServerName`。
    OTHER_SERVER = "other_server"
    #: 擁有者成立之後的新位址沒有回答它是哪一台（連不上、不是 Jellyfin）：認不出是不是同一台，
    #: 所以沒有存。`detail` 是那一次測試的 `ConnectionReason`。既有的位址連不上是下面那一種；
    #: 這一種剩套件內 compose 位址換了，以及原本那一台認不出（票 18 之前的擁有者）。
    UNVERIFIED = "unverified"
    #: 既有服務那一次測不過，什麼都沒存（測過才存，M4 票 45）。`detail` 是那一次的
    #: `ConnectionReason`，整份結論另外帶在 `attempt`：畫面照它把錯誤標在位址或憑證欄。
    CONNECTION_FAILED = "connection_failed"
    #: 換 qBittorrent 時勾了移除空分類，原本那一台卻沒答上來或沒收下（M4 票 65）：沒有移除，也沒有
    #: 換台。`detail` 是原文。
    CATEGORIES_NOT_REMOVED = "categories_not_removed"


class InterfaceLoginRefusal(StrEnum):
    """套件內 qBittorrent / Prowlarr 的介面登入沒寫（M4 票 15 的「沿用 Jellyfin 帳密」）。"""

    #: 勾了沿用，但 Jellyfin 不認這個密碼是擁有者的。兩台都沒被寫。
    OWNER_PASSWORD = "owner_password"
    #: 勾了沿用，但 Jellyfin 連不上，驗不了。`detail` 是原文。
    JELLYFIN_UNREACHABLE = "jellyfin_unreachable"


class OwnerRefusal(StrEnum):
    """精靈第 1 步「擁有者」做不下去（`services/setup.claim_owner`、M4 票 06）。

    擁有者就是 Jellyfin 的管理員（brief §11、ADR-0012）：帳密交給 Jellyfin 驗，
    Berth 自己不存。
    """

    #: 還不知道 Jellyfin 在哪裡：探測中、逾時，或探不到而使用者還沒填位址。
    JELLYFIN_UNRESOLVED = "jellyfin_unresolved"
    #: Jellyfin 不認這組帳密。帳號不存在與密碼錯誤是同一種（`auth.InvalidCredentialsError`）。
    INVALID_CREDENTIALS = "invalid_credentials"
    #: 帳密對，但這個人不是 Jellyfin 管理員。擁有者要改得動設定，一般使用者不行。
    NOT_ADMINISTRATOR = "not_administrator"
    #: Jellyfin 那一段序列有一步失敗（版本太舊、連不上、建不了 API key）；`detail` 是原文。
    JELLYFIN_FAILED = "jellyfin_failed"
    #: 擁有者已經成立（M4 票 18）：這一支不重建擁有者。換 API key 的重新登入是另一支
    #: （`POST /setup/jellyfin/connect`）。
    OWNER_EXISTS = "owner_exists"
    #: 表單帶的位址或 ServerId 與 Berth 現在要連的那一台不同（M4 票 28）：擁有者成立前頁 1 是
    #: 匿名的，別人在你填表時換了目標。帳密沒有送出去，重新測試再送。
    TARGET_CHANGED = "target_changed"


class AccessRefusal(StrEnum):
    """替 session 那個人讀寫 Jellyfin 時被擋下來（`services/jellyfin_access.py`，M1.5 票 03）。

    權限的判定全部在那一處，這裡是它攤給畫面的四種答案加上一種參數錯誤。**說得出理由的拒絕
    是答案不是故障**，所以前端拿到它就不重試（`retryUnlessRefused`）。
    """

    #: 帳號在 Jellyfin 被停用或刪除（M2 票 11）；Berth 已經刪掉他的每一張 session。
    ACCOUNT_DISABLED = "account_disabled"
    #: 這位使用者看不到這個媒體庫。**沒有權限與不存在是同一個回應。**
    LIBRARY_NOT_VISIBLE = "library_not_visible"
    #: 這位使用者看不到這個 item，或根本沒有這個 item。
    ITEM_NOT_VISIBLE = "item_not_visible"
    #: 問不到 Jellyfin。
    JELLYFIN_UNREACHABLE = "jellyfin_unreachable"
    #: 排序鍵不在這一種媒體庫的選單上（票 06）。前端照 `sorts` 畫選單，所以只有手改的
    #: 網址走得到；Jellyfin 自己對打錯的參數是靜靜換一種順序，所以由 Berth 擋。
    SORT_NOT_OFFERED = "sort_not_offered"


class IssueRefusal(StrEnum):
    """對一件 Issue 動手或按下對帳時，在做出任何改變之前就停下來了（M2 票 05）。

    **修復失敗不在這裡**：`relink_failed` 是例外——硬鏈接這一步真的碰了磁碟才知道成不成，
    而它的原文（`errno` 與哪兩個掛載）正是使用者要看的那一句，包成別的字串等於丟掉它
    （plan §8.6）。其餘每一種都是「還沒開始就停住」。
    """

    #: 沒有這個 id 的 Issue。
    ISSUE_MISSING = "issue_missing"
    #: 這一件已經處理過了（`resolved` / `ignored`）。多半是另一個分頁先按了。
    ISSUE_NOT_OPEN = "issue_not_open"
    #: 這一種 Issue 沒有這一顆（`ISSUE_ACTIONS`），或這一筆現在按不了它——「連 complete
    #: 一起刪」要有一筆還在的 Job，而重新入庫建出來的帳本沒有（`ledger.job_hash` 是弱引用）。
    ACTION_NOT_AVAILABLE = "action_not_available"
    #: 要重新鏈接，而 complete 裡那個來源檔也不在了。**兩邊都沒有就不是鏈接的事**，
    #: 使用者要按的是另外兩顆。
    SOURCE_MISSING = "source_missing"
    #: 鏈接真的做了但沒成（跨掛載、權限、目標被佔）。`detail` 是系統原文。
    RELINK_FAILED = "relink_failed"
    #: 要向 qBittorrent 動手而它問不到（「連 complete 一起刪」的先決條件，brief §9.2）。
    CLIENT_UNREACHABLE = "client_unreachable"
    #: 上一輪對帳還在跑。**不排隊**：排隊的那一輪看到的會是同一份磁碟（plan §3.2）。
    RECONCILE_RUNNING = "reconcile_running"
    #: 要刪的那個 complete 目錄現在有主了（qBittorrent 上某個 torrent、Berth 的某一筆 Job 或
    #: 帳本上的一列指著它）。偵測與按下去之間隔了一段時間，而刪錯的代價是別人正在做種的資料。
    IN_USE = "in_use"
    #: 要以硬鏈接取代，而媒體庫那一份與來源現在大小不一樣了（多半是被轉碼覆蓋）。
    SIZE_DIFFERS = "size_differs"
    #: 要請 Jellyfin 掃描媒體庫而它問不到（或它沒有那個排程任務）。
    JELLYFIN_UNREACHABLE = "jellyfin_unreachable"
    #: 刪除真的做了但沒成（權限、唯讀掛載）。同 `relink_failed`，`detail` 是系統原文。
    DELETE_FAILED = "delete_failed"
    #: 重新送單時，存下來的下載連結拿不回同一個 torrent（索引站的代理連結過期了、或它現在
    #: 給的是另一個 hash）。什麼都還沒動。
    SOURCE_UNAVAILABLE = "source_unavailable"
    #: 重新送單真的送了，qBittorrent 不收（409 / 415）。同 `relink_failed`，`detail` 是原文；
    #: 那一筆現在是 `submit_failed`，這一件仍然開著、再按一次就是再送一次。
    RESUBMIT_FAILED = "resubmit_failed"
    #: 重新送單時那一筆的 Route 用不了（被刪了、停用了、紅著、改收別種作品）：送出去也入不了庫。
    #: 與第一次送單同一組前提（`services/jobs.check_route`）。
    ROUTE_UNUSABLE = "route_unusable"
    #: 認領類的兩顆要帶一部作品，而這一次沒帶、或 Berth 在 TMDB 上找不到它（票 10）。
    MEDIA_REQUIRED = "media_required"
    #: 「認領進帳本」配不上（`ClaimMiss`，`detail` 是那一種的值）。那一件照舊開著（票 10）。
    UNCLAIMABLE = "unclaimable"


class PlanRefusal(StrEnum):
    """逐列改 Plan、核准或拒絕時，在做出任何改變之前就停下來了（M2 票 07）。

    **改動不合法是拒絕，不是默默接受**（票面驗收）：集數範圍反了、動作與檔案分類矛盾，後端都
    說得出是哪一種，畫面照它說下一步。`detail` 是那一列的檔名或那條撞上的路徑，不翻譯。
    """

    #: 沒有這個 id 的 Plan（多半是重新規劃把它換掉了，或那筆下載被刪了）。
    PLAN_MISSING = "plan_missing"
    #: 這一份已經不在等人了：另一個分頁先核准或拒絕了，或那筆下載已經離開 `review`。
    NOT_PENDING = "not_pending"
    #: 這份 Plan 裡沒有這個 id 的列。
    ITEM_MISSING = "item_missing"
    #: 這一列已經鏈接進媒體庫了；改它要拆舊鏈接，那是重新匹配的事（票 08）。
    ITEM_APPLIED = "item_applied"
    #: 這個處置與檔案的分類矛盾（`EDITABLE_ACTIONS`）：字型不會變成一集。
    ACTION_NOT_ALLOWED = "action_not_allowed"
    #: 劇集的一列要入庫，就要有季與起始集。
    EPISODE_REQUIRED = "episode_required"
    #: 迄集比起集小。
    EPISODE_RANGE_REVERSED = "episode_range_reversed"
    #: 季集只屬於劇集的入庫：電影、特典、略過、對不到都沒有季集可填。
    EPISODE_NOT_ALLOWED = "episode_not_allowed"
    #: 這份 Plan 沒有作品快照，算不出任何目標路徑，所以沒有東西寫得進媒體庫。
    MEDIA_MISSING = "media_missing"
    #: 兩列會寫到同一條路徑（brief §6.4 第 5 點）。`detail` 是那條路徑。
    TARGET_CLASH = "target_clash"
    #: 核准時還有列沒有決定：沒有提案的待審核列（光碟、推不出季集）。`detail` 是那幾個檔名。
    UNDECIDED = "undecided"
    #: 「套用到這個 RSS Series」而這一份不是 RSS Series 送的（或那個 Series 已經刪了，M3 票 14b）。
    NOT_FROM_SERIES = "not_from_series"
    #: 「套用到這個 RSS Series」而檔名讀不出集號：算不出 offset（同 `RematchRefusal` 的那一種）。
    NO_EPISODE_NUMBER = "no_episode_number"


class RematchRefusal(StrEnum):
    """改一個檔案的處置（`POST /files/rematch`）或決定一個重複版本時，在改任何東西之前停下來了
    （M2 票 08）。

    `link_failed` / `unlink_failed` 是例外，理由同 `ReviewRefusal.UNLINK_FAILED`：要真的碰了磁碟才
    知道成不成，而那時**什麼紀錄都還沒改**——先鏈接、成了才拆舊的、都成了才寫帳本。
    """

    #: 沒有這一列帳本（多半是另一個分頁先改掉或撤銷了）。
    LEDGER_MISSING = "ledger_missing"
    #: 沒有這一個 Job 檔案。
    FILE_MISSING = "file_missing"
    #: 這個檔案現在不是「對不到」（另一個分頁先指派了，或它本來就入庫了——那要帶 `ledger_id`）。
    NOT_UNMATCHED = "not_unmatched"
    #: 這一筆的 Plan 還在等審核：那時候改它是 Plan 編輯的事（`PUT /plans/{id}/items`）。
    PLAN_PENDING = "plan_pending"
    #: 沒有這一列 Plan Item，或它不是（或已經不是）一個待決定的重複版本。
    NOT_DUPLICATE = "not_duplicate"
    #: 處置與檔案分類矛盾（`REMATCH_ACTIONS`）。
    ACTION_NOT_ALLOWED = "action_not_allowed"
    #: 劇集的指派要季號與起始集。
    EPISODE_REQUIRED = "episode_required"
    #: 結束集比起始集小。
    EPISODE_RANGE_REVERSED = "episode_range_reversed"
    #: 帶了季集，而這個處置（或這部電影）沒有季集可言。
    EPISODE_NOT_ALLOWED = "episode_not_allowed"
    #: 這個檔案不屬於任何一部作品，或那一部的快照不在了——算不出目標路徑。
    MEDIA_MISSING = "media_missing"
    #: 收它的 Route 不在了。
    ROUTE_MISSING = "route_missing"
    #: 目標路徑上已經有一個別的檔案（另一個來源的鏈接，或不是 Berth 放的）。Berth 不覆寫它。
    TARGET_TAKEN = "target_taken"
    #: 來源檔案不在了，或硬鏈接建不起來。`detail` 是系統原文。
    LINK_FAILED = "link_failed"
    #: 舊的那一條鏈接拆不掉。`detail` 是系統原文；新的那一條已經收回，帳本沒改。
    UNLINK_FAILED = "unlink_failed"
    #: 要「套用到這個 RSS Series」，而這個檔案不是 RSS Series 送的（或那個 Series 不在了）。
    #: M3 票 13。
    NOT_FROM_SERIES = "not_from_series"
    #: 要套用到 RSS Series，而檔名讀不出集號：沒有原本的集號就算不出 offset。`detail` 是檔名。
    NO_EPISODE_NUMBER = "no_episode_number"


class ReviewRefusal(StrEnum):
    """確認或撤銷一個 audit 時，在做出任何改變之前就停下來了（M2 票 06）。

    `unlink_failed` 是例外，理由與 `IssueRefusal.RELINK_FAILED` 相同：移除要真的碰了磁碟才
    知道成不成，而它的原文（權限、路徑逃出 Route）正是使用者要看的那一句。那一次失敗時帳本
    那一列與 Job 都沒動——先拆鏈接、成了才改紀錄。
    """

    #: 沒有這個 id 的帳本列。多半是另一個分頁先撤銷了。
    LEDGER_MISSING = "ledger_missing"
    #: 這一列沒有 `audit` 旗標（已經被確認過，或本來就是 high）。
    NOT_AUDITED = "not_audited"
    #: 硬鏈接拆不掉。`detail` 是系統原文。
    UNLINK_FAILED = "unlink_failed"


class FeedKind(StrEnum):
    """Feed 是哪一站的 RSS（plan §2.4、§8.5）。每一種一個 adapter（`adapters/rss/`）。

    只列**已經有 adapter** 的那幾種（generic 之後）。加 Feed 時由網址的主機認出來
    （`services/rss.kind_of`），認不出來的是 `feed_unsupported`。
    """

    MIKAN = "mikan"
    #: 搜尋 feed 與使用者 feed（M3 票 11）。
    NYAA = "nyaa"
    #: 搜尋 feed（M3 票 11）。
    ACGRIP = "acgrip"


class FeedItemStatus(StrEnum):
    """一筆 Feed Item 走到哪了（`GLOSSARY.md`、plan §2.4）。

    `new`（還沒比對）沒有建：一筆 Item 寫下的那一刻就已經認出 RSS Series、看過排除條件，
    沒有「還沒比對」這一段（M3 票 10）。
    """

    #: 它的 RSS Series 還沒綁到作品：留著不送，綁定之後才送（brief §15）。
    UNBOUND = "unbound"
    #: Series 綁好了，還沒送成（上一次送單被拒時 `error` 是原文，下一輪再送）。
    MATCHED = "matched"
    #: 送出去了，`job_hash` 是那一筆。
    DOWNLOADED = "downloaded"
    #: 排除條件擋下了（`skip_json` 說哪一層的哪一條）。寫下的那一刻看，或規則收緊時看還沒送的
    #: 那幾筆；放寬規則不把它放回來（brief §15）。
    EXCLUDED = "excluded"
    #: 去重擋下了：同一個 torrent 已經送過、或帳本已有同一個版本（`skip_json` 說是哪一種）。
    DUPLICATE = "duplicate"
    #: 新 Feed 的第一輪選了「只追之後的」：選的那一刻已經在 feed 裡的，不送（brief §15、M3 票 11）。
    PASSED = "passed"


class PrimeMode(StrEnum):
    """新 Feed 的第一輪預覽選了哪一個（brief §15「補舊集」最後一句、M3 票 11）。"""

    #: 全部下載：第一輪留著的照一般規則送（綁好的當場送，待綁定的綁定之後送）。
    ALL = "all"
    #: 只追之後的：選的那一刻已經在 feed 裡的都不送，之後才出現的照一般規則送。
    LATER = "later"


class RssRefusal(StrEnum):
    """`/rss` 的一個命令在做出任何改變之前就停下來了（`services/rss.py`、M3 票 08）。

    綁定之後的送單被拒**不在這裡**：綁定本身成立，那幾筆 Feed Item 留在 `matched` 帶著原文，
    下一輪輪詢再送（`docs/specs/m3/rss-shape.md` §3）。
    """

    #: 沒有這個 id 的 Feed。多半是另一個分頁先刪了。
    FEED_MISSING = "feed_missing"
    #: 網址不是認得的來源（`mikanani.me`、`nyaa.si`、`acg.rip`），或根本不是 http(s) 網址。
    FEED_UNSUPPORTED = "feed_unsupported"
    #: 同一個網址已經是一個 Feed 了。
    FEED_DUPLICATE = "feed_duplicate"
    #: 沒有這個 id 的 RSS Series。
    SERIES_MISSING = "series_missing"
    #: 這個 RSS Series 已經綁在一部作品上。要換作品先解除綁定。
    SERIES_BOUND = "series_bound"
    #: `tv:<tmdb>` / `movie:<tmdb>` 在 Berth 手上沒有對應的 Media（畫面先打 `GET /media/{id}`
    #: 讓它長出來，資料夾名才有得預覽）。
    MEDIA_MISSING = "media_missing"
    #: 指定的 Route 不在了，或這部作品一條放得進的 Route 都沒有（M5.6 票 04：Route 由伺服器在提出
    #: 時定）。
    ROUTE_MISSING = "route_missing"
    #: Route 停用中。
    ROUTE_DISABLED = "route_disabled"
    #: 劇集只進得了 tvshows 媒體庫、電影只進得了 movies（`collection_type_for`）。
    ROUTE_KIND_MISMATCH = "route_kind_mismatch"
    #: Feed 的這一種（`detail` 是 `tv` / `movie`）有啟用中的 Route，卻沒說送進哪一條（M4 票 105，
    #: 照 Sonarr Import List 的 Root Folder 必填）。
    ROUTE_REQUIRED = "route_required"
    #: 一條排除條件寫壞了（空白、正則編譯不過、不認得的旗標）。`detail` 是 `<規則>: <原因>`，
    #: 原因是 Python `re` 的原文。儲存時就擋，不等到輪詢時才炸（M3 票 10）。
    RULE_INVALID = "rule_invalid"
    #: 這個 Feed 的第一輪已經選過了（另一個分頁先選了）。
    FEED_PRIMED = "feed_primed"
    #: 「只追之後的」當場讀不到 feed：不知道「之前」是哪幾筆，就不決定。`detail` 是原文。
    FEED_UNREACHABLE = "feed_unreachable"
    #: 這個 Feed 還沒讀過，不收「全部下載」：沒看過的東西不讓人選（M3 票 11）。
    FEED_UNREAD = "feed_unread"
    #: 讀得到，但回的不是 RSS（站上的網頁、登入頁、Cloudflare 的錯誤頁）。多半是貼了頁面的網址而
    #: 不是它的 RSS 連結。`detail` 是原文（M3 票 18）。
    FEED_NOT_RSS = "feed_not_rss"
    #: 沒有這個 id 的 Feed Item。多半是它的 Feed 被刪了（M4 票 111）。
    ITEM_MISSING = "item_missing"
    #: 只放行 `excluded` 的那一筆（M4 票 111）：已送出、重複、等著送的都不必或不能放行。
    #: `detail` 是它現在的狀態。
    ITEM_NOT_EXCLUDED = "item_not_excluded"
    #: 這一筆的 RSS Series 還沒綁定作品，放行了也不知道送到哪裡（M4 票 111）。
    SERIES_UNBOUND = "series_unbound"
    #: 這一筆的 Feed 還在第一輪預覽（`primed_at` 是 `NULL`）：先選「全部下載」或「只追之後的」
    #: （M4 票 111）。
    FEED_UNPRIMED = "feed_unprimed"
    #: 輪詢間隔不在固定檔位裡（`models.rss.FEED_INTERVALS`，M4 票 109）。`detail` 是給的秒數。
    INTERVAL_UNSUPPORTED = "interval_unsupported"
    #: 用作品的名字在 Mikan 搜不到番組，或搜到的幾個番組用開播日分不開（M5.6 票 08）。
    #: `detail` 是作品在 Berth 手上的名字。`rss.subscribe` 收到它時自己退回關鍵字來源（票 09），
    #: 所以只有直接叫 `match_bangumi` 的路徑看得到。
    BANGUMI_NOT_FOUND = "bangumi_not_found"
    #: 找到的番組頁上一個字幕組都沒有：Mikan 上沒人發這部作品（M5.6 票 08）。
    #: `detail` 是番組名。`rss.subscribe` 收到它時自己退回關鍵字來源（票 09）。
    BANGUMI_WITHOUT_SUBGROUPS = "bangumi_without_subgroups"
    #: 模型推薦的字幕組不在這個番組頁上（M5.6 票 08）。卡片上會讓人改選，所以只有卡片之外的
    #: 路徑走得到（人提出的、MCP）。`detail` 是給的字幕組名。
    SUBGROUP_NOT_FOUND = "subgroup_not_found"
    #: 這部作品在 Mikan 上可能不只一季的番組，沒說是哪一個：訂錯季會把舊集送進下載，所以不猜。
    #: 卡片上由人選；沒帶番組的呼叫（卡片之外的路徑、升級前存下的卡）收到它。`detail` 是作品 id。
    BANGUMI_REQUIRED = "bangumi_required"
    #: Mikan 與兩個關鍵字站都問過了，一個字幕組都沒有（M5.6 票 09）。`detail` 是作品在 Berth
    #: 手上的名字。與 `feed_unreachable` 分開：那是讀不到，這是讀得到而沒有人發這部作品。
    SUBGROUPS_NOT_FOUND = "subgroups_not_found"


# --- 通知（plan §11.5〈通知〉、M4 票 123） ---
class Language(StrEnum):
    """通知用哪個語言寫（使用者 2026-10-21 選「每人一個」）。

    值與前端 i18next 的語言碼相同：存 Discord ID 的那一刻，前端把當下的介面語言一起送來。
    收件人不在瀏覽器上，所以這是後端第一個自己組人話的地方（`services.notify`）。
    """

    ZH_HANT = "zh-Hant"
    EN = "en"


class NotificationKind(StrEnum):
    """待送表上一則的種類，也是每個人訂閱的單位（`User.notify_kinds_json`）。

    管理員專屬的兩種（`ADMIN_ONLY_KINDS`）說的是只有管理員進得去的頁面。
    """

    #: 「可以看了」：一筆 Job 的正片在 Jellyfin 全部認出來了（`jellyfin_item_resolved`）。
    READY = "ready"
    #: 「正在下載」：RSS 一輪送出的、人手按的下載（`services/downloading`，M4 票 126）。
    DOWNLOADING = "downloading"
    #: 「有 N 件等你處理」：待審核、開著的 Issue、待綁定的 RSS Series 有新的一件（M4 票 127）。
    #: 只送管理員（`ADMIN_ONLY_KINDS`）。
    WAITING = "waiting"
    #: 週報的摘要：每週一產生一份之後，連到週報頁那一週（M4 票 131）。只送管理員。
    WEEKLY = "weekly"


#: 只有管理員收、也只有管理員勾得到的種類（M4 票 127、131）：說的是只有管理員進得去的頁面。
ADMIN_ONLY_KINDS = frozenset({NotificationKind.WAITING, NotificationKind.WEEKLY})


def default_notify_kinds(role: Role) -> list[str]:
    """新的一列 `users` 預設訂閱哪幾種（`users.notify_kinds_json`）。管理員多「等你處理」與
    「週報」：Berth 平常不必打開的前提就是有事時它會說（plan §11.5），這兩則不該要人先找到勾選才
    收得到。"""
    kinds = [NotificationKind.READY.value]
    if role is Role.ADMIN:
        kinds += [NotificationKind.WAITING.value, NotificationKind.WEEKLY.value]
    return kinds


class NotificationStatus(StrEnum):
    #: 還沒送到。送出迴圈每一輪撿到時間的這一種。
    PENDING = "pending"
    SENT = "sent"
    #: 不再送（M4 票 128）：收件人到不了、Discord 拒收這一則、組不成句子，
    #: 或滿 `notify.GIVE_UP_AFTER` 還沒送到。原因在 `error`。
    ABANDONED = "abandoned"


class DeliveryFailure(StrEnum):
    """送一則給一位收件人失敗的分類（brief §20.23，M4 票 121 實測）。

    分得這麼細是因為下一步不同：token 錯要管理員換、收件人到不了要收件人自己補、限速與連不上
    等一下就好、被拒（長度）是 Berth 自己的錯。
    """

    #: `401`：token 錯或被重設。
    UNAUTHORIZED = "unauthorized"
    #: `403` / `50278`（沒有共同伺服器，或收件人在共同伺服器關了私訊——Discord 分不出來）、
    #: `50007`（不能傳訊息給這位使用者，沒量到過）。
    RECIPIENT_UNREACHABLE = "recipient_unreachable"
    #: `429`。
    RATE_LIMITED = "rate_limited"
    #: 其餘的 4xx：`400` / `50035`（超長）、收件人 ID 不存在。
    REJECTED = "rejected"
    #: 連不上、逾時、5xx。
    UNAVAILABLE = "unavailable"


class NotifyRefusal(StrEnum):
    """通知設定的命令不做的理由（`services.notify`）。"""

    #: Discord 不接受這個 bot token（`GET /applications/@me` 回 401）。
    TOKEN_REJECTED = "token_rejected"
    #: 問不到 Discord（連不上、逾時、5xx）。
    DISCORD_UNREACHABLE = "discord_unreachable"
    #: Discord user ID 不是 17–20 位的數字。
    DISCORD_ID_INVALID = "discord_id_invalid"
    #: 測試時還沒有 bot token。
    BOT_MISSING = "bot_missing"
    #: 測試時按的人還沒填 Discord ID。
    DISCORD_ID_MISSING = "discord_id_missing"
    #: Berth 的網址不是 http(s) 的絕對網址（M4 票 124）。
    BERTH_URL_INVALID = "berth_url_invalid"


class AiProvider(StrEnum):
    """模型走哪一種接口（brief §14〈provider〉、M5 票 09）。"""

    #: Anthropic Messages API（官方，或相容的閘道）。
    ANTHROPIC = "anthropic"
    #: OpenAI 相容的 Chat Completions（官方、OpenRouter、自架閘道、本機模型）。
    OPENAI = "openai"


class AiReasoning(StrEnum):
    """推理程度（M5.5 票 17、brief §20.26）。**沒有「預設」這一級**（使用者 2026-11-01 定），
    沒設過的是 `medium`。怎麼變成請求參數在 `adapters.ai.chat_settings`。"""

    OFF = "off"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class PriceTable(StrEnum):
    """一個價目從哪一份表查到的（`adapters.ai.prices`，M5 票 21b）。"""

    #: Pydantic 維護的 genai-prices（依 base URL 與模型名查），價目跟著套件版本走。
    GENAI_PRICES = "genai_prices"
    #: Berth 自己的補位表：genai-prices 認不得的模型，每一列帶查證日期。
    BERTH = "berth"


class AiProbeFailure(StrEnum):
    """「測試連線」沒成功的分類（`adapters.ai.probe`）。畫面照它挑句子，原文另外附上。"""

    #: `401` / `403`：key 錯、被撤銷或沒有權限。
    KEY_REJECTED = "key_rejected"
    #: `404`：模型名稱不存在，或 base URL 的路徑不對。「取得模型」時是這個端點不提供模型清單
    #: （`404`、`405`、`501`，`adapters.ai.catalog`）。
    NOT_FOUND = "not_found"
    #: 其餘的 4xx / 5xx（含限流、額度用完、服務過載）。
    SERVICE_ERROR = "service_error"
    #: 連不上、逾時、TLS 錯。
    UNREACHABLE = "unreachable"
    #: 回了東西但不是 API 的形狀（base URL 指到一個網頁）。
    BAD_RESPONSE = "bad_response"


class AiModelSource(StrEnum):
    """模型欄的建議從哪來（M5.5 票 02）。"""

    #: 按了「取得模型」，那個端點列出來的。
    ENDPOINT = "endpoint"
    #: 本機價目表照網址認出的那一家（`adapters.ai.prices.known_models`）：沒按、或問不到時。
    PRICES = "prices"


class AiRefusal(StrEnum):
    """AI 設定的命令不做的理由（`services.ai`）。"""

    #: base URL 不是 http(s) 的絕對網址。
    BASE_URL_INVALID = "base_url_invalid"
    #: 要開啟或測試，但這個接口還沒有 key；或 key 欄空著、網址卻與存著的不同（存著的那把只送到
    #: 存它的端點，M5.5 票 01）。
    KEY_MISSING = "key_missing"
    #: 要開啟或測試，但沒填模型名稱。
    MODEL_MISSING = "model_missing"


class AiSecret(StrEnum):
    """AI 設定裡存著的 key（`services.ai.forget_ai_key`）。"""

    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    #: 網路搜尋工具（票 17）。
    TAVILY = "tavily"


class AgentRefusal(StrEnum):
    """側面板對話的端點不做的理由（`services.agent`、M5 票 11）。"""

    #: AI 關著（`settings.ai.enabled`）：側面板只說怎麼設定。
    AI_DISABLED = "ai_disabled"
    #: provider 斷路器開著（連續 5 次失敗，暫停 15 分鐘，M5 票 20）。detail 是暫停到什麼時候。
    AI_PAUSED = "ai_paused"
    #: 這個人已經有一輪在跑（每人同時 1 輪，plan §11.6〈防護〉）。detail 是在跑的那一段對話的 id
    #: （只會是他自己的），側面板照它說是哪一段、接過去或停掉它（M5 票 25）。
    BUSY = "busy"
    #: 送來的最後一則不是有字的使用者訊息。
    NO_MESSAGE = "no_message"
    #: 沒有這段對話，或它不是這個人的（看不到就是沒有）。
    CONVERSATION_MISSING = "conversation_missing"
    #: 恢復那一輪（前端說「按了卡片」）時，還有卡片沒決定（M5 票 13）：前端的核准只是觸發，
    #: 決定以伺服器上的 Proposal 為準。平行的兩張卡要兩張都按了才恢復。
    CARD_UNDECIDED = "card_undecided"
    #: 「繼續」按不了：不是最後一輪、不是被防護停下的、已經續過一次（M5 票 20）。
    NOT_CONTINUABLE = "not_continuable"
    #: 斜線指令沒有這一個：不以 `/` 開頭，或不是登錄表上的名字（後面多帶了字的也是，M5 票 18）。
    #: detail 是打的第一個詞。
    UNKNOWN_COMMAND = "unknown_command"
    #: 送進對話的訊息以 `/` 開頭：那是斜線指令，不交給模型（M5 票 18）。detail 同上。
    SLASH_COMMAND = "slash_command"
    #: 按了停止，這段對話卻沒有正在跑的那一輪（已經答完、或不是這個人的，M5 票 25）。
    NOT_RUNNING = "not_running"


class SlashCommand(StrEnum):
    """側面板的斜線指令（`services.slash`，M5 票 18）。值是打的字去掉 `/`。M7 的 Discord 共用。"""

    #: 開一段新對話（側面板換一個 chat id）。
    NEW = "new"
    #: 壓縮這段對話，只留最後一輪。
    COMPACT = "compact"
    #: 這段對話花了多少：輪數、模型與工具呼叫、token、快取、網搜、估計費用。
    USAGE = "usage"
    #: 用哪個模型、這段對話佔了 context window 的多少、provider 暫停了沒。
    STATUS = "status"
    #: 我還沒決定的確認卡（每一段對話的）。
    PENDING = "pending"
    #: 我用得上的 skills。
    SKILLS = "skills"
    #: 我的對話清單，與側面板的「對話」同一份（M5.5 票 18）。
    #: 不叫 `resume`：那是 Jellyfin 的繼續觀看。
    HISTORY = "history"


class AiRunKind(StrEnum):
    """`ai_runs` 的一列是什麼（M5 票 18）。用量頁照它分開數（票 21）。"""

    #: 一則使用者訊息的回覆（側面板的一輪）。
    CHAT = "chat"
    #: 上下文壓縮的那一次摘要：自動的（一輪開頭）或使用者打的 `/compact`。
    COMPACTION = "compaction"


class AiRunRefusal(StrEnum):
    """一輪的步驟（`services.usage.read_run`，M5 票 21）讀不到的理由。"""

    #: 沒有這一輪，或它不是這個人的（看不到就是沒有）。
    RUN_MISSING = "run_missing"


class AiStopReason(StrEnum):
    """一輪 agent 為什麼停下（`ai_runs.stop_reason`，研究 C5）。用量頁數的是它（票 21）。"""

    #: 模型自己答完了。
    COMPLETED = "completed"
    #: 停在確認卡上，等人按（M5 票 13）。按了之後由下一個請求恢復，那是另一輪。
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    #: 一輪的模型呼叫次數到頂（plan §11.6〈防護〉）。
    REQUEST_LIMIT = "request_limit"
    #: 一輪的 input 或 output token 到頂。
    TOKEN_LIMIT = "token_limit"
    #: 同一個工具同一組參數第 4 次（失敗的不計）。
    REPEATED_CALL = "repeated_call"
    #: 兩個呼叫來回（A-B-A-B）而結果都沒變（M5 票 20）。
    PING_PONG = "ping_pong"
    #: 連續幾次模型呼叫之間的工具都沒帶來新的結果（M5 票 20）。
    NO_PROGRESS = "no_progress"
    #: 這一輪的出錯是 provider 連續第 5 次失敗：斷路器打開，暫停 15 分鐘（M5 票 20）。
    CIRCUIT_OPEN = "circuit_open"
    #: 模型或 provider 出錯（連不上、key 被拒、回了壞東西）。
    ERROR = "error"
    #: 使用者按了停止（M5 票 25 起；之前關掉連線也算，現在斷線照跑完）。
    CANCELLED = "cancelled"
    #: Berth 重新啟動時這一輪還在跑（M5 票 25）：關機時收尾，或崩潰之後啟動時補記。
    INTERRUPTED = "interrupted"


class AiToolOutcome(StrEnum):
    """一次工具呼叫的結果（`ai_tool_calls.outcome`）。"""

    OK = "ok"
    #: 照樣做了，但它與這一輪先前的一次完全相同：結果附一句警告。
    WARNED = "warned"
    #: 第 3 次相同的呼叫：沒有做，回一句「換個做法」。
    BLOCKED = "blocked"
    #: 第 4 次：整輪中止。
    ABORTED = "aborted"
    #: 命令以它宣告的理由拒絕（`CommandRefusedError`）。不算重複。
    REFUSED = "refused"
    #: 參數不對或命令出錯（服務連不上這類）。不算重複：重試是正當的。
    FAILED = "failed"
    #: 出了確認卡（M5 票 13）：命令還沒做，等人按。
    PROPOSED = "proposed"


class ProposalStatus(StrEnum):
    """一張 Proposal 走到哪裡（`services.proposals`，M5 票 08）。"""

    #: 等人按。
    PENDING = "pending"
    #: 等人按，而提出它的那一輪對話已經往下走了（使用者沒按就繼續說話）。之後再按由伺服器直接執行。
    DETACHED = "detached"
    #: 核准了，還沒執行。核准的那一下接著就執行（票 13），所以只有行程死在兩者之間才會停在這裡；
    #: 對話恢復那一輪會補執行（`services.agent`）。
    APPROVED = "approved"
    #: 人拒絕了。
    REJECTED = "rejected"
    #: 執行到一半。行程在這時候死掉的那一張停在這裡、不重跑：已經送出去的那幾列不能再送一次。
    EXECUTING = "executing"
    #: 勾選的每一列都做成了。
    EXECUTED = "executed"
    #: 勾選的列有的做成、有的沒有（總覽卡）。
    PARTIAL = "partial"
    #: 勾選的列一列都沒做成。
    FAILED = "failed"
    #: 沒人按，過了期限。
    EXPIRED = "expired"


#: 還等著人決定的那兩種：決定、脫離、過期只從這裡出發。
WAITING_PROPOSALS = frozenset({ProposalStatus.PENDING, ProposalStatus.DETACHED})


class ProposalRowOutcome(StrEnum):
    """Proposal 的一列執行之後是什麼（逐列結果）。"""

    DONE = "done"
    #: 命令拒絕了（重驗或執行時），`reason` 是它的理由。
    REFUSED = "refused"
    #: 命令丟了沒宣告的例外，`reason` 是例外的型別名。
    FAILED = "failed"
    #: 人沒勾這一列。
    SKIPPED = "skipped"


class ProposalRefusal(StrEnum):
    """決定 Proposal 時做不了的理由（`services.proposals`）。"""

    #: 沒有這一張，或不是你提出的而你也不是管理員（看不到就是沒有）。
    PROPOSAL_MISSING = "proposal_missing"
    #: 已經不在等人決定了（決定過、執行過、過期過）。`detail` 是它現在的狀態。連按兩次的第二次是它。
    PROPOSAL_DECIDED = "proposal_decided"
    #: 按的那一刻剛好過期。
    PROPOSAL_EXPIRED = "proposal_expired"
    #: 勾選是空的、有重複或超出列數。全部不勾等於拒絕，畫面該送拒絕。
    SELECTION_INVALID = "selection_invalid"
    #: 勾著的那一列可選的 Route 不只一條，卻沒選（M5 票 23b）。`detail` 是列號（0 起算）。
    ROUTE_REQUIRED = "route_required"
    #: 選的 Route 不在提出時存下的那份清單裡、那一列沒有要選 Route，或 `routes` 與列數對不上。
    ROUTE_NOT_OFFERED = "route_not_offered"
    #: 勾著的那一列字幕組要人選（可選的不只一個，或模型給的不在搜到的裡面），卻沒選（M5 票 26）。
    #: `detail` 是列號（0 起算）。
    SUBGROUP_REQUIRED = "subgroup_required"
    #: 選的字幕組不在提出時存下的那份清單裡、那一列沒有字幕組可選，或 `subgroups` 與列數對不上。
    SUBGROUP_NOT_OFFERED = "subgroup_not_offered"
    #: 那一列沒有第一輪可選（命令輸入沒有 `first_batch`），或 `first_batch` 與列數對不上
    #: （M5 票 26）。
    FIRST_BATCH_NOT_OFFERED = "first_batch_not_offered"


class ScheduleStatus(StrEnum):
    """時間表上一張卡的狀態（M5.5 票 09，spec〈範圍〉「時間表」）。

    **宣告順序就是優先序**：那一集入庫了就不必再說它訂閱了。每次照資料庫算，不進時間表的快取：
    訂閱完下一次打開就要變。
    """

    #: 帳本裡有正片蓋到卡片上的那一集（同 `EpisodeStatus.IMPORTED`）。
    IMPORTED = "imported"
    #: 卡片上那一集是作品遲到判定裡晚的集（M5.5 票 12，`services.keeping_up.late_by_work`）：
    #: 卡片另帶「晚 N 天」。
    LATE = "late"
    #: 作品現在有一條訂閱（`GLOSSARY.md`：預先綁定它的 Feed，或帶著綁到它的 RSS Series 的 Feed；
    #: `subscriptions.subscribed_media`）。
    SUBSCRIBED = "subscribed"
    UNSUBSCRIBED = "unsubscribed"


class KeepingUpSection(StrEnum):
    """追更頁的一段（M5.5 票 12，`docs/specs/m5.5/tracking-shape.md`）。

    **宣告順序就是頁上的順序**。
    """

    #: 要你動手：有晚的集，或卡在入庫失敗、沒下載成、等審核、待綁定、下載停滯（它們不會自己好）。
    ACTION = "action"
    #: 其餘：跟上了、字幕組還沒發但沒過門檻、下載還在動。
    ON_TIME = "on_time"
    #: 斷更很久：最後一集缺集播出滿 60 天（`parser.overdue.WINDOW`），不再提醒。頁上預設收起。
    DORMANT = "dormant"
