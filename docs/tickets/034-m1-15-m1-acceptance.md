---
status: done
phase: 2
feature: 下載與入庫
needs: [026, 027, 029, 030, 031, 032, 033]
---
# M1 e2e 與里程碑收尾

把 M1 的整條路徑釘進 CI，然後收尾。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

把 M1 的整條路徑釘進 CI，然後收尾。

e2e 在 compose 環境跑：用本地產生的 `.torrent` 與檔案，以 `seedMode` 讓 torrent 立即完成，走通
送單 → 完成 → planning → importing → ledger → Jellyfin 反查，並驗證硬鏈接 inode 與 Jellyfin 真的
查得到 item。nightly 與 release 跑。

收尾包含 M1 六個新頁面的 `/impeccable critique`、`audit`、`polish`，以及票 01–14 的 Comments 逐條
過完——該延後的寫進 plan §11.3 而不是另開票（M0 票 11 的先例）。

## Done when

- [x] compose 環境的 e2e 走通完整流程，用真的 qBittorrent 與真的 Jellyfin
- [x] e2e 驗證硬鏈接 inode 相同，且 Jellyfin 反查得到 item id
- [x] e2e 在 GitHub Actions 的 nightly 綠燈（附一次真的執行紀錄）——`e2e.yml` 手動觸發兩次都綠，排程觸發還沒輪到（見 Comments）
- [x] brief §17 的三部作品（美劇一季、動漫一季、電影）在真環境實跑一次並附證據
- [x] `/impeccable critique`、`audit`、`polish` 對 M1 的新頁面跑完，發現逐條處理或明確記錄為延後
- [x] `DESIGN.md` 依 M1 實際做出來的東西更新
- [x] README、CHANGELOG、CONTEXT.md 更新：`berth bench`、型別產生指令、新頁面與新名詞
- [x] 票 01–14 的 Comments 逐條過完；延後的寫進 plan §11.3，並在 `docs/progress.md` 記錄
- [x] lint / type / test / benchmark 門檻 / 前端測試全綠並貼指令輸出

## 驗證（2026-09-17，`b180aeb`）

```
$ uv run ruff check .
All checks passed!
$ uv run ruff format --check .
275 files already formatted
$ uv run mypy
Success: no issues found in 204 source files
$ uv run lint-imports
Contracts: 6 kept, 0 broken.
$ uv run pytest
1341 passed, 4 deselected in 137.18s (0:02:17)
$ uv run berth bench
32 fixtures, 385 files
overall   385    385/385   188/188  171/171     172           0           79      0       42                 41             37                14
high: 0/84 wrong (0.0%)  medium: 0/88 wrong (0.0%)
$ pnpm -C web lint && pnpm -C web format:check && pnpm -C web typecheck
All matched files use Prettier code style!
$ pnpm -C web test
 Test Files  23 passed (23)
      Tests  323 passed (323)
$ pnpm -C web build
✓ built in 167ms
$ pnpm -C web gen:api && git diff --exit-code -- web/src/api/schema.d.ts
（無 diff）
$ uv run pre-commit run --all-files
（全部 Passed）
```

`4 deselected` 是 e2e（`-m 'not e2e'`）。`berth bench` 與 baseline 相同（172 / 0）。

**e2e**：

