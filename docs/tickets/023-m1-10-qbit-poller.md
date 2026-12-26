---
status: done
phase: 2
feature: 下載與入庫
needs: [022]
---
# qbit_poller、SSE 與 Job 詳情時間線

送單之後不用重整就看得到狀態與進度一路走到 `completed`；Job 詳情頁有時間線（brief §5.2 的事件）；重啟 Berth 不丟狀態。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

送單之後不用重整就看得到狀態與進度一路走到 `completed`；Job 詳情頁有時間線（brief §5.2 的事件）；
重啟 Berth 不丟狀態。

`qbit_poller` 用 `sync/maindata` 帶 rid 做增量，只看本系統 category 的 torrent，驅動 plan §3.1 中
由客戶端狀態觸發的每一個轉換。轉換一律 compare-and-set，每個 job 另有程序內的 `asyncio.Lock`。

順便解掉 plan T1.9 的第四條：**qBittorrent 的 403 要分得出「帳密不對」與「IP 被封」**——4.4.x
連續登入失敗會封 IP 且同樣回 403，現在被顯示成「帳密不對」（plan §8.1）。

`issues` 表在 M2 才建，所以本票的「無主 torrent」先寫 event；這是相對 plan §3.2 字面的偏差，
要記在 `docs/progress.md`。

## Done when

- [x] `qbit_poller` 由 lifespan 啟動、關閉時 cancel 並 await，不留 pending task
- [x] 間隔：有活躍 job 5s、否則 30s、連續失敗退避到 5 分鐘
- [x] plan §3.1 中由客戶端狀態觸發的轉換全部實作：`metadata_ready`、`downloading`、`stalled`、
      `missing_files`、`client_error`、`client_removed`、`completed`
- [x] 轉換一律 compare-and-set（影響 0 列即放棄），有並發測試
- [x] `metadata_ready` 時建立 `job_files`（`torrents/files[].name` 相對 `save_path`，先正規化尾斜線）
- [x] 完成判定依 brief §20.2，4.4 與 5.x 兩個版本各有契約測試
- [x] 進度事件每跨 25% 一筆，不刷屏
- [x] `GET /api/events/stream`（SSE）推送 job 狀態與進度；前端據此讓相關 query 失效
- [x] 送單到完成的狀態在 UI 即時更新、不用重整（playwright 實跑並附結果）
- [x] 重啟 Berth 之後狀態不丟：由 DB 與下一輪 maindata 補上（實跑驗證）
- [x] 無主 torrent 記一筆 event 並在 Job 列表或健康頁看得見（`issues` 表留 M2，偏差記進 progress.md）
- [x] qBittorrent 的 403 分得出「帳密不對」與「IP 被封」，兩種都有測試與可行動的訊息
- [x] Job 詳情頁的時間線顯示 brief §5.2 的事件，走 `/impeccable shape`
- [x] 對比 ≥ 4.5:1；390px 窄版可用；zh-Hant 與 en 並列
- [x] lint / type / test 全綠並貼指令輸出

## 實跑紀錄

**環境**：真的 `lscr.io/linuxserver/qbittorrent:5.2.3`（發佈在 8080——它的 Host 檢查連 port 都比對）
＋ `scripts/fake_setup_server.py --scenario poll`（真的 API、真的資料庫、真的前端 build、真的 poller，
只有 Jellyfin / Prowlarr 是替身）。那一份 torrent 的資料先寫進 category 的 save path，所以
qBittorrent 校驗完就是「完成」——狀態是它算出來的，不是擺出來的。

- **送單到完成不重整**：`/jobs` 開著不動，那一列自己走過三個樣子——
  `(尚未出現)` → `已取得檔案清單 · 大小 39 KB · 進度 —`（+5.8 秒）→
  `下載完成 · 大小 39 KB · 進度 100%`（+10.8 秒）。全程
  `performance.getEntriesByType('navigation').length === 1`（只有最初那一次載入）。
  後端 log 的 `sync/maindata?rid=` 逐輪遞增，增量真的成立。
- **重啟不丟狀態**：同一個 config-root 重開，`/jobs` 仍是 `下載完成 · 進度 100%`，展開的時間線
  仍是 `created → submitted → metadata_received → completed` 四筆，各自帶著自己那幾格
  （`route=anime`、`berth-anime` + `/downloads/complete/anime`、`2 個檔案 · 39 KB`、`39 KB`）。
