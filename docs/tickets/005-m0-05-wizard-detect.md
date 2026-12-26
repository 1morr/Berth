---
status: done
phase: 1
feature: 安裝精靈
needs: [003]
---
# 精靈骨架、建立管理員與服務偵測（第 1–2 步）

這是第一張 UI 票：開頭先跑 `/impeccable hooks on` 與 `/impeccable init`，新頁面先 `shape` 再實作。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

這是第一張 UI 票：開頭先跑 `/impeccable hooks on` 與 `/impeccable init`，新頁面先 `shape` 再實作。

乾淨環境開瀏覽器落在 `/setup`，走完精靈前兩步：建立 Berth 管理員（帳號、密碼，勾選「同一組帳密也套用到 qBittorrent 與 Prowlarr 介面」，預設勾），然後 Berth 逐一探測三個 compose 主機名，在畫面上逐服務顯示判定結果是「套件內」還是「既有」。setup 未完成時 `setup/*` 匿名開放、其他頁一律導向精靈。

**與 plan 的偏差**：plan §11.1 把 adapters（T0.4）與精靈（T0.6）分成兩個任務，本里程碑改成按精靈步驟垂直切票，每張票帶進自己需要的 adapter 能力、Fake 與契約測試。開工時確認這條已在 `docs/progress.md` 的「偏差與決定」。

## Done when

- [x] `GET /api/setup/status` 回目前步驟與各服務判定；setup 完成後 `setup/*` 需登入（登入本身在票 07，在它落地之前完成後一律 401）
- [x] `POST /api/setup/admin` 存下管理員帳號與**明文**密碼，以及「套用到其他服務」的勾選（改用明文的理由見 progress.md 偏差；密碼只進不出，回應裡沒有它）
- [x] `POST /api/setup/detect` 逐一探測 `jellyfin:8096` 的 `/System/Info/Public`、`qbittorrent:8080` 的 `/api/v2/app/version`（免密）、`prowlarr:9696` 的 `/ping`，並從唯讀掛載的 `/ext/prowlarr/config.xml` 讀 API key
- [x] 判定規則正確：Jellyfin `StartupWizardCompleted=false`、qBittorrent 免密可進、Prowlarr 讀得到 key 且無索引站 → 套件內；否則既有並顯示連線表單
- [x] 服務未就緒時輪詢至多 2 分鐘，UI 顯示等待狀態，逾時後可重試
- [x] 三個服務可任意組合：把 Jellyfin 從 `COMPOSE_PROFILES` 拿掉後該服務顯示為既有並出現表單，其餘兩個仍判為套件內
- [x] Prowlarr 讀不到 API key 時退回手動貼上，也支援 `PROWLARR__AUTH__APIKEY` 的部署方式
- [x] 探測用到的三個 adapter 各有 `Protocol` 介面與 `Fake`，契約測試對 `tests/fixtures/http/` 的錄製回應綠燈
- [x] 前兩步各自可重跑且不產生重複資料
- [x] 未完成 setup 時直接開 `/` 會被導向 `/setup`
- [x] playwright 對 Fake 後端跑通前兩步並附結果

## References

- plan §9.3（第 1–2 步）、§6（setup 群組）、§7、§11.1（T0.6）；brief §16.3

## Evidence

舊流程在 `07d0ccda`（2026-09-07）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 實跑結果（2026-09-07）

`scripts/fake_setup_server.py` 起真的 Berth（真 API、真 DB、真前端 build），只把三個外部服務換成 Fake。

- **`bundled`**：`/` 導向 `/setup` → 建立管理員 `skipper`（剖面四列即時跟著帳號與勾選變）→ 探測 →
  三格泊位點亮為「套件內」，帶實測值 `10.11.11`、`v5.2.3 · Web API 2.15.1`；重新整理後仍在第 2 步（續行成立）。
- **`mixed`**：Jellyfin `not_deployed`、qBittorrent `auth_required`、Prowlarr `has_indexers` →
  三格轉「既有」並就地展開連線表單（Jellyfin 只有位址、qBittorrent 加帳密、Prowlarr 加 API key），
  `not_deployed` 那條另附可複製的 `COMPOSE_PROFILES=…`。
