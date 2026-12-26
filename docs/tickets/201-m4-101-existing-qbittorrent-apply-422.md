---
status: done
phase: 6
feature: 安裝精靈
---
# `POST /setup/qbittorrent/apply` 對既有那一台一律 422

- 票 38 拿掉既有 qBittorrent 的「確認，不改任何設定」之後，前端只在套件內那一台呼叫這一支（`QbittorrentStep` 的介面登入）。
- 既有那一台現在：帶登入回 422；**不帶登入時照樣再連一次、記密碼那一條 `skipped`**。後者沒有任何消費點，只是一條直接打 API 才走得到的死路徑，記下的 `skipped` 也沒有人讀。
- 同一個資源的另一支 `PUT /setup/qbittorrent/login` 對既有那一台已經一律 422。兩支說法應該一致。
- 使用者 2026-10-14 同意：改成一律 422，低優先。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

- 票 38 拿掉既有 qBittorrent 的「確認，不改任何設定」之後，前端只在套件內那一台呼叫這一支（`QbittorrentStep` 的介面登入）。
- 既有那一台現在：帶登入回 422；**不帶登入時照樣再連一次、記密碼那一條 `skipped`**。後者沒有任何消費點，只是一條直接打 API 才走得到的死路徑，記下的 `skipped` 也沒有人讀。
- 同一個資源的另一支 `PUT /setup/qbittorrent/login` 對既有那一台已經一律 422。兩支說法應該一致。
- 使用者 2026-10-14 同意：改成一律 422，低優先。

## Approach

1. `apply_qbittorrent`：既有那一台不管帶不帶登入，在連線與寫入任何東西之前就拒絕（沿用 `_refuse_existing` 與它的訊息）。刪掉 docstring 裡「直接打 API 時只是再連一次」那一段。
2. API 照舊把 `ValueError` 轉成 422；不新增失敗代碼。
3. 測試：
   - `test_setup_existing_untouched.py` 那一條改成兩種都 422、`qbittorrent.writes == []`，而且沒有連線（替身記下的呼叫為空）。
   - 雙向：套件內那一台不帶登入照舊回 200、密碼那一條 `pending`（`test_setup_api.py` 現有那一條守著，確認它仍綠）。
4. CHANGELOG `[Unreleased]` 的 Changed（或 Removed）記一筆破壞性變更。

## Done when

- [x] 整合測試（雙向）：既有那一台帶或不帶登入都 422，沒有連線、沒有寫入；套件內不帶登入照舊 200
- [x] 前端不必改（確認 `web/src` 沒有對既有那一台呼叫這一支的路徑）
- [x] CHANGELOG 已記
- [x] 全部檢查（`pre-commit run --all-files`）、test 綠燈；progress.md 已更新

## References

- `berth/services/qbittorrent.py` 的 `apply_qbittorrent` 與 `_refuse_existing`；`berth/api/setup.py` 的 `post_qbittorrent_apply`、`put_qbittorrent_login`；M4 票 38 的 Comments 與 progress.md 票 38 那一條偏差；brief §16.4；`tests/integration/test_setup_existing_untouched.py`

## Evidence

舊流程在 `9c6b744e`（2026-10-14）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- code-review（Standards）判斷題，未處理：`apply_qbittorrent` 與 `set_interface_login` 開頭的讀設定 → `qbittorrent_target` → `_refuse_existing` 幾乎同一段，兩個呼叫端還不值得抽 helper；`origin` 在拒絕之後只可能是套件內，照舊傳給 `_status` / `_unreachable`（讀的那一條也用它們）。
- 「版本太舊」與「連不上」兩條 apply 測試改用套件內那一台：apply 碰不到既有那一台了。既有那一台帳密被拒的覆蓋在 `test_setup_choice.py`（連線測試）。

## 舊流程的資料

- 舊編號：M4 票 101（`.scratch/m4/issues/101-existing-qbittorrent-apply-422.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-14 | M4 101 `POST /setup/qbittorrent/apply` 對既有那一台一律 422 | `apply_qbittorrent` 在 `origin is None` 之後、連線與 `resolve_interface_login` 之前就 `_refuse_existing`，帶不帶登入都拒；`_apply_password` 的 `origin` 參數與既有那一條 `skipped` 分支成了死碼一併刪。測試：`test_setup_existing_untouched` 與 `test_setup_api` 各一條雙參數（帶／不帶登入都拒、沒連線、沒寫入）；原本對既有那一台按套用的幾條改掉（`walk_existing`、`test_qbittorrent_login_only`、`test_setup_lost_updates` 拿掉那一按；版本太舊、連不上兩條改用套件內那一台走同一段）。CHANGELOG 記 API 破壞性變更，plan §API、`schema.d.ts` 同步；前端不必改（`onApply` 只在 `web_ui_login` 時渲染）。code-review 兩軸都指出缺 API 層 422 測試，已補 | 回到 M4 剩下的票 |

### 這張票的決定與偏差

- 2026-10-14 M4 票 101：**`test_setup_owned_writes` 既有那一輪的變異注入點從頁 2 的套用改到頁 3 的 `build_routes`**：既有那一台不再有套用，舊的注入點走不到；閘門要對著還有人呼叫的寫入路徑，「既有那一輪順手改全域偏好要紅」的意圖不變。
