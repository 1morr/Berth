---
status: done
phase: 9
feature: 新番與追更
needs: [308]
---
# M5.5 驗收

把 spec〈驗收〉逐條對到證據，然後封存這個里程碑、交棒給 M6。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

把 spec〈驗收〉逐條對到證據，然後封存這個里程碑、交棒給 M6。

## Approach

1. spec〈驗收〉逐條對到一條測試或一次 playwright 實跑，缺的補上；對照表記在 Comments。
2. 關掉 AI 時整個里程碑照樣可用（brief §17）：沒設 provider 跑一次前端 e2e。
3. 真服務 e2e：`pytest -m e2e`，確認既有的 e2e 沒被弄壞。`berth bench` 跑一次，`auto_wrong` 不比 M5 驗收時高。
4. spec〈共同規則〉「同輪要改的文件」逐項確認都改了；CHANGELOG。
5. 要不要發版、push，先問使用者。
6. **封存這個里程碑**（progress.md〈寫法與封存〉）：列與條搬到 `docs/archive/m5.5.md`，用 `scripts/docs_moved_lines.py` 證明遺失 0；里程碑表改成「已驗收（日期）」；session 紀錄加一列 `M6 準備`，「下一步」寫 `/to-tickets docs/plan.md 拆 M6 的票`。

## Done when

- [x] spec〈驗收〉每一條都有對應的測試或實跑紀錄（列在 Comments）
- [x] 關掉 AI 的前端 e2e 綠；`pytest -m e2e` 綠；`berth bench` 數字貼上
- [x] 全部檢查、pytest、vitest、前端 e2e 綠；CHANGELOG 已更新
- [x] 已封存到 `docs/archive/m5.5.md`（遺失 0），progress.md 最後一列的下一步是 M6 的開工指令

## References

- spec〈驗收〉〈共同規則〉；brief §17 的 M5.5 列；`docs/progress.md`〈寫法與封存〉；`docs/development.md`〈全部檢查〉〈e2e〉〈前端 e2e〉

## Evidence

舊流程在 `c96bfb96`（2026-11-04）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 2026-11-04 spec〈驗收〉逐條對照

