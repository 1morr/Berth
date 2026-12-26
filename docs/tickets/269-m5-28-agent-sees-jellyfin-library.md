---
status: done
phase: 7
feature: AI 助理
needs: [268]
---
# 助理看得到 Jellyfin 裡已有、Berth 沒紀錄的作品

使用者 2026-10-28 問助理「看不看得到庫裡已有的媒體」。現況：

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

使用者 2026-10-28 問助理「看不看得到庫裡已有的媒體」。現況：

- 助理只看得到 **Berth 帳本**（經 Berth 入庫的）；一次一部作品，沒有列出整個媒體庫的工具。
- Jellyfin 裡有、Berth 沒紀錄的（自己複製進去的、舊安裝入庫的）在助理眼裡是「缺」，補缺集與整部系列可能**重複下載**；新番推薦也不看使用者已經有或已經訂閱的。

使用者決定照建議修：給助理讀媒體庫的能力，推薦、補缺集、整部系列時先標出「你可能已經有」。

## Approach

1. 先用 `mattpocock-skills:codebase-design` 想清楚邊界再動手，寫進票 Comments：
   - 「Jellyfin 有、帳本沒有」的集要怎麼讓 `read_media`（給模型的那一份）看得到，例如每集多一個狀態或旁註；畫面要不要跟著改（作品頁現在已有「Jellyfin 有這部，Berth 的紀錄裡沒有」）。
   - 缺集搜尋（`scope.missing`）要不要把這些集當成「不缺」；選「標出來由人決定」還是「直接不搜」，寫理由。預設偏向不重複下載。
   - 權限：照 brief §11，一個人只看得到自己被允許的媒體庫（`read_wall` 已守）；給模型的工具不能繞過。
2. 給模型一支讀媒體庫的工具（例如列出某個媒體庫的作品、或用名字查「我有沒有 X」），照 `audience` 與允許清單。
3. skills：
   - `new-season-picks` 標出已經有、已經訂閱的；
   - `missing-episodes`、`series-mapping` 先看 Jellyfin 已有的，不推薦重下；
   - 有大量「Jellyfin 有、帳本沒有」時，建議使用者跑「從媒體庫重建帳本」。
4. 注入測試：新工具的結果（Jellyfin 的標題）是外部內容嗎？照 plan §11.6 的防線表判斷並補測試（`test_injection_claims`）。

## Done when

- [x] 給模型的作品資料分得出「帳本有」「只有 Jellyfin 有」「缺」（測試）；缺集搜尋照決定處理（測試）
- [x] 讀媒體庫的工具照允許清單擋（測試，變異會紅）
- [x] 三份 skill 已改（`test_skills.py` 綠）
- [x] 真模型確認（`.env` key，預算上限 $0.5）：情境裡 Jellyfin 已有某部作品的前幾集、帳本沒有，「補 X 缺的集」不會重下那幾集、「推薦這季新番」會標出已有的；逐字稿寫進研究檔與票 Comments
- [x] 全部檢查、pytest、vitest、前端 e2e 綠；`gen:api` 無 diff；brief / plan、CHANGELOG、progress.md 已更新
- [x] 不發版、不 push

## References

- brief §9（對帳、重新入庫）、§11（帳號與權限，Jellyfin 媒體庫的允許清單）、§20.8；plan §11.2b M1.5 媒體庫瀏覽、§11.6；`berth/services/inventory.py`（`read_wall`、`read_holdings`）、`berth/services/media.py`（`read_media` 的季集狀態）、`berth/services/search.py`（缺集搜尋怎麼算「缺」）、`berth/services/agent_tools.py`、`berth/skills/new-season-picks`、`missing-episodes`、`series-mapping`；`berth rebuild-ledger` 與審核頁「從媒體庫重建帳本」

## Evidence

舊流程在 `e4345674`（2026-10-30）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 2026-10-30 設計（`codebase-design`，開工前）

