---
status: done
phase: 7
feature: AI 助理
needs: [247, 255]
---
# 用量頁與每輪步驟頁

使用者決定不以總花費停用 AI，所以要看得到用了多少、哪裡在燒。每一輪的步驟頁則是除錯與信任的依據：AI 做了什麼、為什麼停。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

使用者決定不以總花費停用 AI，所以要看得到用了多少、哪裡在燒。每一輪的步驟頁則是除錯與信任的依據：AI 做了什麼、為什麼停。

## Approach

1. **先 `/impeccable shape`**：用量頁（admin）與步驟頁。
2. **用量頁**：
   - 每日 token（新的 input、快取讀、快取寫、output）、快取命中率、估計費用、網搜次數。
   - 各種防護觸發的次數、被擋下的工具呼叫數。
   - 價格未知的模型寫「未知」。
3. **步驟頁**：一輪裡每一次模型呼叫與工具呼叫，各自的 token、耗時、結果（含被擋的理由），以及停止原因。從側面板每一則回覆連得過來。
4. **花費提醒**（只提醒、不停用）：
   - 使用者自訂的每日提醒值。
   - 近 14 天日中位數 5 倍的異常提醒。
   - 出現在用量頁與側面板，不推 Discord。
5. 一般使用者看得到自己的對話步驟，看不到用量頁。

## Done when

- [x] shape 文件在、實作照它
- [x] 用量頁的數字與 `ai_calls` 加總一致（測試）
- [x] 步驟頁看得到被中止那一輪的數字（實跑，附截圖）
- [x] 提醒門檻與異常提醒有測試；不會停用 AI
- [x] i18n zh-Hant 與 en；全部檢查、pytest、vitest 綠；DESIGN.md、CHANGELOG、progress.md 已更新

## References

- plan §11.6〈分段〉第 8 段；brief §6.10（花費只提醒）、§14；`docs/research/m5-ai-direction-2026-10-27.md` C5；`docs/research/m5-prototype-2026-10-27.md`〈數字〉那一節（頁面要回答的就是這些問題）

## Evidence

舊流程在 `3d6d0cf3`（2026-10-28）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-27 票 17 交接：網搜次數＝`ai_calls.web_searches`（伺服器端）加 `ai_tool_calls` 裡 `web.tavily_search` 的 `ok` / `warned`。**畫面要說明網搜費用**：`ai_calls.web_search_cost_usd` 是 `NULL`（`error` 為空）時是價錢不知道——只有 Anthropic 官方端點每次 $0.01，其他端點（DeepSeek 相容端點、自架閘道）搜了但沒算進 `cost_usd`；Tavily 花的是使用者 Tavily 帳號的 credit，不在估計費用裡。
- 2026-10-27 票 18 交接：`ai_runs` 多一欄 `kind`（`chat` / `compaction`，migration `e6b2d9a4c731`）。壓縮的摘要是自己的一列（`requests = 1`、一列 `ai_calls`、`continues` 永遠是 `NULL`），自動壓縮的那一列 `started_at` 比觸發它的那一輪晚。用量頁的「每輪」只數 `chat`，費用與 token 的合計要含 `compaction`（側面板的 `/usage` 就是這樣算的，`services/slash._usage`）；步驟頁要不要列壓縮由這張決定。
- 2026-10-27 票 21 完成：shape 在 `docs/specs/m5/usage-and-run-shape.md`（使用者選定入口是設定分頁「用量」、提醒值在用量頁就地設、異常的中位數只算有用量的日子且至少 3 天、側面板的提醒只給管理員）。實跑截圖在本目錄（`steps-*.png`、`usage-*.png`、`stopped-in-panel-*.png`，1280 與 390；`pnpm -C web e2e` 的 `agent` 情境說「一直查」重現）。
- 2026-10-27 code-review 已修：`tally` 把知道的 0 當成不知道（加 `counted`）、命中率把不知道的快取讀當 0、正式環境分日用固定偏移（跨夏令時錯一天）、`/agent/status` 每次讀整份 30 天（改 `usage.today_alerts`）、步驟頁的名字只給管理員、費用「+未知」說出幾次、aria-label 走 i18n、`Tally.merge`、提醒值 0 的提示。
- 2026-10-27 code-review 沒處理（判斷過）：
  - ~~出錯沒有回應的呼叫在用量頁算「費用不知道」~~（2026-10-27 協調者推翻：沒有 token 就沒有花費可算，用量頁與提醒都不數它；`ai_runs.cost_usd` 的合計不變）。
  - 「新的 input」只扣掉知道的快取寫：OpenAI 相容接口不報快取寫，那部分算在新的 input 裡。
  - 壞味道留著：`RunPage` 的 `STOP_CHIP` 與 `usage/labels.ts` 的 `STOP_TEXT` 兩張表（一張是色塊、一張是說法）；`usage/alerts.ts` 的 `where` 旗標；「窄版先收起面板」的 `onClick` 在面板兩處；`api/agent.py` 從 `api/usage.py` 拿 `SpendAlertOut`。票 22 的 UI 收尾（critique / audit / polish）可以一起看。
- 2026-10-27 合併票 18（協調者）：照它的交接，用量頁的「每輪」只數 `chat`、合計含 `compaction`（測試 `TestCompactionRuns`）；步驟頁不另列壓縮。Tavily 的計數規則與 `/usage` 共用 `services.usage.tavily_searched(_sql)`。

