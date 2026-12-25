# 12 — M6 驗收

**Status:** ready-for-agent

**Blocked by:** 00–11

**讀:** spec〈驗收〉〈共同規則〉；各票的 Comments；`docs/progress.md`〈寫法與封存〉；`docs/development.md`〈全部檢查〉〈e2e〉〈前端 e2e〉

## 為什麼

spec〈驗收〉逐條對到證據、做里程碑的 code-review、處理各票留下的 Comments，然後封存，交棒給 M6.5。

## 做什麼

1. 里程碑 code-review（`mattpocock-skills:code-review`，對象是 M6 開工的 commit）。
2. 用 `git log --first-parent` 排除並行雜訊核對主線變更與計畫偏差（查證附 `檔案:行`；文件與程式對不上單獨列出問使用者修哪邊）。spec〈驗收〉逐條對到一條測試或一次實跑，對照表記在 Comments，缺的補上；全部檢查在乾淨的 checkout 跑。
3. `berth bench`：`auto_wrong` 不升，貼數字。bench 只跑解析器、不經 AI，review 比例不會因為 AI 任務下降（2026-11-15 計劃審查，使用者同意）：「交給人的變少」改看各任務型別的 AI 評估數字（票 06、08–10 的 Comments）與試用機上「等你處理」的件數。brief §17 的 M6 驗收欄同日跟著改（使用者看過草稿）。
4. 關掉 AI 時與 M4 相同：沒設 provider 跑一次前端 e2e；`pytest -m e2e` 綠。
5. 各票 Comments 裡沒處理的發現逐條歸到修掉、延後（寫進 `docs/roadmap.md` 的〈M6.5 Issue 與巡檢交給 AI〉或〈不排里程碑〉）或不做。
6. spec〈共同規則〉「同輪要改的文件」逐項確認。
7. **使用者試與決策追認**：把啟動方式、spec〈驗收〉`### 使用者試` 清單、本段所有 `（Agent 定）` 決策（`decisions.md`、各票 `決定：`、新 ADR）與偏差／未接手遺留同輪給使用者試用與追認，progress.md 的「下一步」寫 `等使用者：試用 M6`，結束 session。使用者回覆後在新 session 接著做：不滿意或被推翻需改程式的各開一張修復票（排在本票之前），修完再試；追認或改定的決策寫回正式文件後才往下。
8. **封存與 CHANGELOG**：照 `docs/agents/milestone.md`〈驗收票〉第 5、6 步，建 `docs/archive/m6.md`（progress.md 與 decisions.md 裡 M6 的列和條，接上 `python3 scripts/ticket_notes.py m6 --archive` 印的票上紀錄，加〈使用者試〉的結果），`docs_moved_lines.py` 證明遺失 0；`ticket_notes.py m6 --changelog` 印的條目併進 `CHANGELOG.md`〈[Unreleased]〉。要不要發版、push 先問使用者。

## 驗收

- [ ] spec〈驗收〉每一條都有對應的測試或實跑紀錄（列在 Comments）
- [ ] bench 數字貼在 Comments：`auto_wrong` 不升；「交給人的變少」有 AI 評估數字與試用機上的件數為證
- [ ] 關掉 AI 的前端 e2e 綠；`pytest -m e2e` 綠
- [ ] 里程碑 code-review 與 `--first-parent` 偏差對帳做完，各票 Comments 逐條有歸處
- [ ] 全部檢查（乾淨的 checkout）、pytest、vitest、前端 e2e 綠；`ticket_notes.py m6 --changelog` 印的每個功能都在 `CHANGELOG.md`
- [ ] 使用者試過 spec〈驗收〉`### 使用者試` 的每一項並說可以，所有 `（Agent 定）` 決策已追認並寫回正式文件（回覆記在 Comments）
- [ ] 已封存到 `docs/archive/m6.md`（遺失 0，`--archive` 印的每一行都在），progress.md 最後一列的下一步指向下一階段（排在 M6 之後的佇列或 `/to-tickets docs/roadmap.md 拆 M6.5 的票`）

## Comments