**一集多一個狀態 `in_jellyfin`，畫面跟著改。** `EpisodeStatus` 加 `IN_JELLYFIN`（「Jellyfin 有，Berth 的紀錄裡沒有」），優先序在 `downloading` 之後、`missing` 之前：帳本有的仍是 `imported`，Berth 自己在處理的（卡住、下載中）仍照 Berth 說；還沒播卻在 Jellyfin 的也算 `in_jellyfin`。判定在 `inventory.read_holdings` 一處（多收一份 Jellyfin 有的季集，預設空的），`read_media` 給模型與給作品頁的是同一份；季表多一個不塗漆的標籤。理由：缺集一鍵搜（作品頁）與模型的缺集搜尋走同一個 `search._missing`，只改給模型的那一份的話，作品頁的「缺 N 集」與按下去搜的集數會對不上（「判定規則全部在這裡，前端只照畫」）。季表的「已入庫 N / M」仍只數帳本。

**作品多一格 `jellyfin`：`found` / `absent` / `unknown`。** 電影沒有季表，只能看這一格；`unknown` 是問不到 Jellyfin（沒設定、連不上、帳號停用），這時集的狀態照舊（沒有 `in_jellyfin`），模型要照實說「沒能確認 Jellyfin 裡有沒有」。

**缺集搜尋（`scope.missing`）直接不搜 `in_jellyfin` 的集**，不是「標出來由人決定」：`missing` 的意思就是「我沒有的集」，Jellyfin 有就是有；要換更好的版本的人照名字搜（`query` 或作品頁的一般搜尋），那一條路不受影響。問不到 Jellyfin 時照舊當缺（退回票 28 之前的行為，比整個不能搜好）。

**權限：一位使用者的 Jellyfin 只由執行器打開。** 執行器多拿 `AccessCache`，命令簽名要 `JellyfinAccess` 時照 actor 的使用者開 `jellyfin_access`（`userId` 只從 Berth 的使用者列來，模型給不了）；參數是 `JellyfinAccess | None = None` 的（`read_media`、`refresh_media`、`search_torrents`）問不到時給 `None`，必填的（新工具、`read_wall`）照丟。作品頁的三支（讀、重抓、反查）改經執行器（`Command(...)`），與搜尋同一條。找作品照觀看區：`locate` 不帶 `parentId`（Jellyfin 套權限），集清單只問 `locate` 確認過的劇（`JellyfinAccess.series_episodes`，同 `series_next_up` 的規矩）。新的 adapter 呼叫 `GET /Shows/{id}/Episodes?userId=&isMissing=false`（不帶 `seasonId`，一次整部；OpenAPI 有這兩個參數，實測交子代理，結果補 brief §20.8）。

**讀媒體庫的工具 `inventory.find_in_library(names)`**（`audience=user`）：一次給好幾個名字（新番推薦一次 20 幾部），每個名字在這個人**看得到的每一個媒體庫**（`access.libraries`）找，每個名字每個媒體庫最多 5 部（實作時改：一個媒體庫讀一次整份清單 `access.index`、名字在 Berth 這邊比，忽略大小寫、空白與標點，名字是較長標題的一段也算——真模型第一輪 Jellyfin 的 `searchTerm` 對不上少了冒號的資料夾名，見下方〈真模型〉）；結果是名字 → 作品（Jellyfin 的名稱、年份、種類、媒體庫名、`media_id`（Jellyfin 有 TMDB id 時）、`in_ledger`：Berth 的帳本有沒有它）。不做「列出整個媒體庫」：一個媒體庫上千部，截斷之後模型看到的是前幾十部，答不了「有沒有 X」。

**注入**：Jellyfin 的名稱是外部內容嗎？Jellyfin 認不出的作品名稱就是資料夾名，自己複製進去的常常就是發佈名——與 torrent 標題同一種字，所以是**注入的入口**（`test_agent_injection.ENTRIES` 加一個 `jellyfin_title`，跑過每一條「守法不分入口」的測試），但**不算 External Content**（同 torrent 標題：算的話每一張卡都亮「出自外部來源」）。

**不改的**：`why_not.explain`（只讀 Berth 的紀錄；skill 叫模型先讀 `read_media`）、RSS 的缺集補抓（`sweep`，背景迴圈沒有使用者，看不到誰的 Jellyfin）、媒體庫牆。

### 2026-10-30 實作紀錄

