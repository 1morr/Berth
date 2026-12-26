---
status: done
phase: 2
feature: 媒體庫
needs: [025]
---
# 媒體庫頁、版本清單與 Jellyfin 深連結

入庫的東西要看得見、點得進去播。媒體庫頁依 Route 分頁、卡片牆顯示已入庫作品與狀態，點卡片深連結到 Jellyfin 播放；Media 詳情頁補上最後一塊——檔案清單與多版本並存清單。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

入庫的東西要看得見、點得進去播。媒體庫頁依 Route 分頁、卡片牆顯示已入庫作品與狀態，點卡片
深連結到 Jellyfin 播放；Media 詳情頁補上最後一塊——檔案清單與多版本並存清單。

深連結用 ledger 的 `jellyfin_item_id`；反查還沒完成或耗盡時要說明原因，不給死連結。

Berth 不做內嵌播放器（brief §12），播放一律交給 Jellyfin。

## Done when

- [x] `/library/:routeSlug` 依 Route 分頁，卡片牆顯示已入庫作品與狀態（使用者拍板：牆上是這條 Route
      上有 Job 的全部作品，含還沒入庫的）
- [x] 篩選：有 Unmatched / 有待審（資料來源是 plan 與 ledger；Issue 篩選留 M2）
- [x] 卡片深連結到 Jellyfin 的該作品；`jellyfin_item_id` 還沒反查到時說明原因而不是死連結（劇集連
      Series，靠新的 `jellyfin_series_id`；卡片本體連 Media 詳情，深連結是並排的另一條，使用者拍板）
- [x] Media 詳情頁補上檔案清單：每個檔案的季集、Tags、目標路徑、ledger 狀態（外加 Jellyfin 反查狀態與
      對不到的檔案）
- [x] Media 詳情頁補上多版本並存清單（brief §7.7；~~劇集經 MergeVersions 合併後顯示的是整個檔名主幹~~ —— 票 14b 改掉這個前提：版本名一律讀 Jellyfin 回的 `MediaSources[].Name`，還沒收錄就照實說）
- [x] Media 詳情的各集狀態反映實際入庫情形（使用者拍板五種：已入庫 / 卡住 / 下載中 / 缺 / 未播出）
- [x] 一條 Route 都還沒有東西時的空狀態說得出下一步該做什麼
- [x] 媒體庫頁走 `/impeccable shape`（`docs/specs/m1/library-shape.md`）；playwright 實跑並附結果
- [x] 對比 ≥ 4.5:1；390px 窄版可用；zh-Hant 與 en 並列
- [x] lint / type / test 全綠並貼指令輸出

## 驗證

```
$ uv run ruff format berth tests scripts && uv run ruff check berth tests scripts
199 files left unchanged
All checks passed!

$ uv run mypy
Success: no issues found in 195 source files

$ uv run lint-imports
Contracts: 6 kept, 0 broken.

$ uv run pytest -q
1266 passed in 237.30s (0:03:57)

$ pnpm -C web format:check && pnpm -C web typecheck && pnpm -C web lint && pnpm -C web test
All matched files use Prettier code style!
 Test Files  18 passed (18)
      Tests  257 passed (257)
```

（在 Git Bash 裡跑：票 12 在 PowerShell 裡紅的 11 條 `deploy/` shell 腳本測試這次全綠。）

**playwright 實跑（真環境）**：票 12 的驗收那一套（Jellyfin 12.0.0、qBittorrent 5.2.3、真的 TMDB），berth
換上本票工作目錄 build 的 image（換之前先備份資料庫）。

- `/library` 落在第一條 Route `/library/movies`：`MOVIE · 2023 | 已入庫 | 奧本海默 | Oppenheimer | 1 個版本 |
  在 Jellyfin 開啟`，href `http://localhost:8096/web/#/details?id=662076cd30fb5b73989bcd7fb95753db`（套件內的
  Jellyfin：瀏覽器主機名 + 8096）。**開那一條連結，真的 Jellyfin 畫出「奧本海默」**，版本選單是
  `Oppenheimer (2023) [tmdbid-872585] - [BD][1080p][YTS.MX]`。
- `/library/tv`：`部分 | 大熊餐廳 | 10 / 46 集入庫 | Jellyfin 還在掃描`——這一季是本票之前反查的，帳本沒有
  Series id，所以不給一條連到某一集的連結（見 Comments）。
- 不帶 `serverId` 的深連結：登入後開 `/web/#/details?id=b26853ef1000814d9563768d24869a99`（Series），真的
  Jellyfin 畫出「大熊餐廳」與「第 3 季」。
