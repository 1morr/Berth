---
status: done
phase: 2
feature: Route
needs: [027, 029, 034]
---
# Route 設定頁的後續：門禁收緊、並行安全、精靈重跑與 UX

票 14 有兩份獨立實作：main（e34fe18）與 main-2（4f05b9d）。比較之後以 main 為準，理由是 main 的精靈第 7 步「只新增、不改不刪」符合使用者拍板，main-2 重跑精靈會隱式停用、重新啟用 Route，還會覆寫 profile。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

票 14 有兩份獨立實作：main（e34fe18）與 main-2（4f05b9d）。比較之後以 main 為準，理由是 main 的精靈第 7 步
「只新增、不改不刪」符合使用者拍板，main-2 重跑精靈會隱式停用、重新啟用 Route，還會覆寫 profile。

這張票做兩件事：

- 把 main-2 做得比較好的幾處搬進來。
- 修 main 自己的風險，其中並行問題兩份都有。

另外解掉票 14 留下的「待使用者確認」：精靈跑完之前 `/api/routes` 匿名開放，所以匿名呼叫者可以先停用紅燈的
Route，再按完成。

## 使用者拍板（2026-09-15）

- 以 main 為底，main-2 不合併。
- 額外範圍全收：
  - 精靈補目標佔用檢查。
  - 新 Route 先檢查再啟用。
  - 刪除的競態。
  - 並行建立不回 500。
- 停用的 Route，健康迴圈**照樣檢查**（main 現狀，`check_routes` 不過濾 enabled），不搬 main-2 的略過。
- 精靈勾選的寫入目標已經被別的 Route 佔用時**略過**，不回 422。這跟「已有 Route 的媒體庫略過」是同一條只新增規則；
  回 422 的話，套件內模式三個媒體庫自動全勾，一旦 key 對不上，重跑就永遠卡住。

## 後端（照 TDD 順序，每一步結束 repo 都能跑）

skills：services 修 bug 用 `mattpocock-skills:tdd`；鎖 helper 與 `RouteDelete` 的介面用 `codebase-design`；收尾用 `code-review`。

- **B1 釘住啟用語意。** 在 `tests/integration/test_routes.py` 的 `TestUpdate` 加兩條：「已啟用的 Route 存檔時變紅仍維持啟用」、
  「停用永遠允許」。來源是 main-2 的 `tests/integration/test_route_settings.py:391-419`。`update_route` 本來就是這樣做的，
  所以這兩條會直接綠，記一條 TDD 偏差。
- **B2 單條 Route 的引用數改用前綴篩。** 在 `berth/services/routes.py` 新增 `_usage_of(session, route, routes)`：
  - jobs：`count where route_id`。
  - ledger：先用 `LedgerEntry.target_path.startswith(prefix, autoescape=True)` 粗篩，再用既有的 `owning_route` 精判
    （參考 main-2 `routes.py:456-469`）。
  - `delete_route` 改用它。`list_routes` 的 `_usages` 聚合不動，因為清單要算每一條，整張表本來就要讀。
  - 測試：巢狀 Route（`…/tv` 與 `…/tv/anime`）時，單條與清單算出的數字一致。
- **B3 409 改成結構化。** 新增 `RouteInUseError(RouteRejectedError)`，帶 `usage: RouteUsage`。`berth/api/routes.py` 的 `_refuse`
  改成公開的 `route_refusal()`，把 `jobs`、`ledger_entries` 併進 detail（沿用 main 的用詞）。
- **B4 已佔用的路徑帶 Route 名。** `LibraryOption` / `LibraryOptionOut` 的 `locations` 與 `taken` 合成
  `paths: [{path, route_name: str | None}]`，再跑 `pnpm -C web gen:api`。前端 `web/src/settings/AddRoute.tsx` 拿掉
  `routes.find(target_path)` 的反查與 `takenUnnamed`，`web/src/test/fixtures.ts` 跟著改。這是內部 API，不留相容層。
- **B5 送單撞上剛刪掉的 Route。** `berth/services/jobs.py` 的 `add_download`：
  - `try` 往前擴，包住 `session.add`、`record_event` 的 flush 與 commit。外鍵違反在 flush 當下就會丟，等不到 commit。
  - `IntegrityError` 之後：rollback → 查 duplicate → Route 不在就回 `JobRejectedError("route_missing")`（422），不再是 500。
