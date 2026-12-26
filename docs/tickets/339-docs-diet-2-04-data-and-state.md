---
status: todo
phase: 12
feature: 文件
needs: [338]
---
# plan §2〈資料模型〉、§3〈狀態機與背景迴圈〉歸位

現在：資料表和下載狀態的說明逐欄位重複程式碼，容易過期。做完：只留表之間的關係、狀態圖和誰能改狀態。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

兩節各約 24,000 字，大部分是逐欄位、逐狀態的描述，和 `berth/models/` 與狀態機的程式重複。

## Approach

留下：表與表之間的關係與不變量、狀態機的狀態圖與誰能改狀態、背景迴圈之間的分工。逐欄位、逐轉移的說明，找到說明它的 model、migration 或測試後刪掉。

## Done when

- [ ] plan §2、§3 只剩標題與一行指向；`docs/ARCHITECTURE.md` 對應的內容不超過 3,500 字
- [ ] 這張票的〈Evidence〉 有對照表：這張票負責的每一段 → 新位置或刪掉的理由；整段搬移附 `scripts/docs_moved_lines.py` 的輸出（遺失 0）
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## References

- `docs/specs/docs-diet-2/spec.md`；plan §2、§3 全文；`berth/models/`、`berth/pipeline/`

## Notes

- 舊編號：docs-diet-2 票 04（`.scratch/docs-diet-2/issues/04-data-and-state.md`）
- 舊票的 Blocked by：03

## Evidence
