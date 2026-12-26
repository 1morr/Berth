---
status: done
phase: 6
feature: 搜尋與送單
---
# 刪除站點請求預算

拿掉「每站每小時 60 個請求」的共用預算，搜尋、輪詢與補漏不再互相擠掉（使用者 2026-10-19 拍板全刪）。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

使用者 2026-10-19 拍板全刪。

- 每站每小時 60 個的上限不是量出來的：brief §20 記載 Mikan、Nyaa、acg.rip 都找不到公開的限速或封鎖紀錄，60 是照用量推的（plan §3.2）。
- 實際擋到人的只有 Berth 自己：票 77 的紀錄是「使用者訂閱 MyBangumi 後 Mikan 一小時的額度被 RSS 用完」，被擋的是 Berth 自己的計數，不是站點。
- 搜尋經過 Prowlarr，而 Prowlarr 每個索引站本來就有可設定的 Query Limit。Berth 再管一層等於雙重限制，使用者看不到也調不了。
- 站點真的回 429 / 5xx 時，現有退路照樣接得住：Feed 與單集頁「讀不到、記 `last_error`、下一輪再試」，自動綁定的 `lookup_retry`（票 14）。

## Approach

1. **刪掉** `berth/adapters/budget.py`（`RequestBudget`、`BudgetedFetcher`、`BudgetExhaustedError`、`site_of` 若沒有別的消費點）、`BudgetUse`、`ServiceClientFactory.budget`，以及各處的 `take` / `take_each` / `ready_at` 呼叫。
2. **RSS**：`RssRefusal.BUDGET_EXHAUSTED` 與它的 429 刪掉。自動綁定的 `lookup_deferred` 理由刪掉，只剩 `lookup_retry` / `lookup_failed`。
3. **搜尋**：`budget_exhausted`、結果的 `skipped`、`retry_at` / `next_at`、只帶部分 `indexerIds` 的路徑刪掉，照舊整批問全部。`IndexerSearch.sites()` 如果只剩預算在用，連同測試一起刪（全域規則：消費點歸零的介面連同守它的測試一起刪）。
4. **健康頁**：`GET /health/budget`、`BudgetCard`、相關 i18n（zh-Hant、en）刪掉。
5. **資料 migration**：`rss_series.reasons_json` 裡還帶 `lookup_deferred` 的 Series，改成下一輪就到期的 `lookup_retry`，而且不算一次失敗。不處理的話它們永遠不會再被重認，會一直卡在待綁定。`lookup_retry` 的結構裝不下「不算一次失敗」的話，停下回報，不要自行拍板。
6. **閘門**：`tests/unit/test_feed_fetcher_gate.py`、`test_request_budget.py` 如果守的是「每個請求都經過預算」，就連同預算一起刪。commit body 要交代撤掉的閘門由誰接手；沒有接手的，照實寫「回到沒有閘門」。
7. **不動** `berth/adapters/rate.py`：那是 TMDB 的每秒令牌桶，和站點預算是兩回事。
8. **文件**：plan §3.2、§8.4 與 brief 裡請求預算的段落改寫，或註明已推翻；CONTEXT.md 刪「請求預算」條目；CHANGELOG `[Unreleased]` 的 Removed 寫明 `GET /health/budget` 與搜尋回應欄位的移除（對外 API 的破壞性變更，前端是唯一消費者）；progress.md「偏差與決定」記一行，推翻 M3 票 20 與 M4 票 77。

## 不做

- 每秒節流、站點層級的逐級退避：研究檔當初就沒做，現在也沒有 repro。

## Done when

- [x] `rg -i "budget|BudgetUse|lookup_deferred|budget_exhausted" berth web/src tests` 只剩 AI 月預算那類無關的命中（貼輸出）
- [x] 帶 `lookup_deferred` 的 Series 經 migration 後，下一輪輪詢會重認（pytest；alembic upgrade / downgrade 都跑過）
- [x] 搜尋不再跳過任何站，也不再回 `budget_exhausted`（pytest、vitest）
- [x] 健康頁不再出現請求預算卡（vitest；playwright 實跑截圖）
- [x] 全部檢查、pytest、vitest 綠；plan、brief、CONTEXT.md、CHANGELOG、progress.md 已更新

## References

- plan §3.2（`rss_poller` 那一段的「一個站一份請求預算」）、§8.4；brief §20.7、§20.13（三站沒有公開的限速紀錄）；`berth/adapters/budget.py`；progress.md 2026-10-09 票 77 那幾行

## Evidence

