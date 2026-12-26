---
status: done
phase: 5
feature: RSS 訂閱
needs: [083]
---
# 一次性 RSS 連結

貼上一條 RSS 網址 → 解析全部 item → 勾選 → 送單，**不建立 Feed**、不長 RSS Series（brief §15）。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

貼上一條 RSS 網址 → 解析全部 item → 勾選 → 送單，**不建立 Feed**、不長 RSS Series（brief §15）。

- 來源類型從網址認（Mikan / Nyaa / acg.rip），認不出的回清楚的錯誤；generic 不在這一票。
- 每一筆顯示解析結果（季集、tags、`release_kind`）與「帳本已經有了」。
- **合集在這裡可以手動送**：排除條件的預設只作用在自動下載，這裡只標示、不擋。
- 送單時要選作品與 Route，一次勾選的同一批共用。走一般的 `add_download`（`trigger = manual`、帶作品上下文），不是 RSS 的路。
- 放在 `/rss` 頁上的一個區塊，不另開頁。

## Done when

- [x] 貼 Mikan 單一 feed 的網址 → 列出整季 → 勾三集 → 三筆 Job（整合測試，用 fixture 當替身）
- [x] 合集可以勾選並送出
- [x] 不建任何 `rss_feeds` / `rss_series` 列
- [x] 網址認不出或抓不到時，說得出是哪一種失敗
- [x] playwright 實跑，1280 與 390，附結果
- [x] lint、type、test 綠燈

## 結果

- 整合測試 `tests/integration/test_rss_api.py::TestOneshot` 四條：單一 feed 12 筆 → 勾 01–03 走 `POST /jobs` → 三筆 `manual` Job，`/rss/feeds`、`/rss/series`、`/rss/items` 都是空的；合集 `release_kind = collection`、選了作品時 `S01 E01–E12`、全季，送得出去；選了作品與 Route 時第 3 集帶 `job_hash`、第 5 集帶 `known`（帳本另一個 hash 的同一個版本）；四種失敗各自的狀態碼與理由（`feed_unsupported` 422、`feed_unreachable` 502、`feed_not_rss` 502、`media_missing` / `route_missing` 422）。
- 前端 `RssPage.test.tsx` 五條（讀 → 選作品 → 勾三筆、照舊的先送，body 對得上；一筆被拒不擋下一筆；不是 RSS 時說原文；同一條網址讀不到之後再按會重讀；沒有 Feed 時也在）、`oneshotBatch.test.ts` 三條。送單順序與重讀兩條做過變異（拿掉就紅）。
- playwright `rss-oneshot` / `rss-oneshot-390`（`rss` 情境）：單一 feed 讀到 12 筆 → 選《與妳相戀到生命盡頭》、Route 選 Anime → 清單換成 `S01Exx` → 勾 01–03 → 「送出 3 筆；0 筆本來就在了；0 筆沒有送出。」→ Feed 段仍是空狀態、沒有 Feed Item 段 → `/jobs` 三筆；另一條：`example.com` 說「認不得這個網址」、讀不到的 nyaa 網址說「現在讀不到這個網址」、acg.rip 那一份 30 筆標出合集、合集勾得起來。截圖在 `web/test-results/rss-oneshot-*/`（1280 與 390 各一組）；code-review 修完之後連同 rss / rss-exclusions / rss-preview / rss-backfill 重跑 **8 passed**。

## References

- plan §6（`rss/oneshot`）、§11.4；brief §15（「一次性 RSS 連結」、合集那一句）

## Evidence

舊流程在 `faae4d32`（2026-09-26）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

code-review（Standards、Spec 兩軸）修了：同一條網址重按「讀取」不重讀（加測試）、換網址時讀取中勾得到上一個 feed 的項目、重讀失敗時整批清單與結果消失、oneshot 的 query key 掛在 `RSS_KEY` 底下（頁上每個動作都重打一次上游）、送出中作品與 Route 還能改、完成那一句說兩次；`wholeSeason` 改名 `freshSingles`（與後端 `whole_season` 意思不同）、`Batch` 元件改名 `Listing`（撞上 `ReleaseKind.BATCH`）。

沒處理的：

