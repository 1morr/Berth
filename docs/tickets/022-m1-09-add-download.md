---
status: done
phase: 2
feature: 搜尋與送單
needs: [021]
---
# 送單、Job 與下載列表頁

從結果表選一筆 torrent、選一條 Route，送進 qBittorrent：Job 建立、qBittorrent 上出現正確的category 與 save path、下載列表頁看得到這筆 Job。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

從結果表選一筆 torrent、選一條 Route，送進 qBittorrent：Job 建立、qBittorrent 上出現正確的
category 與 save path、下載列表頁看得到這筆 Job。

帶進來的東西：`jobs` 與 `job_files` 表、`add_download` 命令、jobs 群組的讀取端點、下載列表頁。
另外把 plan T1.9 的**結構化日誌帶 job id** 一起做掉——Job 在這一票誕生，之後的迴圈票（10、11、12）
沿用同一個上下文。

qBittorrent 的參數依版本決定（API ≥ 2.11 用 `stopped`，否則 `paused`）。**這是必要條件**：送錯的
參數會被靜默忽略，torrent 就這樣開始下載（brief §20.7）。

## Done when

- [x] `jobs` 與 `job_files` 表與 migration，欄位依 plan §2.3
- [x] `POST /api/jobs`（`{source, media, route}`）建 job（`requested`）→ qBittorrent 接受 → `submitted`，
      兩個轉換各寫一筆 event
- [x] qBittorrent 上出現正確的 category 與 save path（`<complete root>/<route slug>`）
- [x] 參數依版本：`stopped` / `paused` 的選擇有版本矩陣測試；`contentLayout=Original`、`autoTMM=true`、
      `tags=berth`
- [x] 同 hash 重複送單回傳既有 job，不重複送單（plan §3.3）
- [x] **送單確認要印出資料夾名，成功時凍結它**（票 04b、plan §5、brief §4.5）：送單前那串字還跟著
      TMDB 的標題走，`add_download` 成功那一刻寫死在 `media.folder_name`，之後 refresh 不再動它；
      已經凍結過的作品第二次送單不重凍。`media.default_route_id` 同時寫成「上次用的」
- [x] **`tracked` 以 `EXISTS(jobs)` 推導**（票 04b、`CONTEXT.md`），不是欄位：詳情頁與探索牆的
      卡片狀態都讀這一份推導（票 12 的帳本與 M3 的 Rule 之後加進同一個推導）
- [x] qBittorrent 拒絕或不可達 → `submit_failed` 並顯示原因；可手動重試回 `requested`
- [x] Route 的健康是紅的時候擋下送單並說明為什麼（brief §4.4：紅的 Route 送單一定失敗）
- [x] `GET /jobs`、`GET /jobs/{hash}`、`GET /jobs/{hash}/events`
- [x] 下載列表頁顯示每筆 Job 的狀態、進度、Route、trigger，可點進去
- [x] 在 job 上下文裡的每一行 log 都帶 job id（plan T1.9），有測試證明
- [x] 下載列表頁走 `/impeccable shape`；playwright 實跑；對比 ≥ 4.5:1；390px 窄版可用
- [x] zh-Hant 與 en 並列；lint / type / test 全綠並貼指令輸出

## References

- plan §2.3、§3.1（前三列）、§3.3、§6（jobs 群組）、§8.1、§11.2（T1.3、T1.9 第二條）；

## Evidence

舊流程在 `8ac6a320`（2026-09-10）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- **`torrents/add` 的成功形狀依版本判定**，推翻 brief §20.2 記的「一律回 200 `Ok.`」。2026-09-10
  對真的 5.2.3 與 4.4.5 各錄一輪：5.2.3 成功回一份 JSON 摘要。**這個缺陷是實跑當場抓到的**——
  單元測試與替身都看不見它，因為兩者驗的都是我們送出去的那一份表單。已更正 brief §20.2 / §20.7、
  plan §8.1 與 `docs/research/m0-experiments.md`，並錄了五份 fixture。
- **送單前 Berth 自己抓 torrent**（新的 `adapters/torrent.py`）。plan §8.1 原本只寫送參數。
  理由在 progress.md 的偏差條目：`jobs.hash` 是主鍵而索引站不一定報 hash，而交網址給
  `torrents/add` 是背景抓取、失敗永遠沒有下文（實測 `202` + `pending_count`）。
- **`/jobs/:hash` 這一票不做**（使用者拍板）：時間線就地展開在列裡。plan §7 的那條路徑留給
  T1.7 的完整 Job 詳情（檔案清單、Plan、刪除範圍）。
