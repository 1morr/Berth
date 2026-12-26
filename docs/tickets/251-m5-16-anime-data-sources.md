---
status: done
phase: 7
feature: AI 助理
needs: [249]
---
# 動漫資料來源：AniList、Fribb、Bangumi

情境 1（新番推薦）與 2（整部系列）要的資料 Berth 沒有：- 當季清單附評分人數。- 系列的每一輪。- AniList 輪次對 TMDB 季集的換算（TMDB 常把多輪併成一季）。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

情境 1（新番推薦）與 2（整部系列）要的資料 Berth 沒有：
- 當季清單附評分人數。
- 系列的每一輪。
- AniList 輪次對 TMDB 季集的換算（TMDB 常把多輪併成一季）。

prototype 實測過這三個來源的組合可行。

## Approach

1. **adapters**（各一個）：
   - **AniList**（GraphQL）：搜尋、系列走圖（SEQUEL / PREQUEL / SIDE_STORY / PARENT / SUMMARY，可選 SPIN_OFF）、季表（評分人數由分數分佈加總）。
     - **限流 30 次 / 分**，429 照 `Retry-After` 等。結果快取，條款禁止大量收集。
   - **Fribb anime-lists**：執行時下載到 `CONFIG_ROOT`，每週更新一次。
     - **先查授權**：不允許的話改成只用標題搜尋，並記進 brief。
   - **Bangumi** `/calendar`：要帶有意義的 User-Agent。
2. 端點、速率、條款這些外部事實補進 brief §20，附來源（`docs/research/m5-ai-direction-2026-10-27/08-scenario-data-sources.md` 有大半）。
3. 工具（讀取類，外部內容），經登錄表註冊。
4. 系列換算的規則：
   - Fribb 的 `episode_offset` 可能讓區段重疊一集。實測裡模型自己用總集數改正，這一步要寫進 skill（票 19）或做成程式檢查，二選一，記理由。
   - 劇場版在 TMDB 是獨立的 movie：Fribb 對不到時用標題搜尋，卡片上註明「標題比對」。
5. 情境 1、2 用假模型各寫一條整合測試（外部服務用錄下來的 fixture）。

## Done when

- [x] 三個 adapter 都有契約測試（fixture 取自真的回應）；AniList 的 429 退避有測試
- [x] Fribb 授權查過、結論記在 brief §20
- [x] 情境 1、2 的整合測試綠（假模型，不打網路）
- [x] 全部檢查與 pytest 綠；plan §8 補 adapter；progress.md 已更新

## References

- plan §11.6〈已定〉的外部資料、〈分段〉第 6 段；brief §20.3、§20.24；`docs/research/m5-ai-direction-2026-10-27/08-scenario-data-sources.md` §1–§2（Re:Zero 的實例、速率、條款）；`docs/research/m5-ai-direction-2026-10-27.md` C6 情境 1、2；`docs/research/m5-prototype-2026-10-27.md` 的 S1 / S2 逐字稿；`scripts/experiments/m5_agent_chat.py` 的 `anilist_*`、`fribb_lookup`、`bangumi_calendar` 與 `SKILLS["series-mapping"]`

## Evidence

舊流程在 `e266b006`（2026-10-28）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-27 票 19 交接：
  - **命令名**：skills 先用了 `anilist.search_anime`、`anilist.read_franchise`、`anilist.read_season`、`fribb.lookup_anime`、`bgm.read_calendar`（Bangumi 番組計劃用 `bgm`，`bangumi` 這個模組名已經是 Mikan 的番組查詢）。名字不同的話改 `berth/skills/*/SKILL.md`；`tests/unit/test_skills.py::test_a_pending_tool_is_not_misnamed_once_its_module_exists` 會在模組建好、名字對不上時紅。工具進 `TOOLS` 時刪 `PENDING` 的那幾格。
  - **情境 1、2 還要**：`media.read_media` 與 `discover.read_trending` 進 `TOOLS`（目前不是工具、`about` 是空的）。
  - **第 4 點的 offset 重疊**：票 19 寫進了 `series-mapping`（offset + 1 是第一集、同一季的範圍要首尾相接、重疊或有縫時用集數串起來並對 TMDB 的總集數、表上註明改了哪幾段）。要不要另外做程式檢查仍由這張決定、記理由。
