---
status: done
phase: 1
feature: 安裝精靈
needs: [004, 005]
---
# 精靈第 4–6 步：qBittorrent、索引站、TMDB

精靈的三個服務設定步驟，形狀都一樣：畫面先說「將會做什麼」，按一顆按鈕，顯示逐項結果，可重按。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

精靈的三個服務設定步驟，形狀都一樣：畫面先說「將會做什麼」，按一顆按鈕，顯示逐項結果，可重按。

第 4 步 qBittorrent：顯示建議偏好與現值的差異，套用時只寫不同的鍵；套件內另設 WebUI 密碼。第 5 步索引站：套件內 Prowlarr 勾選預設公開站清單並逐站驗證；既有走 Prowlarr 位址 + key 或任意 Torznab 端點。第 6 步 TMDB：內建專案 key，可覆寫，一顆「測試」。

qBittorrent adapter 的版本差異一律依票 04 的實測結果實作，不憑文件猜。

## Done when

- [x] `GET /api/setup/qbittorrent/diff` 列出建議值與現值的差異：`temp_path_enabled`、`temp_path`、`save_path`、`auto_tmm_enabled`、`category_changed_tmm_enabled`
- [x] `POST /api/setup/qbittorrent/apply` 只寫有差異的鍵；勾了「同一組帳密」時一併設定 WebUI 密碼
- [x] 既有 qBittorrent 的 temp path 未啟用只列警告不阻擋
- [x] webapi 版本低於 2.8.4 拒絕接入並提示升級
- [x] qBittorrent adapter 的契約測試對 4.4 與 5.x 兩組錄製回應都綠燈，涵蓋 `paused` / `stopped` 與 `savePath` / `save_path` 的差異
- [x] 套件內 Prowlarr：Nyaa.si、dmhy、AniDex、Anime Tosho、ACG.RIP、Mikan、1337x、YTS、EZTV、The Pirate Bay 預設全勾，以 `indexer/schema` 取定義、`indexer` 新增、`indexer/test` 驗證，逐站顯示成功或失敗
- [x] 既有：可填 Prowlarr 位址 + API key，或任意 Torznab 端點 + key，兩者都有「測試」按鈕
- [x] TMDB 步驟用內建專案 key，可用 `settings.services.tmdb.api_key` 覆寫，「測試」呼叫 `configuration` 驗證
- [x] 三步都可重按且結果一致；重按不會重複新增索引站
- [x] qBittorrent、Prowlarr、TMDB 三個 adapter 各有 `Fake` 與契約測試
- [x] 每顆按鈕失敗時給出可複製的手動步驟

## References

- plan §9.3（第 4–6 步）、§8.1、§8.3、§8.4、§9.2、§11.1（T0.6）；brief §16.3、§20.7；票 04 的實驗結論

## Evidence

舊流程在 `4660154b`（2026-09-08）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

實作與驗證（2026-09-08）：

- **對真的服務錄了新的 fixture**：qBittorrent 4.4.5 與 5.2.3 各起一個容器錄
  `app/version`、`app/webapiVersion`、`app/preferences`、`torrents/categories`；Prowlarr 2.5.2.5491
  錄了 `indexer/schema`（十個預設站）、新增成功與兩種 400、`config/host`、單站 Torznab 的 `?t=caps`；
  TMDB 打真的 `api.themoviedb.org` 錄了 `configuration` 與 401。來源與規則寫在
  `tests/fixtures/http/README.md`。
- **十個站在這台機器上五成五敗**（`nyaasi` 查得到但沒有結果、`Anidex` 與 `animetosho-xyz` 連不上、
  `1337x` 與 `eztv` 被 CloudFlare 擋）。這正是 UI 要撐住的組合，`--scenario bundled` 的假 Prowlarr
  照這一輪的訊息演。
- **`POST /api/v1/indexer` 自己會先連站**（brief §20.7 已補）：逐站成敗來自新增那一支，
  `indexer/test` 給已經存在的站用。`?forceSave=true` 不會跳過這個檢查。
- 實跑驗證：`--scenario bundled` 走完泊位 1→3（含十站逐站結果與 TMDB 測試）、
  `--scenario outdated` 看版本閘門。深淺兩主題各 121–125 組文字對比全部 ≥ 4.5:1（最低 5.22:1），
  390px 寬版面完整可用。

超出票面、但 plan / brief 已要求而順手做掉的：

- **Prowlarr 介面登入**（brief §16.3，使用者決定一起做）：勾了「同一組帳密」時以
  `PUT /api/v1/config/host` 設 Forms 登入，等它自行重啟回來；它是自己一條纜繩（`prowlarr_login`），
  失敗不影響已經加好的站。
- **第 5、6 步的「之後再說」**（plan §9.3 的續行與跳過）。
- **套件內 Prowlarr 的 API key 在探測時就存進 `settings.services.indexer`**：不存的話第 5 步
  會拿空 key 去打真的 Prowlarr，直接 401。

