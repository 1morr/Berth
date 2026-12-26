---
status: done
phase: 7
feature: AI 助理
needs: [261]
---
# 拿掉 Fribb 與 AniList 的系列走圖；整部系列改用精簡流程

使用者 2026-10-28 要程式盡量簡單、沒用的拿掉，並要求用真模型比較「精簡組（TMDB + 網路搜尋）」與「完整組（加 AniList / Fribb / Bangumi）」。結果：

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

使用者 2026-10-28 要程式盡量簡單、沒用的拿掉，並要求用真模型比較「精簡組（TMDB + 網路搜尋）」與「完整組（加 AniList / Fribb / Bangumi）」。結果：

- **整部系列**：17 部、49 個判得出正解的 TV 段，精簡組錯 0 段；Fribb 錯 4 段、AniList 集數串接錯 3 段（無職轉生第二季前半兩者同源一起錯，整季標記也救不了）。精簡組沒有一處比 Fribb 差。
- **新番推薦**：精簡組不穩（評分人數 5/5、2/5、2/5、0/5，有一次列錯季），完整組穩定。

使用者決定：**拿掉 Fribb 與 `anilist.search_anime`、`anilist.read_franchise`；留 `anilist.read_season` 與 Bangumi 放送表**（新番推薦用）。票 23c 取消。

## Approach

1. **拿掉**：`adapters/fribb`、`services/fribb.py`、`fribb.lookup_anime`；`anilist.search_anime`、`anilist.read_franchise`（只留 `read_season` 與它要的 adapter 部分）；工具清單、skills 的 `tools`、`PENDING`、`toolNames.ts`、i18n、Fake 後端與 fixture 裡沒人用的部分一起刪；`CONFIG_ROOT/cache/fribb` 的下載與每週更新拿掉。沒有呼叫端的介面連同守它的測試一起刪。
2. **`series-mapping` 換成精簡版**（從實驗那份來，但改成產品用語），並補強研究指出的三條：
   - 有第 0 集、.5 集或總集篇落在 Specials 時，那一季**一定**整季標「請確認」（主實驗漏過一次）。
   - **沒有網路搜尋時**（OpenAI 相容接口沒填 Tavily key）：改用 `media_read_media` 的 TMDB 各集播出日，以播出空檔切出各段，每一季都標「沒有網頁核對，請確認」；**不准憑記憶給範圍而不說**（奇諾之旅兩次沒搜就憑記憶）。
   - 搜不到網頁時也照上一條。
3. **上下文**：長系列在找種子那一輪撞過每輪 token 上限（Re:Zero）。限制網搜結果進上下文的摘錄長度，或在找種子那一輪前先壓縮；二擇一，寫理由。
4. **AI 設定頁**：選 OpenAI 相容接口而沒填 Tavily key 時，提示「整部系列與評價需要網路搜尋，建議填 Tavily key」。
5. **brief §15〈offset 建議〉改寫**：不再靠 Fribb / AniList，改用「Mikan 番組頁的開播日 → TMDB 同一天播出的那一集（±1 天）= 起始集，offset = 那一集 − 1」（這就是 `fribb-vs-chaining` 研究算正解的方法，49 段沒錯過）；只 Mikan 來源有開播日，其他來源照現在由第一批確認擋；其餘（只給建議值、一鍵套用、先量 benchmark、看第一批改正頻率決定是否排 M6）照舊。brief §20 的 Fribb 條目註明「M5 票 23d 拿掉，研究見 …」，§19 ⑥ 與 plan §11.6 同步。
6. 注入測試：AniList 標題入口保留（`read_season` 還在）；刪掉的工具從「每個讀取工具都叫一遍」的表移除；`test_injection_claims` 照常過。
7. **真模型確認**：用 `scripts/experiments/agent_sources_ab.py` 跑「產品現在的樣子」（就是精簡組）：Re:Zero、無職轉生、HxH 2011 × 兩種接口 × 1 次；另外 OpenAI 接口**不開 Tavily** 再跑這三部 1 次，看沒有網搜時是否整季標記而不憑記憶。只到清單即可，預算上限 $0.3。實驗用的 `agent-live-lean` 情境與精簡 skill 副本，在產品換成精簡版之後拿掉或併回，寫明理由。

