---
status: done
phase: 2
feature: Route
needs: [022]
---
# Route 設定頁：一個媒體庫多條 Route 與明確刪除

M0 票 09 記下的那條債：精靈第 7 步是以媒體庫名建索引、**重跑會刪掉沒勾的 Route**，而那時候「M0 沒有任何東西引用 route_id」。票 09 之後 Job 引用了它，所以這條必須改成軟處理，並且要有一個真正的 Route 管理入口。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

M0 票 09 記下的那條債：精靈第 7 步是以媒體庫名建索引、**重跑會刪掉沒勾的 Route**，而那時候
「M0 沒有任何東西引用 route_id」。票 09 之後 Job 引用了它，所以這條必須改成軟處理，並且要有一個
真正的 Route 管理入口。

brief §4.3 本來就允許一個 Jellyfin 媒體庫掛多條路徑，所以「一個媒體庫多條 Route」是既有需求，
不是新功能。

## Done when

- [x] `GET/POST /api/routes`、`PUT/DELETE /routes/{id}`、`POST /routes/{id}/check`（外加 plan §6 的
      `GET /api/jellyfin/libraries`，新增 Route 時向 Jellyfin 現查）
- [x] 同一個 Jellyfin 媒體庫建得出第二條 Route（不同 slug 與 target_path，劇集可挑不同 profile）——slug 由
      媒體庫名導出（`tv-2`），名稱另填；電影媒體庫的 Route 不收 anime profile
- [x] 刪除是明確動作並要二次確認；被 Job 或 ledger 引用的 Route 不能直接刪，說明原因並給出路（停用）
- [x] **重跑精靈第 7 步不再隱式刪掉沒勾的 Route**（有測試釘住；使用者拍板：精靈只新增、不改不刪）
- [x] 新建或修改的 Route 跑一次 plan §9.5 的五條纜繩檢查，紅的不給啟用——新建紅燈維持停用、從停用到
      啟用紅燈回 409；精靈跑完之前由第 7 步建的仍直接啟用（紅著就擋完成）
- [x] `/settings/routes` 只有 admin 進得來，規則在門禁 middleware 而不是 router 的相依——`/api/routes` 與
      `/api/jellyfin/libraries` 跟著 `setup/*` 那條規則（精靈跑完之前匿名開放，精靈第 7 步的刪除要用）
- [x] 設定頁走 `/impeccable shape`（`docs/specs/m1/route-settings-shape.md`）；實跑並附結果——playwright 的
      瀏覽器被另一個程序佔用，改用 chrome-devtools 實跑（見 Comments）
- [x] 對比 ≥ 4.5:1；390px 窄版可用；zh-Hant 與 en 並列
- [x] lint / type / test 全綠並貼指令輸出

## 驗證

```
$ uv run ruff format berth tests scripts && uv run ruff check berth tests scripts
202 files left unchanged
All checks passed!

$ uv run mypy
Success: no issues found in 198 source files

$ uv run lint-imports
Contracts: 6 kept, 0 broken.

$ uv run pytest -q
1306 passed in 267.82s (0:04:27)

$ pnpm -C web format:check && pnpm -C web typecheck && pnpm -C web lint && pnpm -C web test
All matched files use Prettier code style!
 Test Files  19 passed (19)
      Tests  278 passed (278)
```

（在 Git Bash 裡跑，`deploy/` 的 shell 腳本測試包含在 1306 裡。`pnpm -C web gen:api` 已重產 `schema.d.ts`。）

## References

- plan §6（routes 群組）、§9.3（第 7 步）、§9.5、§11.2（T1.9 第三條）；brief §4.3、§16.4；

## Evidence

舊流程在 `e34fe181`（2026-09-15）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 實跑（`--scenario routes`，chrome-devtools）

playwright MCP 的瀏覽器被另一個程序佔著（`Browser is already in use`），本機也沒有 playwright 套件，所以
改用 chrome-devtools MCP 開一個隔離的 context 實跑同一個前端 build。沒有去關別人的瀏覽器。

