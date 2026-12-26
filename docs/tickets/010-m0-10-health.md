---
status: done
phase: 1
feature: 健康檢查
needs: [007, 009]
---
# 健康檢查迴圈、健康頁與服務設定頁

背景迴圈定期跑四項健康檢查（Jellyfin、qBittorrent、索引站、Route 硬鏈接與跨服務可見性），健康頁顯示每個服務與每個 Route 的狀態、最後成功時間、失敗原因與修正建議；服務設定頁可重測連線、重新套用建議設定。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

背景迴圈定期跑四項健康檢查（Jellyfin、qBittorrent、索引站、Route 硬鏈接與跨服務可見性），健康頁顯示每個服務與每個 Route 的狀態、最後成功時間、失敗原因與修正建議；服務設定頁可重測連線、重新套用建議設定。

迴圈以 asyncio task 在 lifespan 啟動，各服務獨立 try/except，一個服務掛掉不拖垮其他檢查。
（原文還寫了「與退避」，實作沒有做——理由見 `docs/progress.md` 的偏差與決定。）

## Done when

- [x] `health_checker` 在 lifespan 啟動與關閉，關閉時不留 pending task
- [x] `GET /api/health` 匿名回 ok / degraded；`GET /api/health/detail` 需登入，回逐服務與逐 Route 的明細與最後成功時間
- [x] 健康頁四項綠燈
- [x] 停掉任一服務後 5 分鐘內該項變紅，顯示原因與修正建議；其餘三項不受影響
- [x] 服務重新啟動後自動恢復綠燈，不需重啟 Berth
- [x] 設定頁可對每個服務「測試連線」，結果即時顯示
- [x] qBittorrent 關鍵設定漂移時顯示差異與「還原建議設定」按鈕
- [x] Route 的健康結果寫回 `routes.health_status` 與 `health_detail_json`
- [x] 健康頁走 impeccable `shape`
- [x] playwright 跑通全綠與其中一項紅燈兩種狀態並附結果

## References

- plan §3.2（health_checker）、§6（health、settings、routes 群組）、§9.5、§11.1（T0.8）；brief §16.2

## Evidence

舊流程在 `6bbfffb9`（2026-09-08）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 完成時的狀態（2026-09-08）

- 416 個後端測試 + 103 個前端測試綠燈；ruff / ruff-format / mypy --strict / import-linter /
  eslint / prettier / tsc 全過。
- 四項檢查的實跑證據（`scripts/fake_setup_server.py` 的三個新情境，真的 API、真的資料庫、
  真的檔案系統，只有三個外部服務是 Fake）：
  - `--scenario healthy`：四格泊位板全綠，值都是那一輪量到的——`10.11.11 · 3 libraries`、
    `v5.2.3 · Web API 2.15.1`、`索引站 1`、`3 條 Route`；展開的 Route 顯示
    `dev=11550084160259632778 · inode=50946970784904639 · free=617.1 GB`（Windows NTFS 上真的
    建了硬鏈接再比 inode）。
  - `--scenario degraded`：按「立即重測」後 BTH 3 變紅、另外三格不動，卡片就地展開
    `GET /ping: connection refused`、`連續失敗 1 次`、`最後成功 38 秒前` 與三條可複製的
    docker 指令。
  - `--scenario drifted`：qBittorrent 那一格是 `設定被改過`（黃，不是紅），設定頁列出逐鍵
    差異表與「還原建議設定」；按下去之後差異表變成「五個建議鍵都還是建議值。」。
- **迴圈在真的程序裡自己跑過**：`healthy` 那台 08:51 啟動、沒有人按過任何按鈕，
  `GET /api/health/detail` 的 `checked_at` 在 09:06 已經是新的一輪。
- 深淺兩主題 × zh-Hant / en 都跑過，最低文字對比 **5.71:1**（亮色）與 **6.53:1**（深色），
  兩者都過 WCAG 2.2 AA；390px 窄版沒有頁面層級的橫向捲動。
- `/impeccable shape`：brief 在 `docs/specs/m0/health-shape.md`，direction contract 在
  `.impeccable/surfaces/web-src-pages-healthpage-tsx.md`；detector 對七個新檔案回 `[]`。

### code-review 的發現與處置

兩軸都跑過（Standards / Spec）。已修：逐 Route 缺最後成功時間（票面明寫的驗收）、迴圈第一輪
之前把已接好的服務說成「尚未接上」、漂移連結對非 admin 是死路、差異表的「被改過」只靠顏色、
`ROUTE_SIGNAL` / `ROUTES_SIGNAL` 與四個泊位定義各兩份、恆等映射 `COMPOSE_SERVICE`、
動態組 i18n key、前端型別 `RouteHealthStatus` 名不副實、`Timestamp` 的空值與狀態共用同一句話、
CHANGELOG 未更新。逐條記在 `docs/progress.md` 的「偏差與決定」。

