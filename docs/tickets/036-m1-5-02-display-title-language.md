---
status: done
phase: 3
feature: 作品頁
---
# 顯示用標題與簡介跟著 UI 語言

M1 為止畫面一律顯示 TMDB `zh-TW` 那一輪的標題與簡介，EN 介面上海報牆、詳情頁 h1 與簡介全是中文（票 15的 critique）。2026-09-17 決定改成跟著 UI 語言走：`zh-Hant` 顯示 `zh-TW` 那一輪，`en` 顯示 `en-US` 那一輪。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

M1 為止畫面一律顯示 TMDB `zh-TW` 那一輪的標題與簡介，EN 介面上海報牆、詳情頁 h1 與簡介全是中文（票 15
的 critique）。2026-09-17 決定改成跟著 UI 語言走：`zh-Hant` 顯示 `zh-TW` 那一輪，`en` 顯示 `en-US` 那一輪。

現況的三個缺口：後端不知道使用者的 UI 語言（語言只存在前端）；`en-US` 那一輪的簡介沒有存下來；下載列
一律顯示英文標題，不論介面語言。

範圍是**作品的標題與簡介**。檔名、資料夾名與季名比對用的字串不跟 UI 走（brief §7.5）；集名仍只抓
`en-US`（plan §8.3，集名會進檔名），不在本票。媒體庫牆上已在 Jellyfin 裡的作品顯示 Jellyfin 的名稱，
那是票 03 的事；本票只管 TMDB 來的標題。

## Done when

- [x] EN 介面：探索牆、搜尋結果牆、Media 詳情（h1 與簡介）、下載列、現有媒體庫牆的卡片顯示 `en-US` 那一輪的
      標題與簡介；zh-Hant 介面維持 `zh-TW` 那一輪
- [x] 某一輪缺翻譯時的後備有測試釘住（沿用現有的後備規則，不另發明）
- [x] 在頁面上切換語言，標題與簡介跟著換，不必重新整理
- [x] 既有的快取與快照（`tmdb_cache`、Media 快照）在格式改變之後不會讓畫面壞掉或顯示空標題（有測試）
- [x] 檔名與資料夾名不受影響：命名與凍結資料夾名的既有測試不改期望值照樣綠
- [x] playwright 實跑：EN 與 zh-Hant 各看探索牆、一部劇集與一部電影的 Media 詳情、下載列，附文字結果
- [x] lint / type / test 全綠並貼指令輸出

## References

- brief §7.5、§19（「顯示用標題的語言」那一列）；plan §8.3（TMDB 的三輪與快取）、§11.2b；`PRODUCT.md`

## Evidence

舊流程在 `f6e35ffc`（2026-09-17）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- code-review（Standards）記下沒改的：`JobOut.media_title` 改了語意但沒改名（與 `title` / `title_en` 同一個慣例，
  CHANGELOG 已記）；`MediaTile` 與 `InventoryTile` 挑標題的寫法一樣、`services/jobs` 的 `media.snapshot().title`
  與 `services/inventory` 的 `snapshot.title or media.title_en` 寫法不同但結果相同——媒體庫牆由票 03 換掉，到時再
  看要不要收；`title` / `title_en` 成對欄位出現在九個型別裡（`title_en` 同時是檔名用的標題，包成一個「語言文字」
  型別不乾淨）；`FakeTmdbClient` 的 `translations` 與 `overview_translations` 總是一起出現。
- 媒體庫牆（票 13 那一面）的排序仍照 `zh-TW` 標題，EN 介面上看起來不是字母序；牆的排序在票 03 改由 Jellyfin 提供。
- **海報仍取 `zh-TW` 那一輪**：TMDB 的海報分語言，playwright 實跑時 Moana 在 EN 介面是「海洋奇緣」的中文海報。
  票面範圍只有標題與簡介，沒改；要不要開票由使用者決定（progress.md 的發現）。