- **B6 刪除的競態。** 在 `routes.py` 加私有的 `_write_lock(session)`：
  - 做法：先 `commit()`，再執行一句 0 列的 `UPDATE routes SET id = id WHERE id = -1`。這讓驅動在 legacy 交易模式下發 BEGIN
    並取得寫鎖（SQLAlchemy sqlite 方言文件：legacy 模式不為 SELECT 發 BEGIN）。
  - 規矩：取鎖之後一律重讀，鎖內不打網路。
  - `delete_route` 的順序：取鎖 → `_find_route` → `_usage_of` → delete → commit。
  - 並行測試照 `tests/integration/test_downloads.py:688-714` 的寫法（兩個 session factory + `asyncio.gather`）：
    計數之後，另一個 session 插入一筆引用這條 Route 的 Job。斷言三件事：持鎖時插入被擋住、刪除之後插入拿到外鍵的
    IntegrityError、沒有 `route_id IS NULL` 的孤兒。
  - **「0 列的 UPDATE 也拿得到寫鎖」必須由這條測試實證**；不成立就改成對目標那一列做 no-op UPDATE。
- **B7 並行建立。**
  - `create_route` 的順序：
    1. `_live_library`（網路，鎖外）
    2. 取鎖
    3. 重讀既有 Route
    4. 檢查 `target_taken`
    5. 算 slug、insert、commit
    6. 鎖外跑檢查
  - `IntegrityError` 兜底：rollback 之後重讀。目標被佔就回 `target_taken`，否則回新理由 `route_conflict`（409）。
  - `update_route` / `check_route` 與刪除並行時的 `StaleDataError`，轉成 `route_missing`。
- **B8 精靈的目標佔用。** `_plan` 維護一個 `targets` 集合（既有 Route 加上這一批）。目標已被佔用的選擇略過，docstring
  寫明理由。測試放 `tests/integration/test_setup_routes.py`：
  - 舊 Route 沒有 ItemId、媒體庫又改了名時，重跑不會長出同目標的第二條。
  - 同一批裡兩個選擇指到同一個目標，只建一條。
- **B9 精靈跑完之後重跑時的啟用窗口。**
  - `build_routes`：新 Route 以 `enabled=not setup.completed` 建立。insert 在鎖內，而且是重讀既有 Route、跑完 `_plan` 之後才做。
  - 檢查跑完之後，若精靈已經完成，才把綠的 Route 設成啟用。
  - 測試：檢查途中（包住 fake qBittorrent 的 `ensure_category`）用另一個 session 讀新 Route，`enabled is False`；
    跑完之後綠的已啟用、紅的維持停用。
- **B10 門禁收緊。**
  - `berth/api/setup.py` 新增 `DELETE /setup/routes/{route_id}`：成功回 204，Route 不在回 404 `route_missing`，
    被引用回 409 `route_in_use`。呼叫同一個 `delete_route`，錯誤走 `route_refusal()`。
  - `berth/api/gate.py` 拿掉 `OPEN_UNTIL_SETUP_PREFIXES`，改成 `ADMIN_PREFIXES = ("/settings", "/routes", "/jellyfin/libraries")`。
  - 改寫 `tests/integration/test_routes_api.py` 裡釘住「精靈跑完之前匿名」的兩條：
    - 精靈跑完之前：`GET /api/routes` 與 `/api/jellyfin/libraries` 回 401，`DELETE /api/setup/routes/{id}` 回 204。
    - 精靈跑完之後：非 admin 回 403，admin 回 204。

## 前端

- **F1 刪除之後有回饋。**
  - 先修 `web/src/test/fetch.ts`：204 時 body 給 null（參考 main-2 `web/src/test/fetch.ts:29-33`；現在的寫法會丟 TypeError，
    把刪除成功的測試都遮住了）。
  - `RouteDelete.tsx` 改成注入 `onDelete: () => Promise<void>`（必填）：設定頁傳 `deleteRoute`，精靈的 `RouteStep.tsx`
    傳新的 `deleteSetupRoute`（`web/src/api/setup.ts`）。
  - 頁面層（`RouteSettingsPage`、`RouteStep`）放一個常駐的 aria-live 區塊，播「已刪除「X」。」。
  - `RouteSettingsPage.test.tsx` 與 `SetupPage.routes.test.tsx` 的刪除測試補三個斷言：列消失、有播報、
    精靈打的是 `/api/setup/routes/{id}`。