**沒有處理、留給後續的**：

- **brief §16.4 的「媒體庫掛 TVDB 插件（警告）」沒有納入健康檢查。** 那個警告目前只出現在
  精靈第 3 步與第 7 步的媒體庫清單裡——使用者能在那裡改 metadata fetcher，健康頁沒有對應的
  動作。要納入的話應該與 Reconciler 的 Issue 清單一起做（M2），而不是在服務那一列多一個
  沒有按鈕的黃燈。
- **磁碟空間沒有門檻判定。** 目前只在 Route 的 `hardlink` 纜繩上以 `free=` 顯示實測值。
  plan §3.2 原本把「磁碟空間」列在 `health_checker` 的工作裡；門檻與 Issue 留到 M2 的
  Reconciler（那裡才有 Issue 這個載體）。
- **同一份形狀寫了四層**（`ServiceHealth` → `ServiceHealthView` → `ServiceHealthOut` →
  TS 的 `ServiceHealth`）。前兩層是架構要求的（`api` 不 import `models`），第四層本來就該由
  plan §6 的 `openapi-typescript` 產。這是整個前端的共同債，不是這一票引入的；M1 的 API 面
  長出來之後一起接上型別產生器與 CI 的過期檢查。
- **`GET /api/settings/services` 回的是整份 `HealthDetail`（含 `routes`）**，設定頁用不到那一段。
  好處是兩頁同一個形狀、同一份快取；代價是多讀一次 routes 表。M1 若出現第三個消費者再拆。

## 舊流程的資料

- 舊編號：M0 票 10（`.scratch/m0/issues/10-health.md`）
- 舊票的 Blocked by：07、09

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-08 | 10 健康檢查 | `health_checker` 由 lifespan 啟動（每 30 秒醒、上一輪滿 5 分鐘才跑、精靈跑完前不跑、關閉時不留 pending task）；四項檢查——Jellyfin、qBittorrent（含建議設定漂移）、索引站、每條 Route 的五條纜繩（與精靈第 7 步同一組、寫回同一個欄位並記下最後成功時間）。`GET /api/health` 的 `status` 改由紀錄導出，新增 `GET /api/health/detail`、`POST /api/health/check` 與 `/api/settings/*`（只有 admin）。健康頁 `/health` 與服務設定頁 `/settings/services` 走 `/impeccable shape`（`docs/specs/m0/health-shape.md`），與精靈**同一塊泊位板**。416 個後端測試 + 103 個前端測試綠燈；三個新情境（`healthy` / `degraded` / `drifted`）實跑驗證，深淺兩主題最低對比 5.71:1 | `/implement docs/tickets/011-m0-11-m0-acceptance.md` |

### 這張票的決定與偏差

- 2026-09-08 票 10：健康狀態存進**新的 `settings.health` 分組**，不是 plan §3.2 原本寫的
  `settings.services.*`。理由是那幾組是使用者設定的連線資訊、整組覆寫是它們的常態
  （`write_settings`），把迴圈每 5 分鐘改一次的狀態混進去，兩邊會互相蓋掉。這同時結掉票 02
  留下的「`services.*` 的最後健康狀態延到票 10 定形狀」。plan §2.1、§3.2 已改。
- 2026-09-08 票 10：`health_checker` **沒有逐服務的間隔退避**，推翻票面「各服務獨立 try/except
  與退避」的後半。理由是退避的目的是不要打爆服務，而 5 分鐘一次的檢查本來就打不爆任何東西；
  退避只會延後「服務回來之後自動變綠」這條驗收。隔離靠的是逐項 try/except 加 adapter 的 5 秒
  逾時，連續失敗次數仍然記錄並顯示。plan §3.2 已改。
- 2026-09-08 票 10：迴圈**每 30 秒醒一次、上一輪滿 5 分鐘才真的跑**，而且精靈跑完之前什麼都
  不做。兩層的理由是精靈剛按完「完成」的那一刻——如果醒來的間隔就是檢查的間隔，使用者會對著
  一個空的健康頁等五分鐘。plan §3.2 已補。
- 2026-09-08 票 10：plan §6 的 settings 群組改成 `GET /settings/services`、
  `POST /settings/services/{kind}/test`、`GET|POST /settings/qbittorrent/diff|apply`，
  **不做 `PUT /settings/{group}`**。理由是位址與憑證仍然在精靈裡改（精靈跑完之後它就是設定
  入口，plan §6 本來就這麼寫），複製四份連線表單只會讓兩份規則分岔。plan §6 已改。
- 2026-09-08 票 10：`/api/settings/*` 的 admin 門禁放在**門禁 middleware**（`ADMIN_PREFIXES`）
  而不是 router 的相依，與票 07 把 `setup/*` 搬進門禁同一個理由：底下新掛的端點什麼都不做
  就已經在同一道門後面。
