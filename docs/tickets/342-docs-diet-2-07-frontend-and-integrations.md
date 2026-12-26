---
status: todo
phase: 12
feature: 文件
needs: [338]
---
# plan §7〈前端〉、§8〈外部整合細節〉歸位

現在：外部服務的行為散在計劃裡。做完：事實集中到 `docs/research/`，架構文件只留前端的結構和各服務的接法。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

§8 的外部服務行為多半是事實，該和 `docs/research/facts-*.md` 放在一起。

## Approach

§7 留下前端的結構、i18n 與設計系統的規則。§8 的外部服務行為併進對應的 `docs/research/facts-*.md`（接著 §20.x 編號），adapter 的契約留在 `docs/ARCHITECTURE.md`。

## Done when

- [ ] plan §7、§8 只剩標題與一行指向；`docs/ARCHITECTURE.md` 對應的內容不超過 2,500 字
- [ ] 這張票的〈Evidence〉 有對照表：這張票負責的每一段 → 新位置或刪掉的理由；整段搬移附 `scripts/docs_moved_lines.py` 的輸出（遺失 0）
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## References

- `docs/specs/docs-diet-2/spec.md`；plan §7、§8 全文；`web/`、`berth/adapters/`；`docs/research/facts-*.md`

## Notes

- 舊編號：docs-diet-2 票 07（`.scratch/docs-diet-2/issues/07-frontend-and-integrations.md`）
- 舊票的 Blocked by：03

## Evidence