- **F2 一鍵停用。**
  - `RouteDelete` 加 `onDisable?`。Route 被引用、而且還是啟用時，給一顆「停用這條 Route」。
  - `RouteRow` 用**已存下的** name / profile 送 PUT `enabled:false`，不順帶送出沒儲存的編輯；成功之後播報。
  - `RouteEditor` 在 `route.enabled` 變了時重設勾選框。
  - 改寫 `routeSettings.delete.inUse` 的文案（zh-Hant / en）。
  - 精靈不給停用鈕。
- **F3 拒絕帶數字。**
  - `web/src/api/routes.ts` 的 `routeRefusalOf` 解析選填的 `jobs`、`ledger_entries`，`delete.refused` 的文案帶上數字。
  - `route_conflict` 加進拒絕理由的聯集、`CREATE_REFUSAL` 與 i18n。
- **F4 重新檢查的播報。** 按「重新檢查」之後，aria-live 播「檢查跑完了。」（參考 main-2 `RouteSettingsPage.test.tsx:167-175`）。
- **F5 `/settings` 轉址。** `web/src/routes.tsx` 加 `/settings` 轉到 `/settings/services`；`web/src/AppShell.tsx` 頁首的
  NavLink 改成 `to="/settings"`，兩個設定頁上「設定」都會亮。`SettingsTabs.tsx` 不改名。
- **F6 沒有空路徑時給 Jellyfin 連結。**
  - `web/src/inventory/jellyfinLink.ts` 抽出 `jellyfinBase(web, here)`（參考 main-2），補單元測試。
  - `AddRoute.tsx` 在沒有空路徑時，用既有的 `jellyfinAddressQueryOptions`（`web/src/api/settings.ts`）給
    `${base}/web/#/dashboard/libraries`；base 為 null 時只留文字。

## 文件（跟實作同一個 commit）

- `docs/plan.md`：
  - §6：
    - 改寫門禁段：`routes` / `jellyfin/libraries` 永遠只有 admin，精靈的刪除走 `DELETE /setup/routes/{id}`。
    - setup 列加上那支 DELETE。
    - routes 列改成 `paths[{path, route_name}]`，並寫明 409 帶 `jobs` / `ledger_entries`、新理由 `route_conflict`。
  - §7：加 `/settings`（轉址）。
  - §9.3 第 7 步：補「目標已被佔用就略過」與「精靈跑完之後新建的先停用，綠了才啟用」。
- `CHANGELOG.md`：Changed / Fixed / Security。
- `README.md` fake 情境表的 `routes` 列補兩句：「Anime 沒有空路徑 → Jellyfin 連結」、「TV 被引用 → 一鍵停用」。情境本身不用改。
- `docs/progress.md`：加 session 紀錄；偏差與決定寫這幾條：門禁推翻票 14、精靈略過已佔用的目標、先停用再啟用、寫鎖的做法、API 形狀。
  票 14 的待確認標為已解。

## Done when

- [x] B1–B10、F1–F6 每一項都有測試釘住（B1 是既有行為的回歸測試）。
- [x] 刪除與建立的並行測試（B6、B7）在修正前是紅的、修正後是綠的，證明寫鎖真的擋得住另一條連線。
- [x] 精靈跑完之前，匿名打不到 `/api/routes/*` 與 `/api/jellyfin/libraries`；精靈的刪除照常可用。
- [x] `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run lint-imports && uv run pytest` 全綠，貼指令輸出。
- [x] 跑過 `pnpm -C web gen:api`，`schema.d.ts` 已提交；`pnpm -C web format:check && pnpm -C web typecheck && pnpm -C web lint && pnpm -C web test`
      全綠，貼指令輸出。