- 2026-09-08 票 10：新增 `/health` 路由（plan §7 的清單原本沒有它，只有 brief §13 的「健康與
  問題」頁），`/` 在 M1 的探索頁之前先導向它。plan §7 已補。
- 2026-09-08 票 10：`create_app(clients=...)` 與 `get_client_factory` 改從 `app.state` 取。
  理由是背景迴圈不經過 FastAPI 的相依，`dependency_overrides` 換不掉它要用的 client——
  演練用的 `scripts/fake_setup_server.py` 必須換得掉，否則那台假 Berth 的迴圈會去打真的主機名。
- 2026-09-08 票 10：**Route 那一項與服務不獨立**。它的檢查要問 qBittorrent 與 Jellyfin，
  所以那兩台掛掉時 Route 一起紅——那是事實不是連坐。票面「其餘三項不受影響」字面上只對索引站
  成立（沒有人依賴它），所以 playwright 的紅燈情境用的就是索引站。
- 2026-09-08 票 10：索引站沒接上時是 `unknown` 而不是紅燈——第 5 步可以跳過（plan §9.3），
  跳過的人不該永遠看到一盞紅燈。`ServiceHealth.configured` 就是這件事。
- 2026-09-08 票 10：qBittorrent 的**設定漂移用 `assigned`（需要你）而不是紅色**。那台服務
  還在動，紅色只代表阻擋（direction contract 的法定色規則）。CONTEXT.md 新增 **Drift** 詞條。
- 2026-09-08 票 10：前端共用件從 `setup/` 移到 `components/`（`StepLine`、`steps`、
  `routeChecks`、泊位板的版面與 `BERTHS`），跨頁的 API 型別移到 `api/schemas.ts`（後端對應
  新增 `api/schemas.py`）。理由是精靈、健康頁與設定頁講的是同一批東西；`RouteView` 從
  `api/setup.ts` 匯出會讓「Route 是精靈的東西」這個誤解留在型別上。測試的共用安排同樣從
  `test_setup_routes.py` 抽到 `tests/integration/arrange.py` 與 `conftest.py`，
  `web/src/test/setupStatus.ts` 改名 `fixtures.ts`。
- 2026-09-08 票 10：**開頁不自動重測**（使用者決定）。那一輪檢查會在 qBittorrent 建 category、
  在媒體庫寫探測檔再刪掉，不該是「重整頁面」的副作用；要現在的答案就按「立即重測」。
- 2026-09-08 票 10：`display: flex` 會吃掉 `<summary>` 的三角形，所以 Route 那一列的展開狀態
  用模板字自己說（`展開檢查` / `收起`）。實測沒有這一句時收起來的列看不出它按得開。
- 2026-09-08 票 10 code-review：**逐 Route 也要有最後成功時間**。票面寫的是「每個服務與每個
  Route 的狀態、最後成功時間」，而 `RouteHealth` 原本只有逐項檢查結果。已補
  `checked_at` / `last_ok_at`（失敗時留住上一次成功的時間），畫面在展開的 Route 裡顯示。
- 2026-09-08 票 10 code-review：**迴圈跑第一輪之前，三個已接好的服務被說成「尚未接上」**。
  `ServiceHealth.configured` 預設是 `False`，而前端先判它——精靈按完完成到第一個 tick 之間
  （最長 30 秒）畫面會叫使用者「到設定精靈接它」。判定順序改成「沒有 `checked_at` → 尚未檢查」
  優先。
- 2026-09-08 票 10 code-review：**漂移的「到服務設定」連結對一般使用者是死路**（守衛會把他
  彈回健康頁）。改成只給 `admin`，與頁首的設定入口同一條規則。
- 2026-09-08 票 10 code-review：差異表的「這一鍵被改過」原本只靠紅字，違反 plan §7 與
  PRODUCT.md 的「狀態不只靠顏色」。補上「已改」色塊。
- 2026-09-08 票 10 code-review：`ROUTE_SIGNAL` 與 `ROUTES_SIGNAL` 逐字相同、`COMPOSE_SERVICE`
  是恆等映射（CONTEXT.md 已定「服務名字串同時是 compose 服務名」）、四個泊位的號碼與名字兩份，
  全部收成一份；動態組出來的 `routes.health.*` key 改成查表（與票 06 的決定一致）。
  前端型別 `RouteHealthStatus` 改名 `HealthStatus`（與後端 enum 同名，它現在同時給服務用），
  匿名端點那個 ok/degraded 改名 `OverallStatus`。
- 2026-09-08 票 10 code-review：`Timestamp` 沒有值時說「沒有紀錄」而不是「尚未檢查」——後者
  與那一項的狀態標籤同字，紅著的服務也可能從來沒成功過，兩件事不該共用一句話。
