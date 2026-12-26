---
status: done
phase: 5
feature: RSS 訂閱
needs: [080, 082]
---
# Mikan 補舊集 + 每日補漏

聚合 feed 只有最近的集數，所以中途訂閱的作品要靠這一票補齊舊集。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

聚合 feed 只有最近的集數，所以中途訂閱的作品要靠這一票補齊舊集。

- **綁定時補舊集**：Mikan 的 RSS Series 綁定當下，用它的單一 feed（`/RSS/Bangumi?bangumiId=&subgroupid=`）列出整季，**預設勾選補下載**（使用者 2026-09-24 拍板）。帳本已有、或已有 Job 的集數跳過。人工綁定時畫面讓人取消勾選；自動綁定（票 09）照預設全補。寫 `backfilled_at`。
- **每日補漏**：每天用同一個單一 feed 對每個已綁定的 Mikan RSS Series 補一次，接住 Berth 停機期間被聚合 feed 捲掉的集數。排程放哪、幾點跑照 §3.2 的形狀決定，寫進 plan。請求量先照固定節奏，預算在票 20 統一。

補下載與一般 RSS 送單走同一條路（排除、去重、`trigger = rss`），不另開一條。

## Done when

- [x] 綁定一部中途訂閱的作品 → 單一 feed 裡帳本沒有的集數全部送單、已有的跳過（整合測試，對應 M3 驗收第二條前半）
- [x] 人工綁定時取消勾選 → 不補
- [x] 模擬停機：聚合 feed 捲掉一集 → 每日補漏一輪之後那一集有 Job（整合測試）
- [x] 補下載的 item 照樣經過排除條件（合集不因為補舊集而被送）
- [x] plan §3.2 寫明每日補漏的排程
- [x] lint、type、test 綠燈

## References

- plan §2.4（`backfilled_at`）、§3.2（新迴圈或排程怎麼放）、§11.4；brief §15（「補舊集」）；`docs/research/rss-sources.md`（Mikan 單一 feed）

## Evidence

舊流程在 `e560a9d7`（2026-09-25）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-25 實作（`/implement`）。補下來的寫成 RSS Series 的 **home Feed**（最早帶到它、還在的 Mikan Feed）的 Item：`(feed_id, guid)` 去重、三層排除、`_submit_waiting` 全部沿用，沒有第二條送單的路。每日補漏在 `rss_poller` 輪到 home Feed 時做，每個 Series 以 `backfilled_at` 滾動一天（plan §3.2 寫了為什麼不用固定鐘點）。
- 取消勾選記在 RSS Series 的 `passed_before`（綁定那一刻），不是記在那幾筆 Item 上：code-review Spec 軸抓到 Item 跟著 Feed 刪掉、同一個 Series 換到另一個 Feed 補漏時會把略過的集數送出去（紅 → 綠三條：第二個 Feed、刪掉 Feed 後綁、解綁後勾著重綁）。因此初版的「取消勾選而讀不到單一 feed 就 502」刪掉。
- migration `e8a3d6c1f59b` 把既有已綁定的 Mikan Series 的 `passed_before` 補成 `created_at`：升級那一刻不替沒被問過的送出整季（Spec 軸 (b)）；`test_database.py` 守著（變異轉紅）。
- playwright：`rss-backfill` / `rss-backfill-390` 預設全補，綁定後 `/jobs` 12 筆、全部入庫；`rss`、`rss-exclusions` 走取消勾選那一條（原本的斷言不變）。390 寬勾選框、說明與確認鍵「綁定、送出 2 集並補舊集」都在、無溢出。
- code-review Standards 軸：CONTEXT.md 補「補舊集 / 每日補漏 / 單一 feed」並擴充 `passed` 定義（硬違規，已修）；讀單一 feed 的兩份失敗處理收成 `_backfill`；`_record` 的 `passed` 旗標拿掉；Mikan 判斷補上字幕組 id；migration 日期；前端 `mikan && backfill` 收成一個值。
- 沒處理、記下：
  - **`_record` 仍有 `known=` 一個模式參數**（Standards 判斷題）：拆成兩支會重複整段寫 Item 的程式，暫留。
  - **補漏的失敗與輪詢的失敗拼在同一個 `last_error` 字串**：畫面上只顯示原文，沒有讀者要分開；要分時（M4 通知）再拆欄。
  - **綁過的 Series 季末之後仍每天讀一次單一 feed**：請求量隨綁過的部數線性長，預算在票 20 統一。
  - **使用者自己把單一 feed 加成 Feed**：那個 Feed 走一般輪詢，`passed_before` 不作用在它身上（只作用在補舊集讀到的）；同一集在兩個 Feed 下各一筆，後到的是重複。

