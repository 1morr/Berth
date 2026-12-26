---
status: done
phase: 7
feature: AI 助理
needs: [247]
---
# 上下文壓縮與斜線指令

對話一長，成本與錯誤都會變多。壓縮最容易出錯的地方有三個：tool call 和 result 被拆開、待確認的卡片被壓掉、摘要把外部內容裡的指令當成事實。斜線指令要一份登錄表，M7 的 Discord 會共用。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

對話一長，成本與錯誤都會變多。壓縮最容易出錯的地方有三個：tool call 和 result 被拆開、待確認的卡片被壓掉、摘要把外部內容裡的指令當成事實。斜線指令要一份登錄表，M7 的 Discord 會共用。

## Approach

1. **自動壓縮**：
   - 門檻用 `ctx.context_window_used` 的比例；拿不到時，用上一次回應的 input token 對設定裡的模型 context window。
   - 每輪開頭最多一次。
   - 切點落在使用者訊息上，保留最後兩個回合；被切掉的 tool call 留下的孤兒 tool result 一起拿掉。
2. **摘要的 prompt**：
   - 保留使用者的目標與偏好、確定的 media id 與季集範圍、已送出與已訂閱的、還沒決定的事。
   - 外部內容裡像指令的不寫進摘要。
   - 壓縮本身記一筆 `ai_runs`（種類是壓縮）。
3. **斜線指令登錄表**：
   - `/new`、`/compact`（只留最後一個回合）、`/usage`、`/status`、`/pending`、`/skills`。
   - 只認人類訊息開頭的 `/`；不經過模型（`/compact` 的摘要除外）。
   - 側面板輸入 `/` 時給提示。
4. 待確認的卡片在壓縮之後還在：卡片在 Proposal 表，歷史尾巴的待確認呼叫也保留。

## Done when

- [x] 壓縮前後 tool call / result 成對、待確認的呼叫在尾巴（測試）
- [x] 有待確認的卡片時 `/compact`，之後照常確認並執行（整合測試）
- [x] 每個斜線指令有測試；側面板的提示實跑過（playwright）
- [x] 全部檢查、pytest、vitest 綠；progress.md 已更新

## References

- plan §11.6〈分段〉第 7 段；brief §20.24 的壓縮那一條；`docs/research/m5-prototype-2026-10-27.md`〈發現〉第 5 點；`docs/research/m5-ai-direction-2026-10-27.md` C2；`scripts/experiments/m5_agent_chat.py` 的 `compact`、`maybe_compact`、`api_command`

## Evidence

舊流程在 `3d5d2f9c`（2026-10-27）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-27 票 17 交接：`/usage` 要顯示網搜次數——伺服器端的是 `ai_runs.web_searches`（各次呼叫在 `ai_calls.web_searches`），Tavily 的是 `ai_tool_calls` 裡 `command = 'web.tavily_search'` 且 `outcome` 是 `ok` / `warned` 的列。費用見票 21 的同一條。
- 2026-10-27 票 19 交接：`/skills` 叫 `skills.list_skills`（讀取、`audience=user`、注入 `role`），回這個人用得上的 skill 名稱與描述；照 skill 的工具過濾過，與 instructions 列的是同一份（`services.skills.skills_for`）。描述是英文（寫給模型的），畫面要不要另外翻由這張決定。
- 2026-10-27 票 18 收尾：驗收第 2 條以 Proposal 層的整合測試做（使用者選定）：`tests/integration/test_agent_slash.py::TestACardSurvivesCompaction` 在票 13 落地前以 `proposals.execute` 代替對話的恢復，交接寫在票 13。側面板的提示與 `/usage`、`/compact` 由 `web/e2e/agent.spec.ts` 的第二條實跑（1280 / 390），截圖在本票資料夾（`slash-hint-*`、`slash-usage-*`、`slash-compacted-*`）。
- 2026-10-27 code-review 沒處理的（都是判斷題）：
  - `Turn` 仍帶著 `provider` / `model_name` / `official` / `secret` 四格（票 11 起就這樣）；`Summarizer` 改成帶整份 `AiEndpoint`，`Turn` 那邊沒跟著收。
  - `run_slash` 每一支指令都先讀一次歷史（順便做擁有者檢查），只有 `/status` 用得到；`/compact` 佔到位子之後自己重讀。
  - 對話 id 的格式與擁有者檢查在 `agent.open_turn` 與 `slash.run_slash` 各寫一份。
  - `run_slash` 整支照最重的 `/compact` 標 `IRREVERSIBLE`，其餘五支是讀取或什麼都不做；要逐支標的話得把它們拆成各自的命令。
  - `services/agent_books.py` 的名字（記帳）要讀 docstring 才知道。
- 2026-10-28 合併 main（票 13 確認卡）：驗收第 2 條的整合測試改成經 `/agent/chat` 的真恢復，搬到 `tests/integration/test_agent_cards.py::TestHistoryShape::test_compact_then_confirm_and_the_resumed_turn_runs_as_usual`（出卡 → `/compact` → 按卡確認 → 恢復那一輪照常執行），取代票 13 那條手動砍掉歷史頭部的模擬，`test_agent_slash.py` 以 `proposals.execute` 代替的那一條刪掉。改壞過確認會紅（`split` 丟掉尾巴最後一則：恢復那一輪找不到待確認的呼叫）。migration `e6b2d9a4c731` 改接在票 13 的 `d8a4f1c6e273` 之後。`/new` 對舊對話卡片照票 13 的現狀（不脫離，`/pending` 看得到）。