- `/media/tv:136315`：季列 `S03 · 10 / 10 集入庫`、`S01 · 0 / 8 集入庫`；S03 各集「已入庫」、S01 各集「缺」；
  「檔案與版本」10 列，逐列 `正片 · S03E01 · [WEB][1080p][SuccessfulCrab]`、完整目標路徑、`帳本 對得上 ·
  Jellyfin 已收錄`。
- 對比與窄版：`/library/movies`、`/library/tv`、`/media/tv:136315`、`/settings/services` × 深淺兩主題 × 1280 /
  390px，逐一計算每個有文字的元素對它實際底色的對比——**深色最低 6.53:1、亮色最低 5.71:1**，390px 頁面
  層級橫向捲動 0。截圖在 `.playwright-mcp/ticket13/`（gitignored）。

**playwright 實跑（`inventory` 演練情境）**：真的 TMDB，替身 Jellyfin 會「掃到」入庫的檔案，送單、poller、planner、
importer 與 resolver 全是產品自己的程式碼。兩包送進 Anime 之後：

- `/library/anime` 那一格：`TV · 2022 | 待審 | SPY×FAMILY 間諜家家酒 | SPY x FAMILY | 3 / 50 集入庫 | 在 Jellyfin 開啟`。
  深連結的 id 是 resolver 走完兩段查詢、從 Episode 的 `SeriesId` 寫進帳本的那一個。切換列
  `Movies 0 部 | TV 0 部 | Anime 1 部`，篩選 `全部 | 待審 1 | Unmatched 0`。
- 按「待審」：剩 1 格、網址是 `?filter=review`、`aria-live` 說「顯示 1 部作品」。按「Unmatched」：0 格，
  說「沒有 Unmatched 的作品。」與「顯示全部」。
- `/media/tv:120089`：`S01 · 3 / 25 集入庫`、E01–E03「已入庫」、E04 起「缺」；「檔案與版本」5 個檔案（外掛字幕、
  三集正片、NCOP 特典），正片「Jellyfin 已收錄」，版本那一塊說「每一集都只有一個版本。」。
- 同樣三個畫面（含 `?filter=review`）× 深淺 × 1280 / 390px：深色最低 6.53:1、亮色最低 5.71:1，橫向捲動 0。

## References

- plan §7、§11.2（T1.7）；brief §12、§13（媒體庫、Media 詳情）

## Evidence

舊流程在 `b40bdd42`（2026-09-15）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

這一票**沒有做**、或做法與票上字面不同的地方（每一條都記在 `docs/progress.md` 的「偏差與決定」）：

- **程式碼叫 inventory**：`CONTEXT.md` 的 `library` 指 Jellyfin Library，網址仍是 `/library/:routeSlug`。
- **深連結不帶 `serverId`**，只在 12.0.0 驗過；10.10 / 10.11 沒測不帶的形式。
- **本票之前就反查完的劇集沒有 `jellyfin_series_id`**，卡片會一直說「Jellyfin 還在掃描」，直到 M2 的對帳
  重新反查。沒有做回填：migration 裡問不了 Jellyfin，而在 resolver 裡為舊資料加一條補填路徑是相容層。
- **真環境裡沒有待審、Unmatched 或失敗的作品**，那幾種卡片與兩個篩選由前端測試與 `inventory` 演練情境驗。
- **沒有 Issue 篩選**（票面寫明留 M2）。
- **TDD 的偏差**：`services/inventory.py` 的牆那一組測試是整批寫完再寫實作，不是一條一條紅轉綠；其餘接縫
  （resolver、各集狀態與檔案、API、前端三頁、深連結純函式）都先看過紅燈。

code-review（兩軸，基準 `6baef14`）**處理了的**：前端 `Library*` 改名 inventory、卡片的 `·` 改用 `Dot`、
導覽方塊類名共用、`owning_route` 拿掉多餘的泛型、`aria-label` 不再掛在 `<p>` 上、holdings 從
`services/media.py` 搬到 `services/inventory.py`、沒有多版本時說一句話、只有 Unmatched 時也說「還沒入庫」、
季列的計數改由後端算、多版本以資料夾分組。

code-review **沒處理、留著的**：

- 「Jellyfin 找到了沒」後端兩支（`presence_of` 看作品、`_file_presence` 看單一檔案）：語意不同——牆上那一格
  要 Series id，一個檔案不必——所以不合併。
