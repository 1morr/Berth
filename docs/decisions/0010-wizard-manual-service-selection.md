---
status: accepted
decided-by: you
---
# 精靈每個服務由使用者手動選「套件內」或「既有」，不偵測；精靈只管第一次

2026-09-26 的做法是只有 compose 主機名上探到的才可能是套件內、其餘泊位偵測。使用者試跑全新環境後 2026-09-29 推翻：

- **Jellyfin、qBittorrent、Prowlarr 各一頁，進頁先手動選**；選擇存下來、選完要測試。選了套件內而 compose 沒起那個服務時，說出怎麼補 `COMPOSE_PROFILES`；套件內但已初始化過改成登入。慣例照 Seerr 與 Sonarr / Radarr 的「手動填 → Test → Save」、TRaSH 的單一 `/data`（brief §20.14）。
- **不做 remote path mapping**，把「既有服務要與 Berth 在同一台主機、把同一個父目錄掛在同一個容器路徑」講清楚；套件容器名用 `berth-*` 前綴。
- **只有 Berth 時，套件內卡片進頁只查主機名、不對服務發請求**，不預選、不停用。
- **套件內 qBittorrent / Prowlarr 的介面登入**預設沿用 Jellyfin 帳密；Berth 寫進那兩台的介面密碼只存加鹽雜湊（沿用時它就是 Jellyfin 密碼，存明文會推翻「資料庫裡沒有擁有者的明文密碼」）。
- **精靈只管第一次，跑完之後的修改在設定頁**：設定頁按五個泊位分頁（Jellyfin、qBittorrent、Prowlarr、TMDB、媒體庫路徑），與精靈共用同一批元件（Jellyseerr 的做法；Sonarr / Radarr / Prowlarr 的設定頁按領域分頁、每頁可增刪測）。TMDB 是自己的泊位，不與 Prowlarr 併成「來源」。原本「精靈跑完之後它就是設定入口」讓調整索引站要跳回靠泊流程的中間，字與流程都不對。

來源：brief §19 舊列「精靈改為每個服務手動選擇」「精靈的泊位與媒體庫」「只有 Berth 時的『套件內』卡片先查主機名」「既有服務不被改動」的判定規則那一半（原文在 `docs/archive/m2.md`、`docs/archive/m3.md`、`docs/archive/m4.md`）；查證在 `docs/specs/m4/wizard-manual-choice-decision.md`。

## 當時的決定原文

- **精靈改為每個服務手動選擇（2026-09-29）**：使用者試跑全新環境後拍板：**Jellyfin、qBittorrent、Prowlarr 各一頁，進頁先手動選「套件內」或「既有」，不再偵測**；選擇存下來、選完要測試（選了套件內而 compose 沒起那個服務時說出怎麼補 `COMPOSE_PROFILES`）；套件內但已初始化過改成登入；compose 裡用不到的服務拿掉，忘了拿掉也不致命。頁面順序：Jellyfin（擁有者）→ qBittorrent → 媒體庫與路徑 → Prowlarr 與索引站（併成一頁）→ TMDB → 完成，拿掉「偵測服務」那一步；媒體庫與路徑維持在 qBittorrent 之後（M3 票 06d 的理由：掛載設錯最常卡住，越早知道越好）。同日拍板：① Jellyfin 版本下限維持 12.0；② 不做 remote path mapping，把「既有服務要與 Berth 在同一台主機、把同一個父目錄掛在同一個容器路徑」講清楚；③ 套件容器名改成 `berth-*` 前綴；④ Prowlarr 與索引站併成一頁，套件內 qBittorrent / Prowlarr 的介面登入預設「沿用 Jellyfin 帳密」；⑤ Berth 寫進那兩台的介面密碼只存加鹽雜湊（勾了沿用時那就是 Jellyfin 密碼，存明文會推翻 M4 票 06 的「資料庫裡沒有擁有者的明文密碼」；取代 M4 票 07 存明文的做法）。**推翻** 2026-09-26 的兩件：「既有服務不被改動」的判定規則（只有 compose 主機名上探到的才可能是套件內），與「精靈改為 Jellyfin 優先」的「其他服務每一個泊位偵測」；票 05 的保護（既有服務不寫帳密、不改全域偏好）保留，改讀使用者的選擇。慣例照 Seerr 與 Sonarr / Radarr 的「手動填 → Test → Save」、TRaSH 的單一 `/data`（§20.14）（§16.3、§16.4、§18、§20.14、plan §9.1、§9.3–§9.5；M4 票 15、16、17、08、09；`docs/specs/m4/wizard-manual-choice-decision.md`）
- **精靈的泊位與媒體庫（2026-09-24）**：使用者重跑精靈時拍板三件。**TMDB 從「來源」拆成自己的泊位**：泊位板變 5 格（Jellyfin、qBittorrent、Prowlarr、TMDB、媒體庫路徑），每格一個服務、用產品名；原本一格兩半只能叫「來源」，看不出底下是 Prowlarr，又夾著 TMDB。**套件內 Jellyfin 的媒體庫由使用者命名、增刪**，不只預設的 Movies / TV / Anime（照 Jellyfin 啟動精靈「新增媒體庫」的內容類型 + 名稱 + 資料夾）；精靈之後新增媒體庫仍是在 Jellyfin 建、再到 Route 設定頁接。**精靈要有導覽**：泊位做完停在結果上、上一個 / 下一個泊位、走過的泊位可點（線性 stepper 的慣例），步驟仍由狀態導出。**套件內的 Route 那一步自動跑**（2026-09-25）：媒體庫是 Berth 自己建的，沒有要選的東西，那一顆按鈕只是儀式；每一條檢查照樣逐條顯示，既有 Jellyfin 仍要勾選。那一步只依賴 Jellyfin 與 qBittorrent，要不要移到 qBittorrent 之後由 06d 的 shape 決定。**精靈只管第一次，跑完之後的修改在設定頁**（2026-09-25）：設定頁分五頁對應五個泊位、與精靈共用同一批元件（Jellyseerr 的做法；Sonarr / Radarr / Prowlarr 的設定頁按領域分頁、每頁可增刪測）。原本「精靈跑完之後它就是設定入口」讓調整索引站要按「改位址或憑證」跳回靠泊流程的中間，字與流程都不對（§16.3、plan §6、§9.3–§9.4、§11.4、M3 票 06d–06f、06i）
- **既有服務不被改動（2026-09-26；**判定規則那一半 2026-09-29 被「精靈改為每個服務手動選擇」那一列取代**，不寫帳密、不改全域偏好那一半保留）**：`berth-lab` 實測：使用者自己的 Prowlarr 還沒加索引站就被判成套件內，登入被覆寫成第 1 步的帳密；既有 qBittorrent 的全域下載路徑被改成 Berth 的目錄。**只有 compose 主機名上探到的才可能是套件內，使用者填的位址一律既有（Jellyfin 例外：沒跑過初始精靈的那一台沒有任何人的帳號可蓋，M4 票 05 定）；既有服務不寫帳密、不改全域偏好，只用 Berth 自己的分類**（Sonarr / Radarr 對下載器的慣例）（§16.3、§16.4、plan §9.3、§9.5；M4 票 05）
