---
status: done
phase: 6
feature: 開發基礎
---
# 簡化：刪掉前端沒讀的 API 回應欄位

票 86 審計逐欄搜過 `web/src` 與 `web/e2e`，下面這些回應欄位一個讀取點都沒有。留著會讓人以為有人在用，改的時候還得顧著它們。使用者（2026-10-13）照協調者建議：刪掉清單上的欄位，留兩組。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

票 86 審計逐欄搜過 `web/src` 與 `web/e2e`，下面這些回應欄位一個讀取點都沒有。留著會讓人以為有人在用，改的時候還得顧著它們。使用者（2026-10-13）照協調者建議：刪掉清單上的欄位，留兩組。

## Approach

- **刪**（只從 `*Out` 拿掉；services 的欄位與資料庫不動）：
  - `DeletionEstimateOut.link_bytes`、`source_bytes`
  - `JobOut.route_slug`、`trigger_ref`、`user_id`、`completed_at`、`imported_at`
  - `BudgetOut.window_seconds`、`SiteBudgetOut.frees_at`、`DeferralOut.since`
  - `ItemOut.seen_at`、`BangumiOut.premiere`、`UnmatchedRowOut.file_kind`
- **留**：
  - `JobOut.content_path`：真實服務的 e2e 靠它找檔案。
  - `PlanOut.engine`、`engine_version`：M5「AI 提案還是規則提案」會用到。在 plan 的 API 段寫一句為什麼留。
- 刪欄位之後，services 端如果有只為了這些欄位而算的東西，一併拿掉；有別的讀者的留著。

## Done when

- [x] 上列欄位已從回應拿掉；`gen:api` 重跑；後端斷言與前端 fixture 跟著改（審計列了位置）
- [x] 留下的兩組在 plan 寫明理由
- [x] plan 的 API 段（`GET /health/budget` 的「放得下的時刻」、番組的 `premiere`）同步；CHANGELOG 記在 Removed（對外 API 回應形狀變了）
- [x] 全部檢查、pytest、vitest、前端 e2e 綠；progress.md 已更新

## References

- `docs/research/simplification-audit-2026-10-13.md` 的 S32；`docs/plan.md` 的 API 段（`plan.md:402`、`plan.md:404`）

## Evidence

舊流程在 `06fe6981`（2026-10-13）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-13 收尾 code-review（Standards、Spec 兩軸）唯一的發現是 plan 的 review 列還寫著 `file_kind`，已改。未處理的兩條（都不是這張票造成的）：
  - `adapters/budget.SiteUsage` 的 `limit`、`window` 沒有讀者（`window_seconds` 讀的是 `BudgetView.window`，已刪）。
  - `deletion.estimate_deletion` 拿掉兩個位元組數之後，`_measure(placed)`、`_measure(paths.sources)` 只剩 `.found` 有人讀，每個檔案仍 `stat` 兩次。

## 舊流程的資料

- 舊編號：M4 票 94（`.scratch/m4/issues/94-drop-unread-api-fields.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-13 | M4 94 簡化：刪掉前端沒讀的 API 回應欄位 | 十三欄從 `*Out` 拿掉：`JobOut` 的 `trigger_ref`、`route_slug`、`user_id`、`completed_at`、`imported_at`，`DeletionEstimateOut` 的 `link_bytes`、`source_bytes`，`BudgetOut.window_seconds`、`SiteBudgetOut.frees_at`、`DeferralOut.since`，`ItemOut.seen_at`、`BangumiOut.premiere`、`UnmatchedRowOut.file_kind`；services 端唯一讀者是這些欄位的一併刪（`JobView` 五欄、`DeletionEstimate` 兩欄、`BudgetView.window`、`SiteUsage.frees_at`、`BangumiView.premiere`、`UnmatchedRow.file_kind`），`Deferral.since`（`_still_waiting`）與 `MikanBangumi.premiere`（自動綁定）有別的讀者留著；資料庫不動。留 `content_path` 與 `PlanOut.engine` / `engine_version`，plan 的 plans 列寫明理由；plan 的 review、rss、health 三列同步，CHANGELOG Removed。`gen:api`；後端五個測試檔、前端九個測試檔的斷言與打樁跟著改（`test_jobs` 改從資料庫讀送單者）。pre-commit 全綠、pytest 3862 passed、vitest 1503 passed、前端 e2e 35 passed。code-review 兩軸只抓到 plan review 列殘留 `file_kind`（已改），兩條既有的死碼記在票的 Comments |

### 這張票的決定與偏差

- 2026-10-13 M4 票 94：**services 端只為被刪欄位存在的 dataclass 欄位也刪**（票面「services 的欄位與資料庫不動」與下一條「只為了這些欄位而算的東西一併拿掉」並列）：照後者讀，前者指資料庫 model 不動；判準是除了被刪的 `*Out` 之外還有沒有產品程式碼讀它，只有測試讀的改測底下的事實（送單者改讀 `jobs.user_id`）。
