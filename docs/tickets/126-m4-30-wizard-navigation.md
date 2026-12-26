---
status: done
phase: 6
feature: 安裝精靈
---
# 精靈導覽：上一頁回到上一步、重新整理留在原頁、手機首屏、套件內卡片先查主機名

- **瀏覽器「上一頁」直接離開精靈（兩邊，實測證實）。** 精靈步驟不進 history（`web/src/pages/SetupPage.tsx:108-131`）。
  NN/g 的精靈準則要求可以回上一步。截圖 B3-03、E10-06。
- **回頭看某一頁時重新整理，被帶回目前這一步；已完成的頁重新整理被推到下一頁（實測證實）。** 截圖 B3-01。
- **手機寬度的首屏被泊位板和底部固定列佔掉（全新，實測證實）。** 390 寬沒有橫向溢出，但一進頁幾乎只看到泊位板
  （`web/src/setup/BerthBoard.tsx`）。截圖 B11-08、B11-09。
- **只有 Berth 時「套件內」照常列出（使用者 2026-10-01 決定）。** 選了才說主機名解不到。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼（2026-10-01 精靈實測）

- **瀏覽器「上一頁」直接離開精靈（兩邊，實測證實）。** 精靈步驟不進 history（`web/src/pages/SetupPage.tsx:108-131`）。
  NN/g 的精靈準則要求可以回上一步。截圖 B3-03、E10-06。
- **回頭看某一頁時重新整理，被帶回目前這一步；已完成的頁重新整理被推到下一頁（實測證實）。** 截圖 B3-01。
- **手機寬度的首屏被泊位板和底部固定列佔掉（全新，實測證實）。** 390 寬沒有橫向溢出，但一進頁幾乎只看到泊位板
  （`web/src/setup/BerthBoard.tsx`）。截圖 B11-08、B11-09。
- **只有 Berth 時「套件內」照常列出（使用者 2026-10-01 決定）。** 選了才說主機名解不到。決定：進頁只做主機名解析
  （`jellyfin`、`qbittorrent`、`prowlarr`），不對服務發請求；解不到的卡片直接寫「這套 compose 沒有起 X」並附加回
  `COMPOSE_PROFILES` 的指令；**不預選、不停用**。brief §19「每個服務手動選擇、選之前不發請求」不變。截圖 E9-01、E9-02。

## Approach

1. 目前看的步驟放進 URL（例如 `/setup?step=3`），上一頁／下一頁在「≤ 後端頁」的範圍內移動；超出時回到後端頁。重新整理
   留在 URL 指的那一頁。
2. 手機寬度的泊位板收成一列摘要（可展開），首屏先看到這一頁要做的事。依 `/impeccable shape` 的結果定。
3. 新增一支唯讀 API（或併進 `GET /setup/status`）回三個套件內主機名能不能解析；服務頁的套件內卡片據此加註與補法。
4. progress.md「偏差與決定」記第 3 點（只查 DNS 不算「選之前發請求」）。

## Done when

- [x] vitest：URL 的 step 與畫面一致；瀏覽器上一頁回到上一步、不離開精靈；超過後端頁的 step 被拉回
- [x] 整合測試：主機名解不到的服務標為不在 compose；解得到的不標（雙向）；過程沒有對服務發 HTTP 請求
- [x] vitest：套件內卡片的加註與補法；卡片仍可選
- [x] playwright：390 寬首屏截圖、上一頁、重新整理；只有 Berth 時頁 1 的卡片加註。附截圖
- [x] 全部檢查（`pre-commit run --all-files`）、test、前端 e2e 綠燈

## References

- `docs/research/wizard-qa-2026-10-01.md`（第 23、24 條與「兩條決定」第二條）；brief §19（每個服務手動選擇）；

## Evidence

舊流程在 `fa6eac1f`（2026-10-03）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**2026-10-03 實作紀錄**

- 導覽：`/setup?step=N`（`navigation.stepOf` / `shownStep` / `go`，路由的 `validateSearch`）。原本的 `pinned` 與 `hold` 刪掉——網址一直
  寫著畫面上那一頁。SetupPage 的 vitest 改掛在 `test/render.renderInRoute` 的路由上；泊位板的查詢收到 `test/board.boardCells()`
  （摘要列的名字裡也有目前那一格的泊位碼）。
- 窄版泊位板：shape 三題照建議（`docs/specs/m4/wizard-navigation-shape.md`），`components/BerthBoard` 的 `summary`；DESIGN.md 記板與
  三重編碼的例外。
- `GET /setup/compose`：`services.setup.resolve_bundled` → `adapters.dns`。卡片加註在 `ServiceChoice`（`composeHosts`），還沒選時卡片
  下給 `signals.bringBack` 的兩行，與 `not_deployed` 的補法同一組。
- 演練伺服器：`ScenarioHosts`（照情境回答，真的解析器在宿主上要等好幾秒）、新情境 `berth-only`、`absent` 標 Jellyfin 沒起；e2e
  多 `compose-absent`／`compose-absent-390`，wizard 加 390 首屏、重新整理、上一頁／下一頁。

**實測（工作樹 build 的 image `berth:qa-t30`，`berth-qa/bundled` 以 override 換 image；用完 down、清 config、刪 image；沒碰
berth-trial、berth-existing）**

1. `COMPOSE_PROFILES=`（只有 `qa-berth`）：`GET /api/setup/compose` 200、約 2.6 秒、三個都 `false`；容器裡三個名字都是
   `gaierror -5`、各約 1.27 秒（brief §20.14）。390 寬首屏是一列摘要＋二選一，「套件內」卡片寫「這套 compose 沒有起 Jellyfin。」，
   卡片下兩行補法；展開是整塊 2+2+1（`.playwright-mcp/t30-01-berth-only-390.png`、`t30-02-board-expanded-390.png`，不進版控）。
