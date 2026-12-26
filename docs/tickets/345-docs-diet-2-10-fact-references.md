---
status: todo
phase: 12
feature: 文件
needs: [344]
---
# 程式碼的事實引用改指 facts 檔、章節號全面禁止

現在：程式碼約五百處用需求文件的編號指外部事實，那一節一搬就斷。做完：改成直接指到事實所在的檔，之後不准再用章節號。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

09 做完後，程式碼裡還剩約 520 行寫 `brief §20.x`：那是事實的編號，內容其實在 `docs/research/facts-*.md`，卻掛在 brief 名下，brief 的節一搬就斷。project-init 的規則是程式碼、測試與註解只引 ADR 編號或事實編號，brief 與架構文檔的章節號只寫在文件與票裡（2026-11-17 同步時開，使用者選了開成票）。

## Approach

1. 寫腳本把 `berth/`、`web/`、`tests/`、`deploy/`、`scripts/`、`.github/` 等 git 追蹤的非 Markdown 檔裡的 `brief §20.x` 換成 `<facts 檔名> §20.x`（例 `facts-jellyfin.md §20.4`），哪一節在哪個檔照 brief〈事實索引〉；09 之後還剩的其他 `brief §`、`plan §` 一併列出、換掉或刪掉指向留下理由。腳本留在 `scripts/`，輸出貼這張票的〈Evidence〉。
2. `test_doc_ratchets.py` 的章節號從 ratchet 改成禁止（上限 0），正規式照 project-init 的 `check_docs.py`：認 `architecture`、`plan`、`brief`，文件名到 `§` 之間可隔 40 字內的反引號或節名，但不跨過別的 `.md` 或 ADR；補「隔了節名也算」「facts 檔與 ADR 的節號不算」兩個測試。
3. `AGENTS.md`〈事實與查證〉加一句：程式碼、測試與註解要指向文件時引 ADR 編號或事實編號，brief 與 `docs/ARCHITECTURE.md` 的章節號只寫在文件與票裡；〈上下文紀律〉那句「現有的數量只能減」改成禁止。

## Done when

- [ ] git 追蹤的非 Markdown 檔（`docs/` 除外）沒有 `brief §`、`plan §`、`architecture §` 的引用，由 `test_doc_ratchets.py` 守（上限 0）
- [ ] 每個換掉的 `§20.x` 指到的 facts 檔裡真的有那一節（腳本檢查，輸出貼這張票的〈Evidence〉）
- [ ] `AGENTS.md` 兩處改好，字元數仍在上限內
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## References

- `docs/specs/docs-diet-2/spec.md`；brief〈事實索引〉（§20 的索引表）；`docs/research/facts-*.md` 的節號；`tests/unit/test_doc_ratchets.py`；`AGENTS.md`〈事實與查證〉〈上下文紀律〉

## Notes

- 舊編號：docs-diet-2 票 10（`.scratch/docs-diet-2/issues/10-fact-references.md`）
- 舊票的 Blocked by：09

## Evidence