舊流程在 `d26440d6`（2026-10-21）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-19 實作（`35f5719` 與收尾 commit）。驗證：
  - `rg -i "budget|BudgetUse|lookup_deferred|budget_exhausted" berth web/src tests` 剩下的命中：migration
    `c1d7e4a9b302` 本身與它的兩組測試（`test_database.py`、`test_rss_auto_bind_retry.py::TestHeldBackByTheBudget`）、
    `test_search_api.py` 的反向斷言 `"budget" not in body`，以及無關的 `wizardCopy.test.ts` 的 `CARD_BUDGET`（卡片字數上限）
    和 TMDB fixture 的電影 `budget` 欄。
  - alembic：空資料庫 `upgrade head` → `downgrade -1`（`bec5947663f5`）→ `upgrade head`（`c1d7e4a9b302 (head)`）；
    資料轉換在 `test_series_held_back_by_the_budget_are_due_next_round` 升降都跑。下一輪重認：
    `TestHeldBackByTheBudget` 兩條（綁上；再失敗記成第 1 次）。
  - 搜尋：`test_gaps_in_twelve_seasons_are_asked_batch_by_batch` 斷言每個查詢 `indexer_ids == ()`；`test_search_api` 斷言
    回應沒有 `retry_at` / `skipped` / `next_at` / `budget`；vitest `搜尋問的是全部的站…`。
  - 健康頁：vitest `沒有請求預算那一張卡`；playwright 對 `healthy` 情境實跑 `/health`：標題 健康 / Jellyfin / qBittorrent /
    Prowlarr / 下載迴圈 / 媒體庫路徑，請求預算 region 0 個、沒有任何 `/health/budget` 請求（截圖留在 session scratchpad）。
  - `uv run pre-commit run --all-files` 全過；pytest 4057 passed（唯一失敗是 clone 沒有 `v*` tag 的
    `test_changelog_released`，抓 tag 後重跑通過）；vitest 107 檔 1994 passed。
- code-review 未處理的發現：
  - Spec：每個查詢都以 `ServiceError` 失敗時一律回 `unreachable`（認證錯是 `credential_rejected`），Prowlarr 在、但查詢全回
    5xx / 429 也會說「連不上」。舊的 `sites()` 預檢遇到同樣的錯也是 `unreachable`；連不上與 5xx 在 `adapters.http` 都是
    `ServiceUnavailableError`，要分開得拆例外類別，超出這張票。
  - Standards：commit type 用了 `refactor:`，但它拿掉了對外 API 欄位（CHANGELOG 已寫明）；已提交，不改寫歷史。
  - 判斷題（不改）：`services.rss._site_of` 與同檔 `kind_of` / `_default_name` 各自去 `www.`；`_attempt` 回三元組。

## 舊流程的資料

- 舊編號：M4 票 107（`.scratch/m4/issues/107-drop-request-budget.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-19 | M4 107 刪除站點請求預算 | 刪 `adapters/budget.py`（`RequestBudget`、`BudgetedFetcher`、`BudgetExhaustedError`）、`BudgetUse`、`ServiceClientFactory.budget`、`feed_fetcher`（命令模組直接 `factory.rss()`）；RSS 的 `budget_exhausted` 與 429、自動綁定的 `lookup_deferred`；搜尋的 `skipped`、`retry_at`、`batch.next_at`、`budget_exhausted`、只帶部分 `indexerIds` 的路徑、`IndexerSearch.sites()` / `SearchSite`；`GET /health/budget`、`BudgetCard`、`SkippedSites`、相關 i18n；演練情境 `budget`。`site_of` 只剩 `lookup_retry` 的 `site` 在用，搬成 `services.rss._site_of`。**migration `c1d7e4a9b302`**：`lookup_deferred` → 升版那一刻到期、`attempt` 0 的 `lookup_retry`；已在重認的留那一條、只把 `at` 提前（upgrade / downgrade 都測）。plan §3.2 / §6 / §8.4、brief §15 / §19 / §20.7 / §20.13、CONTEXT.md、DESIGN.md、development.md、CHANGELOG 已改。playwright 實跑 `healthy` 情境的 `/health`：標題只有 健康 / Jellyfin / qBittorrent / Prowlarr / 下載迴圈 / 媒體庫路徑，請求預算的 region 0 個、沒有打 `/health/budget`。驗證與 code-review 留下的發現見票的 Comments |

### 這張票的決定與偏差

- 2026-10-19 M4 票 107：**推翻 M3 票 20 與 M4 票 77，站點請求預算整個刪掉**（使用者 2026-10-19 拍板；plan §3.2「沒有站點請求預算」、brief §19 同日）。撤掉的閘門：`tests/unit/test_feed_fetcher_gate.py`（命令模組抓 RSS 必須經過記帳的 `feed_fetcher`）**回到沒有閘門**——它守的就是預算本身，沒有東西要守了；`test_request_budget.py` 兩份隨程式碼一起刪。
- 2026-10-19 M4 票 107：**migration 用 `attempt` 0 表示「不算一次失敗」**：`lookup_retry.attempt` 本來就是已算進上限的失敗次數（下一次失敗才記 1），裝得下，沒有停下回報。代價：升版到下一輪輪詢之間，待綁定那一列的理由會讀成「第 0 次重試」，下一輪就被重認的結果蓋掉。
- 2026-10-19 M4 票 107：**`sites()` 兼任「Prowlarr 整台問不動」的探測，刪掉之後改由查詢結果判**：票 37 拿掉 `capabilities()` 之後，`sites()` 是搜尋前唯一一個先打的請求，它丟 `ServiceError` 時搜尋回 `unreachable` / `credential_rejected`。票面只說「只剩預算在用就刪」；為了不多打一個請求又保住對外行為，改成**每一個查詢都以 `ServiceError` 失敗**時照舊回那兩種 `problem`，逾時不算（索引站在、背後的站慢，照舊是逐查詢的纜繩；`test_every_query_timing_out_is_said_on_the_cables_not_as_unreachable`）。
- 2026-10-19 M4 票 107：**演練情境 `budget` 一起刪**（`scripts/fake_setup_server.py`、`docs/development.md` 那一列）：它演的就是預算；七季分批的畫面 `test_gaps_in_twelve_seasons_are_asked_batch_by_batch` 照舊守著。
