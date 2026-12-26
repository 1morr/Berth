---
status: done
phase: 6
feature: 開發基礎
---
# SQLite 寫鎖：加鎖順序與握著寫交易打網路

2026-09-26 試跑（main `82d9cd7`）：一個 Mikan MyBangumi 綁定後 11 分鐘內送出 144 個 torrent，其中一筆的pre-plan 在 `INSERT INTO plans` 爆 `sqlite3.OperationalError: database is locked`（事件 `round_failed`）。WAL 與 `busy_timeout=5000` 都開著（`berth/db/engine.py:21,38-40`），所以是有人把寫鎖握超過 5 秒。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

2026-09-26 試跑（main `82d9cd7`）：一個 Mikan MyBangumi 綁定後 11 分鐘內送出 144 個 torrent，其中一筆的
pre-plan 在 `INSERT INTO plans` 爆 `sqlite3.OperationalError: database is locked`（事件 `round_failed`）。
WAL 與 `busy_timeout=5000` 都開著（`berth/db/engine.py:21,38-40`），所以是有人把寫鎖握超過 5 秒。

讀程式碼找到的成因（還沒 repro，第一步就是做出來）：

- **兩把鎖順序相反**。qbit poller 一整輪一個交易（`berth/services/downloads.py:176-210`，`:210` 才 commit）：
  第一筆狀態轉換之後就握著 SQLite 寫鎖，接著逐筆 `async with job_lock(job.hash)`（`:200`），`submitted`
  那幾筆還在鎖裡打 qBittorrent `client.files()`（`:482`）。planner 反過來：`guarded` 先拿 `job_lock`
  （`berth/services/jobs.py:515`），再在 `_preplan → _store` 寫 plans（`berth/services/plan.py:356`、`:846`）。
  planner 握著 Y 的 `job_lock` 等寫鎖、poller 握著寫鎖等 Y 的 `job_lock`，planner 等滿 5 秒就爆。
- **握著寫交易打網路**（Mikan 抓取逾時 30 秒）：`rss._record` 在 flush（`berth/services/rss.py:662`）之後
  還逐筆抓單集頁（`_series_key`，`:686-702`）；`bind_series`（`:1408`）的查詢 autoflush 之後才 `_backfill`
  抓單一 feed；`deletion` 先轉 `removed` 再打 qBittorrent 移除；`jobs._resubmit`（`jobs.py:~403`）先轉
  `requested` 再抓 .torrent、送 qBittorrent。plan §3.2 自己寫過「票 14b 的教訓」，這幾處沒跟上。
- **錯誤掛著不走**：rollback 之後沒有 Plan，下一輪 `_estimable`（`plan.py:271`）會重算，但 `job.error`
  只有狀態轉換會清（`jobs.py:~820`）。qBittorrent 排隊中的那一筆 progress 一直是 0、轉不到 `downloading`，
  畫面上它一直帶著 `database is locked`——試跑重啟後仍是如此。

## Approach

1. **先 repro**：整合測試讓 poller 一輪（Fake qBittorrent，`files()` 慢一點）與 planner 同時跑，重現
   `database is locked`；紅燈才動手。
2. 定一條寫交易紀律並寫進 plan §3.3：**先拿 `job_lock`、再開寫；網路呼叫不在寫交易裡**。poller 逐筆 commit
   或先把要動的 Job 的鎖拿齊再寫，擇一並寫理由。上面列的四處抓取移到交易外（或抓完再寫）。
3. `round_failed` 之後，那一筆下一次成功的一輪（不只是狀態轉換）要清掉 `job.error` 並在時間線留一筆。

## Done when

- [x] 併發 repro 的整合測試：修之前紅、修之後綠（兩者都貼輸出）
- [x] 握鎖打網路的四處各有一條測試或一條閘門守著（例如在 Fake 的網路呼叫裡斷言 session 沒有待寫的改動 / 不在交易中）；閘門要做檔內雙向變異
- [x] pre-plan 失敗後下一輪成功：`job.error` 清空、時間線有一筆（整合測試）
- [x] plan §3.3 寫明交易紀律；§3.2 的「票 14b 的教訓」與它一致
- [x] lint、type、test 綠燈

## References

- plan §11.5「M4 之前先做的修補」、§1.1（單一程序）、§3.2（背景迴圈）、§3.3（冪等與重入）；progress.md 2026-09-26「M3 後的全面審查」那一行

## Evidence

