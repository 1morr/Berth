# 01 — 密鑰掃描、依賴漏洞與依賴更新

Status: ready-for-agent
Blocked by: None
讀: `.scratch/gates/spec.md`；`docs/development.md`〈全部檢查〉〈閘門〉；`.pre-commit-config.yaml`；`.github/workflows/ci.yml`

## What to build

commit 進 token 會被擋下；用到有已知漏洞的套件 CI 會紅；依賴有新版時自動開更新 PR。

## 驗收

- [ ] 密鑰掃描接進 pre-commit 與 CI；造假 token 的檔會紅、拿掉後綠（輸出貼 Comments）
- [ ] Python 與前端的依賴漏洞檢查各一道，在 CI 跑；第一次的結果貼 Comments
- [ ] 依賴更新的設定檔涵蓋 uv、pnpm、GitHub Actions、Docker base image
- [ ] `docs/development.md`〈閘門〉表三列換成指令或設定檔的路徑，有指令的加進〈全部檢查〉
- [ ] 刪掉 `tests/unit/test_doc_formats.py` 的 `NOT_YET_FILLED`，〈閘門〉表再寫「待補」會紅
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## Comments