留給後續的票：

- 完成頁「列出跳過了什麼、在哪裡補」是票 09 的第 8 步。
- `QbittorrentCategory` / `categories()` 與 `pause_parameter` 目前只有契約測試在用——它們是本票
  驗收「涵蓋 `paused` / `stopped` 與 `savePath` / `save_path` 的差異」的載體，消費者分別在票 09
  （category）與 M1（送單）。
- 既有 Prowlarr 的「測試」只驗位址與 key，不檢查它有哪些站；要不要在健康頁列出來由票 10 決定。

## 舊流程的資料

- 舊編號：M0 票 08（`.scratch/m0/issues/08-wizard-services.md`）
- 舊票的 Blocked by：04、05

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-08 | 08 精靈第 4–6 步 | 泊位 2（qBittorrent 逐鍵差異與套用、版本閘門、密碼）與泊位 3（十個預設索引站逐站成敗、既有 Prowlarr / 任意 Torznab、TMDB 內建憑證可覆寫、兩步可跳過）完成。**對真服務錄了 14 份新 fixture**：qBittorrent 4.4.5 與 5.2.3 各一組、Prowlarr 的 schema 與三種新增結果、Torznab caps、TMDB configuration。十個站在本機五成五敗，逐站結果就是 UI 要撐住的東西。297 個後端測試 + 70 個前端測試綠燈；playwright 實跑 `bundled` 與 `outdated` 兩個情境，深淺兩主題文字對比最低 5.22:1 | `/implement docs/tickets/009-m0-09-wizard-routes.md` |

### 這張票的決定與偏差

- 2026-09-08 票 08：**`POST /api/v1/indexer` 在存之前會先連一次那個站**，連不上回 400 加逐條理由
  而且什麼都不建立（`?forceSave=true` 也一樣）。所以「逐站驗證」不是 plan §9.3 原本寫的
  「新增之後再 `indexer/test`」，而是新增那一支本身；`indexer/test` 留給已經存在的站（重按時用）。
  plan §8.4、§9.3 第 5 步與 brief §20.7 已改。實測十個站五成五敗。
- 2026-09-08 票 08：Prowlarr 的介面登入（brief §16.3）一起做了——票面沒有這一條，使用者決定納入。
  它是自己一條纜繩 `prowlarr_login`，**不與既有路徑的 `prowlarr` 同名**：同名會讓「第 5 步做完了沒」
  把一條永遠存在的憑證步驟當成「至少接上了一個站」，十站全失敗也放行。
- 2026-09-08 票 08：**套件內 Prowlarr 的 API key 在第 2 步探測時就寫進 `settings.services.indexer`**。
  它只有唯讀掛載讀得到，不存的話第 5 步會拿空字串去打真的 Prowlarr。使用者貼過的值優先。plan §9.3 已補。
- 2026-09-08 票 08：qBittorrent 設過密碼、Prowlarr 加過索引站之後，那個服務的判定釘住不再重探
  （`ServiceProbe.configured`）。判定規則是「免密可進 / 一個索引站都沒有 → 套件內」，而這兩件事
  正是 Berth 自己剛做掉的。`configured` 的意思因此從「使用者填的」擴成「重探會說謊的」。
- 2026-09-08 票 08：TMDB 的內建憑證用 v4 的 read access token（走標頭，不進網址也就不落在 log 裡），
  但覆寫欄位**兩種形狀都收**——TMDB 的帳號頁同時發 v3 key 與 v4 token，認形狀比多一個設定項好。
  plan §8.3 已改。
- 2026-09-08 票 08：`app/setPreferences` 收的是表單裡一個叫 `json` 的欄位，不是 JSON body；
  `web_ui_password` 只寫不讀，所以「密碼設過了沒」只能比對 Berth 自己上一次寫下去的值。plan §8.1 已補。
- 2026-09-08 票 08 code-review：**路徑鍵的差異比對要正規化尾斜線**。4.4.5 把設進去的 `/data/x`
  讀回來寫成 `/data/x/`，照字面比的話那兩個鍵在 4.4 上永遠「不同」，每次重按都重寫一次同樣的值，
  「重按結果一致」就破了。
- 2026-09-08 票 08 code-review：qBittorrent 的密碼與 Prowlarr 的登入都改成**就地攔下例外**。
  原本它們的失敗會冒到整個命令的 except，把前面五個鍵 / 十個站的結果一起丟掉——而那些事已經做完了。
- 2026-09-08 票 08 code-review：`POST /setup/indexers/apply` 對既有索引站回 422。UI 在那個狀態下
  不給按鈕，但端點本身也要擋——brief §16.4 的紅線是「既有服務只做檢查」。
- 2026-09-08 票 08 code-review：四個泊位各自複製一份 `StepView` 與 `_message`，收斂成
  `services/steps.py`。形狀本來就是同一個：`SetupStep` 是它存下來的樣子，`StepView` 是讀出來的樣子。