2. 起完整套件：同一支 8 毫秒、三個都 `true`，重新整理後卡片不加註。選套件內 Jellyfin、建擁有者、前往頁 2（`?step=2`）→
   瀏覽器上一頁回到「擁有者：qat30owner」（`?step=1`）→ 重新整理仍在頁 1（原本被推到頁 2）→ 下一頁回頁 2 → 手打 `?step=5`
   拉回 `?step=2`（`t30-03`～`t30-05`）。
3. e2e 截圖：`web/test-results/wizard-…-wizard-390/1-first-viewport.png`、`compose-absent-…/1-absent-viewport.png`（桌機與 390）。

**code-review 未處理的發現**

- Standards：`SetupPage` 對 `useSearch({ strict: false }).step` 再跑一次 `stepOf`，與路由的 `validateSearch` 重複（Duplicated Code）。
  留著：測試的 `renderInRoute` 路由沒有 `validateSearch`，頁面自己驗才不靠掛法。
- Standards：`get_host_resolver` → `clients.host_resolver` → `SystemHostResolver` 一路轉手、`HostResolver` 在 `services.clients` 再匯出
  （Middle Man）：`api` 不能 import `adapters`，與 `get_bundled_services` → `bundled_services` 同一個形狀。
- Standards：同一件事有 `resolvable`（API）、`composeHosts`（前端）、`absent`（卡片）、`undeployed`（演練伺服器）幾個名字，既有的理由碼是
  `not_deployed`（Mysterious Name，判斷題）。
- Spec：「過程沒有對服務發 HTTP 請求」由「沒有造任何 client」證明；`SystemHostResolver` 本身只對 `localhost`、含空白的名字與逾時測過。

## 舊流程的資料

- 舊編號：M4 票 30（`.scratch/m4/issues/30-wizard-navigation.md`）
- 舊票的 Blocked by：None — can start immediately
plan §9.3〈前端的導覽〉；`web/src/setup/navigation.ts`；`PRODUCT.md`、`DESIGN.md`；先跑 `/impeccable shape`

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-03 | M4 30 精靈導覽：上一頁回上一步、重新整理留在原頁、手機首屏、套件內卡片先查主機名 | **畫面上那一頁在網址上**（`/setup?step=N`，`navigation.stepOf` / `shownStep` / `go`）：進頁沒寫就以後端那一頁補上（`replace`），換頁都進瀏覽器的歷史；指到後端還沒到的頁拉回、網址一起改。原本的覆寫 `pinned` 與「按下動作那一刻釘住」（`hold`）整段刪掉：網址一直寫著畫面上那一頁，後端前進時畫面本來就不動。測試的掛法改成 `test/render.renderInRoute`（只有那一頁與首頁的路由，不必接守衛）。**窄版泊位板收成一列摘要**（shape 問使用者三題，`docs/specs/m4/wizard-navigation-shape.md`）：`components/BerthBoard` 的 `summary`，五個小色塊＋目前那一格＋展開，紅的另用字說；換頁就收起；DESIGN.md 記板與三重編碼的例外。**`GET /setup/compose`**（`SETUP_OPENING`）：`services.setup.resolve_bundled` → `adapters.dns.SystemHostResolver`（`getaddrinfo`、10 秒上限、逾時當作解得到），不造任何 client；服務頁的「套件內」卡片照它加註、還沒選時卡片下給 `bringBack` 那兩行。演練伺服器多 `berth-only` 情境與 `ScenarioHosts`，e2e 多 `compose-absent`（1280／390），wizard e2e 加上一頁、重新整理與 390 首屏。真實環境：qa-bundled 以工作樹 image 實測（brief §20.14 補解不到要多久）。驗證：`pre-commit run --all-files` 綠、pytest 全綠、vitest 全綠、e2e 全綠 |

### 這張票的決定與偏差

- 2026-10-03 M4 票 30：**只查 DNS 不算「選之前發請求」**（票面第 4 點）：`GET /setup/compose` 只解析三個套件內主機名，不造任何服務的 client（`test_compose_hosts.py` 以一個造 client 就丟例外的工廠守著）。它在擁有者成立之前就開（`SETUP_OPENING_PATHS`）：頁 1 的 Jellyfin 卡片要用，它不寫、不連任何服務。brief §19 的「每個服務手動選擇、選之前不發請求」不變。
- 2026-10-03 M4 票 30：**「釘住」由網址取代**（票面只說把步驟放進 URL）：原本按下動作那一刻設 `pinned`，現在網址一直寫著畫面上那一頁，`hold` 整段刪掉。行為差一處：後端退回去時網址被拉回後端那一頁，後端再前進時畫面不會自己跳回原本看的那一頁（原本的 `pinned` 會）——票面要的就是「超出時回到後端頁」。
- 2026-10-03 M4 票 30：**逾時當作解得到**（票面沒寫）：上游 DNS 不回時說不出結論，就不說「沒有起」。上限 10 秒取自宿主實測（Windows 開發機 `jellyfin` 7 秒才 gaierror）；容器裡實測各約 1.27 秒（brief §20.14）。
- 2026-10-03 M4 票 30：**卡片下的加回指令沿用 `composeProfiles` 原本的算法**：還沒選的服務都算在套件內，所以只有 Berth 時頁 1 那一行是 `COMPOSE_PROFILES=jellyfin,qbittorrent,prowlarr`，與選了之後 `not_deployed` 的補法同一行（`bringBack`）。一度改成「還沒選又解不到的不加回」，code-review 指出容器只是停著時照貼會把它從 profiles 拿掉、而且超出票面，還原。
