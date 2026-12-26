---
status: done
phase: 7
feature: AI 助理
needs: [246]
---
# 其餘防護

票 11 做了基本防護：次數、token、重複呼叫、並發。剩下的是讓失控停得下來、停下來說得清楚。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

票 11 做了基本防護：次數、token、重複呼叫、並發。剩下的是讓失控停得下來、停下來說得清楚。

## Approach

1. **無進展與乒乓**：A-B-A-B 交替、狀態雜湊不變時停下。門檻參考實測：單輪最多 9 次模型呼叫屬於正常。
2. **工具結果截斷**：單筆結果有上限，超過的給摘要和「還有 N 筆」。
3. **provider 斷路器**：連續 5 次失敗暫停 15 分鐘。側面板說明原因，背景的東西退回 M4 行為。
4. **停下來之後**：對話裡留一則說明（哪一條防護、做到哪），使用者可以按一次「繼續」。
5. 每種防護觸發時記在 `ai_runs` 的停止原因，用量頁（票 21）數得到。

## Done when

- [x] 每一種防護各有一條觸發測試，停止原因正確
- [x] 「繼續」只能按一次（測試）
- [x] ~~斷路器開與關的狀態在側面板看得到（playwright 實跑）~~ 搬到票 22（2026-10-27 使用者決定：側面板是票 12，還沒做）；這張做了 `GET /agent/status` 與它的測試（開、關、一般使用者看得到）
- [x] 全部檢查、pytest、vitest 綠；progress.md 已更新

## References

- plan §11.6〈已定〉的防護表；brief §6.10；`docs/research/m5-ai-direction-2026-10-27.md` C3；`docs/research/m5-prototype-2026-10-27.md`〈實跑才抓到的問題〉第 5、8 點

## Evidence

舊流程在 `0bda3cc5`（2026-10-27）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- **收尾（票 22）**：側面板的兩塊 UI：斷路器開與關的狀態（讀 `GET /agent/status` 的 `paused_until`，一般使用者也看得到；管理員另有 `pause_error` 說是什麼錯）、防護停下時的「繼續」（`data-stop` 或對話的 `stop` 裡 `continuable` 是真才畫；按下去送一則按鈕上的字、body 帶 `continues: <turn_id>`；`not_continuable` 時收掉按鈕）。
- 斷路器的狀態在程序裡，重啟就清掉；多個 worker 的部署各數各的（Berth 是單一程序）。
- 被暫停擋下的那幾次沒有 `ai_runs` 的列（同 `ai_disabled`、`busy`）：用量頁數得到的是「暫停了幾次」（`circuit_open`），不是「擋了幾次」。要數後者的話票 21 再決定記在哪。
- 截斷沒有停止原因（它不停），用量頁數 `ai_tool_calls.truncated`。
- code-review（兩軸）修了：被擋下的呼叫被算成有進展（有 repro 測試）、`IntegrityError` 一律翻成「繼續不了」（只在帶 `continues` 時才翻；同時建同一段新對話的競爭不好在測試裡重現，沒有測試）、`_preview` 上限小於 2 時不會停、改名避開 CONTEXT.md 的 run 與 Resume（新詞 **Continue**）、`/agent/status` 多 `pause_error`（只給管理員）、乒乓與無進展收成 `agent_guards.Progress`、截斷又重複時不再包兩層 `result`。
- 協調者補的：「繼續」接的是票 11 `Turn._kept` 存的歷史，原本沒有測試守。`test_a_stopped_turn_keeps_every_step_that_finished`：兩步工具之後被 `request_limit` 停下，存著的歷史有兩組呼叫與結果、最後是停止說明、沒有缺結果的呼叫；把 `_kept` 改成只留 history + prompt 會紅（驗過）。
- 合併票 19 時看過：`skills.load_skill` 回的 SKILL.md 也經過結果截斷（12,000 字）；現有四份最大 3.1 KB，skills 沒有長度上限，寫超過的會被截（附「還有多少」），要不要替 skill 另訂上限或豁免留給 skills 那邊決定。
- code-review 提出、沒改的：暫停到期後放過去「試的一輪」沒有限成一輪，同時開的幾輪（不同的人）都會放行；同一步平行叫 [A, B]、下一步又是 [A, B] 也算乒乓（兩次模型呼叫就停）。兩個都照字面，實跑看到再調。`clip` 的上限只量結果本身，`truncated` 與 `note` 的外包另算（幾百字）。

