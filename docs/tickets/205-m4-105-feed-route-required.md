---
status: done
phase: 6
feature: RSS 訂閱
---
# Feed 的 Route 必填（劇集、電影各一條），待綁定的手動綁定沿用它

使用者 2026-10-16 用兩台 `rss` 演練情境對照之後提的：

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

使用者 2026-10-16 用兩台 `rss` 演練情境對照之後提的：

1. 加 Feed 時「自動綁定送進」可以選「不指定」。不指定時，同類型有兩條以上 Route 收得下的作品停在待綁定（`route_ambiguous`），使用者只是多按一次一鍵候選再選 Route，結果跟自動綁定一樣。這條路只增加摩擦。Sonarr 的 Import List 本來就把 Root Folder 列為必填；票 21 抄它的時候多留了一個「不指定」。
2. Feed 有指定 Route 時，因為**作品**沒認出來而停在待綁定的那幾列，手動綁定的「入庫到」還是「尚未指定」。`preselect` 只看這部作品上次用的 Route 和「只有一條」，不讀 Feed 的設定：RSS Series 不屬於任何一個 Feed，綁定框拿不到它。

推翻 brief §19 2026-09-26 那一列的「沒選的留給人」與「兩條以上啟用中才問」。

## 使用者拍板（2026-10-16）

- **劇集、電影各一條**：Route 分類型（`collection_type`），一條 Route 只收一種。Feed 上兩格都要填，Mikan 的劇場版不會因為有兩條電影 Route 而停住。
- **舊資料能推就推，不能就提示**：migration 裡，某一種類型的啟用中 Route 只有一條時就填它；否則留 `NULL`，Feed 列標出「要選 Route」，並給一個「改 Route」。選之前照現在的行為走（Route 不只一條的留在待綁定）。
- **選了或改了 Feed 的 Route 之後當場綁上**：只處理理由裡有 `route_ambiguous` 的待綁定列，用它存著的候選（`candidates_json[0]`，判出來的那一部）加上新的 Route 走 `bind_series`（`bound_by = system`），不重新上網查。

## Approach

1. **資料**：`rss_feeds.route_id` 改名為 `tv_route_id`，加 `movie_route_id`（同樣是 `ForeignKey("routes.id", ondelete="SET NULL")`）。migration 照上面的「能推就推」補值。從 Media 頁訂閱建的 Feed（`media_id` 有值）把它那一條 Route 寫在作品類型對應的那一欄。
2. **API**：`POST /rss/feeds` 的 `route` 換成 `tv_route`、`movie_route`。某一種類型有啟用中的 Route 卻沒給，422 `route_required`（新的 `RssRefusal`，照 development.md〈API 型別〉的四件事）；給的 Route 不是那一種，422 `route_kind_mismatch`。某一種類型一條啟用中的 Route 都沒有時，那一格不收、存 `NULL`。新增 `PUT /rss/feeds/{id}/routes`（`{tv_route, movie_route}`，同樣的驗證），回那一列，連同當場綁上的數量。`FeedOut` 的 `route_id` 換成兩欄。這是對外介面的破壞性變更，目前只有 Berth 自己的畫面在用，CHANGELOG 照票 83b 的寫法交代。
3. **自動綁定**：`_chosen_route` 依作品類型讀那一欄；Feed 的那一欄是 `NULL`、或那條 Route 停用了，才退回「只有一條」的規則，再不行才是 `route_ambiguous`（僅限舊資料或 Route 被刪的情況）。
4. **當場綁上**：`PUT /rss/feeds/{id}/routes` 成功之後，找出「長出它的 Feed」是這一個、而且理由含 `route_ambiguous` 的待綁定 RSS Series，候選的類型有 Route 就綁。「長出它的 Feed」的定義：這個 Series 最早那一筆 Feed Item 的 `feed_id`。命令要標 `@command`（`tests/unit/test_command_marks.py`）。
5. **手動綁定的預選**：`SeriesOut` 帶長出它的 Feed 的兩條 Route（例如 `feed_routes: {tv, movie}`，名字照 OpenAPI 慣例定）。`preselect` 的順序改成：Feed 那一種類型的 Route（必須在 `detail.routes` 裡）→ 作品的 `default_route_id` → 只有一條。下拉照樣顯示，可以改；確認區照舊重述資料夾名。
6. **畫面**：`FeedSection` 的新增表單在有一條以上啟用中的 Route 時就出現那一種類型的格子；只有一條時預填它，零條時不出現。沒有「不指定」。Feed 列說出兩條 Route；某一格是 `NULL` 而那一種類型有 Route 時，用 `assigned` 塗漆標「要選 Route」。另加一個就地展開的「改 Route」（不是 dialog，同 `SeriesBinder` 的確認區），文案說明會當場綁上幾部。i18n 的 zh-Hant、en 並列。
7. **文件**：brief §15「綁定」與 §19 那一列（新的一列寫今天的決定與理由）、plan §2.4 `rss_feeds`、§6 rss、CONTEXT.md 有必要才改（Feed 的定義要不要提 Route）、docs/development.md 的 `rss` 情境說明、CHANGELOG。progress.md「偏差與決定」記一行。