## Done when

- [x] Fribb 與 `anilist.search_anime` / `read_franchise` 從程式、工具、skills、Fake 後端、文件拿乾淨；`read_season` 與 Bangumi 照舊（測試）
- [x] `series-mapping` 精簡版含三條補強；有網搜時三部全對、該標的全標；沒網搜時每季都標「沒有網頁核對」、不憑記憶給範圍而不說（真模型逐字稿）
- [x] 長系列找種子那一輪不再撞每輪 token 上限（測試或實跑）
- [x] AI 設定頁的 Tavily 提示（vitest；playwright 截圖）
- [x] brief §15〈offset 建議〉改成 Mikan 開播日的做法；brief §19、§20 與 plan 同步
- [x] 全部檢查、pytest、vitest、前端 e2e 綠；`gen:api` 無 diff；CHANGELOG、progress.md 已更新
- [x] 收尾列出發版建議（版本號、CHANGELOG 段落），不發版、不 push

## References

- `docs/research/agent-sources-ab-2026-10-28.md`（全文，尤其〈結論〉〈補跑：另外 14 部〉與「要一起處理的」）；`scripts/experiments/agent_sources_lean_skills/series-mapping/SKILL.md`（實驗用的精簡版 skill）；`docs/research/fribb-vs-chaining-2026-10-28.md`；brief §15〈offset 建議〉、§20 的 Fribb 與 AniList 條目、§19「M5 的方向」⑥；plan §11.6 的外部資料；`berth/services/agent_tools.py`、`berth/skills/`、`tests/unit/test_skills.py`、`tests/integration/test_agent_injection*.py`；票 16、19 的 Comments

## Evidence

舊流程在 `954e4520`（2026-10-28）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- **第 3 點選「找種子那一輪前先壓縮」，做法是拿掉前幾輪的伺服器端網搜**（`compaction.without_earlier_searches`，`agent._DropEarlierSearches`）。理由：撞上限的兩次都是 Anthropic 接口，網搜只有 1 次，而同一題 OpenAI 接口（Tavily 搜 2.5 次）的 input 少了約 28 萬；Anthropic 的 `web_search` 回的是整頁加密內容，Berth 截不短，「限制摘錄長度」只管得到 Tavily（它已截在 1000 字）。拿掉的是**送給模型的那一份**、不動存著的歷史：加密內容 Berth 本來就比對不了，存著的照留，`external_texts` 不受影響；那幾頁讀到的已寫進那一輪的回答。不用既有的摘要壓縮：它保留最後兩輪，第二輪時第一輪原封不動，而且多一次模型呼叫。同一輪的搜尋照留。
- **沒有網搜時的切段要 TMDB 各集播出日，`media.read_media` 給模型的那一份原本把逐集換成「狀態 → 集數範圍」、日期丟了**：補 `aired_blocks`（相鄰兩集隔超過 28 天就算另一段，`agent_tools.AIRING_GAP_DAYS`；一季裡停播一兩週不斷開）。
- **真模型確認**（$0.121，研究 `docs/research/agent-sources-ab-2026-10-28.md`〈票 23d〉、逐字稿 `t23d-*.md`）：有網搜時三部 × 兩種接口範圍全對；OpenAI + Tavily 的 HxH 第一次 S1 漏標（貪婪之島跨 S01–S02），skill 補「一段跨兩季兩季都標」後重跑三季全標（逐字稿 `t23d-openai-hxh2011-before.md` / `t23d-openai-hxh2011.md`）。沒有網搜時三部每季都標「沒有網頁核對」，Re:Zero 明說季名憑記憶。
- **長系列找種子那一輪**：照票面只跑到清單，沒有真模型量（後來補量了，見最後一條）；由 `test_agent_web_search.py::TestEarlierSearchesLeaveTheContext` 與 `test_compaction.py::TestEarlierSearches` 守。清單那一輪的數字支持判斷：Anthropic 接口 Re:Zero 搜 1 次、5 次呼叫吃 245,821 input。
- **AI 設定頁 playwright 實跑**（fake 後端 `healthy`，以 `skipper` 登入、選 OpenAI 相容）：Tavily 欄下讀回「OpenAI 相容接口沒有自己的網路搜尋。整部系列與評價需要網路搜尋，建議填 Tavily key；沒有的話，整部系列的每一季都會標「請確認」。」1280 與 390 截圖都看過（`.playwright-mcp/`，不進 repo）。
- **code-review 未處理的發現**：
  - `_aired_blocks` 與 `_compact_season` 各自過濾一次同一批集（判斷題，留著：合在一起反而讓 `_compact_season` 多管一件事）。
  - 已存 Tavily key、在同一頁按「移除」之後，提示要重新整理才出現（影響小）。
  - skill 裡「matched by title, please check」只寫英文、另兩種標記有中文（票 16 留下的寫法，模型照使用者語言翻，這次實跑都翻對）。
  - `scripts/experiments/fribb_vs_chaining.py` 的說明還指著已刪的 `services/anilist.read_franchise`（保留的歷史實驗，不改）。
  - skill 那句「TMDB moved one of that part's episodes to specials」是 review 後收窄的寫法（原本「任何一集在 specials」讓 OpenAI 對 Re:Zero 誤標），改後沒有重跑真模型。