- 2026-10-28 實作（票 16 本身）：
  - **決定**都記在 progress.md「偏差與決定」2026-10-28 M5 16 那幾行：Fribb 照用（沒有授權檔，執行時下載、不打包）、offset 交給 skill 而程式只給 `first_tmdb_episode`、「標題比對」註明在對話的表上（卡片沒有備註格）、五支工具算外部內容（卡片標記改叫「出自外部來源」）、系列走圖一層一次、`media.read_media` 給模型的精簡版、`PENDING` 拿掉、429 fixture 用文件範例。
  - **code-review 已處理**：AniList 一頁 50 筆與 `relationType(version: 2)` 實測補進 brief §20.3；`noqa` 寫原因；`Bangumi` Protocol 改名 `Bgm`（模組、factory 方法同名）；註解裡指 cour 的「一輪」改掉（Turn 才是一輪）；`ANIME_TOOLS` 一份給 `TOOLS` 與 `EXTERNAL_TOOLS`；實驗腳本改 import `FOLLOWED`；i18n key `fromWeb` → `fromOutside`；CONTEXT 加 Franchise；brief 的 Fribb 授權照實寫「沒有明文授權」的前提與不加署名的理由；`series-mapping` 第 4 步改成「OVA 或劇場版只對到第 0 季也用標題找」，情境 2 補 Memory Snow 用標題找到 TMDB 電影那一條。
  - **code-review 沒處理（判斷題）**：
    - `_int` 在 `adapters/anilist` 與 `adapters/fribb` 各一份（各自解自己的格式，三行）。
    - `TtlCache` 與 `services.sources.SourceCache` 的淘汰寫法相同，沒合併（後者回的是拒絕、id 由它自己生）。
    - `AnimeOut`、`CalendarItemOut` 逐欄抄 adapter 的 dataclass（repo 慣例：adapter dataclass、services pydantic）。
    - `AnimeSeason`（adapter 的 enum）直接出現在 `anilist.read_season` 的簽名（import-linter 允許）。
    - 卡片的說明句只提 AniList、Bangumi，沒提 Fribb：Fribb 的結果只有 id 與數字，沒有抄得上卡片的字。
  - **留給之後**：一般使用者沒有 `new-season-picks`（它要的 `rss.*` 只給管理員）；要給的話是另一張票決定讓一般使用者推薦但不訂閱。
- 2026-10-28 票 15 交接：AniList、bgm.tv 的讀取工具進 `services/agent_tools.TOOLS` 時，`tests/integration/test_agent_injection.py` 的 `test_every_read_tool_is_classified` 與 `test_every_read_tool_is_tried` 會紅。照著做：在 `ENTRIES` 加一個入口（`InjectionEntry`：讓假服務回帶注入的名字或簡介、回模型讀它的那一步），在 `READ_ARGS` 補參數；加 Feed 與送單兩類會自動多跑這個入口。plan §11.6〈注入的防線與守它的測試〉不必改（測試名不變）。
- 2026-10-28 合併 main 時照票 15 的交接處理：兩個新入口（`anilist_title`、`bgm_name`）進 `ENTRIES`，其餘四支進 `SAME_PATH`，六支進 `READ_ARGS`；plan §11.6 對照表的前言跟著改。

## 舊流程的資料

