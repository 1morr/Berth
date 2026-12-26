---
status: done
phase: 2
feature: 作品頁
needs: [016]
---
# 追蹤語意：凍結時機移到送單

票 04 把「追蹤」做成一個使用者動作：按下去凍結 `folder_name`、綁定 Route、把 `tracked` 翻成 true。這跟三處早就寫好的東西衝突：

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

票 04 把「追蹤」做成一個使用者動作：按下去凍結 `folder_name`、綁定 Route、把 `tracked` 翻成 true。
這跟三處早就寫好的東西衝突：

- `CONTEXT.md`：「Tracked Media：Berth **曾為其**下載、訂閱或入庫過的 Media」——一個推導出的結果，
  不是一顆按鈕
- plan §11.2 T1.7：「Media 詳情（搜尋 → 選 torrent → **選 Route** → 送單）」
- 票 09：「從結果表選一筆 torrent、**選一條 Route**，送進 qBittorrent」

而且它在畫面上讀起來像訂閱（使用者回報：「似乎訂閱了這個媒體，新集出來時會自動下載」）。
M3 才有真的訂閱（Rule），到時候這一頁會同時有兩個東西宣稱自己是「追蹤」。

本票把凍結拿掉，讓它回到**第一次真正通向磁碟的那一刻**。凍結最後落在哪：

| 時機 | 誰做 | 票 |
| --- | --- | --- |
| 手動送單 | `add_download` 成功時凍 | 09 |
| 建 RSS Rule | Rule 建立時凍（若還沒凍） | M3 |

兩個都有人在場、都要一次明確確認。**不能拖到入庫才凍**：importer 是背景迴圈，那時候沒有人看著，
而這是整個系統唯一一個定了就改不掉的字串（brief §4.5）。

`tracked` 在票 09 以推導回來（`EXISTS(jobs)`，票 12 加帳本，M3 加 Rule）。本票是**刪掉**它而不是
改成推導：`jobs` / `ledger` / `rss_rules` 三張表現在都還不存在，推導不出任何東西，留著只會是一個
永遠是 false 的死欄位。

**版面不動。** 動作列原地保留、只換語意——票 08 要在這一頁 shape 搜尋結果表，它需要一個穩定的
基礎（shape brief §3 的區塊序列）。

## Done when

- [x] `media.tracked` 欄位與 `POST /api/media/{id}/track` 移除，含 Alembic migration；
      `media.default_route_id` 與 `media.folder_name` 兩個欄位**留著**（票 09 要寫它們）
- [x] `folder_name` 一律跟著標題走（仍然 `sanitize`）：票 04 釘住「refresh 不改 `folder_name`」的
      那條測試反過來，改為釘住「TMDB 改標題後 refresh 會跟著改」
- [x] Route 下拉留在原位，語意改為「入庫到哪裡」的偏好：**不落地、不新增端點**（見 Comments），
      只有一條 `collection_type` 相符的 Route 時自動選它；仍然只列相符的 Route
- [x] 詳情頁不再出現「已追蹤」與「追蹤」按鈕；資料夾名那一列一律是「將會是」，
      並說明它會在送單時定下來
- [x] 探索牆的卡片不再顯示「已追蹤」（`DiscoverItem.tracked` 一併移除；狀態要等票 09 有 Job
      才推導得出來）
- [x] `TrackAction.tsx` 依實際職責改名，i18n 的 `media.tracked` / `isTracked` / `untracked` /
      `retrack` / `trackFailed` 一組清掉，zh-Hant 與 en 並列
- [x] `openapi-typescript` 重產 `web/src/api/schema.d.ts`，CI 不紅
- [x] plan §2.2 刪掉「**`tracked` 是一個欄位而不是有沒有這一列**」那段並改寫 `folder_name` 的規則；
      brief §13 的探索卡片狀態註明為推導；`CONTEXT.md` **不改**（它的定義本來就對）
- [x] 票 08 的驗收補一條「`route` 參數是搜尋用的偏好，不是承諾」；票 09 補兩條「送單確認要印出
      資料夾名，成功時凍結」與「`tracked` 以 `EXISTS(jobs)` 推導」
- [x] 票 04 的 `## Comments` 加一行說明第 2、5、7 條驗收被本票取代（不改它的勾選歷史）
- [x] `docs/progress.md`「偏差與決定」記一行
- [x] lint / type / test 全綠並貼指令輸出

## References