| 驗收 | 守它的測試或實跑 |
| --- | --- |
| 頁首（一般使用者五項、admin 多待處理）；舊網址與週報連結打得開（桌機與 390px） | e2e `navigation.spec.ts`「管理員：五個導覽項帶件數、帳號選單用鍵盤開關、舊網址都打得開」（含 `/rss`、`/review`、`/issues`、`/settings`、`/health`、`/weekly`、`/weekly/{id}`）與「一般使用者：探索、新番（不帶件數）、媒體庫、下載與帳號選單，件數端點 403」，project `navigation` / `navigation-390`；`weekly.spec.ts` 從帳號選單進週報 |
| 時間表列本週新番，未訂閱的卡片訂閱後變「已訂閱」 | e2e `schedule.spec.ts`「時間表：點未訂閱的卡片進作品頁訂閱，下一次打開那張卡變「已訂閱」」；`tests/integration/test_schedule.py::TestTheWeek::test_each_episode_sits_on_the_day_tmdb_says_it_airs`、`::TestTheCache::test_subscribing_shows_on_the_next_opening_without_refetching` |
| 10/28 播出：10/30 不開、10/31 開、入庫後收 | `tests/integration/test_sweep_overdue.py::TestTheGroupHasNotReleasedIt::test_two_days_after_the_day_after_airing_then_closed_once_imported`；`tests/unit/test_overdue.py::TestWhenItIsLate::test_two_days_after_the_day_after_it_aired` |
| 別組或手動已入庫那一集不開 | `test_sweep_overdue.py::TestTheGroupHasNotReleasedIt::test_another_group_or_a_manual_download_brought_it`；`test_overdue.py::TestWhichEpisodesCount::test_an_imported_episode_is_not_late_whoever_brought_it` |
| 停滯或入庫失敗開一件並說卡在哪、入庫後收；追更頁寫「下載停滯」 | `test_sweep_overdue.py::TestWhereItIsStuck::test_stuck_past_the_threshold_says_where_then_closes_once_imported`（`STALLED`、`IMPORT_FAILED`）；`tests/integration/test_keeping_up.py::TestLate::test_a_stalled_download_says_stalled_not_downloading`；`KeepingUpPage.test.tsx`；e2e `tracking.spec.ts`（斷言有「下載停滯」、沒有「下載中」）與 Issue 頁那條 |
| 下載在動、等審核、Job 有開著或被忽略的 Issue 時不開；那件收掉後下一輪開 | `test_sweep_overdue.py::TestAlreadyBeingHandled::test_moving_or_awaiting_review`、`::test_a_job_an_issue_speaks_for_opens_on_the_next_round_once_it_closes`（開著、被忽略）；`test_overdue.py::TestWhatIsAlreadyBeingHandled` |
| Discord 寫作品名與晚的集（zh-Hant、en），超過五部「等 N 部」 | `tests/integration/test_notify_overdue.py::TestTheWaveNamesTheWorks`：`test_one_late_work_names_its_title_and_episodes`、`test_english_from_a_real_sweep_uses_the_english_title`、`test_past_five_works_the_rest_is_a_count`、`test_english_rest_and_next_run` |
| 沒接 Discord 時 Issue 照開、追更頁有提示；收得到的看不到 | **本票補** `test_notify_overdue.py::TestWithoutDiscord::test_the_issue_still_opens_and_nothing_is_sent`（沒有 bot、有 bot 沒填 ID 兩種：巡檢照開、看守與送出各一輪什麼都沒送）；提示：`KeepingUpPage.test.tsx`「沒接 Discord 時頁首說遲到只在這裡」「收得到通知的管理員看不到提示」、e2e `tracking.spec.ts` |
| Re:Zero 停播 56 天是 `next_run`、14 天仍是 `late` | `test_overdue.py::TestNextRun::test_rezero_after_the_56_day_break_is_the_next_run`、`::test_a_14_day_break_in_the_same_run_is_still_late`；經巡檢：`test_sweep_overdue.py::TestNextRunThroughTheSweep::test_a_long_break_opens_next_run` |
| `series_finished` 為真仍開；播出超過 60 天不開 | `test_sweep_overdue.py::TestTheGroupHasNotReleasedIt::test_series_finished_is_not_read`；`test_overdue.py::TestWindow::test_sixty_days_after_the_last_late_episode_aired_it_stops`；`test_keeping_up.py::TestDormant::test_sixty_days_after_the_last_missing_episode_it_is_put_away` |
| 刷新失敗：開著的不收、不開新的 | `tests/integration/test_sweep_refresh.py::TestAFailedRefresh::test_an_open_issue_is_not_closed`、`::test_a_new_issue_is_not_opened` |
| 一輪 TMDB 請求數有上界；`/waiting`、`/schedule/tracking` 對一般使用者 403 或導向 | `test_sweep_refresh.py::TestHowMuchItAsks::test_fresh_and_finished_works_are_skipped`；`tests/integration/test_auth_api.py::TestWhoEachEndpointIsFor::test_an_ordinary_user_is_refused`（含兩支）；`test_waiting_api.py`、`test_schedule_api.py::test_keeping_up_is_for_admins_only`；導向：`KeepingUpPage.test.tsx`、e2e `tracking.spec.ts` |
| 播出日比對：照字面早 8 天放行並記理由、10 天擋、有換算 7 天擋；16 列全放行；`auto_wrong` 不升 | `tests/unit/test_parser_airing.py::TestSimulcastLead`（`test_a_literal_row_eight_days_ahead_passes_with_both_dates`、`test_nine_days_is_the_edge`、`test_a_worked_out_row_seven_days_ahead_is_still_held`）；`tests/unit/test_simulcast_rows.py`（`test_all_sixteen_rows_are_there`、`TestProductionRows::test_passes_the_air_date_check_with_a_note`）；`tests/unit/test_bench.py::TestThresholds`；本票 `berth bench` 實跑 `auto_wrong` 0（下面） |
| 第一批：照字面先行由系統確認；累計編號（夜櫻 40 → S2E13）由系統確認；重數推測與其他絕對編號仍等人 | 解析器層：`tests/unit/test_simulcast_rows.py::TestProductionRows::test_the_first_batch_vouches_for_it`、`tests/unit/test_parser_first_batch.py::TestCumulativeReadings`、`::TestRealReadings`（重數、虛擬季、兩季的只寫集號）。**經 services 的整合測試（本票補）**：`tests/integration/test_first_batch.py::TestSimulcastAndCumulativeReadingsConfirm`——照字面早 7 天、累計編號 S2 - 23/24 都由系統確認，累計編號下一集在發佈前已播的對照組等人；變異（3b 讀法關掉）累計那條紅 |
| 升級後自動重算 | `tests/integration/test_replan_outdated.py`：`test_an_old_review_is_planned_again_with_the_new_rules`、`test_what_a_person_decided_or_what_is_in_the_library_is_left_alone`（`edited_by_hand`、`undone_by_audit`、`already_imported`）、`test_a_restart_on_the_same_version_plans_nothing_again`（`client.requests == []`）、`TestStartup` |
| 模型清單：未存的 DeepSeek 網址、不帶 key 不連外；按鈕才問端點；問不到退回並說明；改網址清單不留 | `tests/integration/test_ai_settings_api.py::TestSuggestedModels::test_the_suggestions_follow_the_typed_address_before_it_is_saved`、`::TestFetchingModels`（`test_the_models_come_from_the_endpoint_on_the_form`、`test_a_failure_falls_back_to_the_price_table_and_says_why`）；`AiSettingsPage.test.tsx` 四條（建議、取得、問不到與改網址、改 key） |
| key 只送到存它的端點 | `test_ai_settings_api.py::TestFetchingModels::test_a_changed_address_with_a_blank_key_sends_no_key`、`::TestSavedKeyStaysOnItsEndpoint`（測試連線、儲存兩種 `enabled`、同網址沿用、留空等於官方網址）；`AiSettingsPage.test.tsx`「key_missing：標在 key 欄下」 |
| `web_search` 清單；串流與重新載入都沒有 `encrypted_content`；模型歷史不受影響 | `tests/integration/test_agent_web_search.py::TestTheBrowserGetsNoSealedContent`（串流、重連、重新載入、`test_the_model_still_gets_it_back`）；`ToolCall.test.tsx`；e2e `agent.spec.ts`「網路搜尋：展開看到標題、網址與日期…」 |
| 清掉再填回 Tavily：`/status`、工具清單、步驟頁 | `test_agent_web_search.py::TestTheSearchToolsRightNow::test_clearing_and_refilling_the_tavily_key_shows_at_once`；`RunPage.test.tsx`「每一次模型呼叫送出了哪些工具」 |
| 推理：收起、重新載入還在；預設 `medium`；DeepSeek 低高帶 effort、關帶 disabled；OpenAI 認不得的不帶 | e2e `agent.spec.ts`「推理：收在預設收起的一格…」；`Reasoning.test.tsx`；`tests/integration/test_agent_reasoning.py::TestReasoningReachesThePanel`；`test_ai_settings_api.py::TestReasoning::test_it_is_medium_until_set`、`::test_settings_saved_before_reasoning_existed_read_back_as_medium`；`tests/integration/test_ai_adapter.py::TestReasoning`（三支） |
| 對話清單：換瀏覽器接上最近、「對話」與 `/history` 切回、新對話重新整理仍空白、看不到別人的 | e2e `agent.spec.ts`「對話清單：換瀏覽器接上最近的一段…」；`AgentPanel.test.tsx` 三條；`tests/integration/test_agent_conversations.py::TestTheList::test_nobody_sees_anyone_elses`、`::TestHistoryCommand::test_it_lists_only_your_own` |

