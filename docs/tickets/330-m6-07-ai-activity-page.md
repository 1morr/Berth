---
status: todo
phase: 11
feature: 背景 AI
needs: [328]
---
# AI 活動頁、審核頁附理由、週報

現在：背景 AI 做了什麼看不到。做完：有一頁列出它每一筆做了什麼、為什麼、花多少，能一筆一筆撤銷；審核頁和週報也看得到它的理由和件數。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

使用者不逐件看 AI 做的事，所以出錯時要找得到、撤得回來。可撤銷是 AI 自己動手的前提（ADR 0008）。

## Approach

1. 走 `/impeccable`：新頁先 `shape`。
2. **AI 活動頁**（admin）：AI 做了什麼（命令、對象）、理由、花費、結論（已套用／交給人／沒通過驗證），逐筆撤銷——用一個專用的撤銷命令經執行器做：Plan 退回審核、rematch 回原本那一集（2026-11-15 計劃審查，使用者同意）。AI 套用的 `approve_plan`、`edit_items`、`rematch_file`、`confirm_audit` 在登錄表都沒有反向命令（`services/commands.py` 的第三種寫法），照登錄表做的話這幾列都不會有按鈕。退回審核的 Plan 要帶 `review_reason`，而 `GLOSSARY.md`〈Review Reason〉把它列為七種的封閉集合：沿用原本的還是新增一種在這張定，要新增就先把詞條草稿給使用者看（`AGENTS.md`〈使用者確認〉）。真的回不去的（例如取代舊版時被換掉的那一條）不給按鈕，並寫明原因。讀取端點與撤銷命令都標 `@command`。
3. **審核頁**：AI 交回人的每一件附 AI 的理由（`ReasonCode` 的文案加自由文字）。
4. **週報**：多列 AI 這週做了幾件、交回人幾件（存下來的週報，舊的不變）。
5. 導覽入口放哪照 `DESIGN.md`〈Navigation〉定，寫進這張票的〈Notes〉。
6. 文件：plan §6（新端點）、§7（新路由）、`GLOSSARY.md`。

## Done when

- [ ] 第 05 張的任務套用之後，活動頁列得出來、撤銷得回來（Plan 回審核）（整合測試與 e2e）
- [ ] 審核頁看得到 AI 的理由（vitest）
- [ ] 週報有 AI 這週的兩個數（整合測試）
- [ ] playwright 實跑，桌機與 390px，附截圖
- [ ] 全部檢查、pytest、vitest、前端 e2e 綠

## References

- spec〈範圍〉〈AI 活動頁與理由〉、〈共同規則〉；brief §14〈可追溯、可撤銷〉；plan §6、§7〈路由〉〈元件〉；`GLOSSARY.md`〈AI Activity〉〈Weekly Report〉；`services/commands.py`（inverse 的三種寫法）；`PRODUCT.md`、`DESIGN.md`

## Notes

- 舊編號：M6 票 07（`.scratch/m6/issues/07-ai-activity-page.md`）
- 舊票的 Blocked by：05

## Evidence