- **`starting`**：qBittorrent `pending`，倒數貼在那一條纜繩上；8 秒內實測 3 次 `POST /setup/detect`
  （首次 + 兩次 3 秒輪詢），超過 120 秒後自動轉「逾時」並換成「重試」按鈕與 `docker compose ps/logs` 指令。
- **對真服務的 smoke**：用 `deploy/docker-compose.yml` 起乾淨的三個容器錄 fixture，並在 compose 網路內
  跑過分類器——`jellyfin:8096` → 200、`sonarr-not-here:8096` → `NOT_DEPLOYED`、`jellyfin:9999` → `UNAVAILABLE`。

**無障礙**（WCAG 2.2 AA，PRODUCT.md）：深淺兩主題所有文字配對實測 ≥ 4.5:1
（深色 `ink/hull` 14.18、`ink-dim/deck` 6.53、`on-signal` 對四個塗裝色 6.53–12.35、`blocked-ink/well` 5.96；
亮色對應值 15.02 / 7.25 / 6.53–12.35 / 6.00），分隔線與按鈕邊框 ≥ 3:1。
Tab 序與視覺序一致、無 positive tabindex，焦點環是內底色外字色的雙環（單色會在黃色塗裝上消失）。
390px 寬無橫向溢出（`documentElement.scrollWidth === clientWidth`），泊位板自己水平捲動。

### code-review 的發現（都已處理）

Spec 軸抓到兩個真的 bug，兩個都在同一個 commit 修掉並補了迴歸測試：
重探會清掉使用者剛填好的連線、以及「測試連線」把套件內的 Prowlarr 永久判成既有。
Standards 軸抓到的死鍵、硬編文案、CONTEXT.md 未更新、共用元件放錯資料夾也一併處理。
細節記在 `docs/progress.md` 的「偏差與決定」。沒有留下未處理的發現。

### 留給後面的票

- **`DESIGN.md` 尚未產生**：新世界剛落地，依 impeccable 的規則由 documenter 在 M0 UI 收尾（票 11）
  依實際做出來的東西寫，不在本票先寫一份規則書。
- **shadcn/ui 未引入**（見 progress.md 偏差）。票 06 起若出現需要行為原語的元件（dialog、popover、
  combobox），在那一票引入並回頭統一。
- **`POST /setup/services/{kind}` 只做到「存下來並測一次」**：Jellyfin 的管理員登入與 API key 在票 06，
  qBittorrent 的偏好差異在票 08，兩者都會擴充同一個 client `Protocol`。
- **CSRF 的伺服器端檢查在票 07**。前端的 API client 已經對所有非 GET 帶 `X-Requested-With`，
  票 07 只需要加伺服器端那一半。

## 舊流程的資料

- 舊編號：M0 票 05（`.scratch/m0/issues/05-wizard-detect.md`）
- 舊票的 Blocked by：03

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-07 | 05 精靈第 1–2 步 | `/setup` 精靈骨架完成：`GET /api/setup/status`、`POST /api/setup/admin`、`POST /api/setup/detect`、`POST /api/setup/services/{kind}`；Jellyfin / qBittorrent / Prowlarr 三個 adapter 各有 `Protocol`、HTTP 實作與 `Fake`，契約測試跑對真服務錄下來的 `tests/fixtures/http/`。UI 依 direction contract「泊位調度板」重寫視覺系統（票 02 的佔位 token 全換），zh-Hant 與 en 並列。125 個後端測試 + 24 個前端測試綠燈；playwright 對 `scripts/fake_setup_server.py` 的三種情境實跑前兩步，深淺兩主題所有文字對比 ≥ 4.5:1 | `/implement docs/tickets/006-m0-06-wizard-jellyfin.md` |

### 這張票的決定與偏差

