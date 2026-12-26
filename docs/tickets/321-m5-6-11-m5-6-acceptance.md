---
status: done
phase: 10
feature: AI 助理
needs: [310, 311, 312, 313, 314, 315, 316, 317, 318, 319, 320, 322]
---
# M5.6 驗收

用和基準同一組情境重跑，證明工具變少、說明變短之後模型做得一樣好、而且更省；然後把 spec〈驗收〉逐條對到證據，封存這個里程碑，交棒給 M6。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

用和基準同一組情境重跑，證明工具變少、說明變短之後模型做得一樣好、而且更省；然後把 spec〈驗收〉逐條對到證據，封存這個里程碑，交棒給 M6。

## Approach

1. 兩種接口重跑 S1–S8 與 S2 的三個變體（同票 01 的指令）。S7／S8 每個接口各跑兩次（種子搜尋次數單次有數次變異），兩個數字都列進〈改後〉表，取較差的一次對 ≤6（S8 對 0）。在研究文檔加〈改後〉一節，把工具呼叫數、input token、費用、種子搜尋次數、要選 Route 的列數和基準並列；品質照 M5 驗收逐項檢查，S2 變體的範圍標記不能變差。
2. 目標：S7 種子搜尋 ≤ 6 次（和基準比，不和原對話的 18 次比）、S8 沒有種子搜尋、送單卡 Route 只選 1 次、skills 總行數 ≤ 80。沒達到的寫明差多少與原因，問使用者要不要補票。
3. spec〈驗收〉逐條對到一條測試或一次實跑，對照表記在 Comments，缺的補上。
4. 關掉 AI 時照樣可用：沒設 provider 跑一次前端 e2e；`pytest -m e2e` 確認既有的 e2e 沒被弄壞。
5. spec〈共同規則〉「同輪要改的文件」逐項確認；整理 CHANGELOG。要不要發版、push，先問使用者。
6. **封存這個里程碑**（progress.md〈寫法與封存〉）：列與條搬到 `docs/archive/m5.6.md`，用 `scripts/docs_moved_lines.py` 證明遺失 0；里程碑表改成「已驗收（日期）」；session 紀錄加一列 `M6 準備`，「下一步」寫 `/to-tickets docs/plan.md 拆 M6 的票`。

## Done when

- [x] 研究文檔〈改後〉有與基準並列的數字與品質結論；四個目標達到，或沒達到的已問過使用者
- [x] spec〈驗收〉每一條都有對應的測試或實跑紀錄（列在 Comments）
- [x] 關掉 AI 的前端 e2e 綠；`pytest -m e2e` 綠
- [x] 全部檢查、pytest、vitest、前端 e2e 綠；CHANGELOG 已更新
- [x] 已封存到 `docs/archive/m5.6.md`（遺失 0），progress.md 最後一列的下一步是 M6 的開工指令

## References

- spec〈驗收〉〈共同規則〉；研究文檔〈基準〉（票 01 寫的）；`docs/progress.md`〈寫法與封存〉；`docs/development.md`〈全部檢查〉〈e2e〉〈前端 e2e〉

## Evidence

舊流程在 `fb58fe3d`（2026-11-08）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 驗收逐條對到證據