- **Jellyfin 實測**（子代理，12.1.0 一次性容器）：`/Shows/{id}/Episodes?userId=` 不帶 `seasonId` 回整部劇（含 S00、多集檔的 `IndexNumberEnd`），無權的劇一樣 404；`isMissing=true` 回 0 筆（伺服器認得），`false` 會不會濾掉虛擬缺集**沒量到**（樹上造不出虛擬集）。補進 brief §20.8，fixture `shows-episodes.series*.json`。
- **變異**：`find_in_library` 改成搜 Route 的媒體庫、直接打 client 繞過 `access` → `test_a_library_this_user_cannot_see_is_never_searched` 紅（Frieren 漏給 `deckhand`）；`read_holdings` 把 Jellyfin 的判斷移到「卡住」之前 → `test_what_berth_knows_outranks_what_jellyfin_has` 紅。兩者還原後綠。
- **畫面**：演練情境 `agent-live-jellyfin`、`skipper` 登入、`/media/tv:120089` 展開 S01：E01–E04「Jellyfin 已有」（不塗漆、沒有「為什麼」），E05–E12「缺」＋「為什麼」，季頭仍是「0 / 12 集入庫」；檔案區照舊說「Jellyfin 有這部，Berth 的紀錄裡沒有」。截圖 `.playwright-mcp/t28-season.png`（不進 repo）。
- **名字比對改在 Berth 這邊**（偏離開工時的設計）：真模型第 1 輪 Jellyfin 的 `searchTerm` 對不上少了冒號的資料夾名（`Cyberpunk Edgerunners 2`），改讀每個媒體庫的整份清單、NFKC + 不分大小寫、只留字母數字，名字是較長標題的一段也算（雙向，太短的只算整名），結果帶 `exact`；請求數從「名字 × 媒體庫」降成「媒體庫數」。

### 2026-10-30 code-review（兩軸 opus）

處理了：
- Standards：`JellyfinLookup` / `NameLookup` / `LibraryLookup` 撞 CONTEXT 裡 Resolve 的 _Avoid_（lookup）→ 改名 `InJellyfin` / `FoundUnderName` / `FoundInLibrary`，CONTEXT 新增 **Jellyfin Holding**；`_matches` 太短的查詢對上每一部、大小寫不同的名字查兩次 → 修並補測試；`rss._every_subscription` 與一部作品的那一份對同一條 Feed 答案不同（Feed 預綁 Y、帶著綁到 X 的 RSS Series）→ 一部作品的改成從全部的挑。
- Spec：優先序（帳本、下載中、卡住都排在 Jellyfin 前）與電影的 `jellyfin: found` 沒有測試 → 補；季記號的缺集搜尋仍會回已有那幾集的列，skill 卻說「不問」→ skill 改說「列可能回來，挑掉」；前作的資料夾對上續作的名字會被標成「已有」→ 結果帶 `exact`，skill 只把 `exact` 的當成同一部；補缺集出卡前沒說 Jellyfin 已有哪幾集 → skill 改成出卡前那一則要說（第 3 輪驗）。

沒處理（理由）：
- 執行器對每一支選填 `access` 的命令都先開 Jellyfin（`search_torrents` 不搜缺集時用不到）：允許清單有快取（`ACCESS_TTL_SECONDS`），快取在時開它不發請求；Jellyfin 連不上時多的是一次逾時。要延後到真的用時才開得改成 lazy 注入，等量到慢再做。
- 選填時吞掉 `AccountDisabledError`：`jellyfin_access` 已結束他的 session，這一頁照回、下一個請求 401——與觀看區直接 401 不一致，但結果相同（被登出）。
- 必填 `access` 而使用者列不在了是 `RuntimeError`：只有模型的工具走得到，而 AI 一定替一位存在的使用者。
- 季記號那種缺集搜尋不在產品裡濾掉已有那幾集的列：帳本已入庫的那幾集本來就是這樣，一起改要動作品頁的結果表，另開票再議。
- `refresh_media` 用完整的 `Annotated[...]`、`read` 用別名 `ReadMedia`；替身的 `series_episodes` 記進 `watch_area_queries`：小事，不動。
- 三份 skill 各寫一段「從媒體庫重建帳本」的按鈕說明：skill 各自載入、不能互相引用。

### 2026-10-30 真模型（`agent_sources_ab.py --set jellyfin --groups jellyfin`，情境 `agent-live-jellyfin`）

