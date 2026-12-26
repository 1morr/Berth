---
status: accepted
decided-by: you
---
# 索引站只接 Prowlarr，不支援 Jackett 與通用 Torznab

套件預設打包 Prowlarr，搜尋、加站、移除、測站都走它的 REST API（`/api/v1/*`）。最初的決定是「Jackett 以 Torznab 端點接入」，2026-10-06 精靈審計（D3）改成只支援 Prowlarr，並拿掉通用 Torznab 端點；已存 `torznab` 的安裝由資料 migration 處理，精靈頁 4 回到待處理，泊位名改「Prowlarr」。

理由：Prowlarr 有文件化的 REST API，可一鍵加索引站、列出與移除；通用 Torznab 只能搜尋，加站與測站要使用者自己去 Jackett 做，精靈的「推薦站、先測試、通過才加入」流程套不上。代價：只有 Jackett、或只有單站 Torznab 網址的使用者沒有路可走（審計量到的對照見 `docs/research/wizard-audit-2026-10-06.md` §D）。同一輪使用者也選了「Berth 帶自己的 Jellyfin 與 Emby 並存」：不支援 Emby、不改回 Jackett，換到 Jellyfin 之後再決定。（使用者的 Unraid 原本跑 Emby 與 Jackett。）要再支援 Jackett，等於同時維護兩套加站與健康檢查路徑。

來源：brief §19 舊列「索引站管理器」「精靈審計後的八項」D3（原文在 `docs/archive/m0.md`、`docs/archive/m4.md`）；Jackett 的查證留在 brief §20.7。

## 當時的決定原文

- **索引站管理器**：套件預設 Prowlarr（有文件化 REST API 可一鍵加索引站）。~~Jackett 以 Torznab 端點接入~~ 已不採用（2026-10-06 D3，M4 票 37）：只支援 Prowlarr（§3、§16.3、§20.7）
- **精靈審計後的八項（2026-10-06，使用者拍板 D1–D8 全照建議；`docs/research/wizard-audit-2026-10-06.md`）**：**D1 接管＝只建立與管理 Berth 擁有的物件**（Jellyfin API key「Berth」、`berth-*` 分類、Berth 路徑、使用者確認加入的站），全域偏好與帳密不碰；套件內與既有共用這條，差別只在套件內由 Berth 讓它有人登得進去（Jellyfin 管理員、介面登入、白名單、掛載的 key）。**D2 套件內 qBittorrent 也不寫三個全域鍵**（`save_path`、`auto_tmm_enabled`、`category_changed_tmm_enabled`；它們不影響 Berth，留著只讓 Route 為了 Berth 不用的路徑轉紅），頁 2 差異表、漂移與「還原建議設定」一起拿掉。**D3 BTH 4 只支援 Prowlarr**，拿掉通用 Torznab 端點（推翻 §3 的「只依賴 Torznab 協定、支援 Jackett」），已存 `torznab` 的安裝要資料 migration、頁 4 回到待處理；泊位名改「Prowlarr」。**D4 密碼只問一次**：頁 1 建擁有者時預設勾「套件內 qBittorrent 與 Prowlarr 也用這組」，精靈期間只留在前端記憶體、不落地，到頁 2、頁 4 照舊先向 Jellyfin 驗過再寫。**D5 拿掉不寫入的確認鍵**（既有 qBittorrent 的「確認，不改任何設定」、重跑時的「套用這 0 項」），測試通過即可前進。**D6 換一台 qBittorrent / Prowlarr 時列出 Berth 在舊那台建的東西**，可一鍵移除 Berth 建的空分類。**D7 頁 3 套件內**預設清單沒改時進頁自動建立並檢查、顯示進度（M4 票 08「進頁不寫」只留給既有）。**D8 P0 修完才發第一個正式 image**（§3、§16.3、§16.4（D1 已寫進 §16.3、§16.4 與 `CONTEXT.md` 的 Existing / Bundled service，M4 票 33；D2–D7 由 M4 票 32、37、38、40、43、47 寫進本文，M4 票 53 逐列核對）；`docs/research/wizard-audit-2026-10-06.md` 改進清單 P0-1–P2-11）
