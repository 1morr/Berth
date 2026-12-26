---
status: todo
phase: 12
feature: 文件
needs: [338]
---
# plan §4〈解析器〉、§5〈命名引擎〉歸位

現在：解析規則在文件和程式碼各寫一份。做完：文件只留解析的階段、信心怎麼決定自動入庫，規則以程式碼和測試語料為準。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

解析器的規則細節由程式與 benchmark fixture 說明，plan 這裡約 19,000 字。

## Approach

留下：解析的階段與每一階段的輸入輸出、信心分級怎麼對到入庫行為、命名模板的契約（Jellyfin 認得什麼）。規則清單與例子刪掉並指出 fixture 或測試。

## Done when

- [ ] plan §4、§5 只剩標題與一行指向；`docs/ARCHITECTURE.md` 對應的內容不超過 2,000 字
- [ ] 這張票的〈Evidence〉 有對照表：這張票負責的每一段 → 新位置或刪掉的理由；整段搬移附 `scripts/docs_moved_lines.py` 的輸出（遺失 0）
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## References

- `docs/specs/docs-diet-2/spec.md`；plan §4、§5 全文；`berth/parser/`、`berth/naming/`、benchmark 的說明

## Notes

- 舊編號：docs-diet-2 票 05（`.scratch/docs-diet-2/issues/05-parser-and-naming.md`）
- 舊票的 Blocked by：03

## Evidence