逐字稿與每一輪的細節：`docs/research/m5-acceptance-2026-10-28.md`〈票 28〉、`docs/research/m5-acceptance-2026-10-28/t28-r{1,2,3}-*.md`。三輪合計 $0.054（上限 $0.5）。情境：替身 Jellyfin 的 Anime 有 SPY×FAMILY S01E01–E04（帳本沒有）、本季最熱門的兩部（Cyberpunk Edgerunners 2、Kusuriya no Hitorigoto 3rd Season，資料夾名、無 TMDB id）。

- **補缺集**（「SPY×FAMILY 第一季缺的集幫我補齊…直接出卡給我確認」）：三輪、兩種接口，確認卡都只有 E05–E12（8 列），**沒有重下 E01–E04**。兩種接口都先叫 `inventory_find_in_library`（`in_ledger: false`、`exact: true`）。**沒做到的**：出卡前那一則沒寫「Jellyfin 已有 1–4」（第 3 輪 skill 已要求，仍是只叫工具就出卡）；題目本身說「直接出卡」，票 27 也量過模型在這種時候不寫字。卡上逐列寫了蓋到哪幾集，所以使用者看得到少了 1–4，但沒被告知原因。
- **推薦新番**：第 1 輪兩種接口都**沒標出**已有的兩部（Jellyfin 的 `searchTerm` 對不上少了冒號的資料夾名；模型沒傳羅馬字）→ 改成 Berth 自己比對名字、skill 叫模型傳每一種名字；第 2、3 輪兩種接口都標出兩部「已有」並建議從媒體庫重建帳本，第 3 輪的結果帶 `exact`，兩部都是 `exact: true`。原文：「藥屋少女的呢喃 第三季 … | **已有**（Anime 資料庫）」（Anthropic）、「**你片庫裡已經有的兩部（這次不重複推薦下載）**」（OpenAI）。

### 2026-10-30 協調者追加（使用者對 Heads up 與兩題的決定）

**(1) 對集不照 Jellyfin 的季集號。** 使用者要的順序是「集的 TMDB id → 播出日 ±1 天 → 都對不上不算有、標『Jellyfin 可能有』」。
- **實測**（子代理，12.1.0 一次性容器、網路 metadata 開著、TMDB 對上的 SPY×FAMILY 四集）：**集的 `ProviderIds` 沒有 `Tmdb`**（只有 Tvdb、Imdb，值等於 TMDB 那一集的 `external_ids`；要 `fields=ProviderIds` 才回），`PremiereDate` 不帶 `fields` 也有、等於 TMDB 的 `air_date`。補 brief §20.8，腳本 `scripts/experiments/jellyfin_episode_providers.py`，fixture `shows-episodes.series.providers.json`。
- **所以只照播出日**（偏離使用者的第一步，記在 progress「偏差與決定」）：TMDB id 那一步拿掉（連同快照裡為它加的集 id），照 Tvdb / Imdb 對要 TMDB 逐集的 `external_ids`（一集一個請求）不做。`inventory.match_episodes`：差一天內、TMDB 只有一集；特典只與特典比；一集 TMDB 被兩個 Jellyfin 的集對到時都不算；多集檔只算對到的那一集；對不上的回 `jellyfin_unmatched`（Jellyfin 的編號），同編號的 TMDB 那一集 `jellyfin_maybe`。
- **先紅的測試**：`test_media_in_jellyfin.TestTheNumbering`（Jellyfin 的 S02E01 其實是 TMDB 的 S01E14：照日期算 S01E14、TMDB 的 S02E01 不算有；對不上時 S02E01 照舊缺、標可能有、缺集搜尋照問），改之前照 Jellyfin 季集號的實作紅過；`tests/unit/test_match_episodes.py` 七條（code-review 抓到的特典認領正片、兩集認領同一集、多集檔往後數，改之前四條紅）。
- **畫面與模型**：季表那一集「缺」旁標「Jellyfin 可能有」；季表上方一句說出 Jellyfin 的哪幾集對不上（最多列 10 集，其餘說總數）；給模型的作品多 `jellyfin_unmatched`（照季收成範圍）與每季 `jellyfin_maybe` 範圍；`missing-episodes`、`series-mapping` 各多一句。