- **`DELETE /jobs/{hash}` 與 `POST /jobs/{hash}/replan` / `reimport` 沒做**：plan §6 的 jobs 群組
  列了它們，但刪除範圍是 M2（brief §9.2）、replan 與 reimport 要等 Plan 存在（票 11、M2）。
- **進度與大小這一票永遠是 `—`**：`torrents/info` 要等票 10 的 poller。欄位現在就在，值回來時
  同一個位置開始跳數字，版面不重排。
- **`job_files` 只建表**：第一批列由票 10 的 `metadata_ready` 寫。
- 送單失敗那一列在畫面上停在 `submit_failed` 直到有人按重試——**沒有自動重試**（plan §3.1 寫的
  就是「可手動重試」）。

## 舊流程的資料

- 舊編號：M1 票 09（`.scratch/m1/issues/09-add-download.md`）
- 舊票的 Blocked by：08
brief §5.1、§5.2、§16.2（結構化日誌）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-10 | 09 送單與下載列表 | `jobs` / `job_files` 兩張表、`add_download`、`POST /api/jobs` 與 jobs 的三支讀取端點、下載列表頁 `/jobs`（`docs/specs/m1/jobs-shape.md`，使用者拍板三件事：時間線就地展開、進度欄現在就畫、純粹最新在前）。**送單前 Berth 自己把 torrent 抓下來**（新的 `adapters/torrent.py`：磁力連結就地解析，`.torrent` 逐位元組取 `info` 再 SHA-1）——`jobs.hash` 是主鍵而索引站不一定報 hash，而且交網址給 qBittorrent 是背景抓取、失敗永遠沒有下文。資料夾名在**送單成功那一刻凍結**（`media.folder_frozen`），`tracked` 改由 `EXISTS(jobs)` 推導（`services/tracking.py`，詳情頁與探索牆同一份）。plan T1.9 的結構化日誌一併做掉：一行一筆 JSON、job id 由 `ContextVar` 在 record 建立那一刻蓋上，「每一行都帶」有測試守著。**對真的 qBittorrent 5.2.3 與 4.4.5 各驗一輪，當場抓到一個實跑才看得見的缺陷**：5.2.3 的 `torrents/add` 成功回的是 JSON 摘要不是 `Ok.`，只認 `Ok.` 的話 5.x 上每一次成功送單都會被判成失敗（brief §20.2 / §20.7 與研究文件已更正，五份 fixture 已錄）；兩台上 category、save path、`berth` tag 與版本對的開始參數都落對了。1006 個後端測試 + 180 個前端測試綠燈，`berth bench` 的 `auto_wrong` 仍是 0 / `auto_correct` 140。playwright 對 `--scenario submit` 與 `submit-failing` 實跑：真 TMDB 的詳情頁 → 搜尋 → 送單確認印出資料夾名 → 送出 → 下載列表看得到 → 展開時間線 → 重試；深淺兩主題 × 桌機與 390px 四輪對比全過（最差 5.71:1），390px 無頁面層級橫向捲動 | `/implement docs/tickets/023-m1-10-qbit-poller.md` |

### 這張票的決定與偏差