對照由子代理（sonnet）逐條 grep 找出，引用的 27 個測試名與 6 條 e2e 標題我再 grep 過一次都在。找到兩個缺口，本票補上（上表標「本票補」）。

### 2026-11-04 關掉 AI 的前端 e2e

演練伺服器只有帶 `ai_script` 的情境（`agent`）會寫 `AiSettings(enabled=True)`，也不讀 `AI_*` 環境變數（`scripts/fake_setup_server.py`）。M5.5 的 `weekly`（頁首）、`schedule`、`tracking`、`rss-simulcast` 都是從沒設過 provider 的 Berth。本機 shell 沒有 provider 的環境變數（只有無關的 `AI_AGENT`）。`pnpm -C web e2e`：100 passed、1 skipped（`schedule.spec.ts` 的開面板那條在 390 寬照設計跳過）。

### 2026-11-04 CHANGELOG 與發版

`[Unreleased]` 少了票 01–06（key 防護、模型清單、搜尋結果、地上波先行、累計編號、升級後重算），本票補上。使用者定發 v0.5.0（協調者轉達）：照 `docs/development/release.md` 第 1 步，`[0.5.0] - 2026-11-04`，升級說明從 0.4.1 寫起（0.4.2-rc1 是演練、程式相同）：兩個 migration、升級後自動重算、第一次巡檢可能開遲到、推理程度預設中（0.4.1 什麼都不送，`git grep` 過）。`pyproject.toml` 0.5.0、`uv lock`。**沒打 tag、沒 push**：合併、push `main`、tag 與發版後確認由協調者做。

### 2026-11-04 共同規則「同輪要改的文件」

逐項 grep 過都已在各票改好：brief §9.1（`episodes_overdue` 那一列與說明）、§13（頁首、時間表、追更三列）、§15（累計編號、照字面共用定義）、§20.26（模型清單實測）；plan §2.1（`overdue_days`）、§2.4（Issue 表、收件條件）、§2.6（`tools_json`）、§3.1（`review → completed` 的啟動觸發）、§6（`/settings/ai/models`、`/waiting`、`/schedule/tracking`、`/agent/conversations`）、§7 路由表；`CONTEXT.md`（Overdue、Keeping up、Next run、時間表、Issue 型別）；`DESIGN.md`〈Layout〉〈Navigation〉與時間表、追更兩節；`parser/airing.py`、`parser/first_batch.py` 開頭的條件說明。

