---
status: done
phase: 6
feature: 問題與對帳
---
# 文件與註解偏差：審計順手找到的 6 處

票 86 審計順手找到 6 處文件或註解跟程式碼對不上，例如 `plan.md:52` 寫有 `berth reconcile` 這個指令，但它從來沒實作過。寫錯的文件會讓下一個人照著錯的做。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

票 86 審計順手找到 6 處文件或註解跟程式碼對不上，例如 `plan.md:52` 寫有 `berth reconcile` 這個指令，但它從來沒實作過。寫錯的文件會讓下一個人照著錯的做。

## Approach

修審計列的 6 處：

- `plan.md:52` 的 CLI 子指令清單照實際寫：`serve`、`openapi`、`bench`、`rebuild-ledger`；手動對帳的入口是 `POST /api/issues/reconcile`。
- `DATA_ROOT`：如果票 93 已經做了就跳過，沒做就照審計 S22 改文件那一半。
- `EventHub.subscribers` 的 docstring 改成「只給測試」。
- `deeplink.py:49` 的註解改指向現在真正做這件事的地方。
- `PlanEngine.AI` 註解的「M4」改成 M5。
- `plan._duplicate_of` 的 docstring 照實際寫。

只改文件與註解，不動程式行為。

## Done when

- [x] 6 處都對得上程式碼（`git log -S`、grep 查過再寫）
- [x] 全部檢查綠；progress.md 已更新

## References

- `docs/research/simplification-audit-2026-10-13.md` 的〈文件與註解偏差〉

## Evidence

舊流程在 `37304797`（2026-10-13）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 票面「手動對帳的入口是 `POST /api/issues/reconcile`」不對：路由是 `berth/api/issues.py` 的 `@router.post("/reconcile")`，前綴 `/api`，實際是 `POST /api/reconcile`；plan.md 照 §6 的寫法記 `POST /reconcile`。
- 票 93 還沒做，`DATA_ROOT` 做了文件那一半（plan.md:30、development.md 的表格），另外根目錄 `.env.example` 的同一句註解也說它是媒體根，一併改成「本機 `berth serve` 用不到」，變數照留（刪不刪、`Config.data_root` 怎麼收由票 93 決定）。
- `parser/planner.py` 的 `episode_span` docstring 說「比帳本的那一半也用它」，與 `_duplicate_of` 的新 docstring 是同一個偏差的另一面，同輪改。
- code-review 未處理：Standards 軸提「還沒選就當既有」寫了三份（`routes._jellyfin_origin`、`health._view`、`deeplink`）與 `_duplicate_of` 裡帳本那側的 span 攤開三次——前者是審計 S26（票 91），後者審計已判為「單集資料的表示慣例」（複核駁回 A 疑點）；本票只改文件與註解，不動。CHANGELOG 不改：沒有行為或設定項變動。

## 舊流程的資料

- 舊編號：M4 票 96（`.scratch/m4/issues/96-docs-and-comments-drift.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-13 | M4 96 文件與註解偏差：審計列的 6 處 | plan.md:52 的 CLI 照 `cli.py` 寫成 `serve`、`openapi`、`bench`、`rebuild-ledger`，手動對帳走 `POST /reconcile`（`git log -S` 查不到 `reconcile` 子指令）；`DATA_ROOT`（票 93 未做，改文件那一半）：plan.md:30、development.md、根目錄 `.env.example` 改成 Berth 沒有地方用它的值、路徑固定在 `/data` 底下（`PathSettings`，plan §9.5）；`EventHub.subscribers` 改「只給測試」；`deeplink` 的註解改指 `routes._jellyfin_origin`、`health._view`；`PlanEngine.AI` 的 M4 改 M5；`_duplicate_of` 與 `parser.episode_span` 的 docstring 照實寫帳本那側是行內攤開。code-review 兩軸：Standards 抓出「媒體庫路徑在 `/data` 底下」對既有 Jellyfin 不成立與章節引用錯，已改；Spec 說 `fake_setup_server` 讀 `.env` 的 `DATA_ROOT`，查證不成立（它傳自己的 dict）。只動文件與註解；`pre-commit run --all-files` 全綠、pytest 3862 passed | 下一張 M4 票（新 session） |

### 這張票的決定與偏差

- 2026-10-13 M4 票 96：**手動對帳寫 `POST /reconcile`，不是票面的 `POST /api/issues/reconcile`**：路由在 `api/issues.py` 但沒有 `issues` 前綴，實際是 `/api/reconcile`（`web/src/api/issues.ts` 也這樣呼叫）。
