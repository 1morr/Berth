---
status: done
phase: 6
feature: 安裝精靈
---
# 既有服務不被改動：判定規則與 qBittorrent 全域偏好

2026-09-26 在 `berth-lab`（`C:\Users\Roxy\berth-lab`，模擬「另一份 compose 起的舊服務」）走精靈實測：

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

2026-09-26 在 `berth-lab`（`C:\Users\Roxy\berth-lab`，模擬「另一份 compose 起的舊服務」）走精靈實測：

- **舊 Prowlarr 被判成套件內，登入被覆寫**。使用者自己的 Prowlarr（表單登入 `homeprowlarr`、還沒加索引站）在第 2 步
  填位址與 API key 按「測試連線」後判成「套件內」（理由 `no_indexers`），第 6 步加站時 Berth 以第 1 步的帳密
  `PUT config/host`，登入帳號被改成 `labgate` 並重啟——畫面一路寫著「你自己的既有服務不會被改動」。
  成因：`_verdict_prowlarr` / `_verdict_qbittorrent`（`berth/services/setup.py:447-475`）同時用在 compose 主機名
  的探測與使用者填的位址，判定只看「沒有索引站」「免密可進」。qBittorrent 同一條路：開了「本機 / 子網免驗證」的
  舊 qBittorrent 會被判成套件內、WebUI 密碼被寫（推論，這張票要 repro）。
- **舊 qBittorrent 的全域偏好被改**。既有 qBittorrent 在第 4 步「套用這 5 個鍵」把全域 `save_path` 從
  `/data/downloads` 改成 `/data/torrent/complete`、`temp_path` 也換掉——使用者之後不經 Berth 加的 torrent 全部
  跑去 Berth 的目錄。brief §16.4 寫的是「用自己的 `berth-*` category 與新的 save path」「temp path 未啟用只給警告」，
  實作對既有服務也寫全域鍵。Sonarr / Radarr 對下載器只用分類，不碰全域偏好。

## Approach

1. **先 repro**：整合測試兩條——使用者填的 Prowlarr 位址沒有索引站、使用者填的 qBittorrent 位址免密可進，
   都不得判成套件內，之後的步驟不得寫它們的帳密（Fake 上斷言沒有 `config/host` PUT / `setPreferences` 帶密碼）。
2. **判定規則**：只有 compose 主機名（`services.clients.bundled_targets`）上探到的才可能是套件內；使用者填的
   位址一律既有。Jellyfin 例外要想清楚並寫進 plan §9.3：使用者填的位址上是一台還沒跑過初始精靈的 Jellyfin，
   代建管理員不會蓋掉任何人的帳號——06 會重寫這一步，這裡只定規則。
3. **既有 qBittorrent 不寫全域鍵**：第 4 步對既有服務只列建議與現值、說明影響，不提供「套用」全域的
   `save_path` / `temp_path` / `temp_path_enabled`；Berth 的路徑全靠分類（建立時帶 save path）與逐個 torrent 的
   `autoTMM=true`。Route 檢查第 2 條（`download_path`）對既有服務改看分類回報的路徑，不看全域 `save_path`
   （plan §9.5 那一條原本寫「全域那一條在第 4 步就已經被設成 Berth 的 complete 根目錄」，一併改）。
   `auto_tmm_enabled`、`category_changed_tmm_enabled` 同樣只對套件內寫，既有的逐個 torrent 指定。
4. 已經被這條 bug 寫過的安裝沒有 migration：只有被判錯的那一台受影響，而判定結果存在 `settings.setup`；
   在 CHANGELOG 說明「曾把既有 Prowlarr / qBittorrent 判成套件內的安裝，請在該服務自己的介面確認登入」。

## Done when

- [x] 兩條 repro 修前紅、修後綠（貼輸出）；雙向：compose 主機名上的空 Prowlarr / 免密 qBittorrent 仍判套件內
- [x] 既有 qBittorrent 走完第 4、5 步後全域 `save_path` / `temp_path` 不變，送單照樣落在 Berth 的分類路徑（整合測試）
- [x] `berth-lab/reset.sh existing` 之後用 playwright 走一次精靈：舊 Prowlarr 的登入帳號、舊 qBittorrent 的預設下載路徑都沒變
- [x] plan §9.3、§9.5 與 brief §16.3、§16.4 同步；CHANGELOG 一條
- [x] lint、type、test 綠燈

## References

- plan §9.3 第 2、4、6 步、§9.5；brief §16.3、§16.4、§19 2026-09-26「既有服務不被改動」那一列；progress.md 2026-09-26「試跑回饋」那一行

## Evidence

舊流程在 `bd6c860e`（2026-09-27）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-27 實作（session 紀錄見 progress.md）。repro 修前的輸出：`test_a_typed_prowlarr_without_indexers_is_existing_and_keeps_its_login`、`test_a_typed_password_free_qbittorrent_is_existing_and_gets_no_password` 都在判定紅——`At index 0 diff: <ServiceOrigin.BUNDLED: 'bundled'> != <ServiceOrigin.EXISTING: 'existing'>`（`2 failed, 2 passed`）；修後 `7 passed`（含 code-review 補的 `connect_indexer` 那一條與第 4、5 步、漂移兩條）。
- code-review 沒處理的：
  - `qbittorrent_target` 與 `indexer._target` 在沒有判定時預設 `BUNDLED`。正常流程裡第 4、6 步之前一定有判定，寫不出失效條件，沒改；判定缺失、位址卻已存的舊資料才會走到。
  - 測試的 `tests/integration/factories.COMPOSE` 手寫了 qBittorrent 的預設 port 8080；`verdict()` 小工具在三個測試檔各有一份。
  - `QbittorrentStep.tsx` 裡 `writes ? … : …` 出現七次；既有那一台的畫面長大時再拆成自己的元件。