- **無主 torrent**：把資料庫清掉、torrent 留在 qBittorrent，下一輪就寫了一筆
  `issue_detected(unknown_torrent)`，健康頁的「下載迴圈」列出 `stalledUP · 發佈名 · berth-anime · 短 hash`。
- **重試**：qBittorrent 已經有同一個 hash 時送單得到 `409`，那一列是 `送單失敗` + 原文；
  在 qBittorrent 上刪掉之後按「重新送單」就回到 `已送出`。
- **窄版**：390×844 的健康頁，`scrollWidth - clientWidth === 0`（沒有頁面層級橫向捲動），
  剖面塌成單欄；zh-Hant 與 en 兩種語言都跑過。1440px 的健康頁上「下載迴圈」排在三個服務
  之後、Route 清單之前。

**code-review 之後又改了什麼**（都在同一個 commit 裡，改完重跑了整段實跑）：
被封的 IP 現在一路傳到畫面上（`DetectionReason.IP_BANNED` + `ServiceHealth.banned` + 兩種語言的
下一步）；推播改成「一筆 job 一輪最多一個訊號，而且只有真的變了才推」；無主 torrent 那一列的
`client_state` 從 `.label` 換成 `.value`（`.label` 會把 `stalledDL` 大寫成 `STALLEDDL`）；
時間線的事件型別收成一份清單，少寫一個 renderer 會在 `tsc` 就紅。

## References

- plan §3.1、§3.2（qbit_poller）、§6（events 群組）、§8.1、§11.2（T1.4）；

## Evidence

舊流程在 `b77ad71e`（2026-09-10）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

這一票**沒有做**、或做法與票上字面不同的地方（每一條都記在 `docs/progress.md` 的「偏差與決定」）：

- **pre-plan 不在這一票**。plan §3.1 的 `metadata_ready` 副作用有兩半，`plans` 表到票 11 才建，
  所以這裡只做前半（`job_files` + `metadata_received`）。
- **`issues` 表留給 M2**。無主 torrent、`missing_files`、`client_error`、`client_removed` 在 M1 的
  載體是一筆 `issue_detected` 事件（`IssueType` 四個值），加上健康頁那份「現在還在不在」的清單。
- **健康檢查的兩條 M0 技術債仍未做**（plan §11.3 已記）：磁碟空間的門檻判定、媒體庫掛 TVDB 插件的
  警告要成為一則 Issue。兩條都在等 `issues` 這個載體。
- **`poll` 演練情境在 Windows 上會留下一個 `C:\downloads`**（容器路徑在那裡是「目前磁碟機的根目錄
  底下」）。跑完要刪掉，否則 `tests/integration/test_setup_routes.py` 裡「Berth 看不到那條 save path」
  的兩條會誤判成通過。已寫進 README 的那一段。
- **登入時的一個既有缺陷**（票 07 的範圍，這一票只是撞到）：同一個新使用者兩次登入同時進來時，
  `users.jellyfin_user_id` 的 unique 會讓其中一次變成 500。實跑時因為連按兩次登入而觸發，
  `add_download` 的主鍵撞車已經有對應的處理（票 09），這一支還沒有。
- **本機的 11 個測試失敗與這一票無關**：`tests/unit/test_entrypoint.py` 與
  `tests/unit/test_qbittorrent_preseed.py` 用 `shutil.which("bash")`，而這台 Windows 上它解到
  `C:\WINDOWS\system32\bash.exe`（WSL 的殼）並回 127。在 `8ac6a32`（本票開工點）上 stash 掉所有
  變更之後跑同樣兩個檔案，一樣是那 11 個失敗。

## 舊流程的資料