- **發版建議**（不發版、不 push）：`v0.4.0`。最近的 tag 是 `v0.3.0`，`[Unreleased]` 收的是 M5 整個 AI 側面板（新功能、加了 AI 設定），照 SemVer 0.x 升 minor。CHANGELOG 把 `## [Unreleased]` 那一段原樣改成 `## [0.4.0] - <發版日>`，其中「助理會推薦新番、整理整部系列（M5 票 16、23d）」那一條已是拿掉 Fribb 之後的寫法。
- **發版前補量（協調者要求，2026-10-28；`docs/research/m5-acceptance-2026-10-28.md`〈票 23d〉）**：Re:Zero、Anthropic 接口跑到出卡 2 次，**修之前兩次都超過每輪 400K**：
  - 第 1 次找種子那一輪 409K（`token_limit`）：種子搜尋 19 次、13 次頂到 12,000 字，結果在這一輪累積。
  - 第 2 次列清單那一輪 457K：同一輪搜兩次網頁（約 21 萬 token），之後每次呼叫都重送；原本的「前幾輪不送」管不到同一輪。
  - **修法**：種子搜尋給模型只看前 10 列加 `rows_not_shown`（`agent_tools.MODEL_SEARCH_ROWS`）；伺服器端網搜只送最近一則回應裡的（`compaction.latest_searches_only`，取代 `without_earlier_searches`），掛伺服器端搜尋時 instructions 叫模型搜完就寫下要的。沒選限制搜尋次數（一次就可能 10 萬 token）、沒選換摘要（加密內容讀不到）。測試各補一條，變異各紅過。
  - **修之後** 2 次都出卡、清單全對：每輪最多 166K（42%）與 143K（36%），種子搜尋 15、10 次，沒有一筆被截斷。
  - **無職轉生**（skill 收窄後）兩種接口各跑 2 次（修上下文前後各 1 次）：第二季 S02E01–E12、整季標「未經核對」，四次都對。
  - 花費 $0.247（上限放寬到 $1）。逐字稿 `docs/research/m5-acceptance-2026-10-28/t23d-*.md`。
- **補缺集（協調者要求，同日）**：「只給前 10 列」之後，補缺集一季只搜一次，一季十幾集各自一個發佈時前 10 列蓋不完。
  - 紅燈 `test_agent_anime_scenarios.py::TestMissingEpisodes`（一季 14 集、只有單集發佈，修之前模型只看得到第 1–7 集）。
  - 修法：前 10 列之外，之後「符合」而帶來新集數的列也給模型（`agent_tools._rows_to_show`）。選它是因為不靠模型再搜，`scope` 也不必支援指定集數；工具說明同步。單元測試 `test_later_rows_come_in_only_for_episodes_not_yet_shown`。
  - 真模型：新演練情境 `agent-live-missing`（替身索引站、真模型），兩種接口各 1 次到出卡，**卡片 12 列涵蓋第 1–12 集**，$0.024。`docs/research/m5-acceptance-2026-10-28.md`〈票 23d〉。