- 舊編號：M5 票 16（`.scratch/m5/issues/16-anime-data-sources.md`）
- 舊票的 Blocked by：14

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-28 | M5 16 動漫資料來源：AniList、Fribb、Bangumi | **查證** `docs/research/m5-anime-sources-2026-10-28.md`（Fribb 沒有授權檔、上游 ODbL；AniList 降級 30 次 / 分、429 封一分鐘；Bangumi 的 UA 規定），結論與實測補進 brief §20.3〈動漫資料來源〉。**adapter** `adapters/anilist`（GraphQL 三種問法；全程序一個 `Throttle`：兩秒一個、429 照 `Retry-After` 整個停、再試兩次；回應記 6 小時，`adapters/ttl.TtlCache`）、`adapters/fribb`（表在 `CONFIG_ROOT/cache/fribb/`，7 天重抓，解得開才換掉舊檔，更新不了用舊的）、`adapters/bgm`（`/calendar`，帶 `1morr/berth/<版本>` UA，記一小時），各有替身；`scripts/experiments/anime_sources.py` 對真服務錄 fixture（429 用文件範例）。**service** `anilist.search_anime` / `read_franchise`（一層一次 `id_in`，Re:Zero 五次）/ `read_season`、`fribb.lookup_anime`（`first_tmdb_episode`、`unmapped`）、`bgm.read_calendar`，都是讀取、`audience=user`；`discover.read_trending` 開給一般使用者。**agent**：六支進 `TOOLS`、五支進 `EXTERNAL_TOOLS`（卡片標記改叫「出自外部來源」）；`media.read_media` 給模型的精簡版（85 集的一季原本被截斷）；`test_skills.PENDING` 拿掉，`series-mapping` / `new-season-picks` 上線（後者只給管理員）；前端工具名六個。測試：三個契約檔、services、`TtlCache`、情境 1 與 2 的整合測試（假模型、真 adapter 加錄製回應，含守法擋下只出自 Fribb 的 id、OVA 用標題找到電影、長季看得到總集數），變異手跑過；code-review 兩軸修了命名（`Bgm`、cour 不叫一輪、Franchise 進 CONTEXT）、brief 的 Fribb 授權前提與兩個 AniList 事實、OVA 的標題比對，其餘記在票 Comments。plan §8.10、CONTEXT、CHANGELOG、development.md、guide（備份不必帶 `cache/`）、實驗 README 同步。驗證：pre-commit 全過、`pytest -m "not e2e"` 5099 passed / 1 skipped、vitest 2269 passed、e2e `agent` / `agent-390` 10 條綠 | 15、21b、22 任一張（新 session；23 最後） |

### 這張票的決定與偏差