- [x] 用 `uv run python scripts/fake_setup_server.py --scenario routes` 實跑，工具用 playwright；被佔用時改 chrome-devtools
      或 claude-in-chrome，並記在 Comments。要看的畫面：
  - [x] `/settings` 轉址，頁首「設定」在兩個設定頁都亮。
  - [x] TV 一鍵停用：出現停用色塊、有播報、按鈕消失。
  - [x] 新增時選 Anime，出現 Jellyfin 連結，核對 href。
  - [x] TV 已佔用的路徑，顯示後端給的 Route 名。
  - [x] 建 TV 2 再刪掉：列消失、有播報。
  - [x] 重新檢查有播報。
  - [x] `/setup?berth=4` 的刪除打的是 `/api/setup/routes/{id}`。
  - [x] 切 EN。
  - [x] 深淺兩主題 × 1280 / 390：對比 ≥ 4.5:1，沒有橫向捲動。
- [x] 文件已更新、已 commit。

**不做：**

- `routes.target_path` 的 unique index：兩個建立點都在鎖內檢查過；字串唯一也擋不住結尾斜線、大小寫這類語意上的重複；
  不做就不用 migration。
- 精靈勾選表上標出已被佔用的路徑：記債。
- 刪除時清掉 qBittorrent 的分類：票 14 已記。

## 驗證

```
$ uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run lint-imports && uv run pytest -q
All checks passed!
262 files already formatted
Success: no issues found in 198 source files
Contracts: 6 kept, 0 broken.
1321 passed in 263.59s (0:04:23)

$ pnpm -C web format:check && pnpm -C web typecheck && pnpm -C web lint && pnpm -C web test
All matched files use Prettier code style!
$ tsc -b --noEmit
$ eslint .
 Test Files  20 passed (20)
      Tests  295 passed (295)
```

（Git Bash 裡跑，`deploy/` 的 shell 腳本測試包含在 1321 裡。`pnpm -C web gen:api` 已重產 `schema.d.ts`。）

寫鎖與前綴修正的「修正前紅」（暫時改 `routes.py` 再還原，`cmp` 確認還原）：

```
--- 拿掉 `_write_lock` 取鎖那一句：
E       Failed: DID NOT RAISE IntegrityError                              # 刪除競態：插入先落地
E       AssertionError: assert ['route_conflict', 'tv-2'] == ['tv-2', 'tv-3']   # 兩條不同路徑並行建立
2 failed
--- 前綴換回照字面的 `rstrip("/")`：
1 failed                                                                  # 巢狀 `…/tv//anime` 引用數
```

## References

- plan §6（門禁段、setup 列、routes 列）、§7（路由與守衛）、§9.3（第 7 步）、§9.5；票 14 全文與

## Evidence

舊流程在 `7426c097`（2026-09-15）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- main-2 的 worktree（`C:\Users\Roxy\orca\workspaces\MediaServer\main-2`，分支 `1morr/main-2`）這張票完成之前先不動；
  完成之後再問使用者要不要清理（先問要不要備份）。→ 票完成時已詢問使用者，worktree 仍未動。

### 實跑（`--scenario routes`，playwright）

playwright 這次沒有被佔用。前端 build 過兩次：code-review 修正之後重 build，對比、EN 與 Anime 連結是在新 build 上看的；
一鍵停用、建 TV 2 再刪、精靈刪除是在修正前的 build 上看的（修正只動了拒絕文案、型別與連結的組法，這三條流程的行為有測試守著）。

- **`/settings`**：未登入時導到 `/login?redirect=%2Fsettings%2Fservices`；登入 `skipper` 之後落在 `/settings/services`。頁首「設定」
  的 `href` 是 `/settings`，在服務頁與媒體庫路徑頁都是 `aria-current="page"`。console 只有登入前兩個 `/api/auth/me` 401。
- **TV 一鍵停用**：展開 TV 是「1 筆下載、0 個入庫檔案指著這條 Route，所以它刪不得。停用它，新的送單就不會再選到它；已經在路上的
  下載照常入庫。」→「停用這條 Route」→ `PUT /api/routes/2` body `{"name":"TV","profile":"standard","enabled":false}` → 播報
  「已停用「TV」：新的送單不會再選到它。」→ summary 多「停用」色塊、按鈕消失、勾選框未勾，說明換成「它已經停用……」。
- **新增 → Anime**：沒有空路徑，連結「到 Jellyfin 替媒體庫加路徑」`href=http://127.0.0.1:8096/web/#/dashboard/libraries`、
  `target=_blank`（套件內 Jellyfin：瀏覽器主機名加 8096，`/api/settings/jellyfin` 回 `port: 8096`）。