- plan §2.2、§5（`folder_name`）、§6（media 群組）、§11.2（T1.7）；

## Evidence

舊流程在 `1809f268`（2026-09-09）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- **code-review（兩軸）修掉五條**：plan §8.3 與 `services/discover.py` 的模組 docstring 還在說
  「追蹤狀態不進快取」、brief §4.5 還在說「第一次被 track 時決定」（那正是被推翻的那一句）、
  `test_media_api.py` 的 fixture 註釋還在說「牆與詳情頁共用的那一個事實」、`_decorate` 已經不
  decorate 任何東西（改名 `_wall`）、`RoutePicker` 外層剩一個子節點的 `grid gap-3` 空殼。
  另外票 04 的驗收**第 3 條**（「refresh 不改 `folder_name`」）也被本票取代，本票的驗收漏列了它，
  已補進票 04 的 Comments。
- **code-review 抓到的兩個真缺陷**（都不在驗收上，但都會咬人）：migration 的 `downgrade` 補回
  `tracked` 時留下了 `server_default`，降版後的 schema 與 `e13597cc3295` 建的那一份不同——
  既有的兩條 migration 測試都測不到（一條降到 base、一條降完再升回 head，兩條都會把差異蓋掉），
  補了 `test_downgrading_the_last_revision_lands_on_the_previous_schema`（拿掉修正會紅）。
  另一個是探索頁「防抖」那條測試的偽陰性：等的 `Moana` 在熱門那面牆上本來就有，機器一忙就
  在搜尋送出前先綠了（實測 3/6 紅），改成等一個只有搜尋結果才有的標題。
- **實作偏離：動作列這一票不黏底。** `RoutePicker` 留在動作列的位置上，但拿掉了 `STICKY_ACTION`
  ——390×844 實跑量到那條 bar 永遠佔著 ~80px，而裡面沒有任何東西按得下去（同「按鈕永遠按得下去」
  與「點下去沒反應的格子比不能點的格子更糟」的家族）。票 08 的搜尋鍵回到這一行時它跟著回來，
  已寫進元件的 docstring。
- **實作偏離：`default_route_id` 一併退出 `MediaOut`。** 欄位留在資料表（票 09 要寫），但這一票
  之後沒有任何東西寫得了它，回應裡它會永遠是 `null`——與「留著只會是一個永遠是 false 的死欄位」
  同一個判斷。票 09 寫得下它的時候再放回回應。下拉的初值改由「只有一條相符的 Route 就選它」決定。
- **Route 的選擇不落地，也不新增端點。** 票 04 用 `POST /track` 順便存了 `default_route_id`；
  拿掉 track 之後要保住「記得上次選的」就得補一支 `PUT /media/{id}/route`——為了一個下拉的初值
  加一個對外介面不划算。改成：頁面狀態，票 08 的搜尋當查詢參數送、票 09 的送單當 body 送，
  `default_route_id` 由 `add_download` 寫成「上次用的」。多數人只有一條相符的 Route，
  自動選中之後這件事根本不存在。
- **不做 watchlist。**「想要但還不下載」在本票之後沒有地方標。定位（brief §1.1）是取得與入庫
  協調，request 管理是 Overseerr / Jellyseerr 的活；真要片單那是獨立功能，不該由 `tracked` 兼差。
- **本票之後到票 08 之前，詳情頁是唯讀的瀏覽頁。** 這是現況的誠實版本——票 04 的追蹤鍵按下去
  本來也看不到任何事發生。第一個真的動作是票 08 的搜尋。
- **`media` 列仍然在點進詳情頁時就寫下。** 快照要有地方放，這一條票 04 判斷正確，不動。

## 舊流程的資料

- 舊編號：M1 票 04b（`.scratch/m1/issues/04b-tracking-semantics.md`）
- 舊票的 Blocked by：04
brief §4.5、§13（探索、Media 詳情）；`CONTEXT.md`（Tracked Media、Rule）；
`docs/specs/m1/media-detail-shape.md` §3（版面契約）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-09 | 04b 追蹤語意 | **「追蹤」不再是一個動作**：`media.tracked` 欄位（含 migration `5225422c03ef`，升得上去也降得回來）、`POST /api/media/{id}/track`、`DiscoverItem.tracked` 與 `TrackAction` 全部移除；`folder_name` 改成一律跟著 TMDB 的標題走（票 04 釘住「refresh 不改它」的那條測試反過來），凍結移到票 09 的送單成功那一刻——那是它第一次真的通向磁碟，而且有人在場。Route 下拉原地留下、語意換成「入庫到哪裡」的偏好：不落地、不新增端點，只有一條相符時自動選它。plan §2.2 / §6 / T1.1、brief §9 / §13、CHANGELOG、shape brief 與票 04 / 08 / 09 同輪改完。520 個後端測試 + 144 個前端測試綠燈；playwright 對 `--scenario discover`（真 TMDB）實跑詳情頁：劇集兩條相符的 Route 不預選、電影只有一條時自動選 Movies、資料夾名那一列說得出它什麼時候定下來 | `/implement docs/tickets/018-m1-05-parser-skeleton.md` |