| 在哪裡 | 版本 | 結果 |
| --- | --- | --- |
| 本機 Docker Desktop（乾淨重建） | 工作目錄 | 4 passed in 797s |
| GitHub Actions [run 35187094041](https://github.com/1morr/Berth/actions/runs/35187094041)（workflow_dispatch） | `e76c21d` | 4 passed in 772s，job 14m08s |
| GitHub Actions [run 35194127527](https://github.com/1morr/Berth/actions/runs/35194127527)（workflow_dispatch） | `b180aeb`（最終版本，含 code-review 強化的斷言） | 4 passed in 773s，job 14m12s |

CI（`ci.yml`）在 `b180aeb` 上五個 job 全綠（run 35194117919）。

## References

- plan §10、§11.2（T1.8）；brief §17（M1 那一列）

## Evidence

舊流程在 `bbbf9e54`（2026-09-17）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### e2e 的做法（與票面字面不同的兩處）

- **recheck 取代 `seedMode`**：`seedMode` 是 qBittorrent Web API 2.16 起才有（5.2.3 是 2.15.1），而且要由送單的
  一方帶——那是 Berth。改成送單之後問 qBittorrent 下載路徑、把位元組放過去、`recheck`（票 12 驗收實證過的
  做法）。plan §10 已改。
- **打真的 TMDB**（使用者拍板）：精靈第 6 步是閘門，planning 也要真的快照。憑證是 repo secret `TMDB_API_KEY`，
  由本機 `.env` 以 `gh secret set` 設定，沒有印出值。季集對語料、不對集名（集名來自活的 TMDB，會被編輯）。
- Prowlarr 起來讓精靈偵測，第 5 步跳過索引站；送單直接帶 `torrents` 容器送的 `.torrent` 網址。搜尋不在 e2e 裡。
- 斷言：三筆都是 `imported` 且時間線依序走過 created → submitted → metadata_received → completed →
  plan_generated → linked → jellyfin_scan_requested、送單之後沒有任何人為事件；帳本的季集對語料；硬鏈接兩端
  在容器裡 `stat` 同一個 device / inode 且 nlink ≥ 2；帳本逐檔的 `jellyfin_item_id` 等於 Jellyfin 在那條路徑上的
  item、Episode 的季集是 Jellyfin 認的、媒體庫卡片的 Series / Movie 是 Jellyfin 以 TMDB id 認出來的那一個。
- **nightly 的排程**：`e2e.yml` 的 `schedule`（每天 18:23 UTC）在這個 session 結束前還沒輪到過；兩次真的執行都是
  同一份 workflow 的 `workflow_dispatch`。第一次排程跑完之後值得回頭看一眼 Actions。

### e2e 抓到的缺陷

- **每個請求的 commit 發生在回應送出之後**（`berth/api/deps.py`）：FastAPI 對 `yield` 相依的預設 scope 是
  `request`。第一輪 e2e 在精靈第 2 步回 200 之後馬上打第 3 步，讀到的 Jellyfin 位址還是空的
  （`UnsupportedProtocol`）。改成 `scope="function"`，紅燈測試在回應開始的那一刻另開連線讀資料庫。

### brief §17 的三部作品（真環境證據）

本機那一輪（Berth 由工作目錄 build、qBittorrent 5.2.3、Jellyfin 12.1.0、Prowlarr、真的 TMDB；`/data` 是 Docker
Desktop VM 的 ext4 named volume）。Jellyfin 以管理員 token 查 `/Items`：

```
Movie:  奧本海默 (2023)   Tmdb=872585 poster=200 image/jpeg 201689B
        /data/library/movies/Oppenheimer (2023) [tmdbid-872585]/Oppenheimer (2023) [tmdbid-872585] - [BD][1080p][YTS.MX].mp4
Series: 大熊餐廳 (2022)   Tmdb=136315 poster=200 image/jpeg 1483359B   S3: 10 集（1 翌日 … 10 永遠）
Series: 葬送的芙莉蓮 (2023) Tmdb=209867 poster=200 image/jpeg 956010B  S0: 11 集、S1: 28 集（1 冒險結束 … 28 因為下次再見時會很難為情）
```

Berth 的媒體庫：大熊餐廳 10 / 46 集入庫、葬送的芙莉蓮 28 / 38 集入庫、奧本海默完整，三格都「在 Jellyfin 開啟」，
item id 與上面相同。帳本 50 筆正片的 `jellyfin_item_id` 50 / 50 等於 Jellyfin 在那條路徑上的 item。容器內 `stat`：

```
196201 2 /data/torrent/complete/tv/The.Bear.S03.COMPLETE.1080p.HULU.WEB.H264-SuccessfulCrab[TGx]/The.Bear.S03E01.1080p.WEB.H264-SuccessfulCrab.mkv
196201 2 /data/library/tv/The Bear (2022) [tmdbid-136315]/Season 03/The Bear (2022) - S03E01 - Tomorrow [WEB][1080p][SuccessfulCrab].mkv
```

票 12 / 14b 留下的舊驗收環境為此 `docker compose -p berth down`（沒有 `-v`：`berth_berth-m1-data` volume 與舊
session scratchpad 裡的設定目錄都還在），因為容器名、網路與 port 撞在一起。

### `/impeccable critique` → `audit` → `polish`（M1 的新頁面）

「六個新頁面」取為探索、Media 詳情、搜尋結果（詳情頁裡的一區，在 fake `submit` 情境看）、下載、媒體庫、Route
設定。

- **critique**：26 / 40，dual-agent，報告 `.impeccable/critique/2026-09-17T06-17-18Z__web-src-pages.md`。
  檢測器 CLI 0 findings；頁內 overlay 的 `text-occlusion` 是誤報（收合 `<details>` 的內容沒有渲染）。
  使用者拍板：修 P1 三條（390px 破版、medium 待確認看不見、送單的焦點與錯誤）加結構性無障礙；詳情頁版面交
  M1.5 的 shape（這一票只做連續 `linked` 合成一行與「展開 / 收起」）；顯示用標題的語言記進 brief §19。
- **audit**（改動之前）：a11y 2、效能 3、響應式 2、主題 4、實作一致性 3，14 / 20。細目在 `docs/progress.md`。
- **polish**（改完之後）：playwright 在 e2e 那一套量五頁 × 深淺 × 1280 / 390，頁面層級橫向捲動全 0，最低對比
  深色 6.53:1、亮色 5.71:1；console 零錯誤；鍵盤走過 skip link（浮出時 90×35px）與送單確認（展開時焦點在確認、
  Esc 回送單鍵、送出後 `role="status"` 宣告、焦點落在「看下載列表」）；檢測器對改過的檔案 0 findings。
- 沒做、已記錄：詳情頁版面與展開沒有上限（plan §11.2b）；critique 的其餘小項（plan §11.3 的兩條）。
- critique 的 snapshot 沒有 close：第 5 條（詳情頁版面）交給了 M1.5，Priority Issues 沒有全部清掉。

### 票 01–14f 的 Comments

逐條的判定在 `docs/progress.md` 的偏差與決定（三條：修掉的、延後的、不排里程碑的）。修掉的四條：凍結資料夾名
沒被 planning 讀、`inventory._survey` 前綴沒正規化、PowerShell 下 `deploy/` 腳本測試全紅、英文單複數。延後的在
plan §11.3（M2）、§11.4（M3）、§11.2b（M1.5）；兩條產品問題在 brief §19 待決（TMDB 連不上就走不完精靈、顯示用
標題的語言）。票 14 / 14e 點名留給這一票的精靈泊位 4 剖面兩條由 code-review 帶出、已修。

### code-review（兩軸，基準 `d5027a6`）

處理了的在 `docs/progress.md`。**沒處理**：

- `747f20f` 與 `31cfd72` 的 commit body 各有一行 73–74 字元（全域 CLAUDE.md〈Git〉）。兩個都已經 push，改寫要
  force push。
- audit 計數在 `services/jobs._view`（逐筆）與 `services/inventory._audits`（批次）形狀相近，聚合粒度不同，不合併。

### 其他

- 實跑時 **cookie 不分 port**：在 8484（fake 情境）登入會蓋掉 8383 的 session。
- fake `inventory` 情境把 demo torrent 網址寫死成 8484，換 port 就送不了單（plan §11.3 記了）。

## 舊流程的資料

- 舊編號：M1 票 15（`.scratch/m1/issues/15-m1-acceptance.md`）
- 舊票的 Blocked by：13、14、14b、14c、14d、14e、14f

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-17 | 15 M1 e2e 與里程碑收尾 | **M1 驗收完成**。`tests/e2e/` 疊在正式 compose 上，對真的 qBittorrent 5.2.3、Jellyfin 12.1.0 與 TMDB（Prowlarr 起來讓精靈偵測）走完精靈八步 → 送 The Bear S03 / 葬送的芙莉蓮 S01+特典 / 奧本海默 → 放資料 + recheck → 不經人工入庫 → Jellyfin 反查：本機 4 passed（13:17），GitHub Actions 的 `e2e.yml`（nightly、`v*` tag、手動）在 `e76c21d` 與最終版本上各綠一次；帳本 50 筆的 item id 全部等於 Jellyfin 在那條路徑上的 item、硬鏈接兩端同一個 inode、Jellyfin 的名稱 / 季集 / 海報都對。**e2e 第一輪就抓到每個請求的 commit 發生在回應送出之後**（修成 `scope="function"`）。票 01–14f 的 Comments 逐條過完：修掉凍結資料夾名沒被 planning 讀、媒體庫牆的前綴沒正規化、PowerShell 下 `deploy/` 腳本測試全紅、英文單複數；延後的寫進 plan §11.3 / §11.4 / §11.2b，兩條產品問題進 brief §19 待決。`/impeccable critique` 26 / 40（使用者拍板修 P1 三條 + 結構性無障礙，詳情頁版面交 M1.5），audit 14 / 20，polish 之後五頁 × 深淺 × 1280 / 390 橫向捲動全 0、最低對比 6.53:1 / 5.71:1；DESIGN.md Refresh。code-review 兩軸處理完（見偏差與決定）。1341 個後端 + 323 個前端測試綠燈，`berth bench` 172 / 0 | M1 完成。`/to-tickets docs/plan.md` 拆 M1.5 |

### 這張票的決定與偏差

- 2026-09-17 票 15：**e2e 以 recheck 取代 `seedMode`**，推翻 plan §10 的字面。`seedMode` 是 qBittorrent Web API 2.16 起才有（5.2.3 是 2.15.1），而且要由送單的一方帶——那是 Berth，為了測試讓產品送一個它平常不送的參數等於測的不是產品。改成票 12 驗收實證過的做法：送單之後問 qBittorrent 下載路徑、把位元組放過去、`recheck`。plan §10 已改。
- 2026-09-17 票 15：**e2e 打真的 TMDB**（使用者拍板）：憑證是 repo secret `TMDB_API_KEY`（由本機 `.env` 以 `gh secret set` 設定，沒有印出值）。不做替身 TMDB——那要在產品加一個 base URL 設定點、再替三部作品錄回應。代價是 TMDB 壞掉時 nightly 會紅。**季集斷言對語料、不對集名**：集名來自活的 TMDB，會被編輯。
- 2026-09-17 票 15：**e2e 的三部作品取自 benchmark 語料**（The Bear S03、葬送的芙莉蓮 S01 + 特典、奧本海默，票 12 驗收的同三包），影片是兩支 330 秒的種子（`tests/fixtures/e2e/`，短於 5 分鐘會被分類成特典）加檔名當尾巴。`/data` 是 named volume：發佈名太長，Windows bind mount 的 260 字元放不下。compose 專案名換成 `berth-e2e`，`down --volumes` 才不會刪到正式部署的 volume；容器名與網路名沿用正式那一份（berth 的固定 IP 是 qBittorrent 免密白名單的依據），所以不能與正式部署同時跑。
- 2026-09-17 票 15：**「三部作品在真環境實跑」就是 e2e 的本機那一輪**（Docker Desktop，Berth 由工作目錄 build，qBittorrent 5.2.3、Jellyfin 12.1.0、Prowlarr、真 TMDB），另外再收 Jellyfin 的名稱、季集與海報當顯示正確的證據。票 12 / 14b 留下的那一套舊驗收環境為此 `docker compose -p berth down`（沒有 `-v`：`berth_berth-m1-data` volume 與舊 session scratchpad 裡的設定目錄都還在），因為容器名、網路與 port 撞在一起。
- 2026-09-17 票 15 e2e 抓到：**每個請求的 commit 發生在回應送出之後**（FastAPI 對 `yield` 相依的預設 scope 是 `request`，context7 查證）。精靈第 2 步回 200、測試馬上打第 3 步，讀到的 Jellyfin 位址還是空的（`UnsupportedProtocol`）。瀏覽器裡按鈕之間的間隔蓋掉了它，而 commit 失敗時客戶端手上已經是成功。`SessionDep` 改成 `scope="function"`，紅燈測試在回應開始的那一刻另開連線讀資料庫。
- 2026-09-17 票 15 Comments 逐條（票 01–14f）——**這一票修掉的**：凍結的資料夾名沒有人讀（票 07 留下「票 11 / 12 接上時決定由哪一邊供應」，一直沒決定；brief §4.5 與 plan §5 早就寫明凍結的勝出，於是 `Media.snapshot()` 帶著它、命名先看它）；`inventory._survey` 前綴沒正規化（票 14a）；PowerShell 裡 `deploy/` 腳本測試全紅（票 10 / 12，改成問 bash 讀不讀得到宿主路徑；Git Bash 下 11 條全綠，票 12 記的「乾淨 HEAD 上也紅的兩條」已不重現）；英文單複數（CHANGELOG 記的「其他頁面的同類鍵留給 M1 的 UI 收尾」，補齊七個鍵並加一條成對的測試閘門）。
- 2026-09-17 票 15 Comments 逐條——**延後，寫進 plan §11.3**（M2）：brief §7.8 的 `duplicate`、Plan item 理由的封閉集合、`list_jobs` 批次查詢、`/jobs/:hash`（plan §7 同步改）、`jellyfin_series_id` 回填、合併後的主條目、`/Items` 帶 `MediaSources` 的成本、兩個有 repro 的 500（同時兩次首次登入、`check_routes` 途中刪 Route）、`Season 3 - 46` 的區間誤讀、精靈與設定頁的四條（BTH 3 詳情列、明文 API key、`complete.failed` 文案、勾選表標出佔用路徑）。**寫進 plan §11.4**（M3）：以發佈時間推測虛擬季（票 06）。**寫進 brief §19 待決**：TMDB 連不上就走不完精靈（票 02b）。
- 2026-09-17 票 15 Comments 逐條——**不排里程碑、維持現狀**（等證據或等消費者）：Tags 的解析度改讀 mediainfo（票 11，等發佈名說謊的真實案例）、`.default` 字幕旗標（票 07，等字幕語言偏好）、`_missing()` 捏的 `tmdb_id=0`（票 04，等 MCP 這種 API 消費者）、TMDB 別名順序佔查詢名額與同名作品通過粗篩（票 08，要先量）、語料沒有 `sample` 檔（票 05，真實發佈幾乎不附）、`api-types` job 重複安裝（票 02，CI 時間還不是問題）、登入表單的帳密選填（票 02，刻意）、季表不分頁與每季序列請求（票 04，使用者拍板）、`include_adult` 寫死與 popular 不分頁（票 03，沒有需求）。其餘各票「留著的」都是已經寫明理由的判斷題，不重開。票 01 未量到的部分記在研究文件 §8。
- 2026-09-17 票 15 `/impeccable critique`（M1 五頁，dual-agent）：26 / 40，3 條 P1、2 條 P2（`.impeccable/critique/2026-09-17T06-17-18Z__web-src-pages.md`）。檢測器 CLI 0 findings；頁內 overlay 的 `text-occlusion` 是誤報（收合 `<details>` 的內容沒有渲染，`checkVisibility()` 為 false）。**使用者拍板**：修 P1 三條加結構性無障礙；詳情頁的版面（動作沉底、全綠纜繩佔 311px、檔案清單逐列）交給 M1.5 的 shape（plan §11.2b 本來就要重排這一頁），這一票只做不牽動版面的兩件——連續的 `linked` 合成一行、可展開列加「展開 / 收起」；顯示用標題固定 zh-TW（EN 介面也是中文標題）記進 brief §19 待決。
- 2026-09-17 票 15：**medium 自動入庫的待確認數浮到摘要層**——`JobOut.audits` 與 `InventoryItemOut.audits`（後端加總 `plan_items.audit`），下載列與媒體庫卡片各一塊 `assigned` 色塊「N 個待確認」，計劃裡待確認的列線變重。原本 Frieren 那一筆是綠色「已入庫」，11 個 medium 特典只寫在展開 7,876px 之後的弱字裡（PRODUCT 原則 3）。撤銷仍是 M2。
- 2026-09-17 票 15：**就地確認有自己的焦點管理**（`components/useInPlaceConfirm.ts`，送單與 `ConfirmAction` 共用）：展開時焦點進確認區塊、取消或 Esc 回觸發鍵、送出成功落在「看下載列表」並以 `role="status"` 宣告；送單確認重述「入庫到「Route」」，選了 Route 之後「先選一條 Route」的錯誤不再殘留，錯誤句不再懸著冒號。沒有改成 dialog：DESIGN.md 的 The Failure Expands In Place Rule 照舊。
- 2026-09-17 票 15：**機器字串一律 `wrap-anywhere`**（`overflow-wrap: anywhere`），推翻 DESIGN.md 寫的 `break-words`。後者不改 flex / grid 子項的最小寬度，沒有空格的發佈名在 390px 上把 `/jobs` 撐出 67px 橫向捲動；散文照舊 `break-words`。同一輪：窄版上發佈名與季名各自一行、季表欄序改成「集號 → 絕對編號 → 入庫 → 集名」且窄版不畫片長與播出日（shape §8 本來就要絕對編號貼著集號）。
- 2026-09-17 票 15：**結構性無障礙**：頁首加 skip link（`not-sr-only` 會把 padding 歸零，浮出時的 padding 寫在 `focus:`，實跑量到 58×15px 才發現）與 `<nav aria-label>`、探索頁補 sr-only 的 h1、Route 設定頁的標題 h2 → h1、`Cutaway` 多一個 `level`（詳情頁 h1 之後直接是 h2）、下載列的作品連結從 `<summary>` 移到展開區、語言鍵 `min-h-6`、探索牆計數改 sr-only 句子、`MediaTile` 的中點改 `Dot`。媒體庫切換列的 Route 名不再被 `.label` 大寫；`client_removed` 等非阻擋 issue 不再是紅字；S00 的正片標「特別篇」；`medium_not_allowed` 不再叫人去改一個不存在的設定。
- 2026-09-17 票 15 實跑：playwright 在 e2e 那一套（真資料）量探索、下載（展開 Frieren）、Media 詳情（展開 S01）、媒體庫、Route 設定五頁 × 深淺 × 1280 / 390：頁面層級橫向捲動全部 0，最低對比深色 6.53:1、亮色 5.71:1；各頁 console 零錯誤；送單流程在 fake `submit` 情境逐步驗過焦點與宣告。**cookie 不分 port**：在 8484 登入會蓋掉 8383 的 session，實跑時要重登。沒修、記下的：fake `inventory` 情境把 demo torrent 網址寫死成 8484（換 port 就送不了單）。
- 2026-09-17 票 15 code-review（兩軸，基準 `d5027a6`）處理了的：**Spec**——e2e 原本沒有逐檔拿帳本的 `jellyfin_item_id` 比對 Jellyfin（API 只給 `presence`），改在 berth 容器裡讀帳本、逐檔比 Jellyfin 在那條路徑上的 item（真資料 50 / 50 對得上）；時間線要依序出現 created → submitted → metadata_received → completed → plan_generated → linked → jellyfin_scan_requested；plan §10、README、CHANGELOG 不再說 e2e 測了 Prowlarr（它只被精靈偵測，索引站那一步跳過）；精靈泊位 4 的剖面不再把已經建好的 Route 列成「將建立」、「Route 數」改叫「這一輪要建的 Route」（票 14、14e 留給這一票的兩條）；critique 沒修也不屬於 M1.5 版面的幾條寫進 plan §11.3 / §11.2b。**Standards**——機器字串 `break-words` 與 `break-all` 在整個前端清掉（含 M0 的精靈與服務設定頁 12 處 `break-all`），`web/src/wrapping.test.ts` 守著（雙向：舊的 `RouteStep.tsx` 會紅、散文與名稱相近的 class 不會）；`.env.example` 的 `TMDB_API_KEY` 說明補上 e2e；共用的收成一份——`routes.target_prefix`、`ConfirmPanel`、`ExpandHint`、`AuditChip`（i18n 鍵改 `common.audits`）、時間線的阻擋判定查 `JOB_SIGNAL`、`Media.stored_snapshot()`；`MediaSnapshot.folder` 改名 `folder_name`；e2e 的 JSON 型別有名字（`Json`）也說得出為什麼是 `Any`。**沒處理**：`747f20f`、`31cfd72` 的 commit body 各有一行 73–74 字元，兩個都已經 push，改寫要 force push；audit 計數在 `jobs._view` 與 `inventory._audits` 形狀相近但聚合粒度不同（逐筆 vs 批次），不合併。
- 2026-09-17 票 15 `/impeccable audit`（技術面，改動之前的狀態，證據是 critique 的 B 軸量測與主對話的複核）：a11y 2（缺 h1、標題跳級、頁首沒有 landmark 與 skip link、`<summary>` 包連結、語言鍵 23px、確認之後焦點掉回 body）、效能 3（圖片都 lazy；季表收起仍渲染整張集表）、響應式 2（`/jobs` 67px 橫向捲動、季名疊字、集表的入庫欄在畫面外）、主題 4（全部走 token、沒有 `dark:` / `light:`、兩主題 AA）、實作一致性 3（檢測器 0 findings；`·` 與 `Dot` 兩種、`client_removed` 紅中性不一）——**14 / 20**。修完之後的 `/impeccable polish`：同一套量測重跑（5 頁 × 深淺 × 1280 / 390）橫向捲動全 0、對比不降，console 零錯誤，鍵盤走過 skip link 與送單確認，檢測器對改過的檔案 0 findings。