- 失敗 / 卡住 / 在路上的狀態分類，後端 `inventory.py` 與前端 `jobState.ts` 各一份：跨語言，共用不了。
- `season` / `episode_start` / `episode_end` 三欄一起旅行（Data Clumps）：它們是 plan §2.3 的欄位形狀，
  `Covers` Protocol 已經收住讀取端。
- 空狀態容器的類名在 `InventoryPage` 裡重複三次：與 `JobsPage` 同一個寫法，抽出來不比較清楚。
- **探索牆既有的兩處同類問題沒改**（票 03 留下的）：`MediaTile` 的 `·` 沒有 `aria-hidden`、`MediaWall` 的筆數
  `aria-label` 掛在 `<p>` 上。留給票 15 的 `/impeccable audit`。
- impeccable hook 回報 `.impeccable/design.json` 比 `DESIGN.md` 舊（沒有照 skill 規則自動修），留給票 15 的
  `/impeccable document`。

## 舊流程的資料

- 舊編號：M1 票 13（`.scratch/m1/issues/13-library-page.md`）
- 舊票的 Blocked by：12

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-15 | 13 媒體庫頁與 Jellyfin 深連結 | `/library/:routeSlug`（程式碼叫 inventory）：Route 切換列、卡片牆（六種狀態依序取、`N / M 集入庫`、Jellyfin 找到了沒）、「待審」「Unmatched」篩選；Media 詳情補上「檔案與版本」（季集、Tags、目標路徑、帳本與反查狀態、對不到的檔案、多版本並存）與集表的入庫欄。`/impeccable shape` 使用者拍板四題（牆上放全部有 Job 的作品、選填對外網址 + 推導、各集五種狀態、卡片本體連詳情）。深連結 `{主機}/web/#/details?id=…` **不帶 `serverId`**（12.0.0 實測），帳本多 `jellyfin_series_id` 讓劇集連到作品。code-review 兩軸修掉十處（前端 `library` 命名、多版本跨 Route 誤併、季列分母在前端算…）；**測試抓到一個自己的缺陷**：migration 用 batch 重建 ledger，外鍵順序不固定讓「降版再升版」的 schema 比對偶發紅，改用原生 `ADD COLUMN`。playwright 對真環境（Jellyfin 12.0.0）點卡片的深連結開到「奧本海默」，對 `inventory` 演練情境看到真的 resolver 寫下 Series id 與待審篩選；深淺兩主題 × 1280 / 390 最低 6.53:1 / 5.71:1、無橫向捲動。1266 個後端 + 257 個前端測試綠燈 | `/implement docs/tickets/027-m1-14-route-settings.md` |

### 這張票的決定與偏差