- **新增 → TV**：`…/library/tv` 選不了，旁邊「已是「TV」」（後端的 `route_name`）；`…/library-disk2/tv` 可選。
- **建 TV 2 再刪**：「已建立「TV 2」：五條纜繩全綠，已經啟用。」→ 刪除 → 播報「已刪除「TV 2」。」、那一列消失。
- **重新檢查**（Movies）：「檢查跑完了。」，`aria-live="polite"`。
- **`/setup?berth=4`**：每條 Route 底下有刪除、0 顆停用鈕；刪 Anime → `DELETE /api/setup/routes/3` → 204、播報「已刪除「Anime」。」、
  剩 2 顆刪除鍵。接著按「建立 1 條 Route 並檢查」（精靈跑完之後重跑）→ Anime 建回來 `health=ok`、`enabled=true`
  （先停用、綠了才啟用；中間那一刻由 `test_after_setup_a_rerun_enables_new_routes_only_once_they_pass` 釘住）。
- **EN**：頁首 Settings 仍是當前頁、連結「Add a path in Jellyfin」同一個 href、三顆「Check again」。
- **對比與窄版**（展開全部列、新增區塊打開到 Anime 的連結，逐一算 150 個文字元素對實際底色）：深色 1280 / 390 最低 **5.22:1**、
  淺色 1280 / 390 最低 **5.71:1**；四輪頁面層級橫向捲動都是 0。截圖在 session scratchpad（`t14a-*.png`）。
- 實跑腳本自己寫錯過兩次選擇器（Movies 那一列的比對、精靈確認鍵出現後刪除鍵消失），不是產品的問題；改寫腳本重跑都過了。

### code-review（兩軸，基準 `95dfb88`，工作目錄 diff）

**處理了的**：
- Spec：B7 的並行測試原本證明不了寫鎖（拿掉鎖、只靠 IntegrityError 兜底也會綠）→ 新增「同一個媒體庫兩條不同路徑並行建立」，
  拿掉鎖時是 `route_conflict`（見〈驗證〉）。
- Spec：B9 改包 `ensure_category`（票面原文）。
- Spec：「精靈不給停用鈕」的斷言不可能失敗 → 拿掉，改在 `RouteDelete.test.tsx` 釘「沒給 `onDisable` 就沒有停用鈕」。
- Spec：409 沒帶數字時說成「後端可能沒在跑」→ 新文案 `delete.refusedUncounted`。
- Spec：`_usage_of` 的前綴照 importer 用 `PurePosixPath` 正規化（`…//…` 的目標會少算、被引用了還刪得掉）。
- Spec：`_write_lock` 取鎖那句移進 `try`，等不到鎖也會 rollback。
- Standards：`RouteDelete` 的 counts 抽成 `usageCounts`、`usage` 型別改用 `RouteUsage`；Jellyfin 網頁路由收進
  `jellyfinLink.ts`（`jellyfinLibrariesUrl`）；`_gone_is_missing` 改名 `_stale_write_as_missing`；`files` 別名改 `ledgerEntries`。

**沒處理、留著的**：
- `_usage_of` 與 `_usages` 兩份計數：票面指定清單的聚合不動（整張表本來就要讀），規則在 docstring 互相指著。
- `api/setup.py` import `api/routes.py` 的 `route_refusal()`：票面指定它放在那裡；import-linter 沒有禁止。
- `_TAKE_WRITE_LOCK` 是 services 層第一句 raw SQL：只有 routes 用，等出現第二個使用者再搬去 `db`。
- 兩個頁面各一份播報區塊（兩行）；`onDisable?.()` 的可選呼叫是 hook 不能放在條件裡的結果（註解已寫）。
- `create_route` 的檢查也包了 stale 轉換、`populate_existing`、`inUseDisabled` 文案：票面沒寫，理由在 progress.md。

### 這一票沒做、另外記下的

- `check_routes`（健康迴圈、精靈重跑第 7 步）途中另一個分頁刪掉 Route，仍是 `StaleDataError`：健康迴圈有接住（那一輪 Route 項記紅），
  `POST /api/setup/routes` 會是 500。票面只點名修改與重新檢查。
