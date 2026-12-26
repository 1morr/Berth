---
status: done
phase: 7
feature: AI 助理
needs: [246]
---
# 側面板（tracer：為什麼沒入庫）

M5 第一個看得到的東西：每一頁都叫得出的對話面板，走完唯讀的「為什麼沒入庫」。後面的確認卡、外部資料、壓縮都長在它上面。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

M5 第一個看得到的東西：每一頁都叫得出的對話面板，走完唯讀的「為什麼沒入庫」。後面的確認卡、外部資料、壓縮都長在它上面。

## Approach

1. **先 `/impeccable shape`**：
   - 側面板在桌面與手機上的樣子（手機是全螢幕的面板）。
   - 怎麼叫出來、跟目前頁面的關係。
   - 訊息、工具呼叫、錯誤、防護停下時的說明各長什麼樣。
   - 輸出 `docs/specs/m5/side-panel-shape.md`。
2. **相依**：`ai`、`@ai-sdk/react`，釘當前的 stable，knip 閘門照舊。
3. **實作**：
   - `useChat` 加 `DefaultChatTransport`，只送最後一則。
   - 重新載入頁面時從 `GET /agent/conversations/{id}` 接回來。
   - 一個目前的對話加「新對話」；對話清單不在這張。
   - 工具呼叫收成一行，展開看參數與結果。
4. **安全**：
   - markdown 要消毒。
   - **不載入外部圖片**：圖片網址是常見的外洩通道（brief §14、`docs/research/m5-ai-direction-2026-10-27.md` C4 第 6 點）。
5. **沒設 provider 時**：管理員看到去設定頁的連結；一般使用者看到「管理員還沒設定」。其餘頁面與 M4 相同。
6. **Fake 後端多一個 `agent` 情境**：腳本化的假模型（參考 `scripts/experiments/m5_agent_selftest.py`），UI 驗證與前端 e2e 不需要金鑰；`docs/development.md` 的情境表補一列。
7. i18n zh-Hant 與 en。

## Done when

- [x] shape 文件在、實作照它
- [x] 在 `agent` 情境問「X 為什麼沒入庫」，得到票 10 的結論分類；重新載入頁面之後對話還在（playwright 實跑，附截圖）
- [x] 回覆裡的外部圖片不會被載入（vitest）
- [x] 沒設 provider 時兩種角色各自看到對的說明（vitest＋實跑）
- [x] 手機寬度沒有橫向捲動（實跑）
- [x] 前端 e2e 加一條側面板的 tracer
- [x] 全部檢查、pytest、vitest 綠；DESIGN.md、CHANGELOG、progress.md 已更新

## References

- plan §11.6〈已定〉的串流那一條、〈分段〉第 4 段、§7（前端）；brief §13、§14；`PRODUCT.md`、`DESIGN.md`；`docs/research/m5-prototype-2026-10-27.md`〈形狀〉；`scripts/experiments/m5_agent_chat.html`（只參考行為，不參考樣式）；`web/src/AppShell.tsx`；`docs/development.md`〈UI 的 Fake 後端〉

## Evidence

舊流程在 `03b33961`（2026-10-27）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-27 實作（票 12 session）：
  - **shape**：`docs/specs/m5/side-panel-shape.md`；使用者選定桌面並排、頁首一顆鍵換頁不關、不送頁面脈絡。截圖在 `12-side-panel/`（`agent-*` 是 e2e 的桌機與 390、`off-*` 是 AI 沒開的管理員 1280 與一般使用者 390）。
  - **偏離 shape**（使用者決定）：停下的說明照票 11 當一般助理文字，「停下」訊息塊的畫法移到票 22（票 20 在改串流）。
  - **code-review 已改**：markdown 改成白名單（task list 的勾選框、註腳拆掉）、沒寫語言的 code block 不再疊行內 code 的底色、輸入欄上限改成 6 行、送不出去的那一句放進一直掛著的 `aria-live`、面板標題不再拿掉焦點環、`conversation_missing` 與 `ai_disabled` 兩條分支補測試、`api/agent.ts` 與 `client.ts` 共用 `responseError` / `CSRF_HEADERS`、讀取與讀不到的外框收成 `PanelStates`、假模型的結論表改用 `WhyNot` 當鍵。
  - **未處理**（判斷後留著）：
    - `ToolCall.TOOL_NAMES` 是工具名 → i18n key 的對照表，後端加一支工具要改四處。留著：repo 的慣例是查表給 `t()` 字面 key（`requestProblem.PROBLEM_TEXT`），`resources.test` 才查得到每個 key 有人用；認不得的工具照原文畫，不會壞。
    - `useNarrow` 的 `(max-width: 63.999rem)` 是手抄 Tailwind 的 `lg`，與 class 裡的 `lg:` 兩份來源。
    - 按「停止」之後，後端存的「連線被關掉」那則說明要重新載入才看得到——串流中與重新載入後的畫面短暫不同，歸票 22（「串流與重新載入要是同一個形狀」）。
    - 送不出去時的標籤是 `RequestFailed` 的「失敗」+「這一則沒送出去：」，shape 已改成這樣寫。
  - **實跑觀察**：e2e 以 `--repeat-each` 加多個 worker 對同一台伺服器跑時，同一個帳號撞到「每人同時一輪」，畫面正確顯示「等一下」；正式設定一台伺服器只跑一條，不會撞。