- **新番推薦（協調者要求，同日）**：產品現在的樣子（AniList 季表 + Bangumi 放送表 + 網搜），Anthropic 2 次、OpenAI 1 次跑到出卡。三次都是 5/5 有 AniList 分數與人數、Bangumi 4/5（缺的那部是放送表沒收的 ONA，有說明）、都是 2026 秋季、都標出 Edgerunners 2 的跨站分歧，三次都出 Mikan 訂閱卡。與 A/B 研究完整組同一水準，**沒有變差，不用修**。$0.036。`docs/research/m5-acceptance-2026-10-28.md`〈票 23d〉。

## 舊流程的資料

- 舊編號：M5 票 23d（`.scratch/m5/issues/23d-drop-fribb-and-franchise-walk.md`）
- 舊票的 Blocked by：23b

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-28 | M5 23d 拿掉 Fribb 與 AniList 的系列走圖 | **拿掉** `adapters/fribb`、`services/fribb.py`、`anilist.search_anime` / `read_franchise`（adapter 的 `search` / `entries` / `relations`、`CONFIG_ROOT/cache/fribb` 的下載、`HttpServiceClientFactory(config_root=)`），工具、`toolNames.ts`、i18n、Fake、fixture 與守它們的測試一起刪；`read_season`、Bangumi 照舊，注入的 AniList 標題入口改走 `anilist_read_season`。**`series-mapping` 換成精簡版**（網搜集數表 + TMDB 季集表串接）並補：第 0 集 / .5 集 / 總集篇一定整季標；沒有網搜或搜不到照 `aired_blocks`（`media.read_media` 給模型的那一份新加，隔 >28 天斷段）切段、每季標「沒有網頁核對」、憑記憶要說；一段跨兩季兩季都標（真模型 HxH 漏標後加）。**上下文**：下一輪起送給模型的歷史拿掉前幾輪的伺服器端網搜（`compaction.without_earlier_searches`，存著的歷史不動；理由在票的 Comments；同日後續改成 `latest_searches_only`）。**AI 設定頁**：OpenAI 相容而沒有 Tavily key 時 Tavily 欄下建議填（vitest 2 條；playwright 實跑讀回 1280 / 390 都在、Anthropic 或有 key 時不出現）。`agent-live-lean` 情境與精簡 skill 副本拿掉（產品已是它），`agent_sources_ab.py` 加 `--no-tavily`。brief §15〈offset 建議〉改 Mikan 開播日對 TMDB 播出日，§19 ⑥、§20.3、plan §8.10 / §11.6、CONTEXT（Franchise、External Content）、CHANGELOG、development.md、guide 同步。**真模型**（只到清單）：三部 × 兩種接口 + OpenAI 不開 Tavily，範圍全對、該標的全標、沒有網搜時不憑記憶給範圍而不說；$0.121（研究檔〈票 23d〉）。驗證：pre-commit 全過、`pytest -m "not e2e"` 5131 passed / 1 skipped（code-review 修正後再跑動到的 8 個檔 205 條綠）、vitest 2301 passed、前端 e2e 62 passed、`gen:api` 無 diff | 協調者：發版建議見票的 Comments（不發版、不 push）；找種子那一輪沒用真模型量，下次 M5 驗收重跑情境 2 時看 |
| 2026-10-28 | M5 23d（發版前補量） | 協調者要的兩項真模型（`docs/research/m5-acceptance-2026-10-28.md`〈票 23d〉）。**Re:Zero、Anthropic 接口到出卡，修之前兩次都超過每輪 400K**：找種子那一輪 409K（種子搜尋 19 次、13 次頂到 12,000 字）、列清單那一輪 457K（同一輪搜兩次網頁、每次呼叫重送）。**修**：種子搜尋給模型只看前 10 列加 `rows_not_shown`；伺服器端網搜只送最近一則回應裡的（`compaction.latest_searches_only`），instructions 叫模型搜完就寫下要的；測試三條（變異各紅過）。**修之後** 2 次都出卡、清單全對，每輪最多 166K（42%）、143K（36%）。無職轉生兩種接口（skill 收窄後）第二季仍整季標記、範圍對。$0.247。合併 main（已是最新，無變更）。驗證：pre-commit 全過、`pytest -m "not e2e"` 5135 passed / 1 skipped、`pnpm -C web test` 2301 passed、e2e `agent` / `agent-390` 16 passed | 協調者：發版（v0.4.0 建議不變） |
| 2026-10-28 | M5 23d（補缺集） | 協調者：「種子搜尋只給前 10 列」之後補缺集一季只搜一次，一季十幾集各自一個發佈時蓋不完。紅燈 `TestMissingEpisodes`（14 集單集發佈，模型只看得到 1–7 集）→ 前 10 列之外，之後「符合」而帶來新集數的列也給（`agent_tools._rows_to_show`），單元測試一條。新演練情境 `agent-live-missing`（替身索引站、真模型），`agent_sources_ab.py --set missing --groups missing` 兩種接口各 1 次到出卡，卡片都涵蓋第 1–12 集，$0.024。驗證：pre-commit 全過、`pytest -m "not e2e"` 5137 passed / 1 skipped、`pnpm -C web test` 2301 passed、e2e `agent` / `agent-390` 16 passed；main 沒有新 commit | 協調者：發版（v0.4.0 建議不變） |
| 2026-10-28 | M5 23d（新番推薦確認） | 協調者：確認拿掉 Fribb 與 AniList 走圖之後新番推薦沒變差。`agent_sources_ab.py --only picks`，Anthropic 2 次、OpenAI 1 次到出卡：三次都 5/5 有 AniList 分數與人數、Bangumi 4/5、都是 2026 秋季、都抓到 Edgerunners 2 的跨站分歧、都出 Mikan 訂閱卡；與 A/B 研究的完整組同一水準，不用修。$0.036（`docs/research/m5-acceptance-2026-10-28.md`〈票 23d〉）。驗證：pre-commit 全過、`pytest -m "not e2e"` 5137 passed / 1 skipped、`pnpm -C web test` 2301 passed、e2e `agent` / `agent-390` 16 passed；main 沒有新 commit | 協調者：發版（v0.4.0 建議不變） |

