---
status: accepted
decided-by: you
---
# 部署只用 compose 檔加 `.env`；`.env` 只放 Berth 在容器裡看不到的主機端事實

使用者試跑時，套件的預設 port 與開發環境相撞：手改 compose 之後，深連結仍開到容器內的 8096，qBittorrent 的 WebUI 也回 401。決定：

- **`.env` 只放主機端事實**，也就是五個對外 port；Jellyfin 的 port 同時交給 Berth 推導深連結，qBittorrent 的 WebUI port 內外兩側一起換。
- **其餘設定不搬進 `.env`**：同一個值有兩個來源時必須選邊（Immich 設了 `IMMICH_CONFIG_FILE` 就把 UI 整個鎖住；Servarr 只把少數 key 開放成 `APP__SECTION__KEY` 環境變數）；Route 是動態的；`.env` 不放秘密（秘密在 DB，brief §16.2）；精靈「打開 8383 就能設定完」的價值要留著。
- **部署只用 compose 檔加 `.env`**（2026-10-09 使用者推翻「release zip 含 `preseed/`」）：貼進 Unraid Compose Manager 或任何資料夾就能 `up`，不下載 zip、不放額外檔案；preseed 腳本內嵌進 compose（brief §20.18）。2026-10-13 部分恢復：每一版的 Release 附上 `docker-compose.yml` 與 `example.env`（取自那一版的 tag），README 連 `releases/latest/download/<附件名>`，發版不必改連結（Immich 的慣例，§20.17）。使用者先前在意的是 zip，兩個純文字附件不在此限。

來源：brief §19 舊列「部署的 port 進 `.env`」「第四輪可用性審計的八項」E4、「部署檔改成最新 Release 的附件」（原文在 `docs/archive/m2.md`、`docs/archive/m4.md`）。

## 當時的決定原文

- **部署的 port 進 `.env`（2026-09-24）**：使用者試跑時，套件的預設 port 與開發環境相撞：手改 compose 之後，深連結仍開到容器內的 8096，qBittorrent 的 WebUI 也回 401。**只有 Berth 在容器裡看不到的主機端事實進 `.env`**，也就是五個對外 port；Jellyfin 的 port 同時交給 Berth 推導深連結，qBittorrent 的 WebUI port 內外兩側一起換。**其餘設定不搬進 `.env`**：同一個值有兩個來源時必須選邊（Immich 設了 `IMMICH_CONFIG_FILE` 就把 UI 整個鎖住，[文件](https://docs.immich.app/install/config-file)；Servarr 只把少數 key 開放成 `APP__SECTION__KEY` 環境變數）；Route 是動態的；`.env` 不放秘密（秘密在 DB，§16.2）；精靈「打開 8383 就能設定完」的價值要留著（§12、§16.3、plan §9.1–§9.2、§11.4、M3 票 06b）
- **第四輪可用性審計的八項（2026-10-08，使用者拍板 E1–E7 照建議、E8 提供機器；`docs/research/usability-audit-2026-10-07.md` §2）**：**E1 既有 Jellyfin 缺某類型的媒體庫時，頁 3 多一列「新建一個媒體庫」，勾了才建**：新建的媒體庫是獨立物件，納入「Berth 擁有的物件」（推翻 §16.4「既有不建媒體庫」）。**E2 Jellyfin 掃描收斂成只刷新 Berth 寫入的那個媒體庫**；Jellyfin 沒有可用的單一媒體庫端點時，退而把全庫掃描寫進 §16.4 物件表與既有服務卡片（先查 OpenAPI）。**E3 設定 → Prowlarr 加「不用 Prowlarr」**：健康不再檢查、搜尋改說明走 RSS。**E4 部署檔改成 release 附件**（compose、`.env.example`、`preseed/` 一個 zip，Immich 的做法），不內嵌 preseed、不叫人 clone。**2026-10-09 使用者推翻 E4：部署只用 compose 檔加 `.env`**（貼進 Unraid Compose Manager 或任何資料夾就能 `up`，不下載 zip、不放額外檔案）；preseed 腳本內嵌進 compose（§20.18），Release 頁保留、只放那一版的說明不附檔案，README 連到這一版 tag 底下的原始檔（M4 票 70、71）。**E5 現在發 0.2.0**（含 M4 票 43–54）。**E6 偵測到媒體庫裡有 Berth 不認得的檔案時，在畫面上給「從媒體庫重建帳本」**（`rebuild-ledger`）。**E7 README 安裝頁只留必讀**（取得檔案、改 2–4 個值、`up -d`、先申請 TMDB key、精靈每頁一句），其餘搬到 `docs/`。**E8 原生 Linux 實跑用使用者電腦上 VMware Workstation 的 Linux VM**（M4 票 42 的機器）。同日補充：**使用者實際要跑 Berth 的機器是 Unraid**，另開一張 Unraid 實跑，結果會影響 E4 的部署檔與 E7 的 README。那台現在跑的是 Emby 與 Jackett；**使用者選 (a)：Berth 帶自己的 Jellyfin 與 Emby 並存**（不支援 Emby、不改回 Jackett，換到 Jellyfin 之後再決定），Unraid 實跑是 M4 票 55。（本報告 §2、§9；拆票從 M4 票 55 起）
- **部署檔改成最新 Release 的附件（2026-10-13，使用者；M4 票 97）**：每一版的 Release 附上 `docker-compose.yml` 與 `example.env`（取自那一版的 tag），README 連 `releases/latest/download/<附件名>`，發版不必改連結；要固定某一版把 `latest/download` 換成 `download/v<版號>`。推翻票 71 的「Release 頁只放說明、不附檔案」：使用者先前在意的是 zip，兩個純文字附件不在此限。Immich 的慣例（§20.17）（§20.17；plan §9.1；`docs/development.md`〈發版〉）