## 不做

- 不給 RSS Series 加 `feed_id` 欄位：「長出它的 Feed」從 Feed Item 推得出來，`CONTEXT.md`「不屬於任何一個 Feed」不變。
- 已綁定的 RSS Series 不因為 Feed 改了 Route 而搬家。

## Done when

- [x] migration：兩種類型各只有一條啟用中的 Route 時兩欄都補上；某一種有兩條時那一欄留 `NULL`；`alembic upgrade`／`downgrade` 都跑得過（測試）
- [x] `POST /rss/feeds`：缺必填的那一格是 422 `route_required`，類型不符是 422 `route_kind_mismatch`，某一種類型零條 Route 時不要求（integration 測試）
- [x] 自動綁定：劇集照 `tv_route_id`、劇場版照 `movie_route_id`，依據各是 `feed_route`（services 測試，含兩條電影 Route 的情況）
- [x] `PUT /rss/feeds/{id}/routes`：舊 Feed 選了 Route 之後，原本 `route_ambiguous` 的待綁定列當場綁上並送單，其他理由的列不動（integration 測試）
- [x] 手動綁定：Feed 指定 Anime 時，作品沒認出來的那一列選好作品，「入庫到」預選 Anime；選了電影作品就照電影那一格（vitest）
- [x] 前端：新增表單沒有「不指定」，只有一條時預填；Feed 列的「要選 Route」與「改 Route」（vitest，zh-Hant 與 en）
- [x] e2e：`rss.spec.ts` 那一條改成「加 Feed 選 Route → 輪詢 → 那一部自動綁定」不再有一鍵候選這一步；另加一條「舊 Feed 沒有 Route → 改 Route → 當場綁上」，或改既有的；playwright 實跑截圖 1280 與 390 寬
- [x] 全部檢查、pytest、vitest、前端 e2e 綠；`pnpm -C web gen:api` 的產出一起提交；progress.md 已更新

## References

- brief §15「綁定」、§19「RSS 自動綁定送進哪一條 Route（2026-09-26）」；plan §2.4 `rss_feeds`、§6 rss；`berth/services/rss.py` 的 `_auto_bind`（`_chosen_route`、`_route_reason`）；`web/src/rss/FeedSection.tsx`、`SeriesBinder.tsx`、`preselect.ts`；`CONTEXT.md` 的 RSS Series、Feed

## Evidence

舊流程在 `b54ab99f`（2026-10-17）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-17 code-review 沒處理的發現：
  - **Spec 軸——已處理（2026-10-17 使用者拍板排除）**：從 Media 頁訂閱建的搜尋 Feed 一律以 `_prebind` 綁到它那一部，另一種的那一格用不到。後端 `_route_kinds` 判斷它只用得到作品那一種，`FeedOut.route_kinds` 帶給畫面：另一格不標「要選 Route」、`PUT /rss/feeds/{id}/routes` 不要求（給了也存 `NULL`）、自動綁定不讀、`awaiting_route` 不算它；建 Feed 時那一格留空。測試：`test_rss_subscribe.py::test_only_the_works_kind_needs_a_route`、`test_rss_api.py::test_a_search_feed_of_a_series_asks_for_no_movie_route`、`RssPage.test.tsx`「從作品頁訂閱一部劇集的 Feed」。
  - **Standards 軸（判斷題，沒改）**：`FeedSection` 的 `AddFeed` 與 `FeedRoutes` 各有一份「動過的格子 ?? 預填」的合併，兩處只差 `FeedRoutes` 多一層 Feed 現值；tv/movie 的分支在 `_check_routes`、`_subscribed_routes` 各寫一次。
  - 真服務 e2e `tests/e2e/test_4_m3_rss.py` 改了加 Feed 的請求形狀（`tv_route`、`movie_route`），沒有跑（要整套服務，約 20 分鐘）。

## 舊流程的資料

