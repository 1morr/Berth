# gates — 補齊密鑰掃描與依賴閘門

不是里程碑：規格就是本檔（使用者 2026-11-15 同意，project-init 同步時開）。不改產品行為；只動 `.pre-commit-config.yaml`、`.github/`、`docs/development.md` 與 `docs/development/`、守設定的測試、`docs/tickets/`。

## 目標

`docs/development.md`〈閘門〉表的八道閘門都有著落。格式、Lint、型別、單元測試、端到端冒煙已經有了；這裡補上缺的三道：密鑰掃描、依賴漏洞、依賴更新。

## 範圍

### 做

- **密鑰掃描**：token、密碼、API key 被 commit 進去時擋下。pre-commit 與 CI 都跑；`tests/fixtures/` 是逐字錄下的服務回應，裡面的值已經寫成 `***`，誤報用工具的設定檔排除，不整個目錄跳過。
- **依賴漏洞**：Python（`uv.lock`）與前端（`web/pnpm-lock.yaml`）各一道，CI 跑；有已知漏洞就紅。
- **依賴更新**：自動開更新 PR 的設定檔，涵蓋 uv、pnpm、GitHub Actions 與 `deploy/` 的 Docker base image。
- 〈閘門〉表三列的「待補」換成指令或設定檔的路徑；有指令的加進〈全部檢查〉與 CI。

### 不做

- 不回頭改寫 git 歷史；歷史裡掃出來的東西列在票的〈Notes〉 給使用者決定。
- 不升級依賴本身；第一次跑出的漏洞列在這張票的〈Notes〉，修不修問使用者。

## 共同規則

1. 工具照現在的主流選，先查證再定（`AGENTS.md`〈事實與查證〉）；在票的〈Notes〉 寫明採用誰的做法、版本與來源。
2. 新加的 pre-commit hook 照 `tests/unit/test_hygiene_skip.py` 的規則處理 CI 的 `SKIP`。
3. 收尾跑 `docs/development.md`〈全部檢查〉與 `pytest tests/unit`。

## 驗收

### Agent 驗

- 造一個假 token 的檔，密鑰掃描在 pre-commit 與 CI 都紅；拿掉後綠。
- 依賴漏洞的兩道在 CI 跑出結果（綠，或紅且漏洞列在這張票的〈Evidence〉）。
- 依賴更新的設定檔通過該服務的格式檢查。
- 〈閘門〉表沒有「待補」。

### 使用者試

無：三道都是 CI 與 hook，Agent 驗的輸出就是全部的證據；依賴更新的 PR 要 push 到 GitHub 後才會出現，push 先問使用者。

## 票序

01（一張做完）。排在 M6 之後。