- 2026-10-27（票 20）：防護停下時串流在說明之後多一則 `data-stop`（`{turn_id, reason, continuable}`），`GET /agent/conversations/{id}` 多 `stop`（同形狀），`GET /agent/status` 回 `enabled` 與斷路器的 `paused_until`（一般使用者也讀得到，沒設 provider 的說明可以用它）。「繼續」按鈕與斷路器的畫面排在票 22；這張做說明那一則的樣子時可以順手留位子，不是驗收。

## 舊流程的資料

- 舊編號：M5 票 12（`.scratch/m5/issues/12-side-panel.md`）
- 舊票的 Blocked by：11

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-27 | M5 12 側面板（tracer：為什麼沒入庫） | 先 `/impeccable shape`（`docs/specs/m5/side-panel-shape.md`，使用者選定：桌面並排頁面讓位、頁首一顆「助理」換頁不關、不送頁面脈絡）。**相依** `ai@7.0.153`、`@ai-sdk/react@4.0.157`（pnpm 11 的發佈天數閘門擋當日 latest，不加豁免）、`react-markdown@10.1.0`、`remark-gfm@4.0.1`，全部釘死版號。**後端** `GET /agent/status`（`agent.ai_enabled`，`internal`；一般使用者讀不到 `/settings/ai`），`gen:api`。**前端** `web/src/agent/`：根路由的 `AgentProvider`（開關記 `sessionStorage`、對話 id 記 `localStorage`、未送出的字）、`AgentPanel`（`lg` 以上右側 `26rem` 一欄、以下全螢幕 dialog 且頁面 `inert`；AI 沒開時管理員有去設定頁的連結、一般使用者一句「管理員還沒設定」）、`Conversation`（`useChat` + `DefaultChatTransport` 只送最後一則與介面語言；`Chat` 放查詢快取撐過換頁；`busy` / `conversation_missing` / `ai_disabled` 各自處理、字放回輸入欄）、`ToolCall`（一行收著、展開看參數與結果）、`Markdown`（白名單、原始 HTML 不渲染、**圖片不載入**只印網址）。**Fake 後端** `agent` 情境：照腳本回答的假模型（`why_not_script`，搜尋作品 → 為什麼沒入庫 → 照結論分類回答），`development.md` 兩張表補列。測試：pytest 3 條（狀態、角色、登出）加門禁表一列、vitest 17 條（markdown 6、面板 11，關鍵幾條手動變異過）、前端 e2e `agent` / `agent-390`（問、展開工具、重新載入、換頁、外部圖片零請求、Esc 焦點回鍵、沒有橫向捲動）。實跑抓到兩個焦點 bug（對話還在讀時打開、窄版關閉時頁面還是 `inert`）已修。code-review 已改與未處理的見票的 Comments；停下說明的畫法移到票 22（使用者決定）。DESIGN.md（側面板一節、窄版疊層記進 Known contradictions）、plan §6／§7、CONTEXT（Assistant 改 M5）、CHANGELOG 同步。驗證：pre-commit 全過、pytest 4732 passed / 1 skipped、vitest 2216 passed、e2e agent 兩條綠 | `/implement` 13（確認卡，新 session） |

### 這張票的決定與偏差

- 2026-10-27 M5 12：**多一支 `GET /agent/status`**（`{enabled}`，登入就讀得到；使用者同意）：一般使用者讀不到 `/settings/ai`，面板一打開就要分得出「可以問」與「AI 沒開」。服務端是 `agent.ai_enabled`，標 `internal`（門禁的一環，同票 06 的身分與門禁，不當工具）。
- 2026-10-27 M5 12：**停下的說明照票 11 當一般助理文字顯示**（使用者 2026-10-27）：shape 原本要改串流、畫成 `assigned` 的「停下」訊息塊；票 20 在另一個分支改串流裡的停止資料，兩邊同時改會撞，畫法記在票 22 的 Comments，等票 20 定下形狀由 22 接。
- 2026-10-27 M5 12：**相依釘在 `ai@7.0.153` / `@ai-sdk/react@4.0.157`**（當日 latest 的前一版）：pnpm 11 預設的發佈天數閘門擋 7.0.154，不加 `minimumReleaseAgeExclude` 豁免。markdown 用 `react-markdown@10.1.0` + `remark-gfm@4.0.1`（消毒、擋圖片由自己的 `img` 元件做）。
- 2026-10-27 M5 12：**開關與對話放在根路由的 `AgentProvider`，`Chat` 放在查詢快取**：每一頁各自包一層 `AppShell`，換頁時它重掛；放在 `AppShell` 裡的話換頁就斷掉還在串流的那一輪。
- 2026-10-27 M5 12（合併 main，票 17）：面板的工具人話對照補上票 17 的 `web_tavily_search`（「網路搜尋（Tavily）」）與 Anthropic 伺服器端 `web_search`（「網路搜尋」），`ToolCall.test.tsx` 守著；認不得的工具仍照原名畫。