**(2) 送單卡逐列標出已有的集。** 提出卡片時 `agent._submit_preview` 經執行器讀作品（Jellyfin 照提出卡片的那個人打開，同一張卡同一部作品讀一次），那一列的發佈照結果表的預估（`search.estimate`）蓋到的集裡帳本有或 `in_jellyfin` 的存進 `preview.held`（`search.held_in_release`），卡片那一列寫「含已有的第 1 季第 4 集」（zh-Hant / en）。測試：`test_card_held_episodes.py`（把 `in_jellyfin` 從「已有」拿掉會紅）、vitest、e2e `agent` / `agent-390` 的送單卡（第 4、5 集那兩列有、第 6 集沒有）。截圖：`web/test-results/agent-送單卡…-agent/card.png`（1280）與 `…-agent-390/card.png`（390），複本 `.playwright-mcp/t28-card-{1280,390}.png`（不進 repo）。

**真模型第 4 輪**（`--set jellyfin`，情境多一個整季合集，$0.014，上限 $0.2）：兩種接口都挑了合集、卡上那一列的 `held` 正好是 E01–E04，所以卡寫出「含已有的第 1 季第 1–4 集」，而模型出卡前仍一個字都沒說——標示來自伺服器。兩種接口都只出一列合集，「只蓋 E05–E12 的列沒有 `held`」這一半由 e2e 的第 6 集那一列守。四輪合計 $0.068。

**code-review（opus，一軸看兩邊）處理了**：特典認領正片、兩集認領同一集、多集檔往後數（都會漏一集）→ 改規則並補測試；送單卡逐列各讀一次作品（13 列 26 次 Jellyfin）→ 同一張卡共用；Jellyfin 認不到 metadata 時整部劇都對不上、清單上千筆 → 給模型的照季收成範圍、畫面最多列 10 集；為什麼不用 Tvdb / Imdb、「差一天」沒量過 → 寫進 brief 與 docstring；實驗腳本與兩處註解說錯的改正。**沒處理**：同一天兩集（雙集首播、整季同日上架）整段對不上、照舊下載——照使用者的「寧可多下一集」，要放寬（例如同一天時看 Jellyfin 的集號挑）得使用者再決定；`jellyfin_maybe` 的集不在卡上標（卡只標確定已有的）。

## 舊流程的資料