| spec〈驗收〉 | 證據 |
| --- | --- |
| S7 種子搜尋 ≤ 6；13 列同一部作品的卡 Route 只選 1 次 | 研究文檔 §8 表格（兩種接口各兩次：anthropic 7／7、openai 5／6；Route 列數 13、選擇次數 1）；`web/e2e/agent.spec.ts`〈整季的卡 13 列同一部作品只選一次 Route；兩部作品可以全部套用〉（`agent`、`agent-390`） |
| S8 沒有種子搜尋 | 研究文檔 §8 表格（anthropic 6／0、openai 0／0） |
| skills 3 個、總行數 ≤ 80、不點名作品；工具 18 支 | `tests/unit/test_skills.py::TestTheBudget::test_the_repo_skills_fit`、`::test_the_limits_from_the_tickets`、`::TestNoWorkIsNamed::test_the_repo_skills_name_none`；`tests/unit/test_agent_tools.py::test_the_model_has_eighteen_tools`。實測 65 行（download 29、subscribe 19、recommend 17） |
| S1–S6 與 S2 三個變體品質不比基準差、S2 變體範圍標記不變差 | 研究文檔 §8〈品質〉（逐字稿在 `.local/experiments/results/m5_acceptance/after-core/`）：S2 四列 E01–E85、無重疊；S2-mushoku／S2-hxh 漏標 0；S3、S4、S5 與基準同水準 |
| 單季、第 1 季整季缺的 CJK 作品問得到動畫站（單元測試＋一次實測） | `tests/unit/test_search_missing.py::test_a_single_season_work_that_misses_the_whole_season_asks_by_name_alone`、`::test_specials_of_a_single_season_work_keep_their_mark`；實測 brief §20.28（`scripts/experiments/single_season_marks.py`） |
| 模型輸入沒有 `route_id`；兩條問一次並預選上次；一條不用選；零條拒絕 | `tests/unit/test_agent_tools.py::test_a_route_command_never_takes_a_route_from_the_model`、`::test_the_model_no_longer_looks_up_routes`、`::test_every_card_tool_that_sends_into_a_route_declares_route_missing`；`tests/integration/test_proposal_routes.py::TestManyRoutesFit::test_the_route_this_work_used_last_is_preselected`、`::test_the_card_stores_each_rows_choices_and_preselects_none_without_a_default`、`TestOneRouteFits::test_the_row_asks_nothing_and_runs_with_the_only_route`、`::test_a_work_with_no_route_is_refused_before_a_card` |
| 升級前存下、帶 `route_id` 的 Proposal 照樣核准與執行 | `tests/integration/test_proposal_routes.py::TestOneRouteFits::test_a_card_stored_before_the_upgrade_still_runs` |
| 一次 `query` 加 `contains` 拿到整季單集 | `tests/integration/test_search.py::TestContains::test_one_search_brings_a_subgroups_whole_season`；`tests/unit/test_agent_tools.py::test_a_narrowed_search_shows_more_rows`、`::test_a_narrowed_search_still_says_what_it_left_out` |
| `find_in_library` 帶 Jellyfin 季集範圍；沒刮到 TMDB id 也答得出 | `tests/integration/test_find_in_library.py::TestFindInLibrary::test_a_show_says_which_episodes_the_library_has`、`::test_the_model_gets_episodes_on_shows_only` |
| `rss.subscribe` 走 Mikan／退關鍵字、卡片說出來源；RSS 頁行為不變 | `tests/integration/test_rss_subscribe_work.py::TestSubscribing::test_it_creates_the_same_feed_as_subscribing_by_bangumi_id`、`TestFallingBackToKeywordSources::test_a_work_mikan_does_not_carry_is_subscribed_by_keyword`、`::test_a_subgroup_the_bangumi_has_never_asks_the_keyword_sites`、`TestMatchingTheBangumi::test_several_bangumi_are_picked_by_the_premiere_date`；RSS 頁沿用 `tests/integration/test_rss_subscribe.py`（`TestMikan`、`TestSearchFeed`、`TestOneSubgroup`）；UI `web/e2e/agent.spec.ts`〈以作品訂閱…〉 |
| 確認卡分組與「全部套用」桌機與 390 可用、鍵盤操作得到 | `web/e2e/agent.spec.ts`〈整季的卡…〉（`agent`、`agent-390`；「全部套用」用鍵盤 type-ahead）；vitest `web/src/agent/ConfirmCard.test.tsx`〈one route choice per work (M5.6 ticket 03)〉 |
| 助理側面板可拖拉、記住寬度、390 不畫把手 | `web/e2e/agent.spec.ts`〈側面板的把手：桌機拖寬、鍵盤調、重新載入記得上次的寬度；390 不畫把手〉（`agent`、`agent-390`） |