- 舊編號：M4 票 105（`.scratch/m4/issues/105-feed-route-required.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-17 | M4 105 Feed 的 Route 必填，劇集、電影各一條；舊 Feed 選了 Route 當場綁上 | **資料**：migration `bec5947663f5`（`route_id` 改名 `tv_route_id`、加 `movie_route_id`，原本那一條寫進它那一種的那一欄，某一種只有一條啟用中的 Route 時補上，否則留 `NULL`；`test_database` 兩條含降版）。**後端**：`add_feed` / `_check_routes`（那一種有啟用中的 Route 卻沒給是新的 `RssRefusal.ROUTE_REQUIRED`，類型不符 `route_kind_mismatch`，零條時存 `NULL`）；`_chosen_route` 先看 Feed 那一種的那一條（依據 `feed_route`），空的或停用了才「只有一條」；`_prebind` 依作品類型讀那一欄；新命令 `set_feed_routes` / `PUT /rss/feeds/{id}/routes`：存下之後用 `candidates_json[0]` 當場綁上這個 Feed 長出（`_grown_by`：最早那一筆 Feed Item 的 Feed）、理由含 `route_ambiguous` 的待綁定列，不重新上網查；`FeedOut` 兩欄加 `awaiting_route`、`SeriesOut.feed_routes`（`gen:api`）；訂閱建的 Feed 寫作品那一種、另一種同 migration 規則。既有測試改用 `routed_feed`（每一種只有一條時預填，與畫面一致）。**前端**：`FeedSection` 新增表單兩格（有 Route 才出現、一條時預填、沒有「不指定」，未選時是選不到的提示、加入鍵停用）；Feed 列說出兩條、空著的那一種用 `assigned` 標「要選 Route」；就地展開的「改 Route」說出會當場綁上幾部，結果與輪詢共用一個狀態句；`preselect` 順序改成 Feed 那一種 → 上次用的 → 唯一的（`feedRoutes.ts`、`preselect.test.ts`、`RssPage.test.tsx` 含 en）。**e2e**：`rss.spec` 改成選 Route → 自動綁定；`rss-auto-bind` 改成新情境 `rss-legacy-feed` 的「要選 Route → 改 Route → 當場綁上」，加 390；`rss-backfill` 移到同一情境（手動綁定的演練起點）；其他 RSS spec 走 `e2e/feed.ts`。全部 36 條綠，截圖 1280 / 390。真服務 e2e `test_4_m3_rss.py` 改了請求形狀但沒跑（要整套服務、約 20 分鐘）。brief §15 / §19、plan §2.4 / §6、CONTEXT.md、development.md、CHANGELOG 同步 | 下一張票 |
| 2026-10-17 | M4 105 收尾：從作品頁訂閱建的 Feed 只問作品那一種 | 使用者拍板 code-review 留的題。`services.rss._route_kinds`（`media_id` 有值只用得到作品那一種）進 `FeedView` / `FeedOut.route_kinds`（`gen:api`）；`set_feed_routes` 只檢查、只存用得到的那幾種，`_auto_bind` 不讀另一格，`awaiting_route` 只算用得到的；`subscribe_search` 另一格留空。前端 `unsetKinds`、`bindsNow`、「改 Route」的格子與 `complete` 照讀 `route_kinds`。測試：services、API、vitest 各一條（兩條電影 Route、訂閱一部劇集的 Feed 不標要選）。brief §19、plan §2.4 / §6、CHANGELOG、票的 Comments 同步 | 開新 session 做下一張票 |

### 這張票的決定與偏差

- 2026-10-17 M4 票 105：**Feed 說了 Route 時依據一律是 `feed_route`**，即使那一種只有一條（驗收要求）：`_chosen_route` 改成 Feed 那一條優先、再「只有一條」，推翻票 21 的「只有一條時不看 Feed」。`only_route` 只剩 Feed 那一格空著或停用時。
- 2026-10-17 M4 票 105：**`FeedOut` 多 `awaiting_route`（照種類數的 `route_ambiguous` 待綁定）**，票面只說「文案說明會當場綁上幾部」：畫面在按下去之前要有數字。確認區在還沒選時就說存下那一刻的數字（有 Route 的每一種都得選了才存得下）。
- 2026-10-17 M4 票 105：**從作品頁訂閱建的搜尋 Feed（`media_id` 有值）只看作品那一種的 Route**（使用者拍板，code-review Spec 軸留的題）：後端 `_route_kinds` 判斷、`FeedOut.route_kinds` 帶給畫面——另一格不標「要選 Route」、`PUT` 不要求（給了也存 `NULL`）、自動綁定不讀、建 Feed 時留空。Mikan 單一 feed 不預先綁定作品，兩種都用得到，另一格照 migration 的規則（只有一條時填）。
- 2026-10-17 M4 票 105：**給了停用的 Route 是 409 `route_disabled`**（與綁定同一個判斷），票面只列 `route_required` 與 `route_kind_mismatch`。
- 2026-10-17 M4 票 105：**`rss-backfill` 的 e2e 移到 `rss-legacy-feed` 情境**：加 Feed 必選 Route 之後，`rss` 情境裡認得出的那一部一輪詢就自動綁上，手動綁定（一鍵候選 → 補舊集）只剩舊 Feed 與認不出作品時會走；留一條 e2e 守它。
