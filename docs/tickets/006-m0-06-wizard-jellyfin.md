---
status: done
phase: 1
feature: 安裝精靈
needs: [005]
---
# 精靈第 3 步：Jellyfin（套件內全自動 + 既有接入）

精靈第 3 步的兩條路徑。套件內：按一顆按鈕，Berth 跑完 plan §9.4 的九步序列，畫面逐步顯示進度與結果。既有：連線表單 + 測試連線 + 以管理員帳密登入建立 API key + 列出媒體庫與各自路徑 + 兩顆需二次確認的按鈕（加入 Berth 路徑、安裝 MergeVersions）。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

精靈第 3 步的兩條路徑。套件內：按一顆按鈕，Berth 跑完 plan §9.4 的九步序列，畫面逐步顯示進度與結果。既有：連線表單 + 測試連線 + 以管理員帳密登入建立 API key + 列出媒體庫與各自路徑 + 兩顆需二次確認的按鈕（加入 Berth 路徑、安裝 MergeVersions）。

既有 Jellyfin 的紅線：絕不自動建立媒體庫、不改既有 `LibraryOptions`、不呼叫 `DELETE /Items/*`、不建議搬媒體庫路徑。

## Done when

- [x] `POST /api/setup/jellyfin/bootstrap` 跑完 §9.4 全序列，結束時 Jellyfin 有 Berth 管理員、Movies / TV / Anime 三個媒體庫（`EnableRealtimeMonitor=false`、`SeasonZeroDisplayName=Specials`、zh-TW metadata）、MergeVersions 已安裝
- [x] 建立媒體庫時的 `LibraryOptions.TypeOptions[].MetadataFetchers` 是設定值而非寫死（預設 TMDB），為 brief §10 的 TVDB【研究】（anime profile 改用 TVDB 季集來源）留一個切換點
- [x] API key 建立後存入 `settings.services.jellyfin`
- [x] 安裝插件後重啟 Jellyfin 並輪詢直到恢復；逾時給明確錯誤與可複製的手動步驟
- [x] `MergeMoviesTask` 與 `MergeEpisodesTask` 的 `Id`（不是 `Key`）存進 settings
- [x] 重按 bootstrap 不會重複建立媒體庫或重複安裝插件
- [x] 既有路徑：連線表單可測試連線、以管理員帳密登入取得 API key、列出媒體庫與路徑；掛 TVDB 插件的媒體庫顯示警告
- [x] 既有路徑：「加入 Berth 路徑」對選定媒體庫呼叫 `POST /Library/VirtualFolders/Paths?refreshLibrary=false`，舊路徑原地不動
- [x] 既有路徑：「安裝 MergeVersions」需二次確認並說明會重啟 Jellyfin
- [x] Jellyfin adapter 的 `Fake` 覆蓋兩條路徑，契約測試綠燈
- [x] 任一步失敗時畫面給出可複製的手動步驟，且該步可單獨重試

## References

- plan §9.4、§9.5（既有 Jellyfin）、§8.2、§11.1（T0.6）；brief §16.3、§16.4、§20.7

## Evidence

舊流程在 `3fb1eadc`（2026-09-07）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 對真 Jellyfin 的驗證（2026-09-07）

`jellyfin/jellyfin:10.11.11`，走真的 API 端點（`httpx.ASGITransport` 打真的 FastAPI app + 真的
`HttpJellyfinClient`），不是 Fake：

- 第一次 bootstrap：九步全 `ok`，**69 秒**（大半是插件下載與重啟）。事後直接查那台伺服器：
  使用者 `skipper`（`IsAdministrator=true`）、三個媒體庫各自 `EnableRealtimeMonitor=false`、
  `SeasonZeroDisplayName='Specials'`、`PreferredMetadataLanguage=zh-TW`、`MetadataCountryCode=TW`、
  `TypeOptions` 的 metadata fetcher 是 `TheMovieDb`；`Auth/Keys` 只有**一把** `Berth`；
  `/Plugins` 有 `Merge Versions 10.11.0.1`；`/Repositories` 有 `danieladov`。
- 第二次 bootstrap：**0.2 秒**，第 1 步 `ok`、其餘八步 `skipped`，沒有第二個媒體庫、沒有第二把 key、
  沒有第二次重啟。精靈的步驟隨之前進到 4。
- 既有路徑（同一台，另建一個使用者自己的 `Films` 媒體庫並掛上官方 TVDB 插件）：`connect` 取回
  API key（既有的那把，標成 `skipped`）、列出四個媒體庫與各自路徑、`Films` 的 `uses_tvdb=true`；
  「加入 Berth 路徑」把 `/data/library/films` 加上去而 `/data/nas-films` 原地不動，再按一次不重複；
  「安裝 MergeVersions」在已裝的情況下是 `skipped`；密碼打錯 → `api_key` 步驟 `failed`，原文
  `POST /Users/AuthenticateByName: 401`。