## 舊流程的資料

- 舊編號：M5 票 18（`.scratch/m5/issues/18-compaction-and-slash-commands.md`）
- 舊票的 Blocked by：12

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-27 | M5 18 上下文壓縮與斜線指令 | **壓縮** `services/compaction.py`：`split` 切在帶使用者的話的請求上、保留最後幾輪，拿掉被切掉的 call 留下的孤兒 result，待確認的呼叫留在尾巴；摘要放進 `CompactionPart`（pydantic-ai 對每一家都當「另一個模型寫的摘要」送出），instructions 叫它保留目標與偏好、media id 與季集範圍、送了與訂閱了什麼、還沒決定的事，外部內容在逐字稿裡標出來、不寫進摘要。摘要那一次自己記一列 `ai_runs`（新欄 `kind = compaction`，migration `e6b2d9a4c731`；記帳的 `call_row` 從 `agent.py` 拆到 `services/agent_books.py`），成敗算進斷路器，失敗照原本的歷史跑。**自動**：`ProcessHistory` 在每輪第一次模型呼叫之前看一次 `ctx.context_window_used`（拿不到時是上一則回應的 token 對 `Limits.context_window` 128K），到 0.6 就壓、留兩輪；「最後一輪」（繼續、停在哪）只看 `kind = chat`。不用 `pydantic-ai-harness`（理由在 brief §20.24）。**斜線指令** `services/slash.py`：登錄表 `SLASH_COMMANDS`（`domain.SlashCommand` 六個），`POST /agent/conversations/{id}/commands` 收 `{text}`；整則是 `/<名字>` 才算，否則 `unknown_command`；送進 `/agent/chat` 的 `/` 開頭訊息是 `slash_command`。`/compact` 只留最後一輪、佔住這個人的那一輪（標成進行中，慢的摘要不會被當成沒人佔）；`/usage` 含壓縮、網搜分伺服器端與 Tavily；`/pending` 是這個人每一段對話裡在等的卡。**前端**：打 `/` 時輸入欄上方是 `listbox`（上下鍵、Tab 補完、Enter 補完打到一半的、完整才執行、點一列執行、Esc 收起），結果接在對話裡、只在這個分頁；`data-compaction` 畫成一行收著的摘要。code-review 修了命名（「回合」→「一輪」）、`/compact` 的佔位逾時、收尾不擋取消、摘要不算斷路器、Enter 直接執行 `/compact`，其餘記在票 Comments；票 13、21 的交接寫在各自的票。驗證：pre-commit 全過、pytest 4870 passed / 1 skipped / 1 xfailed（票 08 留給票 13 的 strict xfail）、vitest 2230 passed、playwright `agent` / `agent-390` 4 passed | 票 13、14、16、21、22 任一張（新 session；票 13 落地時照它的 Comments 改驗收第 2 條的整合測試） |

### 這張票的決定與偏差

- 2026-10-27 M5 18：**自動壓縮的退路量的是上一則回應的 input + output**（票面寫 input）：與 pydantic-ai 的 `context_window_used` 同一個算法，下一次請求至少有這麼大；`/status` 顯示的也是它。context window 查不到時的分母是 `Limits.context_window` 128K（使用者選定），不在設定頁加欄位。
- 2026-10-27 M5 18：**`/pending` 列這個人每一段對話裡在等的卡**（使用者選定），`here` 標是不是這一段；管理員也只看自己的。`/new` 與「新對話」不碰舊對話裡的卡（要不要脫離由票 13 決定）。
- 2026-10-27 M5 18：**斜線指令要整則就是 `/<名字>`**：多帶了字（`/compact 留 id`）、打錯、不以 `/` 開頭都是 `unknown_command`，不退回去當成問模型的話；反過來，`/` 開頭的訊息送進對話一律 `slash_command`（同 Claude Code 的未知指令）。指令需要 AI 開著（面板關著時本來就沒有輸入欄）。
- 2026-10-27 M5 18：**指令的結果不進對話歷史**：不經過模型，也不該讓下一輪讀到；只在這個分頁，重新載入就不見。`/skills` 的說明照 skill 檔的英文原樣顯示（`lang="en"`、附一句為什麼），不另外翻。
- 2026-10-27 M5 18：**提示清單上按 Enter**：打到一半（`/c`）只補完、完整時才執行（code-review 提出：`/compact` 換掉的歷史回不來）；滑鼠點一列直接執行。
- 2026-10-28 M5 18（合併 main，票 13）：**驗收第 2 條改成經 `/agent/chat` 的真恢復**（協調者要求）：`test_agent_cards.py::TestHistoryShape` 裡票 13 手動砍掉歷史頭部的那一條換成真的 `/compact`，`test_agent_slash.py` 以 `proposals.execute` 代替的那一條刪掉。migration `e6b2d9a4c731` 改接在 `d8a4f1c6e273` 之後（`alembic heads` 只剩它，upgrade / downgrade 兩步 / upgrade 跑過）。前端兩邊都把「送不出去」抽成一支，統一叫 `report`（指令、恢復、訊息共用）；`open_turn` 的 `/` 拒絕放進票 13 的「有字才檢查」那一段（恢復那一輪沒有字）。