- 舊編號：M5 票 28（`.scratch/m5/issues/28-agent-sees-jellyfin-library.md`）
- 舊票的 Blocked by：27

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-30 | M5 28 助理看得到 Jellyfin 裡已有、Berth 沒紀錄的作品 | **一集多一個狀態 `in_jellyfin`**（Jellyfin 已有、帳本沒有；排在下載中之後、缺之前），作品多 `jellyfin`（`found` / `absent` / `unknown`），作品頁與給模型的是同一份（`inventory.read_holdings` 判、`read_jellyfin_holding` 經 `locate` 與新的 `JellyfinAccess.series_episodes` 問；集清單 `/Shows/{id}/Episodes?userId=&isMissing=false` 由子代理在 12.1.0 實測、補進 brief §20.8）。季表多「Jellyfin 已有」標籤，缺集搜尋（作品頁與模型共用 `search._missing`）不問它，問不到 Jellyfin 時照帳本。**執行器照 actor 打開他的 Jellyfin**（`AccessCache`；選填的問不到給 `None`），作品頁三支與 `/search/queries` 改經執行器。**新工具 `inventory.find_in_library`**：每個媒體庫讀一次整份清單、名字在 Berth 這邊比（不分大小寫、空白、標點，一段也算，帶 `exact`、`in_ledger`），只找允許清單上的媒體庫（變異會紅）；`rss.list_subscriptions` 不帶作品時列每一條。三份 skill 改；Jellyfin 名稱是注入入口（`ENTRIES` 多 `jellyfin_title`，不算 External Content）；CONTEXT 新詞 **Jellyfin Holding**。**真模型**三輪 $0.054：補缺集的卡片三輪都只有 E05–E12，但出卡前沒說 Jellyfin 已有哪幾集（題目叫它直接出卡）；推薦新番第 1 輪漏標（`searchTerm` 對不上少冒號的資料夾名），改成 Berth 自己比之後第 2、3 輪兩種接口都標出兩部已有。code-review 兩軸 opus，處理與未處理的見票的 Comments。驗證：pre-commit 全過、`pytest -m "not e2e"` 5222 passed / 1 skipped、`pnpm -C web test` 2317 passed、`pnpm -C web e2e` 72 passed（code-review 修正之前；之後前端只換了產生的型別名）、`gen:api` 無 diff | 協調者：補缺集出卡前不說原因要不要再追（skill 已要求）；季記號的缺集搜尋要不要在產品裡濾掉已有那幾集的列；發版與 push |
| 2026-10-30 | M5 28（協調者追加）集照播出日對、送單卡標出已有的集 | **對集不照 Jellyfin 的季集號**（使用者決定）：`inventory.match_episodes` 照 `PremiereDate` 差一天內、TMDB 只有一集；特典只與特典比、一集 TMDB 被兩個認領都不算、多集檔只算對到的那一集；對不上的不算有（缺集搜尋照問），作品多 `jellyfin_unmatched`、集多 `jellyfin_maybe`，季表標「Jellyfin 可能有」。使用者要的第一步「集的 TMDB id」子代理在 12.1.0 實測沒有（只有 Tvdb、Imdb），拿掉並記進 brief §20.8。**送單卡逐列 `preview.held`**（`agent._submit_preview` 經執行器讀作品、`search.held_in_release`），卡上「含已有的第 N 集」，zh-Hant / en。測試：`TestTheNumbering`（TVDB 編號的 S02E01 = TMDB S01E14，先紅）、`test_match_episodes.py` 七條、`test_card_held_episodes.py`、vitest、e2e `agent` / `agent-390` 送單卡（截圖 1280、390）。演練情境 `agent` 的 SPY×FAMILY 第一季改成每週一集的 12 集、Jellyfin 有第 4、5 集。真模型第 4 輪 $0.014：兩種接口都出整季合集、卡上標出第 1–4 集。code-review（opus）修了三種會漏一集的對法與逐列重讀，其餘見票的 Comments。驗證：pre-commit 全過、`pytest -m "not e2e"` 5236 passed / 1 skipped、`pnpm -C web test` 2320 passed、`pnpm -C web e2e` 72 passed（先 `pnpm -C web build`）、`gen:api` 無 diff | 協調者：同一天兩集（雙集首播、同日上架）整段照舊下載要不要放寬；發版與 push |

### 這張票的決定與偏差

- 2026-10-30 M5 28：**`GET /media/{id}` 帶這個人看得到的 Jellyfin 的答案**（推翻 plan §6「那一份永遠不帶 Jellyfin 的任何東西」）：多 `jellyfin`（`found` / `absent` / `unknown`）與集的 `in_jellyfin`，item id、圖、觀看紀錄照舊不帶。作品頁的「缺 N 集」與缺集一鍵搜要跟模型那一份是同一個判定（`search._missing` 共用），只改給模型的那一份兩邊會對不上。作品頁三支（讀、重抓、反查）與 `GET /search/queries` 改經執行器；`media.refresh_media`、`search.plan_queries` 的 `audience` 改成 `user`（門禁本來就是登入可用）。
- 2026-10-30 M5 28：**執行器打開使用者的 Jellyfin**（`JellyfinAccess` 注入）：照 actor 的使用者列開 `jellyfin_access`；選填的問不到給 `None`，必填的照丟。
- 2026-10-30 M5 28：**`rss.list_subscriptions` 不帶作品時列每一條**（票面沒列）：新番推薦一季二三十部、多半還沒有 `media_id`，一部一次問不完；每一列多 `media_id`、`title`（確認卡上不畫）。
- 2026-10-30 M5 28（使用者決定，協調者轉達）：**Jellyfin 的集照播出日對 TMDB，不照它的季集號**；對不上的不算有、標「Jellyfin 可能有」。**偏離使用者的第一步「先照集的 TMDB id」**：Jellyfin 12.1.0 的集不帶它（實測，brief §20.8），照 Tvdb / Imdb 對要 TMDB 逐集 `external_ids` 不做。特典只與特典比是唯一看 Jellyfin 季號的地方。
- 2026-10-30 M5 28（使用者決定）：**送單卡逐列標出作品已經有的集**（帳本或 Jellyfin），伺服器算、不靠助理說（`preview.held`）。