## 舊流程的資料

- 舊編號：M5 票 20（`.scratch/m5/issues/20-remaining-guardrails.md`）
- 舊票的 Blocked by：11

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-27 | M5 20 其餘防護 | **乒乓與無進展**（`Turn._progress`，模型再被叫之前看上一段工具）：最後四次有結果的呼叫 A-B-A-B 而結果不變停 `ping_pong`，連續 3 段都沒有沒看過的（呼叫, 結果）停 `no_progress`，被擋下的算沒新東西、失敗的不算數。**截斷**（`services/agent_guards.clip`）：結果的 JSON 超過 12,000 字從最大的清單或字串砍一半直到放得下，附 `truncated`（`at`／`shown`／`more`）與「縮小範圍再問」，`ai_tool_calls.truncated` 記一筆。**斷路器**（`ProviderBreaker`，`AgentRuntime.breaker`）：一份 provider 設定連續 5 次 `ModelAPIError` 暫停 15 分鐘，讓它暫停的那一輪是 `circuit_open`，期間開輪 409 `ai_paused`，`GET /agent/status` 回 `enabled` 與 `paused_until`。**繼續**：`POST /agent/chat` 帶 `continues`，只有對話的最後一輪、被防護停下的五種、它自己不是續的；串流多 `data-stop`、對話多 `stop`；`ai_runs.continues` 有唯一索引。migration `c4e7a9d2b158`。側面板的兩塊 UI 搬到票 22（使用者決定）。plan §2.6、§6、§11.6，CHANGELOG 同步；`pnpm gen:api`。驗證：pre-commit 全過、pytest 4755 passed / 1 skipped、vitest 2199 passed | `/implement docs/tickets/248-m5-13-confirm-cards.md`（新 session；票 12 已先合進 main） |

### 這張票的決定與偏差

- 2026-10-27 M5 20：**側面板的兩塊 UI（斷路器的狀態、「繼續」按鈕）與 playwright 那一條驗收搬到票 22**（使用者選定）：票 20 只擋在票 11 後面，而側面板是票 12、還沒做。這張做後端、介面與測試，票 12 的 Comments 記了介面。
- 2026-10-27 M5 20：**「繼續」叫 Continue，不叫 resume**（CONTEXT.md 的 Resume 是 Jellyfin 的繼續觀看；code-review 提出）：body 與欄位是 `continues`，停下的資料是 `{turn_id, reason, continuable}`。
- 2026-10-27 M5 20：**「繼續」是一則帶 `continues` 的訊息**（字是按鈕上的），不是另一支端點：`useChat` 的 `sendMessage` 本來就能帶 body，模型也看得到使用者說了「繼續」。一次的意思是**一條停下的鏈只續一次**：續的那一輪再停下就不能再續。只有防護停下的五種能續（出錯、斷路器、關掉連線的重新問就好）。
- 2026-10-27 M5 20：**無進展的「狀態雜湊」是這一輪看過的（呼叫, 結果）**：M5 的工具都是讀取類，Berth 看得到的「進展」只有結果變了沒。門檻 3 段：A-A-A-A 在那之前已由重複呼叫擋下，實測最多 9 次的那一輪每次都換關鍵字、每次都有新結果。
- 2026-10-27 M5 20：**斷路器以一份 provider 設定為單位、狀態在程序裡**：換 key 或模型的人不必等 15 分鐘；它擋的是失控的重試，重啟清掉不要緊。只算 `ModelAPIError`（模型回了怪東西不是 provider 掛了）。plan 說「背景的東西退回 M4 行為」：M5 沒有背景 AI 任務，M6 的背景任務讀同一份 `AgentRuntime.breaker`。
- 2026-10-27 M5 20（合併 main：票 12、17）：**`GET /agent/status` 只留一支**（協調者要求）：票 12 的 `{enabled}`（`agent.ai_enabled`）與票 20 的暫停資訊併成 `agent.read_status`，回 `enabled`、`paused_until`、`pause_error`（只給管理員）；`ai_enabled` 拿掉，兩票的測試照新形狀改。前端 `ReasonSet` 補 `ai_paused`、`not_continuable`，`ai_paused` 目前落到一般的「送不出去」，畫法在票 22。migration `c4e7a9d2b158` 改接在票 17 的 `c3e7a1f9d524` 之後。網搜額度用完被擋下的那一次（票 17）也算無進展的「沒有新東西」，同其他被擋下的呼叫。