- 舊編號：M1 票 10（`.scratch/m1/issues/10-qbit-poller.md`）
- 舊票的 Blocked by：09
brief §5.1、§5.2、§20.2

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-10 | 10 poller | `qbit_poller`（maindata 增量、plan §3.1 由客戶端狀態觸發的七個轉換、進度事件每跨 25% 一筆）、`GET /api/events/stream`（SSE）讓下載列表不重整就自己動、`job_files`、時間線五種新事件、健康頁的「下載迴圈」區塊與無主 torrent、`IpBannedError`（解掉 T1.9 第四條）。對真的 4.4.5 與 5.2.3 各錄一輪 fixture（maindata 全量 / 增量 / 移除、`torrents/files`、封鎖的 403）。實跑：真的 qBittorrent + 真的 poller，送單 7 秒內走到「下載完成」且全程 0 次頁面載入；重啟 Berth 後狀態與時間線都在。1062 個後端測試 + 198 個前端測試綠燈 | `/implement docs/tickets/024-m1-11-planner-runner.md` |

### 這張票的決定與偏差

- 2026-09-10 票 10：**無主 torrent 在 M1 的載體是一筆 `issue_detected` 事件加健康頁的一份清單**，
  不是 plan §3.2 字面的 `issue`（`issues` 表在 M2，票上已預告）。事件**一個 hash 只寫一次**——
  迴圈每 5 秒跑一輪，每輪一筆的話一天一萬七千筆；「現在還在不在」由 `settings.poller` 那份
  每輪重寫的清單回答。`IssueType` 四個值先定下來，M2 建表時它就是那張表的同一欄。
- 2026-09-10 票 10：**`settings.poller` 自己一列**，plan §3.2 原文寫的是「連續失敗次數與最後錯誤
  寫入 `settings.health`」。理由與當初把健康結果從 `settings.services.*` 分出來時一樣：`write_settings`
  是整組覆寫，而兩個迴圈一個 5 分鐘一個 5 秒，共用一列會互相蓋掉。plan §3.2 已同步。
- 2026-09-10 票 10：**輪詢間隔每次醒來重算**（迴圈每 5 秒醒一次，滿了間隔才真的問），
  與 `health_checker`「醒得比檢查頻繁」同一個形狀。沿用上一輪算出來的 30 秒的話，使用者按下送單
  那一刻多半落在間隔中間，他要對著那一列等最多半分鐘才看到第一個變化——而那正是這一票要拿掉的
  體驗。代價是一次帶索引的 `SELECT ... LIMIT 1`。plan §3.2 已補。
- 2026-09-10 票 10：**一輪可以走好幾步**。已經做完種的 torrent 加進來時，同一輪裡它走完
  `submitted → metadata_ready → downloading → completed`。plan §3.1 的表是逐狀態寫的，照字面
  一輪一步的話輪詢間隔會決定使用者看到幾個階段，而時間線仍然說得出它經過了哪些站。plan §3.1 已補。
- 2026-09-10 票 10：**`metadata_ready` 只做前半**（建 `job_files` + `metadata_received`），
  plan §3.1 的另一半 pre-plan 留給票 11——`plans` 表到那一票才建。plan §3.1 已註明。
- 2026-09-10 票 10：**完成判定的第四條（`stat` 每個檔案）只在 Berth 解析得了那條路徑、而且真的
  看得到它的時候才算數**。看不到就視為通過：那不是這一筆 torrent 的問題，而是掛載對不上，
  而那件事有專門的檢查在報（Route 的 `download_path` 纜繩）；在這裡翻成 `missing_files` 會讓每一筆
  Job 都紅著，而紅的理由指向錯的地方（PRODUCT 原則 4）。看得到卻少檔案才是 `missing_files`。
  「解析得了」是 `Path(save_path).is_absolute()` ——**Windows 上實跑當場踩到**：qBittorrent 報的
  `/downloads/complete/anime` 在那裡是「目前磁碟機的根目錄底下」，而那台機器上剛好有一個同名目錄，
  於是完成的 torrent 被判成 `missing_files`。plan §8.1 已補。
- 2026-09-10 票 10：**`stalled` 的門檻量 qBittorrent 自己的 `last_activity`（10 分鐘）**，不是 Berth
  另存一個「什麼時候變成 `stalledDL` 的」——客戶端本來就在量同一件事，少一個欄位就少一個會與它
  不一致的東西。10 分鐘偏長是刻意的：門檻太短會讓一列在 `downloading` 與 `stalled` 之間跳來跳去。