- 2026-09-10 票 09：**送單前 Berth 自己把 torrent 抓下來**（新的 `adapters/torrent.py`），plan §8.1 原本只寫「把參數送給 `torrents/add`」。兩個理由：`jobs.hash` 是主鍵而索引站不一定報 info hash（實測 ACG.RIP 不報，brief §20.7），沒有 hash 就沒有 Job；以及交一條**網址**給 `torrents/add` 是背景抓取——實測 5.2.3 回 `202` + `pending_count: 1`，抓失敗之後永遠沒有下文，那樣 plan §3.1 的 `submit_failed` 這個狀態永遠觸發不到。代價是一個 bencode 掃描器（不解碼，只取 `info` 的位元組範圍再 SHA-1——解出來再編回去只在鍵剛好照字典序時才等價）。plan §8.1 已補。
- 2026-09-10 票 09：**`torrents/add` 的成功形狀依版本判定**，推翻 brief §20.2 / §20.7 與 `docs/research/m0-experiments.md` §2.1 記的「一律回 200 `Ok.`」。2026-09-10 對真的 `lscr.io/linuxserver/qbittorrent:5.2.3` 與 `:4.4.5` 各錄一輪：4.4.5 成功回 `200` + `Ok.`，**5.2.3 成功回 `200` 加一份 JSON 摘要**（`failure_count` / `success_count` / `added_torrent_ids`）。只認 `Ok.` 的話 5.x 上每一次成功的送單都會被判成失敗——這個缺陷是實跑當場抓到的，單元測試與替身都看不見它。另外量到 `409 Conflict`（同一個 hash 已經在，或 category 的 save path 用不了）與 `415`（那份 `.torrent` 無效）。五份 fixture 已錄，brief §20.2 / §20.7、plan §8.1 與研究文件都已更正。
- 2026-09-10 票 09：`torrents/add` 送的那個開始參數**值是 `false`**（只送版本對的那一個鍵），plan §8.1 原本沒說值。理由是 qBittorrent 有一個「加入後不自動開始」的全域偏好，而 plan §3.1 的狀態機假設送出去的 torrent 會自己走到 `metadata_ready`；不明講的話，開著那個偏好的使用者身上每一筆 Job 都會永遠停在 `submitted`。實測 5.2.3 送出去之後是 `queuedDL` / `metaDL`，不是 `stoppedDL`。plan §8.1 已補。
- 2026-09-10 票 09：`jobs` 多一欄 **`source_url`**，plan §2.3 的欄位表沒有它。理由是「送單失敗可手動重試」要重送得出去，而畫面上那一輪搜尋早就不在了、Prowlarr 的代理連結每次搜尋都不一樣（brief §20.7）——重新搜一次不會給出同一條。
- 2026-09-10 票 09：`media` 多一欄 **`folder_frozen`**，plan §2.2 只描述了「第一次真的通向磁碟那一刻凍結」而沒有給它一個開關。**推導不出來**：送單失敗的 Job 也是一列 `jobs`，而那一刻磁碟上什麼都沒發生；刪掉那筆 Job 也不該讓資料夾名重新開始跟著 TMDB 跑。`services/media._store` 因此多一個守衛，拿掉它時新的那條測試會紅。
- 2026-09-10 票 09：**索引站給不出那份 torrent 時不建 Job**（HTTP 502 + `source_unavailable`），而 qBittorrent 收不下時**建**（200 + `submit_failed`）。票上只寫了後者。理由是 `jobs.hash` 是主鍵而 Job 記的正是「一個 torrent 的生命週期」（`CONTEXT.md`）——連是哪一個 torrent 都還不知道時，沒有東西可以記。
- 2026-09-10 票 09：**紅的 Route 擋下送單只認 `failed`，`unknown` 放行**。brief §4.4 說的是「紅的 Route 送單一定失敗」，而 `HealthStatus` 有三個值。`unknown` 是「還沒檢查」不是「壞了」，而健康迴圈五分鐘才跑一輪（plan §3.2）——拿它擋人等於精靈剛跑完的那五分鐘裡誰都送不了單。
- 2026-09-10 票 09：**送單前若快照超過六小時就先刷新一次**（plan §8.3 本來就這樣寫，這一票落地）。失敗不擋送單——TMDB 連不上時存下來的標題仍然是真的標題。順帶修掉 `services/media._view` 的一個潛在崩潰：沒有快照的 `media` 列會讓 `MediaSnapshot.model_validate({})` 炸掉，現在退回那一列自己知道的那幾欄。
- 2026-09-10 票 09：`services/routes` 送給 qBittorrent 的 category save path 改成**計劃裡那一串字**，不是 `str(Path(...))` 走一趟回來的樣子。容器路徑一律 POSIX，而 Windows 上那一趟會換成反斜線——送單比對的是同一支 `save_path_of` 的輸出，兩邊差一種分隔符就會判成衝突。兩條既有測試跟著改。
- 2026-09-10 票 09：`_sign_in` 從 `services/routes` 搬到 `services/qbittorrent` 並改名 `sign_in`。它問的是 qBittorrent 的事，而 Route 檢查與送單只是兩個呼叫端。
- 2026-09-10 票 09：**下載列表頁不另建 `/jobs/:hash`**（使用者拍板）：點一列就地展開時間線、info hash 與重試（The Failure Expands In Place Rule）。plan §7 的 `/jobs/:hash` 留給 T1.7 的完整 Job 詳情（檔案清單、Plan、刪除範圍）。排序**純粹最新在前**，不把失敗置頂——同一筆 Job 會在重試成功之後跳位置，而使用者剛剛才在那個位置按過按鈕。進度欄現在就畫、沒有值就說 `大小 —` / `進度 —`。
- 2026-09-10 票 09：`ApiError` 多帶一個 `detail`。拒絕的理由是封閉集合，而畫面要照理由說出下一步（PRODUCT 原則 4）——只有狀態碼的話「這條 Route 是紅的」與「這條 Route 停用了」在畫面上是同一句話。
- 2026-09-10 票 09：`CopyLine` 補 `min-w-0`。它常常是 grid 項目，而底下的 `<code>` 是 `whitespace-pre`，所以那一整串不斷行的字會變成整欄的 min-content、`overflow-x-auto` 永遠沒事做（票 04 的集表踩過同一個坑）。390px 實跑量到的。
- 2026-09-10 票 09 code-review：**打 qBittorrent 之前就要 commit 那一列 Job**。原本一路到送完才 commit，於是 `_submit` 期間任何一個沒接住的例外或斷線都會 rollback——而 torrent 可能已經進了下載器，那就成了一個沒有 Job 的孤兒（plan §3.2 的 `unknown_torrent`）。改成建完 job + `created` 事件就 commit，與精靈每一步「做之前先寫 `running` 並 commit」同一個道理（plan §2.1）。順帶接住主鍵撞車：兩個分頁同時送同一筆時回既有那一列，不是 500（plan §3.3）。
- 2026-09-10 票 09 code-review：**`→ submitted` 與 `→ submit_failed` 也走 compare-and-set**。plan §3.1 寫的是「轉換**一律** compare-and-set」，而原本只有重試那一條走了。`error` 與狀態同一句 UPDATE——分兩次寫的話中間那一瞬間的狀態與理由對不起來。票 10 起的迴圈會寫同一列，這一條在那時候才真的擋得住東西。
- 2026-09-10 票 09 code-review：**重試與第一次送單走同一組前提**（`_check_route`）。原本重試只檢查健康，於是一條被停用、或被改成收別種作品的 Route 上「第一次送不出去、重試卻送得出去」——同一個決定兩種答案。
- 2026-09-10 票 09 code-review：**送單這一步不刷新 TMDB 快照**，推翻本輪自己先做的「plan §8.3 的六小時」。理由是送單會**凍結** `folder_name`，而刷新會在使用者按下確認與那串字落地之間把它換掉——凍下去的必須就是他剛剛在確認畫面上看到的那一串（brief §4.5「有人在場、有一次明確確認」、PRODUCT 原則 2）。六小時那條規則留給票 11 的 planning，它的理由（新播集數會變）本來就是為 planning 寫的。plan §8.3 已改。
- 2026-09-10 票 09 code-review：`SearchResult` 多一格 **`info_hash`**。`key` 的定義是「info hash **或** guid」，而送單原本把它當 hash 送——不報 hash 的站（實測 ACG.RIP）那一格是一條網址，拿去當 hash 是在說謊（重複檢查也永遠不命中）。
- 2026-09-10 票 09 code-review：`adapters/torrent.py` 三處收緊——大小上限改成**邊讀邊擋**（原本整份進記憶體之後才判，那個上限只保護了 bencode 掃描器）、bencode 掃描器加深度上限（`RecursionError` 不是 `_MalformedError`，會穿過 `except` 冒成 500）、hash 的十六進位／base32 轉換只留 `adapters.indexer.normalise_info_hash` 一份實作（這裡只多一層「認不得就回空字串」的嚴格檢查——猜一個 hash 會讓兩個不同的 torrent 變成同一列）。
- 2026-09-10 票 09 code-review：`TorrentRejectedError` 的 docstring 原本寫「實測 `415` + body `Fails.`」，那是**抄錯的**——`Fails.` 是 4.x 登入失敗的 body。改成這一輪真的量到的兩種（`409 Conflict` 與 `415` + 檔名與原因）。
- 2026-09-10 票 09 code-review：沒選 Route 時**前端不打 API**。原本送 `route: 0` 出去，換回一句「那條 Route 不在了」——而使用者根本還沒選過（PRODUCT 原則 4）。
- 2026-09-10 票 09 code-review：`Dot` 收成 `components/Dot.tsx`（票 08 的結果表與這一票的下載列表各寫了一份）。它是一個字元，而 DESIGN.md 的 Don't 寫著「不用字元當裝飾標記」——那條規則說的是會進無障礙名稱的那種，而 `Dot` 掛 `aria-hidden`；CSS 畫的刻度跟不上一行會換行、寬度由內容決定的值列表。已寫進 DESIGN.md 的 Known contradictions。