- 2026-10-28 M5 16：**Fribb 照票面用，不改成只用標題搜尋**（票面「不允許的話改」）：倉庫沒有授權檔，但它是 ODbL 資料庫（anime-offline-database）的衍生資料庫，公開使用只能照 ODbL，而 ODbL 明文允許使用與重製、署名與 share-alike 只在公開傳遞時適用。所以使用者的 Berth 在執行時下載到自己的 `CONFIG_ROOT`、只自己查詢；**不打包進 repo 或 image**，fixture 只留 17 筆原文（brief §20.3〈動漫資料來源〉、`docs/research/m5-anime-sources-2026-10-28.md`）。
- 2026-10-28 M5 16：**Fribb offset 差一集交給 skill，不做程式檢查**（票面第 4 點二選一）：改正要 AniList 每一輪的集數、Fribb 的 offset 與 TMDB 那一季的總集數，分散在三個工具的結果；程式檢查等於多一支把三個來源併起來的工具，而模型在原型實測（S2）照集數自己改對了，結果還要經使用者看表、按卡。程式只多做一件便宜的事：`fribb.lookup_anime` 直接給 `first_tmdb_episode`（offset + 1），免得模型讀錯 offset 的意思。
- 2026-10-28 M5 16：**「標題比對」註明在對話裡的表上，不在確認卡上**（票面「卡片上註明」）：卡片只有命令的參數，沒有給模型寫備註的格子；為這個加一格等於讓模型的自由文字上卡片。`series-mapping` 第 4 步寫明表上註明、卡片沒有地方放。
- 2026-10-28 M5 16：**五支動漫工具算外部內容**（`EXTERNAL_TOOLS`，票面「外部內容」）：AniList、Bangumi 是社群編的資料站，Fribb 是社群維護的對照表。後果兩個：它們結果裡的 id 不算「出自工具結果」（Fribb 給的 `tv:65942` 要先 `media_read_media` 才能上卡；實際上 `media_ids` 本來就不是 `_RESULT_ID_KEYS` 認的鍵，兩道一起守），抄進卡片的字會被標——所以標記從「出自網頁」改叫「出自外部來源」（zh-Hant / en、CONTEXT 的 External Content 跟著改）。
- 2026-10-28 M5 16：**系列走圖一層問一次**（`id_in`），不是原型的一個節點一次：Re:Zero 六個條目五次問完，在每分鐘 30 次的上限下省一半以上的等待。同一層超過上限（40）時剩下的帶到下一輪、`truncated` 照實說（測試抓到原本默默截掉）。
- 2026-10-28 M5 16：**`media.read_media` 給模型的那一份改成精簡版**（票面沒提，情境 2 的整合測試抓到）：Re:Zero 的 TMDB 第 1 季 85 集，一集一筆的集表超過單筆結果上限，`clip` 把 `seasons` 砍到只剩 Specials，模型看不到總集數，`series-mapping` 就對不了範圍。`agent_tools.MODEL_VIEWS` 把逐集換成「狀態 → 集數範圍」、檔案只留季集與狀態、拿掉海報網址與英文簡介。畫面與 API 的那一份不變。
- 2026-10-28 M5 16：**`test_skills.PENDING` 整個拿掉**：最後一批還在等的工具上線了，「還在等」的機制與只為它存在的防呆測試一起刪，改成「宣告的工具都是側面板工具」。推薦新番那一份只給管理員（它要的 `rss.*` 只給管理員），一般使用者的側面板沒有它。`discover.read_trending` 開成 `audience=user`（`/discover` 登入就能用）。
- 2026-10-28 M5 16：**AniList 的 429 fixture 是文件上的範例，不是錄的**（驗收寫「fixture 取自真的回應」）：要錄就得刻意撞上限、被封一分鐘，正是條款不要的事；其餘十份都是對真服務錄的（`tests/fixtures/http/README.md` 逐份註明）。
- 2026-10-28 M5 16（協調者）：**Fribb 抓不到時 `series-mapping` 有退路**：表還沒下載過、這一刻又下載不到（`ServiceUnavailableError`），工具失敗交給模型；第 3 步要它用 AniList 各條目的集數照播出順序串、對 `media_read_media` 的 TMDB 該季總集數，那些列標「未經對照表，請確認」。整合測試 `test_without_the_mapping_table_the_model_chains_counts_and_marks_the_rows`（拿掉 skill 那一段、工具失敗就中止整輪，各紅過）。Fribb 授權使用者拍板照現行做法（執行時下載、只本機查詢、不打包、不開 issue）。
- 2026-10-28 M5 16（合併 main：票 15、21b）：票 15 留的兩條紅燈照它的做法補上——`test_agent_injection.ENTRIES` 多兩個入口（`anilist_title`：AniList 條目的日文標題是注入，`bgm_name`：放送表的中文名是注入），加 Feed 與送單兩類各多跑兩次；系列圖、季表、Fribb、`discover.read_trending` 歸 `SAME_PATH`（前兩支與搜尋同一份資料、Fribb 只有 id 與數字、趨勢是 TMDB 的標題），六支補進 `READ_ARGS`。plan §11.6〈注入的防線與守它的測試〉的前言改列六個入口、後三個是 External Content；表的列不變（測試名沒變），`test_injection_claims` 照樣過。衝突只有票 16 的 Comments（兩邊都留）。alembic 單一 head `a9c3e5f1b742`，`gen:api` 無 diff。
- 2026-10-28 M5 16 之後（協調者決定，推翻票 16「off-by-one 只交給模型自己串接改正」）：**`series-mapping` 兩種算法都算、不一致就整季交給人**。實驗 `docs/research/fribb-vs-chaining-2026-10-28.md`（17 部）顯示 Fribb 與集數串接都會錯、錯在不同地方，而「任一列 A、B 不一致、串接超出 TMDB 那一季的總集數、或那一季沿用連續編號」把整季拿出來看沒有漏也沒有誤報；所以第 3 步改成 Fribb 可用時也串接，那幾種情況整季標「兩種算法不一致，請確認」、兩種範圍並列，不自己挑一邊。退路找作品的規則寫進 skill（只留動畫、同名多部取首播年最接近、english / romaji / native 依序）；`discover.search_media` 的結果補 `animation`（TMDB `genre_ids` 有 16，`TmdbEntry` → `MediaCard` → `DiscoverItem`；畫面的 `DiscoverItemOut` 不帶，`gen:api` 無 diff；舊的探索快取讀出來是 `None`）。整合測試 `test_when_the_table_and_chaining_disagree_the_whole_season_is_marked`、`test_without_the_table_a_remake_is_found_by_animation_and_the_closest_year`（拿掉整季標記、拿掉搜尋規則、卡片不帶 `animation`，各紅過）；契約 `test_a_search_result_says_whether_it_is_animation`。brief §20.3 補一句實測結論。