### 這張票的決定與偏差

- 2026-09-09 票 04b：**推翻票 04 的「追蹤」**。`CONTEXT.md` 早就寫著 Tracked Media 是「Berth 曾為其下載、訂閱或入庫過的 Media」——一個推導出來的結果，不是一顆按鈕；而畫面上那顆按鈕讀起來像訂閱（使用者回報：「似乎訂閱了這個媒體，新集出來時會自動下載」），M3 真的訂閱（Rule）進來時這一頁會有兩個東西都自稱「追蹤」。`tracked` 是**刪掉**而不是改成推導：`jobs` / `ledger` / `rss_rules` 三張表都還不存在，留著只會是一個永遠是 false 的死欄位（票 09 起以 `EXISTS(jobs)` 推導回來）。plan §2.2 的「`tracked` 是一個欄位而不是有沒有這一列」整段刪除。
- 2026-09-09 票 04b：**凍結 `folder_name` 的時機從「追蹤」移到「送單成功」**（票 09；M3 的 Rule 建立時同理）。理由是那一刻才是第一次真的通向磁碟，而且與追蹤一樣有人在場、有一次明確確認。**不拖到入庫才凍**——importer 是背景迴圈，那時候沒有人看著，而這是整個系統唯一一個定了就改不掉的字串（brief §4.5）。`sanitize()` 仍然每次都跑：票 04 的理由（現在寫進去的非法路徑之後改不掉）在凍結點移走之後依然成立。
- 2026-09-09 票 04b：**動作列這一票不黏底**（偏離票上的「版面不動」）。`RoutePicker` 留在動作列的位置上，但拿掉 `STICKY_ACTION`——390×844 實跑量到那條 bar 永遠佔著 ~80px，而裡面沒有任何東西按得下去。票 08 的搜尋鍵回到這一行時它跟著回來（已寫進元件 docstring 與票的 Comments）。
- 2026-09-09 票 04b：**`default_route_id` 一併退出 `MediaOut`**（欄位留在資料表，票 09 要寫）。這一票之後沒有任何東西寫得了它，回應裡它會永遠是 `null`——與刪掉 `tracked` 同一個判斷。下拉的初值改由「只有一條 `collection_type` 相符的 Route 就選它」決定，多數人身上這件事根本不存在。
- 2026-09-09 票 04b：`web/src/pages/MediaDetailPage.tsx` 在票 04 交出去時**沒有通過 `prettier --check`**（`pnpm -C web format:check` 會紅，CI 的前端 job 因此在 main 上是壞的）。本票的 `pnpm format` 順手修好，沒有另開票——它是票 04 的收尾漏掉的一步。
- 2026-09-09 票 04b code-review：**migration 的 `downgrade` 留下了一個當初沒有的 `server_default`**。SQLite 補一個 NOT NULL 欄位得先給預設值填舊列，填完要 `alter_column(server_default=None)` 拿掉。既有的兩條 migration 測試都測不到它——一條降到 base（整張表沒了）、一條降完再升回 head（差異被下一次升版蓋掉）。補的 `test_downgrading_the_last_revision_lands_on_the_previous_schema` 比的是 `PRAGMA table_info` 而不是 `sqlite_master.sql` 原文：batch migration 是「建新表再搬」，回來的 DDL 會多一組引號、欄位順序也會變，那兩件事不是差異，而預設值是。
- 2026-09-09 票 04b code-review：探索頁「防抖」那條測試是**偽陰性**——它等的 `Moana` 在熱門那面牆上本來就有，所以搜尋還沒送出就綠了，機器一忙就翻成紅（實測 3/6）。結果那一筆的標題不能與牆上任何一格相同。這是票 03 留下的，本輪順手修掉。
