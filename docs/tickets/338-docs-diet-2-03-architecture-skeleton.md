---
status: todo
phase: 12
feature: 文件
---
# 補 `docs/ARCHITECTURE.md` 的骨架，搬 plan §0、§1

現在：實作計劃有二十多萬字，沒有一份讀得完的架構說明。做完：`docs/ARCHITECTURE.md` 有了放細節的骨架，後面幾張票才有地方搬。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

先有骨架，後面幾張票才有地方放。

## Approach

把 `docs/ARCHITECTURE.md` 補成放得下細節的骨架，開頭的圖與模組表留著：檔頭寫明寫法（只寫現況、節用標題不編號、上限 15,000 字），節是〈執行形態〉〈模組地圖〉〈依賴規則〉〈跨模組的資料與契約〉〈主要依賴〉〈測試策略〉〈風險與回寫點〉。把 plan §0〈工程慣例〉、§1〈架構總覽〉歸位；`AGENTS.md`〈架構規則〉和它重複的地方只留一處。

## Done when

- [ ] `docs/ARCHITECTURE.md` 存在、七個節都有標題；plan §0、§1 只剩標題與一行指向
- [ ] 這張票的〈Evidence〉 有對照表：這張票負責的每一段 → 新位置或刪掉的理由；整段搬移附 `scripts/docs_moved_lines.py` 的輸出（遺失 0）
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## References

- `docs/specs/docs-diet-2/spec.md`；plan §0、§1 全文；`AGENTS.md`〈架構規則〉

## Notes

- 舊編號：docs-diet-2 票 03（`.scratch/docs-diet-2/issues/03-architecture-skeleton.md`）
- 舊票的 Blocked by：None

## Evidence