### 四個目標（取兩次裡較差的一次）

- **S7 種子搜尋 ≤ 6**：anthropic **7／7，未達**（基準 11，差 1）；openai **5／6，達到**（基準 22）。
- **S8 沒有種子搜尋**：anthropic **6／0，未達**（基準 0）；openai **0／0，達到**（基準 6）。
- **13 列同一部作品的卡 Route 只選 1 次**：達到（`route_choices` 兩輪兩種接口都是 1；前端 e2e 守）。
- **skills 3 份、65 行、工具 18 支**：達到（測試守）。
- 2026-11-07 已問過使用者：S7／S8 的缺口**接受、記在票上封存**（不再開票）。原因見研究文檔 §8：S7 的 7 次是模型在「先看有哪些字幕組」那一步多搜；S8 的 6 次是 anthropic 把「幫我找」讀成「有什麼可下載」，同一接口另一輪是 0，屬同一模型的判斷變異。

### 品質與新發現

- **S1／S6 訂閱綁錯季（新發現，已排 M6 第一張票）**：`rss.subscribe` 用作品的 `first_air_date` 比對 Mikan，同一個 TMDB 條目、Mikan 每季各一頁時（《黑色五葉草》第二季、《葬送的芙莉蓮》第二季）挑到第一季的番組，backfill 送出 100／39 筆舊集；模型事後自己發現並刪掉訂閱。缺陷、證據與修法方向寫進 **brief §20.29**；使用者決定不在這張票加票（驗收票維持最後一張），M6 開工拆票時第一張就是它，progress.md 的「M6 準備」列已寫明。
- S1 的基準是乾淨訂閱、S6 的基準是停在「要哪個字幕組」；這次兩個情境都多了一筆錯的送單。品質上比基準差，差別只在上面那一條。
- S2 系列變貴但品質沒差：同樣八個情境的工具 91→123（anthropic）／81→125（openai）、input 994K→2.08M／842K→1.55M，帳單反而從 $0.104→$0.082、$0.085→$0.069（多送的是快取讀）。S2-mushoku 連「只要列清單」都先搜了 20 次（基準 0）。
- S2 變體標記：無職轉生兩邊都標第 2 季（季粒度，基準是 cour 粒度），HxH 三季都提到，**漏標 0**；`unchecked` 固定字樣只有 openai 一次照寫，anthropic 寫「未核對」——判準是逐字稿，不是 summary 的 `phrase_seen`。

### 真服務 e2e：未綠，等 11b

三次 `uv run --env-file .env python -m tests.e2e.stack`（2026-11-07 UTC 約 12:35–13:05、13:10–13:51、13:53–14:23）都是 **27 passed、1 failed**，紅的是同一條：

```
FAILED tests/e2e/test_5_m4_notify.py::test_an_rss_hit_tells_the_crew_it_is_downloading_then_ready_to_watch
AssertionError: timed out after 600s waiting for the ready-to-watch notice
```

- 三次的斷言一模一樣（`tests/e2e/test_5_m4_notify.py:252` 的 `_arrives(..., 600)`）；同一條裡「正在下載」有到、`resolved()`（帳本那一列有 `jellyfin_item_id`）也過，只有「可以看了」沒在 600 秒內送到 `BOSUN`。
- **不是這次改動造成的**：main 的 nightly e2e 也紅在同一條——2026-11-06（run `42310408822`）是同樣的「600s waiting for the ready-to-watch notice」、2026-11-05（run `42131140979`）是同一條測試的下一步「120s waiting for the admin's ready-to-watch notice in Chinese」。那兩次都早於 M5.6 的第一個 commit（2026-11-07 08:43 UTC，`f4a234b4` 起）；`berth/pipeline/` 與 `berth/services/notify.py` 自 `v0.5.0` 起沒有改過（`git diff --stat v0.5.0..HEAD`）。
- 查到的線索（還沒定根因）：`resolver._announce` 只在 `_all_found` 不是 `None`、且這一筆 Job 還沒有 `jellyfin_item_resolved` 事件時呼叫 `queue_ready`；`queue_ready` 在沒有 Route、沒有收件人、或組內容丟例外時回 0（後者會寫 log，三輪的容器 log 都沒有那一行）；送出時 `send_due` 才問 Jellyfin 看不看得到那個媒體庫。三次的容器 log 也沒有看到「ready notification not queued」。
- **環境沒有留住**：`tests/e2e/stack.py` 不論結果都 `down --volumes`，三次跑完都已經拆掉；11b 要重現得自己再跑一次。
- 前端 e2e（`pnpm -C web e2e`，48 個 project）**102 passed、1 skipped**，含「AI 從沒設定過」的 `healthy` 情境與確認卡、面板兩條。