## 舊流程的資料

- 舊編號：M3 票 12（`.scratch/m3/issues/12-mikan-backfill.md`）
- 舊票的 Blocked by：08（綁定命令）、10（帳本已有的跳過）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-25 | M3 12 Mikan 補舊集 + 每日補漏 | **綁定 Mikan 的 RSS Series 時讀它的單一 feed 補齊舊集**（預設勾選；帳本已有、已有 Job 的由送單前的去重跳過，合集照樣被排除），補下來的寫成 home Feed（最早帶到它、還在的 Mikan Feed）的 Item，排除、去重、送單全部沿用；自動綁定照預設全補。**每日補漏**在 `rss_poller` 輪到 home Feed 時做，`backfilled_at` 滾動一天，讀不到記在 Feed 的 `last_error`、下一輪再試（plan §3.2）。取消勾選記在 Series 的 `passed_before`。`rss_series` 多兩欄（migration `e8a3d6c1f59b`，既有已綁定的補成 `created_at`）；`PUT /rss/series/{id}/binding` 多 `backfill`；`SeriesBinder` 多「同時補下載舊集」。code-review：Spec 軸抓到取消勾選的決定原本存在 Item 上、換 Feed 就失效（改成 `passed_before`，紅 → 綠三條，502 那條路刪掉），Standards 軸的 CONTEXT.md 硬違規已補；其餘記在票的 Comments。ruff / format / mypy（320 files）/ lint-imports（6 kept）綠，`pytest` **2736 passed**、`berth bench` 172 / 0；eslint / tsc / prettier 綠、vitest **862 passed**、`pnpm -C web e2e` rss / rss-exclusions / rss-backfill（各 1280 與 390）+ rss-preview **7 passed** | 開新 session：`/implement docs/tickets/085-m3-13-series-season-offset.md` |

### 這張票的決定與偏差

- 2026-09-25 M3 票 12：**補下來的 Item 掛在 RSS Series 的 home Feed 底下**（票面沒說放哪）：`rss_items.feed_id` 不能是空的，而掛在聚合 Feed 底下正好沿用 `(feed_id, guid)` 去重與 Feed 那一層排除條件；Feed 刪掉就是不再訂閱，補漏跟著停。
- 2026-09-25 M3 票 12：**每日補漏以每個 RSS Series 的 `backfilled_at` 滾動一天，不是固定鐘點**（票面「排程放哪、幾點跑照 §3.2 的形狀決定」）：同 `rss_poller` 的形狀，重試節奏就是 Feed 的間隔，請求分散在一天裡。plan §3.2 已寫。
- 2026-09-25 M3 票 12：**取消勾選記在 `rss_series.passed_before`**（plan §2.4 沒有這一欄）：記在 Item 上的話，Item 跟著 Feed 刪掉、換到另一個 Feed 補漏時會把略過的集數送出去（code review 抓到）。勾著重綁時略過的放回來送。
- 2026-09-25 M3 票 12：**升級時既有已綁定的 Mikan Series 不補整季**（`passed_before = created_at`）：它們沒被問過，與票 11 把既有 Feed 當成選過同一個取向；出現之後被捲掉的照樣補。