- 登入 `skipper` 之後直接到 `/settings/routes`：子分頁列「服務 | 媒體庫路徑」、三條綠燈 Route 收起；
  TV 那一列（演練情境塞了一筆已入庫的下載）展開後沒有刪除鍵，寫著「1 筆下載、0 個入庫檔案指著這條
  Route，所以它刪不得。停用它……」。
- **一庫多條**：「新增 Route」按下去才向 Jellyfin 問；選 TV 之後 `/data/library/tv` 選不了、旁邊寫
  「已是「TV」」，第二顆碟自動選定；名稱改「TV 2」、選動漫、建立並檢查 → 清單多一列
  `TV 2 · berth-tv-2`，五條纜繩全綠、已啟用。
- **紅燈建立**：Movies 那條沒掛進 Berth 的路徑 → `Movies · berth-movies-2` 建立但停用、就地展開，
  `library_path` 紅燈附服務原文與 berth 的 compose 片段；勾啟用再儲存 → 「五條纜繩沒有全綠，這條 Route
  維持停用」，勾選框退回未勾。
- **刪除**：那一條沒有東西指著它 → 「刪除這條 Route」→ 就地展開後果說明 →「確定刪除」→ 列消失。
- **精靈泊位 4**（`/setup?berth=4`）：按鈕是「重新檢查 5 條 Route」，每條 Route 底下有同一個刪除元件。
- **健康頁**：Route 區塊有「到 Route 設定」。
- code-review 修完之後重 build、重起情境再走一次：TV 的「刪不得」由後端的 `in_use` 決定，刪除警告不再
  插入 category；切到 EN，子分頁、`1 download / 0 downloads`、刪不得的說明與警告都是英文。
- 對比與窄版（逐一計算每個有文字的元素對它實際底色的對比）：淺色 1280 最低 **5.71:1**、深色 1280 最低
  **5.22:1**、深色 390（新增區塊展開）最低 **6.53:1**、淺色 390（新增區塊展開）最低 **5.71:1**；四輪頁面
  層級橫向捲動都是 0。截圖在 session scratchpad（`t14-*.png`）。
- 定時的健康檢查在實跑途中把 Movies 那條既有 Route 驗成紅燈（情境刻意多掛了一條看不到的路徑）：它維持
  啟用，沒有被默默停掉——與「已啟用的 Route 變紅不會被停用」的決定一致。

### 與票面字面不同、或這一票沒做的

每一條都記在 `docs/progress.md` 的「偏差與決定」：

- 精靈只新增不改不刪、紅燈建立但停用、PUT 只改名稱 / profile / 啟用——使用者拍板。
- 停用的 Route 不算進健康總結、精靈的完成條件與泊位板的信號（票面沒寫，是停用成為出路之後的後果）。
- **待使用者確認**：上一條加上 `/api/routes` 在精靈跑完之前匿名開放，代表那一刻匿名呼叫者可以把紅燈 Route
  停用再按完成（spec 軸 code-review 指出）。畫面沒有這個入口，暴露面與同一時期整組匿名的 `setup/*`
  相同；記下來而沒有再加一條規則。→ 由票 14a 處理（門禁收緊，2026-09-15 使用者拍板）。
- 刪除不清掉 qBittorrent 的分類與 complete 子目錄。
- 精靈泊位 4 的剖面「將建立」在全部建好之後仍列出三條（套件內）；「只新增」之後它說的其實是「會涵蓋的」，
  沒有改文案。
- **TDD 的偏差**：「紅燈建立但停用」那一條在實作 `create_route` 時一起寫進去，測試寫的時候已經是綠的；
  健康頁「到 Route 設定」與「停用」色塊的測試也是直接綠（實作與測試同一輪寫）。其餘接縫（精靈重跑、
  建立 / 修改 / 刪除 / 重新檢查 / 清單、API 與門禁、設定頁各切片、精靈的鎖與刪除、code-review 的五條
  spec 修正）都先看過紅燈。
