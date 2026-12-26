---
status: todo
phase: 11
feature: 背景 AI
needs: [323, 324, 325, 326, 327, 328, 329, 330, 331, 332, 333, 334]
---
# M6 驗收

現在：各張票分開驗過，沒有整個階段一起驗。做完：你在試用機上開著 AI 用幾天，照清單試過、看過我們自己定的事，這個階段才算結束。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

`docs/specs/m6/spec.md`〈驗收〉逐條對到證據、整個階段的差異審查一次、處理各票留下的發現，然後收尾，交棒給 M6.5。

## Approach

1. 沒參與實作的新 session 審查整個階段的差異（從 M6 開工的 commit 起）。
2. 用 `git log --first-parent` 排除並行雜訊核對主線變更與計畫偏差（查證附 `檔案:行`；文件與程式對不上單獨列出問使用者修哪邊）。spec〈驗收〉逐條對到一條測試或一次實跑，對照表記在這張票的〈Evidence〉，缺的補上；全部檢查在乾淨的 checkout 跑。
3. `berth bench`：`auto_wrong` 不升，貼數字。bench 只跑解析器、不經 AI，review 比例不會因為 AI 任務下降（2026-11-15 計劃審查，使用者同意）：「交給人的變少」改看各任務型別的 AI 評估數字（票 06、08–10 的這張票的〈Evidence〉）與試用機上「等你處理」的件數。brief §17 的 M6 驗收欄同日跟著改（使用者看過草稿）。
4. 關掉 AI 時與 M4 相同：沒設 provider 跑一次前端 e2e；`pytest -m e2e` 綠。
5. 各票的〈Notes〉 裡沒處理的發現逐條歸到修掉、延後（開成票，或寫進 `docs/ROADMAP.md` 的〈M6.5 Issue 與巡檢交給 AI〉或〈不排進階段〉）或不做。
6. spec〈共同規則〉「同輪要改的文件」逐項確認。
7. **使用者試與決策追認**：把啟動方式與 spec〈驗收〉`### 使用者試` 清單寫進 `docs/STATUS.md` 的 `## Try`，連同還沒追認的決定（`docs/decisions/` 與各票〈Notes〉）、計畫偏差與沒接手的遺留一次交給使用者。不滿意或被推翻、要改程式的各開一張票，排在這張之前，修完再試。
8. **收尾**：`docs/STATUS.md` 與 `docs/ROADMAP.md` 更新到下一階段；每張票合併時寫的 `CHANGELOG.md` 對一遍有沒有漏。要不要發版、push 先問使用者。

## Done when

- [ ] spec〈驗收〉每一條都有對應的測試或實跑紀錄（列在這張票的〈Evidence〉）
- [ ] bench 數字貼在這張票的〈Evidence〉：`auto_wrong` 不升；「交給人的變少」有 AI 評估數字與試用機上的件數為證
- [ ] 關掉 AI 的前端 e2e 綠；`pytest -m e2e` 綠
- [ ] 整個階段的差異審查與計畫偏差核對做完，每個發現都有歸處
- [ ] 全部檢查（乾淨的 checkout）、pytest、vitest、前端 e2e 綠；每張票帶來的功能都在 `CHANGELOG.md`
- [ ] 使用者試過 spec〈驗收〉`### 使用者試` 的每一項並說可以，所有 agent 定的決定都已追認（回覆記在這張票的〈Notes〉）
- [ ] `docs/STATUS.md` 的 `## Next` 指向下一階段

## References

- spec〈驗收〉〈共同規則〉；各票的〈Notes〉；`docs/development.md`〈全部檢查〉〈e2e〉〈前端 e2e〉

## Notes

- 舊編號：M6 票 12（`.scratch/m6/issues/12-m6-acceptance.md`）
- 舊票的 Blocked by：00–11

## Evidence