- `services/media._fetch` 的 `display.title or base.title` 在正式環境走不到：adapter 已把空標題換成原文，而 TMDB
  未翻譯時回英文（brief §20.3）。它是既有的防禦，沒有測試守、也沒刪。

## 舊流程的資料

- 舊編號：M1.5 票 02（`.scratch/m1.5/issues/02-display-title-language.md`）
- 舊票的 Blocked by：無 —— 可立即開工
（英文是一等公民）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-17 | M1.5 02 顯示用標題跟著 UI 語言 | **API 兩輪都送、前端照 `i18n.language` 挑**（`web/src/i18n/tmdbText.ts`）：探索牆、搜尋結果、Media 詳情的 h1 與簡介、下載列、媒體庫牆在 EN 介面顯示 `en-US` 那一輪，切換語言當場換、不重抓。快照多 `overview_en`（舊快照讀出來是空字串），`JobOut` 的 `media_title` 改為 `zh-TW` 那一輪並多 `media_title_en`。後備都有測試與變異證明：`zh-TW` 缺簡介落回英文、英文缺簡介不借中文、英文 `name` 空落回原文（adapter 契約）；M1 形狀的舊快照與舊快取各一條。命名與凍結資料夾名的測試沒動。code-review 兩軸：修掉 `tmdbText` 用不到的泛型與比程式說得多的註解，補搜尋結果牆與 adapter 空標題兩條測試，標題後備那條改照 brief §20.3 的實測；其餘記在票的 Comments。playwright 對 `--scenario inventory`（真的 TMDB）實跑 EN / zh-Hant 的探索牆、SPY×FAMILY 與 Moana 詳情、下載列、媒體庫牆，切換時 0 個 API 請求。**發現（沒修）：EN 介面的海報仍是 `zh-TW` 那一輪的**。1348 個後端 + 329 個前端測試綠燈 | 問使用者海報語言要不要開票；`/implement docs/tickets/037-m1-5-03-jellyfin-library-wall.md`（新 session） |

### 這張票的決定與偏差

- 2026-09-17 M1.5 票 02：**API 兩種語言都送，前端照 UI 語言挑**，後端不知道 UI 語言（票面列的缺口「後端不知道使用者的 UI 語言」因此不必補）。另一條路是 `Accept-Language` 由後端挑：每個 query key 都要帶語言、換語言要重抓、`tmdb_cache` 與 SSE 推送都得分語言。形狀沿用專案自己從票 03 起的 `title` / `title_en` 成對欄位，沒有另外去看外部產品的做法。plan §8.3 已改。
- 2026-09-17 M1.5 票 02：**`JobOut.media_title` 從英文標題改成 `zh-TW` 那一輪**（缺就是英文），另加 `media_title_en`，與 `title` / `title_en` 同一個慣例。內部 API，不留相容層，CHANGELOG 已記。
- 2026-09-17 M1.5 票 02：**英文那一輪沒有簡介時，EN 介面就不印簡介，不借中文**。票面要「沿用現有的後備規則，不另發明」，而既有規則只有「`zh-TW` 缺 → 英文」這一個方向。
- 2026-09-17 M1.5 票 02：**舊快照不為 `overview_en` 重抓**。M1.5 之前的快照讀出來是空字串，等至多 24 小時後的刷新（或按「立即重新整理」）補上；沒有 migration，也不在 `_fresh` 裡加「缺這一欄就當過期」的相容分支。
- 2026-09-17 M1.5 票 02 發現（沒修）：**EN 介面的海報仍取 `zh-TW` 那一輪**。TMDB 的海報分語言，playwright 實跑時 Moana 在 EN 介面是「海洋奇緣」的中文海報，與 `services/discover._card` 自己寫的「中文標題配英文海報是兩個來源拼出來的東西」是同一個問題反過來。票面範圍只有標題與簡介；要換得讓卡片與快照都帶兩輪海報，要不要開票待使用者決定。