舊流程在 `90cc9b1e`（2026-09-26）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**紅燈（修之前）**：`test_write_discipline.py` 7 failed / 3 passed；併發那一條的原文是
`sqlite3.OperationalError: database is locked … [SQL: INSERT INTO plans …]`，與試跑同一句。修之後 12 passed
（code-review 之後補了鎖順序與每日補漏兩條）。鎖順序那一條另以「保留預抓 `files()`、改回握著寫交易逐筆拿鎖」
的變異驗過會紅（`database is locked`）；pre-plan 那一條在 `test_plan.py`，停掉 `_note_round_recovery` 時紅。

**選擇**：poller 是「網路先問完 → 照 hash 拿齊鎖 → 一個交易寫完」，不是逐筆 commit，理由在 plan §3.3 與
progress.md 偏差。時間線用既有的 `recovered`（`from = round_failed`），沒有新事件型別。

code-review 已處理：`_note_round_recovery` 包 try/except（兩個軸都抓到：它的 commit 撞鎖會衝出 `guarded`）；
補鎖順序與每日補漏的閘門；`poll_downloads` 與 `delete_job` docstring 的不實之處；`subscribe_mikan` 改呼叫
`_backfill`；`type: ignore` 補理由；CHANGELOG 與 progress.md。

未處理（判斷題）：
- `rss._record` 的 `keys` 與 `known` 兩者互斥卻是兩個可選參數（Standards）。改成各自解出 Series 再交進來要動
  三個呼叫端，收益小，留著。
- `_read_season` 回 `tuple[FeedItem, ...] | str`，呼叫端 `isinstance` 分支（Standards）：沿用舊 `_backfill`
  回原文字串的形狀。
- `LISTED_STATES` 不含 `missing_files` / `client_error`：接回時落在 `submitted` 的那一種晚一輪建清單（Spec，
  已記在 plan §3.3 與 progress 偏差）。
- 刪除的 CAS 在移除 torrent 之後：沒拿鎖改狀態的寫者會造成半套（Spec）。目前每一條改 Job 狀態的路都拿鎖，
  docstring 與 progress 偏差已寫明。
- 本票沒碰到的同類：`_plan` 的 TMDB 刷新（`snapshot_for_planning` → `_load`）與 mediainfo 是否在寫交易之後
  才跑沒有閘門；importer 的 Jellyfin 通知同。有 repro 再開票。

## 舊流程的資料

- 舊編號：M4 票 01（`.scratch/m4/issues/01-sqlite-write-lock-order.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-26 | M4 01 SQLite 寫鎖：加鎖順序與握著寫交易打網路 | **試跑的 `database is locked` 先重現再修**：`test_write_discipline.py` 的併發測試（poller 一輪裡 `files()` 慢、planner 同時算 pre-plan）修之前爆的正是 `INSERT INTO plans … database is locked`。poller 改成三段（網路 → 照 hash 拿齊 `job_lock`（`jobs.job_locks`，rematch 共用）→ 一個交易寫完）；`rss` 單集頁先抓完再寫（`_series_keys`）、綁定與每日補漏先讀單一 feed（`_read_season`）、刪除先移除 torrent 再 CAS、重試與重新送單進 `requested` 後先 commit。閘門是 `write_locked`（另開連線試 `BEGIN IMMEDIATE`），掛在每一處網路替身上，檔內有雙向變異；鎖順序那一條以「保留預抓、改回握著寫交易逐筆拿鎖」驗過會紅。`round_failed` 之後下一次成功的一輪清 `Job.error` 並寫 `recovered`（`from = round_failed`），時間線前端補一句（playwright 對 Fake 後端看過）。plan §3.3 寫下交易紀律。閘門：ruff、mypy、import-linter、pytest 2966、eslint、prettier、tsc、vitest 926 綠燈。 |

### 這張票的決定與偏差

- 2026-09-26 M4 票 01：**poller 選「鎖拿齊再寫、一輪一個交易」而不是逐筆 commit**：逐筆 commit 會讓「Job 接回與它的 Issue 收掉是同一刻」（`close_settled`，M3 票 02）破掉，且下載中每一筆每一輪都有進度要寫，一輪上百次 fsync。代價是 poller 等某一把被送單握著跨網路的鎖時，排序在前的那幾筆跟著等（asyncio 等待，不會 `database is locked`）。`torrents/files` 只替 `submitted` / `submit_failed` / `client_removed` 預抓：`missing_files` / `client_error` 接回時落在 `submitted` 的那一種要多等一輪才建清單（plan §3.3）。
- 2026-09-26 M4 票 01：**刪除的 CAS 移到向 qBittorrent 移除之後**，推翻 M3 票 01 的「轉換是鎖裡的第一件事」：鎖裡先比對狀態（擋兩個分頁），CAS 留著當後盾。CAS 輸掉時 torrent 已經移除、回 `moved_on`——只有沒拿鎖改狀態的寫者造得出這種半套，目前沒有這種寫者。