- `read_oneshot` 不檢查 Route 收不收得下這部作品、停用了沒有（`route_kind_mismatch` / `route_disabled`）：給錯 Route 時 `known` 在錯的資料夾比帳本；畫面的 `RoutePicker` 只列收得下的，送單時 `POST /jobs` 會擋。
- `OneshotSection.WorkPicker` 與 `SeriesBinder` 的搜尋區仍重複（防抖、`titleOf` / `aboutOf`、錯誤句子）；這一票只抽出 `Choices` 與 `preselect`。兩處的六個 prop（作品、詳情、Route 與各自的 setter）也可以包成一個 hook。
- `oneshot._item` 沒選作品時「單集的 `episode_end` 補成起始集」與 `search.estimate` 裡同一條規則各寫一次。
- 每一筆各打一次 `library_copy`（N+1）；feed 通常幾十筆，先不動。
- 檔名 `WorkChoices.tsx` 匯出的是 `Choices` 與 `Pickable`。
- 「勾選全部單集」鍵票面沒要求（Spec 軸記為小幅擴張）：一季十幾集逐一勾太累；它刻意不勾合集與已經有的。

## 舊流程的資料

- 舊編號：M3 票 18（`.scratch/m3/issues/18-rss-oneshot.md`）
- 舊票的 Blocked by：11（三種來源的 adapter 都在）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-26 | M3 18 一次性 RSS 連結 | **`/rss` 多一段「一次性 RSS 連結」**：讀是 `POST /rss/oneshot`（`services/oneshot.py`，只讀：不建 Feed、不長 RSS Series、不寫 Feed Item），每一筆帶送單要的 `url` / `info_hash` / `published_at`、`release_kind`、`tags`、季集（選了作品是 `search.estimate` 換算，沒選是發佈名寫的）、`job_hash` 與 `known`（作品與 Route 都選了才比帳本，`rss.library_copy`＝原本的 `_in_library` 拆出來）；失敗四種各有理由，新的 `feed_not_rss`。**送是前端逐筆走 `POST /jobs`**（`trigger = manual`，舊的先，一筆被拒不擋下一筆）。前端 `rss/OneshotSection.tsx`、純函式 `rss/oneshotBatch.ts`；`SeriesBinder` 的 `Choices` / `preselect` 抽成 `rss/WorkChoices.tsx`、`rss/preselect.ts` 共用；搜尋結果表的預估抽成 `search.estimate` 與前端 `estimate()` 共用。code-review 修了 6 條 bug 與 2 個命名，其餘記在票的 Comments。ruff / format / mypy（337 files）/ lint-imports（6 kept）綠，`pytest` **2876 passed**；eslint / tsc / prettier 綠、vitest **905 passed**、`pnpm -C web e2e` rss-oneshot（1280 與 390）+ rss / rss-exclusions / rss-preview / rss-backfill **8 passed** | 開新 session：`/implement docs/tickets/092-m3-19-subscribe-from-media.md` |

### 這張票的決定與偏差

- 2026-09-26 M3 票 18：**送單由前端逐筆走 `POST /jobs`，不另開批次端點**（票面「走一般的 `add_download`」）：勾的那幾筆與搜尋結果表的一列是同一種東西，多開一支送單只會讓兩邊的規則分岔；逐筆也讓每一列各自說結果。代價是關掉分頁會停在一半（沒送的還在 feed 上，重讀再勾）。
- 2026-09-26 M3 票 18：**抓到的不是 RSS 另立一個理由 `feed_not_rss`**（票面「說得出是哪一種失敗」）：與讀不到（`feed_unreachable`）的下一步不同——前者是貼了網頁的網址，後者等一下再試。
- 2026-09-26 M3 票 18：**排除條件完全不算，只標 `release_kind`**（票面「這裡只標示、不擋」）：全域的規則是為自動下載寫的，在手動勾選的清單上逐筆說「會被排除」只是雜訊；合集、區間、季包照樣有色塊。
- 2026-09-26 M3 票 18：**「帳本已經有了」只在選了作品與 Route 之後才有**：季集要照那部作品換算、比的是同一個資料夾；所以作品選單排在清單前面，沒選時季集是發佈名寫的那一個。
- 2026-09-26 M3 票 18：**沒有先跑 `/impeccable shape`**：這是既有頁面上的一段，照 `/rss` 的 shape 與既有元件（`Field`、`Choices`、`RoutePicker`、`STICKY_ACTION`、清單列的寫法）做；「勾選全部單集」是票面沒寫的加項（不勾合集與已經有的）。