- 後端全套件第一輪為了少一點輸出加了 `-p no:logging`，那個旗標拿掉了 `caplog`，`TestJobLogging` 因此
  報 1 error；拿掉旗標重跑是綠的，最後貼的是不帶旗標的輸出。

### code-review（兩軸，基準 `b570172`）

**處理了的**：
- 精靈跑完之後重跑新建的紅燈 Route 改成停用。
- 檢查與精靈認媒體庫改用 `ItemId`。
- 電影不收 anime。
- 補「啟用被拒時名稱與 profile 照樣存下」與精靈跑完之前匿名 `DELETE` / `GET /jellyfin/libraries` 的測試。
- 門禁前綴只開到 `/jellyfin/libraries`，常數改名 `OPEN_UNTIL_SETUP_PREFIXES`。
- `selected` 改名 `has_route`；`in_use` 由後端給。
- `RouteIdentity` 共用；兩處 collection type 從 `.label` 改 `.value`；刪除警告不插 category。
- `SettingsTabs` 改清單、`freePaths`、`_find_route`；演練情境的旗標與函式改名。

**沒處理、留著的**：
- `create_route` 與精靈 `_plan` 的驗證沒合併：兩邊的媒體庫型別（Jellyfin 現查 vs 第 3 步快照）與錯誤型別
  （`RouteRejectedError` vs 精靈的 `ValueError` → 422 字串）都不同，硬合要先統一精靈的錯誤形狀。
- `api/routes.py` 五個端點各一段 `try/except RouteRejectedError`：與 `api/jobs.py` 同一個寫法，改成全域
  exception handler 要兩個 router 一起動。
- `routeRefusalOf` 與 `jobs.ts` 的 `refusalOf` 只差型別，沒泛型化。
- 「已是哪一條 Route」的名字在前端以 `target_path` 反查，沒有讓後端的 `taken` 帶 Route 名。
- 拒絕理由在 Python 端是字串、TS 端是字面聯集（與 `JobRejectedError` 同一個既有模式）。
- 英文分頁叫 `Library paths`，與 CONTEXT.md「library path 是單一媒體庫的路徑」的 _Avoid_ 有落差——精靈第
  7 步的英文標題本來就是這個字，沿用；頁內連結叫「Route 設定」。
- impeccable hook 回報 `.impeccable/design.json` 比 `DESIGN.md` 舊（沒有照 skill 規則自動修），與票 13
  相同，留給票 15 的 `/impeccable document`。

## 舊流程的資料

- 舊編號：M1 票 14（`.scratch/m1/issues/14-route-settings.md`）
- 舊票的 Blocked by：09（Job 開始引用 `route_id`）
`docs/tickets/009-m0-09-wizard-routes.md` 的決定

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-15 | 14 Route 設定頁 | `/settings/routes`（只有 admin）：同一個 Jellyfin 媒體庫的第二條 Route（新增時向 Jellyfin 現查，已經有 Route 的路徑選不了）、改名稱 / profile / 啟用（每次重跑五條纜繩，紅燈不給啟用）、重新檢查、明確刪除（被 Job 或帳本引用就不給刪除鍵、說出路：停用）；`GET|POST /api/routes`、`PUT|DELETE /api/routes/{id}`、`POST /api/routes/{id}/check`、`GET /api/jellyfin/libraries`。使用者拍板三題（精靈只新增不改不刪、紅燈建立但停用、PUT 只改三個欄位），shape 三題（兩頁共用子分頁列、綠燈收起紅燈展開、新增在清單下方就地展開）。**精靈第 7 步重跑不再隱式刪 Route**：已經有 Route 的媒體庫鎖住、每條 Route 底下有同一個刪除；停用的 Route 不算進健康總結與完成條件。code-review 兩軸抓到兩個真缺陷並修掉——精靈跑完之後重跑會建出啟用中的紅燈 Route、檢查以名稱認媒體庫（一庫多條之後改名或同名會驗到別的）——另補三條測試、電影不收 anime、門禁前綴收窄。chrome-devtools 對 `--scenario routes` 實跑（playwright 的瀏覽器被另一個程序佔用）：建出 `berth-tv-2` 全綠、紅燈建立維持停用、啟用被拒、刪除、刪不得的說明、EN；深淺兩主題 × 1280 / 390 最低 5.22:1、無橫向捲動。1306 個後端 + 278 個前端測試綠燈。**一條待使用者確認**：停用不算進完成條件，加上 `/api/routes` 在精靈跑完之前匿名開放，代表那一刻可以匿名停用紅燈 Route 再完成 | `/implement docs/tickets/029-m1-14b-jellyfin-12.md`（新 session） |