- `services/inventory.py` 的 `_survey` 也用照字面的 `rstrip("/")` 前綴篩帳本，與這裡修掉的是同一個問題（不正規的目標會少列檔案）。
- 精靈勾選表上標出已被佔用的路徑：票面「不做」，記債。

## 舊流程的資料

- 舊編號：M1 票 14a（`.scratch/m1/issues/14a-route-settings-followups.md`）
- 舊票的 Blocked by：14（done）。2026-09-15 插入，排在 14 之後、14b 之前。
`docs/specs/m1/route-settings-shape.md`；參考實作 `git show 4f05b9d:<path>`（票 14 的另一份實作，main-2）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-15 | 14a Route 設定頁後續 | **門禁收緊**：`/api/routes/*` 與 `/api/jellyfin/libraries` 永遠只有 admin（票 14 的待確認已解），精靈的刪除走新的 `DELETE /api/setup/routes/{id}`。**並行安全**：刪除算引用數、建立看目標佔用都在同一把 SQLite 寫鎖裡（0 列 UPDATE 取鎖，`TestRaces` 實證拿掉鎖就紅）；送單撞上剛刪掉的 Route 回 422 `route_missing`、兩個分頁同時建立不再 500、修改與重新檢查途中被刪回 404。**精靈**：寫入目標已被佔用的選擇略過（使用者拍板）、跑完之後重跑新建的先停用綠了才啟用。**API 形狀**：`paths[{path, route_name}]`、409 帶 `jobs` / `ledger_entries`、新理由 `route_conflict`。**前端**：刪除之後頁面層播報、被引用的 Route 一鍵停用、拒絕帶數字、重新檢查播報、`/settings` 轉址、沒有空路徑時給 Jellyfin 媒體庫設定的連結。code-review 兩軸抓到五條並修掉（B7 測試證明不了鎖、前綴沒照 importer 正規化、409 沒帶數字的文案、取鎖不在 `try` 內、空斷言）。playwright 對 `--scenario routes` 實跑九個畫面，深淺 × 1280 / 390 最低 5.22:1 / 5.71:1、無橫向捲動。1321 個後端 + 295 個前端測試綠燈 | 詢問 main-2 worktree 要不要清理；`/implement docs/tickets/029-m1-14b-jellyfin-12.md`（新 session），之後 15 |

### 這張票的決定與偏差

