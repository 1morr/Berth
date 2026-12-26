---
status: done
phase: 6
feature: RSS 訂閱
---
# 每個 Feed 可以設定輪詢間隔

使用者 2026-10-19 要在新增 Feed 時就能設間隔，之後也能改。資料庫早就是每個 Feed 一個 `interval_sec`（預設 900），`poll_due` 也照各自的間隔跑；缺的只有 API 和畫面，API 現在只回傳、不收。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

使用者 2026-10-19 要在新增 Feed 時就能設間隔，之後也能改。資料庫早就是每個 Feed 一個 `interval_sec`（預設 900），`poll_due` 也照各自的間隔跑；缺的只有 API 和畫面，API 現在只回傳、不收。

## 慣例

照 FreshRSS（[Refreshing feeds](https://freshrss.github.io/FreshRSS/en/users/09_refreshing_feeds.html)）：每個 Feed 可以設自己的間隔，而且有下限（單一 Feed 15 分鐘），理由是避免把來源站打到封 IP。FreshRSS 另有一個全域預設，這裡不做。

## 使用者拍板（2026-10-19）

- 每個 Feed 各自設，不做全域預設。
- 下拉選固定檔位，不開放自由輸入：15 分、30 分、1 小時、3 小時、6 小時、12 小時、24 小時，預設 15 分。

## Approach

1. **後端**：檔位定義在一處（例如 `models/rss.py` 旁邊的 tuple），`FeedIn` 收選填的 `interval_sec`，預設 900；新增 `PUT /feeds/{id}/interval`，形狀照票 105 的 `PUT /feeds/{id}/routes`。不在檔位裡的值回 422，拒絕理由照現有的 `RssRefusal` 慣例加一種。改間隔是 `services` 的命令函式，要標 `@command`（CLAUDE.md 架構規則）。
2. **生效時機**：照現有 `poll_due` 的算法，下一次 = `last_polled_at` + 新間隔，不立刻輪一次。
3. **從作品頁訂閱**建出來的 Mikan 單一 Feed 用預設 15 分鐘，之後在 RSS 頁可以改；訂閱區塊不加這一格。
4. **前端**：新增 Feed 的表單多一個「輪詢間隔」下拉；Feed 列上現在顯示「每 N 分鐘」的地方可以改，和改 Route 放在同一處。i18n 的 zh-Hant、en 並列。
5. **文件**：plan §3.2、§6 rss；CHANGELOG；progress.md session 紀錄。

## 不做

- 全域預設間隔、停用輪詢（0）、自由輸入分鐘數。

## Done when

- [x] 新增 Feed 可以帶檔位內的間隔；不帶是 900；檔位外的回 422（pytest）
- [x] `PUT /feeds/{id}/interval` 改了之後，`poll_due` 照新間隔判斷到期（pytest）
- [x] 新增表單與 Feed 列都能選間隔，存完畫面顯示新值（vitest，zh-Hant 與 en）
- [x] playwright 實跑新增與修改，附截圖（1280 與 390）
- [x] 全部檢查、pytest、vitest 綠；plan、CHANGELOG、progress.md 已更新

## References

- plan §3.2（`rss_poller`）、§6 rss；`berth/models/rss.py` 的 `interval_sec`；`berth/api/rss.py` 的 `FeedIn`、`PUT /feeds/{id}/routes`（票 105）；`web/src/rss/FeedSection.tsx`

## Evidence

舊流程在 `d26440d6`（2026-10-21）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 截圖：`109-feed-poll-interval/` 的 `add-form-{1280,390}.png`（新增表單選 1 小時）、`change-interval-{1280,390}.png`（Feed 列就地改成 24 小時）、`interval-saved-{1280,390}.png`（存下之後那一列說「每 24 小時」與結果句）。由 e2e `rss` 的 1280 與 390 兩個 project 拍下。
- code-review（開工 commit `82e436d`）已處理：Feed 列三個互斥的狀態句 state 改成一個 `RowNote` union；`FeedOut.interval_sec` 也帶檔位 `enum`，改間隔的編輯器不再有「不在檔位裡就預選 15 分鐘」的分支。
- code-review 未處理：前端 `DEFAULT_FEED_INTERVAL = 900` 與後端 `DEFAULT_INTERVAL_SEC` 沒有閘門鎖住（檔位有 `Record<FeedInterval, true>` 鎖著，預設值沒有）；要鎖得把預設值也放進 OpenAPI（例如 `FeedIn.interval_sec` 的 `default`），型別產生器不產出執行期的值，代價比它防的大，先記著。`services.rss` 轉手 `FEED_INTERVALS`、`DEFAULT_INTERVAL_SEC` 給 API 是 import-linter 的分層要求（api 不得 import models），不是多餘的中間層。偏差兩條記在 progress.md「偏差與決定」。

## 舊流程的資料

- 舊編號：M4 票 109（`.scratch/m4/issues/109-feed-poll-interval.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-19 | M4 109 每個 Feed 可以設定輪詢間隔 | **後端**：檔位 `models.rss.FEED_INTERVALS`（15、30 分，1、3、6、12、24 小時），經 `services.rss` 給 API；`add_feed(..., interval_sec=)` 與新命令 `set_feed_interval`（`@command(Effect.REVERSIBLE)`）檢查檔位，`RssRefusal.INTERVAL_UNSUPPORTED`（422）；`FeedIn.interval_sec` 選填預設 900、`PUT /rss/feeds/{id}/interval`，`FeedIn`／`FeedIntervalIn`／`FeedOut` 的 `interval_sec` 以 `WithJsonSchema` 帶 `enum`（`gen:api`）。生效照 `poll_due`，不當場輪。**前端**：`rss/feedInterval.ts`（`Record<FeedInterval, true>` 與後端 enum 互相鎖住、`intervalLabel` 整點說小時），新增表單「輪詢間隔」下拉，Feed 列「改輪詢間隔」就地展開、放在「改 Route」上面；列的狀態句改成一個 `RowNote` union（code-review）。e2e `rss` 加了新增選 1 小時、改成 24 小時；截圖在票目錄。文件：plan §2.4、§3.2、§6，brief §20 補 FreshRSS 來源，CHANGELOG、development.md 的 e2e 表 |

### 這張票的決定與偏差

- 2026-10-19 M4 票 109：**改間隔是獨立的就地展開「改輪詢間隔」，放在「改 Route」旁邊，沒有併進 Route 的確認區**（票面「顯示每 N 分鐘的地方可以改，和改 Route 放在同一處」）：Route 那一區要整組選齊才存得下、存下會當場綁定送單，舊 Feed 的 Route 還空著時併在一起就改不了間隔；「每 N」那一行維持文字，按鈕緊鄰。
- 2026-10-19 M4 票 109：**`PUT /rss/feeds/{id}/interval` 回 `FeedOut`，不是票 105 的 `{feed, bound, submitted}`**（票面「形狀照票 105」）：路徑、請求體、拒絕寫法照它；改間隔不綁定也不送單，那兩個數沒有意義，同 `PUT /rss/feeds/{id}/exclusions`。