- 2026-09-10 票 10：**無主 torrent 的篩子是「category 或 `berth` tag」的聯集**，plan §3.2 只寫了
  category。只認 category 的話，Route 被刪掉之後它送出去的那些 torrent 就再也沒有人認領。plan §3.2 已改。
- 2026-09-10 票 10：**SSE 只推 job，不推健康變化**（plan §6 的 events 群組寫的是「job 狀態、進度、
  健康變化」）。健康檢查五分鐘一輪，值不到一條長連線；那一頁本來就有一顆「立即重測」。plan §6 已註明。
- 2026-09-10 票 10：**推播在 commit 之後**（實跑抓到的缺陷）。原本 `_advance` 走完就 publish，而那時
  `poll_downloads` 的交易還沒 commit——前端收到「這一筆完成了」立刻重問一次，讀到的是舊狀態，
  於是每一筆事件都把畫面推到**上一個**狀態，永遠慢一步。改成把訊號收進一份清單，commit 之後才發。
- 2026-09-10 票 10：**`/api` 底下的每一個回應都帶 `Cache-Control: no-store`**（門禁補的）。這不是
  最佳化：Berth 原本一個快取 header 都不送，瀏覽器就對 `200` 套用它自己的啟發式快取——實跑抓到
  SSE 推來的重問拿回一份幾秒前的快取，畫面停在錯的狀態。plan §6 已補。
- 2026-09-10 票 10：**SSE 連上的那一刻先重問一次**。這條連線沒有補送，而「訂閱之前」包含那一頁
  自己載入的那幾百毫秒——實跑踩到：送單後那一筆在頁面還在連線時就完成了，畫面因此停在
  「已取得檔案清單」再也不動。同一行也涵蓋每一次重連。
- 2026-09-10 票 10：**SSE 端點不自己查斷線**。原本每秒 `request.is_disconnected()` 一次，而
  `EventSourceResponse` 已經有一個 task 在讀同一條 ASGI `receive` 通道——兩個讀者會互相把訊息搶走。
  等待也從「每秒醒一次」改成「佇列或關機，誰先來」：取消一個正在被喚醒的 `asyncio.Queue` getter
  是最細的那一段語意，而一條開著幾小時的連線會做上萬次那個動作。
- 2026-09-10 票 10：**IP 封鎖與帳密不對分得開了**（解掉 plan T1.9 的第四條）。2026-09-10 對 4.4.5 與
  5.2.3 各實測一輪：連續 5 次帳密錯之後第 6 次回 `403` + `Your IP address has been banned...`，
  **兩版一字不差**；而帳密錯本身在兩版都不是 403（4.4.5 是 `200` + `Fails.`、5.2.3 是 `401`）。
  所以登入端點上的 403 只有一個意思。被封之後其他端點回的是 `403 Forbidden`，與「沒有登入」同形，
  所以這個判定只放在登入那一支。brief §20.2 與 plan §8.1、T1.9 已同步。
- 2026-09-10 票 10：**`sync/maindata` 的 `rid` 掛在 session（SID cookie）上**（實測：不帶 cookie 每一輪
  都回 `full_update`）。所以 `Downloader` 把 HTTP client 握著不放，失敗那一輪才丟掉重造——重造就是
  重新開始，而重新開始本來就會拿到一次全量，兩邊自然對齊。增量那一輪的 `torrents[hash]` 只帶變動
  欄位（實測有的只剩 `{num_leechs, time_active}`），合併因此在 adapter 的 `MaindataCursor` 裡。
  brief §20.2 已同步。
- 2026-09-10 票 10：**未完成時的 `completion_on` 4.4.5 是 `0`、5.2.3 是 `-1`**。完成判定寫 `> 0`
  對兩版都成立，寫 `!= 0` 會讓 5.x 上每一個剛加入的 torrent 都被當成已完成。brief §20.2 已補。
- 2026-09-10 票 10：**下載列表不做「即時」指示器**，無主 torrent 畫在**健康頁**的「下載迴圈」區塊
  而不是下載列表（兩件都是使用者拍板）。DESIGN.md 的這塊板沒有動畫也沒有 spinner，值自己換就是
  訊號本身；而下載列表的每一列都該是使用者自己送的，無主 torrent 問的是「整條線還動得了嗎」。
  記在 `docs/specs/m1/live-jobs-shape.md`。
