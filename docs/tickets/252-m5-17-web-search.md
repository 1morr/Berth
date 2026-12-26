---
status: done
phase: 7
feature: AI 助理
needs: [246]
---
# 網路搜尋

推薦新番時要看網路上的評價。provider 走 Anthropic Messages 時（Anthropic 官方，或 DeepSeek 的相容端點），伺服器端的 `web_search` 不用新帳號；Chat Completions 沒有，要另接 Tavily。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

推薦新番時要看網路上的評價。provider 走 Anthropic Messages 時（Anthropic 官方，或 DeepSeek 的相容端點），伺服器端的 `web_search` 不用新帳號；Chat Completions 沒有，要另接 Tavily。

## Approach

1. provider 是 Anthropic Messages 時，掛伺服器端 `web_search`（pydantic-ai 的 `NativeTool(WebSearchTool(...))`），限制次數，網域預設一份清單。
2. 設了 Tavily key（票 09）時，兩種 provider 都多一個 Tavily 工具（adapter，REST）。外部 MCP client 留到 M7。
3. 搜尋結果是外部內容：標「讀過外部內容」，回覆的引用附網址。
4. 用量：`web_search` 的次數記在 `ai_calls`。Anthropic 官方每次 $0.01；其他端點的價格不知道就不計，畫面說明。

## Done when

- [x] 兩種 provider 的工具組合正確（有沒有 `web_search`、有沒有 Tavily；測試）
- [x] Tavily adapter 有契約測試（fixture）
- [x] 搜尋次數進 `ai_calls` ~~與 `/usage`~~（測試）——`/usage` 還不存在（票 18），顯示交給票 18，見 Comments
- [x] 全部檢查與 pytest 綠；progress.md 已更新

## References

- plan §11.6〈已定〉的外部資料；brief §14〈provider〉、§20.24 最後一條；`docs/research/m5-ai-direction-2026-10-27/08-scenario-data-sources.md` §4（各家比較）；`docs/research/m5-prototype-2026-10-27.md`〈兩種接口的差異〉

## Evidence

舊流程在 `296ab308`（2026-10-27）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-27 實作（session 紀錄見 progress.md）。code-review 沒處理、留給後面的：
  - **自架的 Anthropic 相容閘道不支援 `web_search` 時每一輪都會出錯**：接口是 Anthropic 就一律掛（DeepSeek 實測支援）。組織在 Console 設了網域允許清單、而 `SEARCH_DOMAINS` 不是它的子集時也是 400。真遇到再加開關（設定 → AI 一個「伺服器端網搜」勾選），或照 400 的原文降級。
  - **Tavily 的次數不在 `ai_calls`**：它是工具呼叫，在 `ai_tool_calls`（`command = 'web.tavily_search'`，`ok` / `warned` 才算搜到）。`ai_runs.web_searches` 只算伺服器端的。票 21 的「網搜次數」要兩邊加，票 18 的 `/usage` 同。
  - `external_texts` 收 Tavily 工具的每一個回傳，連 Berth 自己寫的 `blocked` 與錯誤原文也算進去（比實際讀到的多，不會少）。票 14 比對自由文字參數時若誤判太多再收窄（例如只收帶 `pages` 的）。
  - 「回覆的引用附網址」只靠給模型的指示（`SEARCH_INSTRUCTIONS`），沒有程式檢查；Anthropic 的 `citations` pydantic-ai 沒交出來。票 12 的側面板若要顯示來源再看。
  - 伺服器端搜尋在最後一次模型呼叫最多可能多搜 `web_searches - 1` 次（`max_uses` 固定是為了不讓快取失效，plan §8.8）。
  - 一般使用者也能搜（兩種都是）：見 progress.md 偏差。

## 舊流程的資料

- 舊編號：M5 票 17（`.scratch/m5/issues/17-web-search.md`）
- 舊票的 Blocked by：11

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-27 | M5 17 網路搜尋 | **adapter** `adapters/websearch`（`WebSearch` / `WebPage` 不認廠商；`tavily.py` 打 `POST /search`，`basic`、不要 `include_answer`，錯誤照狀態碼分類並帶服務原文；替身 `fake.py`）；契約測試對 `scripts/experiments/tavily_search.py` 用使用者的 key 錄的三份回應（200、401、400），實測 `include_domains` 收子網域。**service** `services/web.tavily_search`（`READ`、`audience=user`，釘進 `NAMED`）只搜 `SEARCH_DOMAINS` 十二個網域。**agent**：Anthropic 接口掛伺服器端 `web_search`（`adapters.ai.native_web_search`，動態 `NativeTool`，`max_uses` 固定、額度用完才不掛）、設了 Tavily key 才給 `web_tavily_search`；兩種共用每輪 5 次（Tavily 在檢查那一刻就扣，平行呼叫也不超過）；有搜尋時給模型附網址的指示；`external_texts(history)` 收外部內容給票 14。**記帳**：`ai_calls.web_searches` / `web_search_cost_usd`、`ai_runs.web_searches`（migration `c3e7a1f9d524`），次數以服務報的 `web_search_requests` 為準、沒報的數回應裡的呼叫；Anthropic 官方端點每次 $0.01 算進 `cost_usd`，其他端點 `NULL`、不計。`FakeAi` 串流送得出伺服器端工具的片段。brief §20.24（Anthropic 與 Tavily 的查證、改工具定義讓快取失效）、plan §2.6 / §8.8 / §8.9 / §11.6、CONTEXT（External Content）、CHANGELOG、實驗 README 同步。code-review 修了：平行的 Tavily 呼叫超額、adapter 套件名、`visible_tools` 預設值、拒絕型別的形狀；其餘記在票 Comments，`/usage` 與用量頁的說明交接到票 18、21。驗證：pre-commit 全過、pytest 4750 passed / 1 skipped / 1 xfailed | 12、13、16 任一張（新 session） |

### 這張票的決定與偏差

- 2026-10-27 M5 17：**網搜的次數上限是每輪 5 次、兩種搜尋共用**（票面只說「限制次數」）：伺服器端 `web_search` 的 `max_uses` 每次請求固定、額度用完才不掛，因為改工具定義會讓整段 prompt 快取失效（brief §20.24）；代價是最後一次呼叫可能多搜，最多 4 次。
- 2026-10-27 M5 17：**一般使用者也能網搜**（兩種都是）：側面板對他是讀取（brief §19 ⑦），花的是管理員的 Anthropic 額度與 Tavily credit，由每輪上限管。之後要收回的話是 `web.tavily_search` 的 `audience` 與 `open_turn` 掛不掛伺服器端工具兩處。
- 2026-10-27 M5 17：**`/usage` 那一半沒做**（驗收第 3 條）：斜線指令在票 18，次數已進 `ai_calls` / `ai_runs`，顯示交給票 18；「其他端點的網搜價格不計，畫面說明」交給票 21（兩張票的 Comments 都記了）。**「標讀過外部內容」做成從歷史推**（`services.agent.external_texts`），不另存旗標：歷史本來就是伺服器存的，票 14 要的是內容本身。
- 2026-10-27 M5 17：**`ai_calls.web_search_cost_usd` 沒有 server default**：SQLAlchemy 的 `default` 與 `server_default` 都會把明設的 `None` 換成預設值（實測），migration 另外把舊列補 0。