### 2026-11-04 code-review（`dbbc8875` 之後，兩軸各一個 opus 子代理）

已處理：CHANGELOG「早 9 天以內…記一條理由」改成早超過 2 天才記（`parser/airing.py` 是這樣）；補票 14 的放送時刻與評分；頁首那句「後兩者只有管理員」改正（下載每個人都有，帶件數的是新番與待處理）；地上波先行補「第一批也由系統確認」；幾行折行過寬。`TestWithoutDiscord` 的 `no_bot` 變體原本管理員也沒填 ID、兩個變體測的是同一件事，改成有 ID 沒 bot。測試類別 `TestM55Readings` 改成照行為命名。

未處理（判斷題）：
- `cumulative_feed` 用 monkeypatch 改 `test_rss.ITEMS`、`test_rss.release_file`、`test_series_review.FEED` 三個模組全域。要換成參數得改 `delivered`、`run_pipeline`、`finish_downloads` 三支共用的 helper 與它們所有的呼叫端，超出驗收票。哪天 import 方式改了導致 patch 失效，檔名會回到 `- 11`、`- 12`，累計那條會紅、不會假綠。
- `aired_on` 與同檔 `one_undated`、`test_series_review.undated` 形狀相近（改某幾集的播出日），沒合併。
- 累計編號的對照組只斷言沒確認，沒斷言是「下一集已播」擋的；它與正向那條只差第 12 集的播出日，原因由這個對比確定。
- 升級說明的「審核佇列會自動重算一次」與〈Changed〉那一條內容重複：前者是升級時要知道的，留著。

### 2026-11-04 驗證輸出

真服務 e2e（`uv run --env-file <主目錄 .env> python -m tests.e2e.stack`，自己的 `berth-e2e` 專案，不碰試跑環境）。**第一次紅**：28 個全是 setup error，`conftest.py` 冷啟動閘門「services were already up: the cold start was not exercised」——精靈開始時三個服務第一次測就連上。當時本機同時在跑 pytest 與 vitest。CI 的 nightly e2e 在 2026-11-03 23:27 與 2026-10-30 22:25 紅在同一行（M5.5 開工前就有），中間三次綠；這是閘門的時間依賴，不是產品退化，沒在這張票修。機器空下來後單獨重跑：

```
test +  0.1s jellyfin=bundled/waiting/starting
test +  2.1s jellyfin=bundled/ok/setup_pending
tests/e2e/test_1_m1_pipeline.py ......                                   [ 21%]
tests/e2e/test_2_m15_library.py ......                                   [ 42%]
tests/e2e/test_3_m2_repair.py .....                                      [ 60%]
tests/e2e/test_4_m3_rss.py .......                                       [ 85%]
tests/e2e/test_5_m4_notify.py ....                                       [100%]
======================= 28 passed in 2097.70s (0:34:57) ========================
```

`uv run berth bench`（M5 驗收時與 M5.5 各票都是 0）：

```
overall   904    904/904   270/270  247/247     255           0           84      0       42                 123            37                363
high: 0/112 wrong (0.0%)  medium: 0/143 wrong (0.0%)
```

（欄位依序是 files、classify、tags、confidence、auto_correct、**auto_wrong 0**、review、missed、…）

其餘：`uv run pre-commit run --all-files` 全過；`uv run pytest` 5716 passed、1 skipped、28 deselected；`pnpm -C web test --run` 133 files、2436 passed；`pnpm -C web e2e` 100 passed、1 skipped；`docs_moved_lines.py HEAD docs/progress.md -- docs/archive/m5.5.md` removed 52、found 52、missing 0；發版相關 `test_changelog_released`、`test_release_gate`、`test_readme_docs` 綠。

給協調者：冷啟動閘門的偶發紅會讓 tag 上的 Release run 的 e2e 段紅；照 `release.md` 按「Re-run failed jobs」重跑同一個 commit。要根治得另開一張票查時序（例如 Berth 起得比 Jellyfin 慢時第一次測就全連上），沒在驗收票做。

## 舊流程的資料

- 舊編號：M5.5 票 20（`.scratch/m5.5/issues/20-m5.5-acceptance.md`）
- 舊票的 Blocked by：19

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-11-04 | M5.5 20 驗收 | spec〈驗收〉逐條對到測試，補沒接 Discord 照開與第一批兩種讀法的整合測試；真服務 e2e 28 passed（第一次冷啟動閘門偶發紅，同 CI 11-03）、bench auto_wrong 0；CHANGELOG 定 0.5.0 | 新 session 下 `/to-tickets docs/plan.md 拆 M6 的票` |
