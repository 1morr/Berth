---
status: done
phase: 6
feature: RSS 訂閱
---
# 簡化：四件已經分岔的小修（服務狀態一支端點、Route 歸屬一種量法、兩個逐字複本）

票 86 的審計找到這四條：同一件事有兩份，而且兩份已經給出不同答案，或者有一份沒人讀卻讓人以為有作用。使用者（2026-10-13）照協調者建議全部要改，S1 刪一支對外 GET 也已同意。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

票 86 的審計找到這四條：同一件事有兩份，而且兩份已經給出不同答案，或者有一份沒人讀卻讓人以為有作用。使用者（2026-10-13）照協調者建議全部要改，S1 刪一支對外 GET 也已同意。

## Approach

1. **S1**：留 `GET /health/detail`，刪 `GET /settings/services` 與前端的 `servicesQueryOptions`；設定頁改讀健康頁那一份快取。之後在健康頁按「重新檢查」，設定頁也看得到。`POST /settings/services/{kind}/test` 不動。
2. **S3**：`routes.owning_route` 改用路徑段數量「最深」；`claims._route_of` 改成呼叫它，找不到時照舊 raise。
3. **S5**：刪 `reconcile._categories`，改用 `qbittorrent.route_categories`。
4. **S6**：刪 `ParseContext.route_collection_type` 與所有寫入點（含 scripts），以及只為它存在的 import。

## Done when

- [x] S1：設定頁與健康頁共用一份查詢；有 vitest 守「健康頁重新檢查之後，設定頁讀到新的狀態」；`GET /settings/services` 已刪，門禁表與測試同步；`gen:api` 重跑
- [x] S3：補一條測試，守「不正規但較淺的 Route 對上較深的 Route 時選較深的」，做變異驗證（改回字串長度要紅）
- [x] S5、S6：沒有殘留的呼叫端
- [x] plan（`plan.md:391`、`plan.md:285`）、CHANGELOG（刪端點記在 Removed）同步
- [x] 全部檢查、pytest、vitest 綠；progress.md 已更新

## References

- `docs/research/simplification-audit-2026-10-13.md` 的 S1、S3、S5、S6（位置、建議、要改的測試都在裡面）；`CLAUDE.md`（架構規則）

## Evidence

舊流程在 `4d809cd2`（2026-10-13）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-13 實作：S6 連 `services.plan.parse_context` 的 `route` 參數一起拿掉（票面只寫 import，那個參數也只為這一格存在）；呼叫端各自仍用 route 做別的事。CHANGELOG 多記一條 S3 的 Fixed（歸屬行為使用者看得到）。S1 的 vitest 放在 `QbittorrentSettingsPage.test.tsx`：重測之後的重讀卡在半路，設定頁畫得出新結果只可能是同一份快取；變異（`HealthSection` 換一把 key）紅。S3 的測試在修之前紅（字串長度那一版）。
- 2026-10-13 code-review 未處理：(1) `claims._route_of` 呼叫 `owning_route(str(path), …)`，`Path` → `str` → `Path` 來回一趟——`owning_route` 收 `str` 是給帳本的字串用，不改簽章；(2) `_route_of` 只剩「查 + 找不到時 raise `UnclaimedError`」，有自己的職責，留著；(3) `TestOwningRoute` 是純函式測試卻寫成 `async def` 放在 integration：那個模組整個標 `pytestmark = asyncio`（同步的會被當成警告失敗），`owning_route` 的其他測試也都在那裡。

## 舊流程的資料

- 舊編號：M4 票 87（`.scratch/m4/issues/87-audit-diverged-backend-fixes.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-13 | M4 87 簡化：四件已經分岔的小修 | **S1**：刪 `GET /settings/services`，設定頁的健康卡與 `useServiceCheck` 改讀 `healthDetailQueryOptions`（`['health', 'detail']`），健康頁按「立即重測」之後設定頁就是新的；門禁表、`test_health_api` 改打留下來的兩支，四個前端測試檔的打樁改 `GET /api/health/detail`，新 vitest（重讀卡住時設定頁照樣是新結果，變異驗證紅）；`gen:api` 重跑。**S3**：`routes.owning_route` 照路徑段數取最深，`claims._route_of` 改呼叫它；新 `TestOwningRoute`（`…/tv/////////` 對 `…/tv/anime`，修前紅）。**S5**：`reconcile` 改用 `qbittorrent.route_categories`。**S6**：刪 `ParseContext.route_collection_type`、所有寫入點（含兩支 scripts）、`search.py` 的 `collection_type_for` import 與 `plan.parse_context` 的 `route` 參數。plan §4.3、§6、CHANGELOG（Removed、Fixed）同步。pre-commit 全綠、tsc 綠、`berth bench` 不變（auto_wrong 0），`pytest` **3856 passed**，`pnpm test` **1468 passed**。code review 兩軸無缺漏，三條判斷題改了（引用改票號、模組說明搬檔頭、測試歸到 `TestDetail`），其餘三條記在票的 Comments | 提醒使用者開新 session；下一張 M4 票 |

### 這張票的決定與偏差

- 2026-10-13 M4 票 87：**`plan.parse_context` 不再收 `route`**（票面只寫拿掉「只為 `route_collection_type` 存在的 import」）：欄位刪掉之後那個參數沒人讀，一併刪；`rss.library_copy` 仍用 route 算資料夾。
