---
status: todo
phase: 11
feature: 背景 AI
needs: [326, 330, 331, 332, 333]
---
# M6 UI 收尾

現在：這個階段新增的畫面是一張一張做的，沒有整體看過。做完：每個畫面在桌機和手機上都走查過，關掉 AI 時也不會留下壞掉的入口。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

`AGENTS.md`〈UI〉：每個里程碑 UI 收尾前跑 `critique`、`audit`、`polish`。M6 動到的畫面有確認卡、Issue 頁、AI 設定頁的開關、AI 活動頁、審核頁的 AI 理由、週報。

## Approach

1. `/impeccable critique`、`audit`、`polish` 走過上面每個畫面，桌機與 390px。
2. 修掉的與沒修的分開記進這張票的〈Notes〉（沒修的寫原因）；`DESIGN.md` 跟著改。
3. M5.6 側面板拖寬沒在觸控裝置驗過（M5.6 票 10b audit）：playwright 開觸控模擬（`hasTouch`）實跑拖寬與 390px 不畫把手，結果記進這張票的〈Evidence〉（2026-11-12 M5.6 回顧）。
4. 關掉 AI 時：AI 活動頁、開關、理由的空狀態說得清楚，不留壞掉的入口。

## Done when

- [ ] critique、audit、polish 的結論與修正在這張票的〈Evidence〉
- [ ] playwright 實跑每個畫面，桌機與 390px，附截圖或文字結果
- [ ] 側面板拖寬在觸控模擬下實跑過，結果在這張票的〈Evidence〉
- [ ] 關掉 AI 的前端 e2e 綠
- [ ] 全部檢查、vitest、前端 e2e 綠

## References

- spec〈共同規則〉；`AGENTS.md`〈UI〉；`PRODUCT.md`、`DESIGN.md`；`docs/tickets/319-m5-6-10-m5-6-ui-wrap-up.md`（上一次收尾的做法）

## Notes

- 舊編號：M6 票 11（`.scratch/m6/issues/11-m6-ui-wrap-up.md`）
- 舊票的 Blocked by：03、07、08、09、10

## Evidence