- 2026-09-15 票 13：**媒體庫的程式碼叫 `inventory`**（`services/inventory.py`、`GET /api/inventory`、`web/src/inventory/`、`InventoryPage`），前端網址維持 plan §7 的 `/library/:routeSlug`。理由是 CONTEXT.md 規定程式碼的 `library` 一律指 Jellyfin Library；新增名詞 **Inventory**。code-review 抓到前端一度仍用 `Library*`（`LibraryRoute` 還撞上名詞表的 Library Route），同一輪全部改掉。plan §6、§7 與 CONTEXT.md 已改。
- 2026-09-15 票 13（使用者拍板）：**牆上是這條 Route 上有 Job 的全部作品**，加上帳本裡目標落在它底下的，不只票面的「已入庫作品」。理由是「有待審」篩選要找得到一個檔案都還沒入庫的作品。卡片狀態六種、依序取第一個成立的（失敗 → 待審 → 下載中 → 已入庫 / 部分 / 沒有檔案），只有需要人的那幾格塗漆。
- 2026-09-15 票 13（使用者拍板）：**各集入庫狀態五種**（已入庫 / 卡住 / 下載中 / 缺 / 未播出），推翻票面的三種：停在待審的那一集說成下載中是騙人，還沒播的集說成缺也是。季列的 `N / M 集入庫` 由後端算、與卡片同一個分母（code-review 抓到前端自己算時分母不一致）。
- 2026-09-15 票 13（使用者拍板）：**深連結的主機 = 選填的 `settings.services.jellyfin.public_url` + 推導**（Seerr 的 `externalHostname`）：既有服務用 `base_url`，套件內用瀏覽器的主機名加 `base_url` 的 port——後者只能在前端補完。新增 `GET|POST /api/settings/jellyfin`，放在服務設定頁自己一個區塊（不塞進 `ServiceCard`，健康頁共用那個元件）。plan §2.1、§6 已改。
- 2026-09-15 票 13：**深連結是 `{主機}/web/#/details?id=…`，不帶 `serverId`**，推翻 brief §12 沿用 Seerr 的 `#!/details?id=…&serverId=…`。2026-09-15 對 12.0.0 以 playwright 實測不帶照樣開到 Series 與 Movie 的詳細頁；10.10 / 10.11 沒有測過不帶的形式，已在 brief §20.1 註明。brief §12、§20.1 已改。
- 2026-09-15 票 13：**帳本多一欄 `jellyfin_series_id`**（migration `7c3e5a9b2d41`）：劇集卡片要連作品而不是某一集，而 `/Items` 的 Episode 自己帶 `SeriesId`（同日實測），反查時一起寫下。**既有的列不回填**（沒有 Jellyfin 回填不了），那些劇集卡片照實說「Jellyfin 還在掃描」——M2 的對帳重新反查時補上。plan §2.3、§8.2、brief §20.1 已改。
- 2026-09-15 票 13：**這一支 migration 升版不用 `batch_alter_table`**。ledger 有兩個外鍵，batch 重建表時它們的順序是反射出來的、不固定，「降版再升版是同一份 schema」那條測試因此偶發紅（這個分支上四次紅兩次，乾淨的 HEAD worktree 五次全綠，抓到差異就是兩個外鍵換了位置）。改用 SQLite 原生的 `ADD COLUMN`，model 那一欄帶同一個 `server_default`；修好之後連跑十次全綠。
- 2026-09-15 票 13：`GET /media/{id}` 多帶 `files` / `unmatched` / `versions` 與各集、各季的入庫狀態（plan §6 的 media 列本來就寫著「檔案 + Unmatched + 版本」）。判定住在 `services/inventory.py` 的 `read_holdings`——code-review 指出它原本塞在 `services/media.py` 讓那一支因兩個不相干的理由改動。多版本以**所在資料夾**分組（code-review：同一部作品入庫到兩條 Route 時會被誤列成版本）。
- 2026-09-15 票 13：電影卡片只有一個版本時寫「1 個版本」，推翻 shape brief 原本的「已入庫」——那一格的色塊已經寫著「已入庫」，計數行再說一次是重複。shape brief 已改。
- 2026-09-15 票 13：`JobTimeline.tsx` 的 `ReturnType<typeof useTranslation>['t']` 在媒體庫的 i18n 鍵加進來之後觸發 TS2589（型別展開太深），改用 `TFunction`。同一個檔案在 HEAD 上就過不了 `prettier --check`（票 12 的驗證沒跑 `format:check`），本票的 `pnpm format` 順手修好。
- 2026-09-15 票 13：季集代號與 `formatEpisode` 收成 `components/episodes.ts`（原本 `jobState.ts` 與 `SeasonList.tsx` 各一份，後者匯出非元件還違反 fast refresh 的 lint）；探索牆與媒體庫共用 `WALL_GRID`，頁首導覽與媒體庫的切換列共用 `NAV_BOX`（不含內距——`px-4` 與 `px-3` 疊在同一個元素上誰贏看的是 CSS 先後）。
- 2026-09-15 票 13 實跑：真環境（票 12 的驗收那一套）的 berth 換上本票 image 之前，先把資料庫以 sqlite backup API 備份成 `/config/berth.before-ticket13.db`（另存一份在 session scratchpad）。沒有手動改帳本。
- 2026-09-15 票 13 之後（使用者拍板，無票）：**媒體庫改成像 Jellyfin 那樣瀏覽**，推翻 brief §12 的「媒體庫頁的價值在『狀態與修正』，不在『取代 Jellyfin 播放』」。範圍：整個 Jellyfin 媒體庫疊上 Berth 狀態（不只 Berth 經手的）、繼續觀看、下一集、已看 / 未看可切換並寫回 Jellyfin、類型與年份排序、Jellyfin 的圖、選季選集；播放仍跳 Jellyfin，內嵌播放器仍延後（電視與手機上的 Jellyfin app 本來就取代不了）。探索與媒體庫共用 `/media/:id`，作品在 Jellyfin 裡時觀看區放最上，不採 Sonarr 那種另建一頁。排成新的 **M1.5**（M1 驗收後、M2 前），M1 的票 14、15 不變。brief §1.1、§1.2、§12、§13、§17、§18、§19 與 plan §11.2b 已改；查證見 `docs/research/library-browsing.md`（brief §20.8）。