### 這張票的決定與偏差

- 2026-09-15 票 14（使用者拍板）：**精靈第 7 步只新增、不改不刪**，推翻 plan §9.3 第 7 步的「重跑覆寫同一組列，沒被勾到的 Route 刪掉」。已經有 Route 的媒體庫的選擇略過、勾選表上鎖住；slug 與整張表比（設定頁建的 `tv-2` 也佔名字）。選錯了的出路是每條 Route 底下同一個明確的刪除。只把刪除拿掉還不夠：舊寫法以 slug 認 Route，重跑時換一個目標會覆寫已經被帳本認著的 `target_path`，而 `by_library` 一庫只認一條，會把設定頁建的第二條當成精靈那一條改掉。plan §9.3 已改。
- 2026-09-15 票 14（使用者拍板）：**新建的 Route 檢查紅燈時照樣建立、維持停用**；**從停用到啟用要那一輪全綠**，否則 409 `route_unhealthy`，名稱與 profile 照樣存下。已啟用的 Route 這一輪變紅不會被停掉——它的紅燈本來就擋送單，默默替人停用是另一種隱式改動。精靈跑完之前由第 7 步建的 Route 仍然直接啟用（它紅著就擋完成，與票 09 的決定一致）；**跑完之後重跑新建的，照這一條紅燈就停用**——code-review 抓到原本兩個時期都直接啟用，精靈跑完之後就沒有完成條件擋著了。
- 2026-09-15 票 14（使用者拍板）：**PUT 只改名稱、profile、啟用**；slug 與寫入目標建立後不可改（category 與 complete 子目錄由 slug 導出、帳本以目標路徑認 Route）。修改一律重跑五條纜繩，連只改名稱也是——票面「新建或修改的 Route 跑一次檢查」照字面做。plan §2.2、brief §4.3 已補。
- 2026-09-15 票 14：**刪除被 Job 或帳本引用時拒絕**（409 `route_in_use`）；帳本不記 Route，以 `owning_route`（最深的那一條）算。刪除不動 qBittorrent 的分類與 complete 子目錄。`GET /routes` 帶引用數，設定頁在按之前就不給刪除鍵、直接說出路（停用）；競態時靠同一個 409。
- 2026-09-15 票 14：**停用的 Route 不算進健康總結與精靈第 7 步的完成條件**（`routes_health`、`routes_ready`）。票面沒寫，是「停用是刪不得時的出路」之後的直接後果：一條沒有人會送單過去的 Route 紅著，不該讓整台 Berth 永遠 degraded。停用的 Route 照樣檢查、照樣逐條顯示。
- 2026-09-15 票 14：**`/api/routes` 與 `/api/jellyfin/libraries` 跟著 `setup/*` 的門禁規則**（精靈跑完之前匿名開放、之後只有 admin），不是 `settings/*` 的「永遠只有 admin」。精靈第 7 步的刪除打的就是 `DELETE /routes/{id}`，而精靈跑完之前還沒有人登入得了。規則仍在門禁（`OPEN_UNTIL_SETUP_PREFIXES`），沒有 router 相依；`/jellyfin` 只開到媒體庫清單那一支（code-review：整個前綴會讓之後掛上的端點也匿名開放）。plan §6 已改。
- 2026-09-15 票 14：**新增 Route 的媒體庫與路徑向 Jellyfin 現查**（`GET /jellyfin/libraries`，建立時再查一次），不讀第 3 步的快照——一庫多條的第二條路徑多半是之後才在 Jellyfin 加的；認媒體庫用 `ItemId`。同一個目標兩條 Route 拒絕（`target_taken`），slug 仍由媒體庫名導出（`tv-2`），名稱是另一個欄位。
- 2026-09-15 票 14：`RouteOut` 多 `id`；精靈的 `Profiles` 抽成 `components/ProfilePicker.tsx`，刪除做成 `components/RouteDelete.tsx`，設定頁與泊位 4 共用；`Checkbox` 多 `disabled`；API client 多 `apiPut` / `apiDelete`。`/settings/routes` 走 `/impeccable shape`（`docs/specs/m1/route-settings-shape.md`，使用者拍板三題：兩頁共用子分頁列、綠燈收起紅燈或停用展開、新增 Route 在清單下方就地展開）。
- 2026-09-15 票 14 code-review：**Route 檢查與精靈認 Jellyfin 媒體庫改用 `ItemId`**（沒有 id 的舊資料才用名字），推翻票 09 起 `library_path` 纜繩與精靈索引的「以名字認」。一庫多條成為正式功能之後，媒體庫在 Jellyfin 改名、或有兩個同名的，第二條 Route 就會驗到別的媒體庫。
- 2026-09-15 票 14 code-review：**電影媒體庫的 Route 不收 anime profile**（422 `profile_unsupported`）。票面寫的是「劇集可挑不同 profile」，原本只有前端把選項藏起來。
- 2026-09-15 票 14 code-review：`LibraryChoice.selected` 改名 `has_route`（語意早已是「已經有 Route、鎖住」）；`ManagedRouteOut` 多 `in_use`，前端不再重算「刪不得」；健康頁與設定頁的 Route 身分帶收成 `components/RouteIdentity.tsx`；`SettingsTabs` 改成一份清單；兩處 Jellyfin collection type 從 `.label` 改 `.value`（DESIGN.md 的 Machine String Rule，`RouteStep` 那一處是既有的債）；刪除警告不再把 category 插進散文。
- 2026-09-15 票 14 code-review 留著沒改的（理由記在票的 Comments）：`create_route` 與精靈 `_plan` 的驗證沒合併、API 五個端點的 `try/except`、`routeRefusalOf` 與 `refusalOf` 沒泛型化、「已是哪一條」的名字在前端反查、拒絕理由在 Python 端是字串。
- 2026-09-15 票 14 待使用者確認：**停用的 Route 不算進完成條件**，加上 `/api/routes` 在精靈跑完之前匿名開放，合起來代表「精靈跑完之前，匿名呼叫者可以把紅燈 Route 停用再按完成」（spec 軸 code-review 指出）。畫面沒有這個入口，而那一刻本來就沒有任何帳號，與 `setup/*` 在同一時期整組匿名開放的暴露面相同；記下來而不是再加一條規則。→ 由票 14a 處理（`/routes` 與 `/jellyfin/libraries` 改為永遠只有 admin，精靈的刪除改走 `DELETE /setup/routes/{id}`）。**已解（票 14a）。**
- 2026-09-15 票 14 之後（使用者拍板，無票）：**票 14 以 main（`e34fe18`）為準，另一份實作 main-2（`4f05b9d`，worktree `workspaces/MediaServer/main-2`）不合併**。main-2 的可取之處與 main 自己的並行、精靈風險由票 14a 搬入與修正；main-2 的健康迴圈略過停用 Route 不搬（停用的照樣檢查）。worktree 在 14a 完成之前不動。