- 2026-09-07 票 05 `/impeccable init`：UI 語言從「zh-Hant 唯一、不做英文版直到有需求」改成 **zh-Hant 與 en 並列**。推翻 brief §16.2 與 plan §7，兩處已改。理由是使用者確認 Berth 是開源給自架者、且要面向英語使用者。`web/src/i18n/` 目前寫死 `lng: 'zh-Hant'` 且只有一個語言檔，票 05 實作時補上 en 與語言偵測。
- 2026-09-07 票 05 `/impeccable init`：裝置假設定為「桌機為主，但每頁都要有真正可用的窄版」。brief 與 plan 原本完全沒有裝置或螢幕尺寸的敘述，已補進 plan §7 與 `PRODUCT.md`。
- 2026-09-07 票 05 `/impeccable init`：無障礙目標定為 **WCAG 2.2 AA**，是驗收條件不是加分項。brief 與 plan 原本沒有任何無障礙要求，已補進 plan §7 與 `PRODUCT.md`；之後每頁的 `/impeccable audit` 以它為準。
- 2026-09-07 票 05 `/impeccable init`：新增根目錄 `PRODUCT.md`（impeccable 的產品脈絡，CLAUDE.md 已列為文件之一）與 `.impeccable/`（設計偵測 hook 設定，`config.local.json` 已加進 `.gitignore`）。`DESIGN.md` 還沒建立——它在第一個頁面 `shape` 之後才由 impeccable 依實際做出來的東西產生。
- 2026-09-07 票 05 `/impeccable shape 設定精靈`：精靈可**續行**（狀態在 `settings.setup`），第 5 步索引站與第 6 步 TMDB **可跳過**，其餘不可跳。plan §9.3 原本沒寫這兩件，已補。同時把八步歸成四個泊位（Jellyfin / qBittorrent / 來源 / 媒體庫路徑），與 M0 驗收的「四項綠燈」對齊。
- 2026-09-07 票 05 `/impeccable shape 設定精靈`：視覺世界定案為「泊位調度板」（concept-seed `b84bd503`，card `assigned`，使用者於決策頁鎖定）。執行契約 **code-led**（此 harness 無圖像生成）。shape brief 寫在 `docs/specs/m0/wizard-shape.md`；direction contract 由票 05 的 build session 寫，DESIGN.md 由票 11 產生。
- 2026-09-07 票 05：`settings.setup` 存的是**明文密碼**，不是票的驗收寫的「密碼雜湊」。理由是雜湊沒有消費者也做不到該做的事——第 3 步要拿這組帳密去建 Jellyfin 管理員（plan §9.4 第 3 步），第 4 步要拿它設 qBittorrent 的 WebUI 密碼，兩者都需要明文；Berth 自己從不驗證這組密碼（登入走 Jellyfin，brief §11）。與其他 `settings.services.*` 的 key 與密碼一致，只靠檔案權限保護（brief §16.2）。票的驗收行已改。
- 2026-09-07 票 05：`settings.setup` 移除票 02 建的 `current_step` 欄位，步驟改成由狀態導出（管理員未建立 → 1；有服務還在探測或逾時 → 2；否則 3）。理由是精靈可續行也可重跑，存游標會在偵測結果變回等待時說謊。已補進 plan §9.3 第 2 步。
- 2026-09-07 票 05：「探不到服務」拆成兩種判定——主機名解不到（`socket.gaierror`）→ 不在 compose 裡，立刻判既有；解得到但連不上 → 容器啟動中，續探到 2 分鐘上限後判逾時。plan §9.3 原本只寫「探不到或已設定過 → 既有」。**實測發現**：這條鏈在 httpx 是 `ConnectError → httpcore.ConnectError → socket.gaierror`，而第二層是 `__context__` 不是 `__cause__`，只走 `__cause__` 會把「服務不在」誤判成「還在啟動」，害使用者白等兩分鐘。在 compose 網路內對 Docker 內建 DNS 實測確認。另外本機開發用的 DNS 會劫持 NXDOMAIN（`.invalid` 也解得到位址），所以逾時的 UI 也給連線表單，兩種 DNS 環境都走得下去。
- 2026-09-07 票 05：新增 `POST /api/setup/services/{kind}`（plan §6 已補）。票只寫「顯示連線表單」，但「Prowlarr 讀不到 API key 時退回手動貼上」要成立，貼上的值就必須真的存得下來並生效，否則表單只是擺設。同時帶進 qBittorrent 的 `auth/login`（既有服務的「測試連線」要真的驗得了帳密）。測不過也照樣存，使用者才能改一個欄位再按一次。
- 2026-09-07 票 05：adapter 的例外名一律以 `Error` 結尾（`ServiceUnavailableError`…），推翻 plan §8.1 原本寫的 `ServiceUnavailable` / `AuthFailed` / `CategoryMissing`。理由是 ruff 的 N818 擋下來，而為了三個名字在專案全域關掉一條 lint 規則不划算。plan §8.1 已改。
- 2026-09-07 票 05：import-linter 的「api and pipeline call services only」契約加上 `allow_indirect_imports`。理由是 `api → services → models` 正是 plan §1.3 要的方向，沒有這個旗標時任何經由 services 的間接依賴都算違規，票 02 沒踩到只是因為當時 api 還沒呼叫過 services。
- 2026-09-07 票 05：**不引入 shadcn/ui**，推翻 plan §7 / §1.4 的「shadcn/ui 為元件基礎」（僅就第 1–2 步而言）。理由是這兩步沒有任何需要行為基礎的元件（無 dropdown / dialog / popover / tabs），原生 `input` / `checkbox` / `button` 的無障礙比 Radix 重寫的更好；真的需要行為原語的那一步再引入。plan §7 未改，等票 06–09 確認是否真的需要。**2026-09-22 結案**：三個里程碑沒有一個元件需要它，plan §1.4 / §7 與 PRODUCT.md 已拿掉 shadcn/ui。
- 2026-09-07 票 05：**不引入 webfont**。方向要求「模板噴字 + 貨櫃編號等寬」，但自架應用不該對 Google Fonts 發請求、離線也要成立，所以改用等寬系統堆疊加重字距、橫線與塗裝色塊承載那個語彙。shape brief 標為「最大實作風險」的字體問題就此定案，已寫進 direction contract 的 Resolved 段。
- 2026-09-07 票 05：`.label` 的中文分岔用**塗上去的刻度**（空 `content` + `inline-block` 背景）而不是 `▸` 字元。實測 `content: '▸ '` 會被算進無障礙名稱，螢幕閱讀器把「帳號」念成「三角形 帳號」。
- 2026-09-07 票 05：四個信號色與 `on-signal` **兩個主題共用**，只有中性色與「當字用」的兩個信號色（`blocked-ink`、`secured-ink`）隨主題換。理由是亮色主題原本把信號色壓深配白字，實測只有 3.60:1，過不了 AA；改成「同一罐漆配黑字」之後兩個主題所有文字配對都 ≥ 4.5:1（實測值記在票的 Comments）。
- 2026-09-07 票 05 code-review：**重探會清掉使用者剛接好的服務**。`detect_services` 整份覆寫 `settings.setup.services`，而前端只要有服務還在啟動就每 3 秒自動探一次——「Jellyfin 被拿掉 profile + qBittorrent 還在啟動」正好是票上寫的組合，填完表單三秒後就被判回「探不到」。`ServiceProbe` 因此多一個 `configured` 旗標，重探跳過它；要重測就用那個服務自己的「測試連線」。
- 2026-09-07 票 05 code-review：**「測試連線」的判定改用與探測相同的規則**，不再一律判「既有」。原本的寫法會讓一台讀不到 API key 的**套件內** Prowlarr 在使用者貼上 key 之後永遠是既有，票 08 的十個預設索引站對它就不會跑。判定看的是服務自己報出來的事實，不是位址是誰填的。唯一的差別是「連不上」：探 compose 主機名時代表容器還在啟動（該等），使用者自己填的位址連不上就是連不上（不給倒數）。
- 2026-09-07 票 05 code-review：信號色的規則收斂成「探測成功與否」而不是單一 reason。既有服務連得上是 `secured`（這一步的事做完了），連不上才是 `assigned`。同時把 `SIGNAL_FILL` 與 `Signal` 從 `setup/` 移到 `components/signal.ts`、控制項移到 `components/controls.tsx`——健康頁已經在用它們，共用元件不該住在精靈專屬資料夾。
- 2026-09-07 票 05 code-review：`SetupStatus` 不再帶 `admin_password`。它只有測試讀得到，API 本來就刻意剝掉，票 06 / 08 直接讀 `settings.setup`。