### 這張票的決定與偏差

- 2026-10-28 M5 23d（使用者決定，見票 23d〈為什麼〉）：**拿掉 Fribb 與 AniList 的標題搜尋、系列走圖**，`series-mapping` 改網搜集數表加 TMDB 季集表；brief §15 的 offset 建議改 Mikan 開播日對 TMDB 播出日（±1 天）。brief §15、§19 ⑥、§20.3、plan §8.10、§11.6 已改。
- 2026-10-28 M5 23d：**伺服器端網搜只送最近一則回應裡的**（`compaction.latest_searches_only`；先做的是「前幾輪不送」，協調者要的真模型確認看到同一輪搜兩次也到 457K 後改成這樣）：只改送出的那一份、存著的歷史不動；選它而不是限制摘錄長度或搜尋次數，因為撞上限的是 Anthropic 的加密網頁，Berth 截不短，而一次搜尋就可到 10 萬 token。**種子搜尋給模型只看前 10 列**（`agent_tools.MODEL_SEARCH_ROWS`）：同一次確認裡找種子那一輪搜 19 次撞到 409K。plan §11.6 已改。
- 2026-10-28 M5 23d：**`series-mapping` 多一條票面沒列的整季標記「一段跨兩季時兩季都標」**：真模型 HxH（OpenAI + Tavily）貪婪之島跨 S01E59–S02E75 而 S01 漏標，補了重跑，三季全標。