- `berth-lab`：`existing/docker-compose.yml` 的 Berth image 改成這一張 build 的 `berth:m4-05`；`CREDENTIALS.md` 的 Prowlarr API key 是 reset 之前那一把（reset 之後 Prowlarr 重新產生，要到它的「設定 → 一般」抄）；精靈第 1 步的帳密記在 `.creds.env` 的 `BERTH_*`。

## 舊流程的資料

- 舊編號：M4 票 05（`.scratch/m4/issues/05-existing-services-untouched.md`）
- 舊票的 Blocked by：None — can start immediately（排在 06 之前：06 會重寫第 1 步，這張先把會毀資料的那條堵住）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-27 | M4 05 既有服務不被改動：判定規則與 qBittorrent 全域偏好 | **使用者填的位址一律既有，除非它就是 compose 主機名**（`clients.same_host` 比 `bundled_targets` 的主機名與 port；`setup.connect_service` 多一個必填的 `compose_hosts`）：qBittorrent 免密可進、Prowlarr 沒有索引站在使用者填的位址上判 `existing` / `connected`；Jellyfin 例外（沒跑過初始精靈的那一台沒有任何人的帳號）。repro `tests/integration/test_setup_existing_untouched.py` 兩條修前紅（判定回 `bundled`）、修後綠，雙向兩條（compose 主機名上的空 Prowlarr、免密 qBittorrent 仍是套件內）一直綠。**code-review 抓到第二扇門**：套件內 Prowlarr 連不上時第 6 步照樣給連線表單，`indexer.connect_indexer` 只存位址、判定留在套件內，加站就會 `PUT config/host`——補 repro（修前紅）並讓它把判定改成既有、釘住。**既有 qBittorrent 一個全域鍵都不寫**：第 4 步五條纜繩記成 `skipped`、細節是現值（`writes_preferences=false`，畫面換成「確認你的 qBittorrent」、剖面「你的偏好（Berth 不會寫入）」、按鈕「確認，不改任何設定」）；Route 檢查 `download_path` 對既有只 `stat` 分類回報的路徑；健康漂移與設定頁的還原只看套件內。整合測試走完第 4、5 步再送單：全域五鍵不變、送單落在 `berth-anime`；mutation（讓既有照舊寫鍵、讓 Route 檢查照舊看全域）各自轉紅。**`berth-lab` 實測**（`berth:m4-05` image、`reset.sh existing`、playwright 走到第 6 步並直打 `indexers/apply` 與 `qbittorrent/apply`）：三個服務都判既有（Prowlarr `connected:0`，修正前是 `bundled:no_indexers`）；走完之後舊 Prowlarr 登入仍是 `homeprowlarr`、容器沒被重啟，qBittorrent 的 `save_path=/data/downloads`、`temp_path`、三個布林與 WebUI 帳號與開工前的基準相同，只多了 `berth-tv shows` 分類；`indexers/apply` 回 422。實跑另修兩處說錯的字：回頭看的說明、`download_path` 的端點標籤。ruff / format / mypy（367 files）/ lint-imports（6 kept）綠，pytest **3204 passed**；tsc / eslint / prettier 綠、vitest **993 passed**；前端 e2e `existing`、`existing-390`、`wizard`、`settings` 綠 | 下一張：M4 06 |

### 這張票的決定與偏差

- 2026-09-27 M4 票 05：**填的就是 compose 主機名時照舊規則判**（票面「使用者填的位址一律既有」的例外之一，另一個是 Jellyfin）：讀不到唯讀掛載的套件內 Prowlarr，使用者貼 key 時填的正是 `http://prowlarr:9696`，判成既有會讓預設站對它不跑（M0 票 05 的測試守著）。比的是主機名與 port，不比 scheme、尾斜線、大小寫。
- 2026-09-27 M4 票 05：**既有 qBittorrent 的第 4 步仍是一步、仍要按**：按鈕只確認連得上、版本夠新，五條纜繩記成 `skipped`、細節是它的現值；`StepStatus.SKIPPED` 的定義補一句「既有服務上 Berth 不該動的東西也是它」。不自動略過這一步：版本低於 4.4 的舊 qBittorrent 要停在這一步說升級。
- 2026-09-27 M4 票 05：**健康頁的漂移與設定頁的「還原建議設定」只看套件內**（票面只提第 4 步）：既有那一台一個鍵都不寫之後，照舊報漂移就是一盞永遠滅不掉、按了也不會寫任何東西的燈。
- 2026-09-27 M4 票 05 收尾時修的（code-review）：**第 6 步的連線表單是第二扇門**。套件內 Prowlarr 連不上時 `IndexerStep` 照樣給表單，`connect_indexer` 只存位址不動判定，之後的預設站與 `config/host` 就對著使用者自己的 Prowlarr 跑。它現在套同一條規則：填的不是 compose 主機名，判定改成既有並釘住。