錄下來的回應在 `tests/fixtures/http/jellyfin/`，契約測試對它們跑。

### UI 實跑（playwright，深淺兩主題）

`scripts/fake_setup_server.py` 的 `bundled` / `failing` / `mixed` 三個情境：九步序列逐條顯示實測值、
失敗那一步就地變紅並展開原文與可複製的手動步驟、泊位 1 隨狀態轉綠 / 轉紅、既有路徑的媒體庫表格與
TVDB 警告、兩顆按鈕的二次確認。**深淺兩主題所有文字對比皆 ≥ 4.5:1**（逐元素量測，0 個未達標）。
390px 窄版無橫向捲動。

### 與票面不同的地方

- 驗收第 4 條字面寫「輪詢 `/System/Info/Public`」。實作輪詢 `/ScheduledTasks`——票 04 就發現
  `/System/Info/Public` 在伺服器還在載入時就回 200 了（plan §9.4 第 8 步、brief §20.7）。
- 「連線表單可測試連線」由第 2 步提供（位址欄與「測試連線」在纜繩上，票 05）。第 3 步只要那台
  Jellyfin 自己的管理員帳密。這一票另外把第 2 步的完成條件改成「每個服務都連得上」，所以位址填
  不對根本走不到第 3 步——兩個地方各放一份位址欄反而會讓人不知道該改哪一個。

### 留下的取捨

- `models.SetupStep` / `services.jellyfin.StepView` / `api.setup.StepOut` 三個同形狀的型別。
  這是 import-linter 的分層要求（`api` 不可 import `models`），不是疏忽；票 05 的 `SetupStatus`
  也是同一個形狀。
- `tests/fixtures/http/jellyfin/packages.merge-versions.json` 是 `GET /Packages` 的**子集**
  （只留 Merge Versions 那一筆，整份太大），不是逐位元組原文。已記在 fixture README。

## 舊流程的資料

- 舊編號：M0 票 06（`.scratch/m0/issues/06-wizard-jellyfin.md`）
- 舊票的 Blocked by：05

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-07 | 06 精靈第 3 步 Jellyfin | 套件內一鍵跑完 plan §9.4 的九步（建管理員、三個媒體庫、API key、裝 MergeVersions、重啟、記下兩個任務 `Id`），每一步冪等、失敗可重試；既有路徑登入取 key、列媒體庫與路徑、TVDB 警告、兩顆需二次確認的按鈕。**對真的 `jellyfin:10.11.11` 跑完全序列 69 秒，第二次 0.2 秒全 `skipped`**；fixture 從那一輪錄下。175 個後端測試 + 38 個前端測試綠燈；playwright 實跑三個情境，深淺兩主題所有文字對比 ≥ 4.5:1 | `/implement docs/tickets/007-m0-07-auth.md` |

### 這張票的決定與偏差

- 2026-09-07 票 06：**精靈第 2 步的完成條件從「有結論」改成「每個服務都連得上」**。判定多一個
  `resolved` 旗標（`not_deployed` / `unreachable` / `auth_required` / `protocol_mismatch` /
  `api_key_missing` 都算未解決），全部解決才離得開第 2 步。推翻 plan §9.3 第 2 步原本的措辭，已回寫。
  理由：接上第 3 步之後才看見的破口——從 `COMPOSE_PROFILES` 拿掉的 Jellyfin 立刻就有結論（既有），
  精靈於是跳到第 3 步，而使用者唯一能填位址的表單在第 2 步。前端的信號色改讀同一個旗標，不再自己
  維護一份「哪些理由算沒解決」。
- 2026-09-07 票 06：判定一出來伺服器就把步驟推到 3，但**畫面停在第 2 步**等使用者按「前往泊位 1」。
  否則他看不到自己剛按下的那一輪靠泊序列——那是票 05 的署名互動。這是前端覆寫，不是後端游標。plan §9.3 已補。
- 2026-09-07 票 06：`POST /Auth/Keys?app=` **回 204、不回傳 key、也不檢查重複**（按兩次就有兩把同名的）。
  所以要先 `GET /Auth/Keys` 找、沒有才建、建完再列一次讀回來。plan §9.4 第 7 步與 brief §20.7 已改。
- 2026-09-07 票 06：`POST /Library/VirtualFolders` **同名不會被拒**，會建出 `Movies2` 指向同一路徑。
  冪等只能靠呼叫端先列。plan §9.4 第 4 步已補。