## 舊流程的資料

- 舊編號：M5 票 21（`.scratch/m5/issues/21-usage-and-run-pages.md`）
- 舊票的 Blocked by：12, 20

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-27 | M5 21 用量頁與每輪步驟頁 | 先 `/impeccable shape`（`docs/specs/m5/usage-and-run-shape.md`，使用者選定四題：設定分頁「用量」、提醒值就地設、異常基準只算有用量的日子且至少 3 天、側面板提醒只給管理員）。**domain** `spend.spend_alerts`（每日提醒值、近 14 天日中位數 5 倍）。**service** `services/usage.py`：`read_usage`（近 30 天依伺服器時區逐日，快取讀寫與費用是 `Tally`＝知道的加總、幾次知道、幾次不知道；命中率只算快取讀知道的那幾次；防護與工具結果計數；最新 20 輪；價目）、`today_alerts`（`internal`，`agent.read_status` 給管理員的 `spend_alerts`）、`read_run`（`audience=user`，別人的 `run_missing`）、`set_spend_alert`（`settings.ai.daily_alert_usd`）。**API** `GET /settings/usage`、`PUT /settings/usage/alert`、`GET /agent/runs/{id}`，`AgentStatusOut.spend_alerts`；每一則助理訊息帶 `metadata.runId`（串流開頭的 `start` 與重新載入的 `ModelResponse.run_id`；停下的說明那一則補上 `run_id`），`gen:api`。**前端** `UsagePage`、`RunPage`、設定分頁「用量」、側面板每一輪最後一則的「步驟」與管理員的提醒，i18n 雙語。演練 `agent` 情境多「一直查」（重複呼叫第 4 次中止），e2e 一條（1280 / 390）走面板 → 步驟頁 → 用量頁，截圖在票目錄。code-review 兩軸：修了知道的 0 被當成不知道、命中率把不知道當 0、正式環境跨夏令時分錯日（time-machine 換 `TZ` 的測試，變異驗證過）、status 每次讀 30 天；其餘記在票的 Comments。驗證：pre-commit 全過、pytest 4877 passed / 1 skipped、vitest 2243 passed、`agent` 的 e2e 4 passed | 票 22 M5 UI 收尾（新 session） |

### 這張票的決定與偏差

- 2026-10-27 M5 21：**異常提醒的中位數只算有用量的日子、至少 3 天**（使用者選定，brief §6.10 已寫）：照字面把沒用的日子算 0，家用幾天才問一次時中位數常是 0，每一次使用都會變成異常。費用只用知道的那部分比。
- 2026-10-27 M5 21：**價目維持只看模型名**（票 09 留給這張決定）：只在官方 base URL 下套用的話，走 Anthropic 接口的 DeepSeek 相容端點（使用者實際在用的那一組）就全變成「未知」；用量頁的「費用怎麼算」說明自架閘道上同名的模型照表上的價估。
- 2026-10-27 M5 21：**「從側面板每一則回覆連得過來」的一則回覆是一輪**：重新載入後一輪拆成好幾則 UI 訊息，「步驟」只掛在最後一則。命令名是 `usage.set_spend_alert`（shape 原寫 `ai.*`），status 的提醒是清單 `spend_alerts`（兩種可同時出現）；shape 已改。
- 2026-10-27 M5 21：**正式環境分日照系統時區逐一換算**（`astimezone()` 不帶參數），不拿 `datetime.now().astimezone()` 的固定偏移：30 天裡跨過夏令時的那幾天會差一小時（code-review 提出）。
- 2026-10-27 M5 21（協調者）：**提醒看不見費用未知的呼叫，畫面要說出來**：模型不在價目表上時每日提醒與異常永遠不響。`SpendCheck` 帶 `unknown_today` / `unknown_before`（前 14 天），用量頁與側面板（管理員）在有未知時多一塊 `neutral`「費用未知」；`AgentStatusOut.spend_alerts` 換成 `spend`（一般使用者 `null`）。~~出錯沒有回應的呼叫也算未知~~（同日協調者推翻，見下一條）。
- 2026-10-27 M5 21（合併票 18）：**用量頁的「輪」只數 `kind = chat`**，壓縮的摘要不算一輪，但它的 token 與費用照算（逐日表本來就從 `ai_calls` 加）；步驟頁不另列壓縮（沒有回覆連到它，id 打得開但不是入口）。**Tavily「真的搜了」的規則只有一份**：`services.usage.tavily_searched`（與 SQL 版 `tavily_searched_sql`），用量頁、步驟頁與 `/usage`（`services.slash`）共用。`/usage` 是一段對話的合計、用量頁是逐日，其餘讀取不重疊。
- 2026-10-27 M5 21（協調者）：**出錯、沒有回應的呼叫不算費用未知**：沒有 token 就沒有花費可算；之前把它算成未知，一次出錯就讓有價目的模型連掛兩週「提醒沒算進」。用量頁的逐日費用與 `spend_check` 都只數「有回應、價目查不到」的（`TestFailedCallsAreNotUnknownCosts`）。`ai_runs.cost_usd`（一輪的合計、步驟頁的總費用）仍照票 11 的記帳：有一次沒有回應就是 `NULL`，沒有改。
