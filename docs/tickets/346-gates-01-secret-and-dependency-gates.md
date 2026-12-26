---
status: todo
phase: 13
feature: 開發基礎
---
# 密鑰掃描、依賴漏洞與依賴更新

現在：不小心把密碼寫進程式碼，或用到有漏洞的套件，沒有東西會擋。做完：帶密碼的 commit 當場被擋，有漏洞的套件讓 CI 變紅，有新版時自動開更新 PR。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

commit 進 token 會被擋下；用到有已知漏洞的套件 CI 會紅；依賴有新版時自動開更新 PR。

## Done when

- [ ] 密鑰掃描接進 pre-commit 與 CI；造假 token 的檔會紅、拿掉後綠（輸出貼這張票的〈Evidence〉）
- [ ] Python 與前端的依賴漏洞檢查各一道，在 CI 跑；第一次的結果貼這張票的〈Evidence〉
- [ ] 依賴更新的設定檔涵蓋 uv、pnpm、GitHub Actions、Docker base image
- [ ] `docs/development.md`〈閘門〉表三列換成指令或設定檔的路徑，有指令的加進〈全部檢查〉
- [ ] 刪掉 `tests/unit/test_doc_formats.py` 的 `NOT_YET_FILLED`，〈閘門〉表再寫「待補」會紅
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## References

- `docs/specs/gates/spec.md`；`docs/development.md`〈全部檢查〉〈閘門〉；`.pre-commit-config.yaml`；`.github/workflows/ci.yml`

## Notes

- 舊編號：gates 票 01（`.scratch/gates/issues/01-secret-and-dependency-gates.md`）
- 舊票的 Blocked by：None

## Evidence