- 2026-09-07 票 06：`LibraryOptions.TypeOptions[]` 只給 `MetadataFetchers` 而省略 `ImageFetchers`，
  後者被存成**空陣列**，該類型從此不抓圖。所以只有 metadata fetcher 是設定值，image fetcher 取自
  `GET /Libraries/AvailableOptions`（政策 `FirstTimeSetupOrDefault`，精靈期間匿名可讀）。
  plan §9.4 第 4 步與 brief §20.7 已補。
- 2026-09-07 票 06：`POST /Library/VirtualFolders/Paths` 目錄不存在回 **404**、同一條路徑送兩次會出現
  重複的 location。所以先建目錄（新增 `adapters/fs.py` 與 `PathSettings.library_root`）、先看 `Locations`。
  plan §9.5 已補。
- 2026-09-07 票 06：初始精靈跑完之後 `/Library/VirtualFolders` 就要管理員憑證，所以**重按 bootstrap 時
  要先登入再列媒體庫**。plan §9.4 第 4 步已補。
- 2026-09-07 票 06：新增 `ServiceBusyError`（503）。Jellyfin 重啟後每一支端點都會有一段時間回 503，
  「還在載入」與「壞了」必須分得開；重啟當下連線還會直接被切，兩種都要當成「繼續等」。plan §8.1 已補。
- 2026-09-07 票 06：bootstrap 是一個可能跑好幾分鐘的請求。**進度不另開通道**：每一步在做之前把自己
  寫成 `running` 並 commit，前端輪詢 `GET /api/setup/jellyfin`。plan §2.1、§6 已補。
- 2026-09-07 票 06：plan §6 原本寫的 `POST /setup/jellyfin/install-mergeversions` 與
  `/add-library-path` 改成 `/plugin` 與 `/libraries/paths`，另加 `POST /setup/jellyfin/connect` 與
  `GET /setup/jellyfin`。已回寫 plan §6。
- 2026-09-07 票 06：brief §20.7 原本寫「`POST /Startup/RemoteAccess` 只有 `EnableRemoteAccess`，
  沒有 `EnableAutomaticPortMapping`」。10.11.11 的 schema 其實有後者（Berth 仍只送前者）。已更正。
- 2026-09-07 票 06：CONTEXT.md 補上 **Jellyfin Library**、**Library root**、**Berth path**、
  **Step status** 四條，並把 Library Route 的 `_Avoid_: library（程式碼中）` 說清楚——那條規則說的是
  「不要用 `library` 指 Route」，而 `library` 正是 Jellyfin 那一端媒體庫的名字。
- 2026-09-07 票 06 code-review：**`pnpm exec tsc --noEmit` 其實什麼都沒檢查**。根 `tsconfig.json` 是
  `files: []` + project references，不帶 `-b` 就是空的 program。正確指令是 `pnpm typecheck`
  （`tsc -b --noEmit`）。換成它之後立刻抓到一個真的型別錯誤（動態組出來的 i18n key）。
- 2026-09-07 票 06 code-review：`i18next.d.ts` 補上 `strictKeyChecks: true`。沒有它，認不得的 key
  只會在畫面上原樣印出來而編譯不吭聲——這一票就踩到（`en` 有而 `zh-Hant` 沒有的 key 一路過關）。
  動態組 key 的地方改成 `satisfies Record<JellyfinStep, string>` 的查表。
- 2026-09-07 票 06 code-review：**「加入 Berth 路徑」失敗變成一條 `failed` 的步驟，不是 HTTP 500**。
  原本只 catch `StepFailedError`，`ensure_directory` 的 `OSError` 與 client 的 `ServiceError` 會冒成
  500，畫面什麼都看不到——而「目錄建得出來但 Jellyfin 看不到」正是 brief §16.4 那句「哪個容器少了
  哪個掛載」最典型的失敗。
- 2026-09-07 票 06 code-review：`POST /System/Restart` 有時在回應送出去之前就把連線切了，那是重啟
  開始了的樣子而不是失敗；`Fake` 補上這個行為並加測試。
- 2026-09-07 票 06 code-review：套件內媒體庫的路徑與既有媒體庫的「Berth 路徑」原本是兩套算法，
  只因 `Movies`→`movies` 巧合一致。改成同一支函式，並加測試釘住三個套件內媒體庫的 `has_berth_path`。
- 2026-09-07 票 06 code-review：`_ACTIONS` 加上 import 時的完整性斷言——漏一步原本是使用者按下去
  才炸的 `KeyError`。
