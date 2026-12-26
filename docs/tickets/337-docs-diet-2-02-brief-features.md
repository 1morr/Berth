---
status: todo
phase: 12
feature: 文件
---
# brief §10–§19 歸位

現在：需求文件的後半混著部署操作和歷史決定。做完：操作說明搬到使用說明，已定的決定只留在決定紀錄。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

後半是 provider、帳號、播放、頁面、AI、RSS、部署、里程碑、延後項、決策紀錄，其中 §15、§16 最長。

## Approach

逐段歸位。§16〈部署與跨切面需求〉的操作說明搬到 `docs/guide/`（英文，照那裡現有的寫法）；§17〈里程碑〉換成一行指到 `docs/ROADMAP.md`；§19〈決策紀錄與待決問題〉裡已定的確認都在 `docs/decisions/` 後，只留待決的。

## Done when

- [ ] §10–§19 合計不超過 16,000 字；brief 全檔不超過 30,000 字
- [ ] 這張票的〈Evidence〉 有對照表：這張票負責的每一段 → 新位置或刪掉的理由；整段搬移附 `scripts/docs_moved_lines.py` 的輸出（遺失 0）
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## References

- `docs/specs/docs-diet-2/spec.md`；brief §10–§19 全文；`docs/guide/`

## Notes

- 舊編號：docs-diet-2 票 02（`.scratch/docs-diet-2/issues/02-brief-features.md`）
- 舊票的 Blocked by：None

## Evidence
