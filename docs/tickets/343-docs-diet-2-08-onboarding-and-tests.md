---
status: todo
phase: 12
feature: 文件
needs: [338]
---
# plan §9〈開箱即用〉、§10〈測試策略〉歸位

現在：安裝精靈的操作、事實和設計混在一節。做完：操作進使用說明，事實進研究檔，架構文件只留設計原則和測試怎麼分層。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

§9 是設定精靈與預設部署的細節，混著操作說明、事實與逐步流程。

## Approach

§9：給使用者的操作說明搬到 `docs/guide/`，外部服務的事實併進 `docs/research/facts-wizard.md`，精靈的步驟與健康檢查的清單由程式與測試說明的刪掉，留下精靈的設計原則與各步驟之間的契約。§10：各層測什麼留在 `docs/ARCHITECTURE.md`，怎麼跑搬到 `docs/development.md`。

## Done when

- [ ] plan §9、§10 只剩標題與一行指向；`docs/ARCHITECTURE.md` 對應的內容不超過 2,500 字
- [ ] 這張票的〈Evidence〉 有對照表：這張票負責的每一段 → 新位置或刪掉的理由；整段搬移附 `scripts/docs_moved_lines.py` 的輸出（遺失 0）
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## References

- `docs/specs/docs-diet-2/spec.md`；plan §9、§10 全文（§9 約 45,000 字，分小節讀）；`docs/guide/`；`docs/development.md`

## Notes

- 舊編號：docs-diet-2 票 08（`.scratch/docs-diet-2/issues/08-onboarding-and-tests.md`）
- 舊票的 Blocked by：03

## Evidence