依協調者 2026-11-07 的決定：這一項**不勾**、**不封存**，插一張 11b 修它；修完合併 main、重跑 `pytest -m e2e` 與最後一輪檢查之後，再回來封存。

### 檢查（2026-11-07）

- `uv run pre-commit run --all-files`：13 個 hook 全過（ruff、format、mypy、import-linter、prettier、eslint、knip…）。
- `uv run pytest -n auto`：**5804 passed、1 skipped**。
- `pnpm -C web exec vitest run`：**2460 passed**（134 檔）。
- `pnpm -C web e2e`：**102 passed、1 skipped**（48 個 project；跳過的是 `schedule` 的窄版面板，既有）。
- 真服務 e2e：**27 passed、1 failed**（上面那一節；待 11b）。
- `uv run berth bench`：overall 904 檔、**auto_wrong 0**（anime 0、tv 0、movie 0）。
- CHANGELOG `[Unreleased]` 補了三條：`contains`、單季季記號、助理側面板拖寬（其餘 M5.6 的條目各票已寫）。
- 同輪文件：brief §14／§20.28／新增 §20.29、plan §6〈agent〉／§7〈確認卡〉（票 03、04、07–09 已改）、`CONTEXT.md`（票 07）、`scripts/experiments/README.md`（票 02 與這張票）。

### 11b 之後：綠（2026-11-08）

11b（`179b8856`，修的是測試：5 分鐘合併窗把第 5、6 集併成一則 `S01E05–E06`，舊斷言只找 `S01E06`；改在 `tests/e2e/harness.py` 讀季集範圍）合併後，這一輪重跑：

- `git merge main`：預設合併訊息，`87342a12`；合併後 pre-commit 的 commit-message hook 也過。
- 真服務 e2e（`uv run --env-file .env python -m tests.e2e.stack`）：**28 passed、0 failed**（2096 秒）。
- `uv run pre-commit run --all-files`：13 個 hook 全過。
- `uv run pytest -n auto`：**5812 passed、1 skipped**。
- `pnpm -C web exec vitest run`：**2460 passed**（134 檔）。
- `pnpm -C web e2e`：**102 passed、1 skipped**（48 個 project）。
- 封存前後另跑 `tests/unit/test_progress_rules.py`、`test_reading_budget.py`、`test_scratch_specs.py`：43 passed。

### 剩下的

- 無：`pytest -m e2e` 已綠、`docs/archive/m5.6.md` 已封存（2026-11-08）。

## 舊流程的資料

- 舊編號：M5.6 票 11（`.scratch/m5.6/issues/11-m5.6-acceptance.md`）
- 舊票的 Blocked by：01–10、10b、11b

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-11-07 | M5.6 11 驗收 | 真模型 26 列 $0.189；13 列卡 Route 選 1 次；S7／S8 的 anthropic 未達目標（使用者接受）；S1／S6 訂閱綁錯季排 M6 第一張票；真服務 e2e 27/28（既有的「可以看了」）待 11b | 等使用者：11b 修好 e2e 之後回來重跑與封存 |