- 2026-09-15 票 14a（使用者拍板）：**`/api/routes/*` 與 `/api/jellyfin/libraries` 永遠只有 admin**，推翻票 14 的「跟著 `setup/*` 匿名開放」。精靈第 7 步只需要刪除，新增 `DELETE /setup/routes/{id}`（同一個 `delete_route`、同一種拒絕，錯誤走公開的 `route_refusal()`）。`OPEN_UNTIL_SETUP_PREFIXES` 刪除，兩個前綴併進 `ADMIN_PREFIXES`。plan §6 的門禁段與 setup 列已改。
- 2026-09-15 票 14a（使用者拍板）：**精靈勾選的寫入目標已經被別的 Route（或同一批前面的選擇）佔用時略過**，不回 422——與「已經有 Route 的媒體庫略過」同一條只新增規則；回 422 的話套件內三個媒體庫自動全勾，舊 Route 的 key 一旦對不上重跑就永遠卡住。plan §9.3 第 7 步已補。
- 2026-09-15 票 14a：**精靈跑完之後重跑第 7 步新建的 Route 以 `enabled=False` 建立，檢查綠了才啟用**，推翻票 14 code-review 的「先啟用、紅了再停」——那個寫法在檢查跑完之前的幾秒裡讓送單選得到還沒驗過的 Route。重讀既有 Route、`_plan` 與插入在寫鎖內。plan §9.3 第 7 步已補。
- 2026-09-15 票 14a：**「先讀再寫」的 Route 命令借 SQLite 的寫鎖**（`services/routes.py` 的 `_write_lock`）：先 commit 收掉前一個交易，再下一句 0 列的 `UPDATE routes SET id = id WHERE id = -1`，讓驅動在 legacy 交易模式下發 `BEGIN` 並拿到寫鎖。做成 async context manager 而不是票面的單一函式：正常離開 commit、丟例外 rollback，被拒的刪除（`RouteInUseError`）不必靠呼叫端記得釋放鎖。規矩是取鎖之後一律重讀（`_find_route` 改 `populate_existing`）、鎖內不打網路。**「0 列的 UPDATE 也拿得到寫鎖」由 `TestRaces` 實證**：修正前計數之後另一條連線的插入立刻落地、刪除把它的 `route_id` 設成 NULL；修正後持鎖的 0.5 秒內插入仍在等、刪除 commit 之後它撞上外鍵 `IntegrityError`、零孤兒。同時建立同一個目標的並行測試修正前是 `UNIQUE constraint failed: routes.slug`，修正後一個建出 `tv-2`、另一個 `target_taken`。修改與重新檢查在鎖外打網路，途中被刪掉的 `StaleDataError` 轉成 `route_missing`（`_gone_is_missing`）。
- 2026-09-15 票 14a：API 形狀——`LibraryOption` 的 `locations` 與 `taken` 合成 `paths[{path, route_name}]`；409 `route_in_use` 另帶 `jobs`、`ledger_entries`（`RouteInUseError.usage`）；新理由 409 `route_conflict`（建立撞上唯一索引、重讀後目標沒被佔）。內部 API，不留相容層。plan §6 routes 列已改。
- 2026-09-15 票 14a：**單條 Route 的帳本引用數以 `PurePosixPath(route.target_path)` 正規化後接 `/` 前綴粗篩**（`_usage_of`），再用 `owning_route` 精判。importer 組目標就是 `PurePosixPath(route.target_path) / 相對路徑`，所以前綴要照同一個正規化——spec 軸 code-review 指出照字面 `rstrip("/")` 的話，目標寫成 `…/tv//anime` 這種不正規形式的 Route 會少算、被引用了還刪得掉（測試以這個形式釘住）。`inventory._survey` 有同一個照字面的寫法，這一票沒動，記在票的 Comments。`test_routes.py` 原本以 `as_posix()` 造帳本路徑，Windows 上與 importer 的寫法不同，改成與 importer 相同。
- 2026-09-15 票 14a：`add_download` 的 `try` 從 `session.add` 開始：外鍵在 `record_event` 的 flush 當下就丟。`IntegrityError` 之後先查重複、再查 Route 在不在，不在是 422 `route_missing`；rollback 之後讀的是參數的 `route_id`，因為 `route` 物件已過期、讀它要 lazy load（async 下是 `MissingGreenlet`）。
- 2026-09-15 票 14a：前端——`RouteDelete` 注入 `onDelete`（必填）、`onDisable`（選填，只有設定頁給）與單一的 `onChanged('deleted' | 'disabled')`，播報放在頁面層；`AddRoute` 不再收 `routes`；刪不得的說明多一種「已停用」的說法（`delete.inUseDisabled`，票面沒寫：停用之後原文案仍叫人去停用）；`RouteEditor` 以「prop 變了時在 render 裡調整 state」的寫法跟著存下來的 `enabled` 重設勾選框。
- 2026-09-15 票 14a TDD 的偏差：B1 的兩條是既有行為的回歸測試，寫下去就是綠的；B5 與 F5 的修正先落地，事後把 `jobs.py`、`routes.tsx` / `AppShell.tsx` 暫換回 HEAD 補看了紅燈（`FOREIGN KEY constraint failed` 經 autoflush 丟出、`/settings` 那一條失敗）。其餘（B2–B4、B6–B10、F1–F4、F6）都先看過紅燈。code-review 之後補的測試：「兩條不同路徑並行建立」與「不正規目標的巢狀引用數」以暫時拿掉寫鎖、暫時換回照字面前綴的方式看過紅燈；`RouteDelete.test.tsx` 與「409 沒帶數字」那兩條是與修正同一輪寫的，沒有先看紅燈。
- 2026-09-15 票 14a code-review（兩軸）：修掉的與留著的逐條記在票的 Comments。留著的主要兩條：`check_routes` 途中 Route 被刪仍是 `StaleDataError`（精靈重跑那一支會 500，票面只點名修改與重新檢查），`inventory._survey` 有同一個照字面前綴的問題。
