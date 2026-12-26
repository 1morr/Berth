---
status: done
phase: 5
feature: RSS 訂閱
needs: [083, 084]
---
# 從 Media 頁訂閱

次要入口（brief §15）：在 Media 詳情頁選一個來源，建一條單一 feed，並**預先綁定這部作品**。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

次要入口（brief §15）：在 Media 詳情頁選一個來源，建一條單一 feed，並**預先綁定這部作品**。

- **Mikan**：選番組與字幕組 → 建 `/RSS/Bangumi?bangumiId=&subgroupid=` 的 Feed → 長出的 RSS Series 直接綁到這部作品與所選的 Route → 照票 12 補舊集（預設勾選）。番組怎麼找（Mikan 搜尋頁或使用者貼網址）在 shape 時決定，要先查 Mikan 有沒有可用的搜尋入口，查到的補進 brief §20。
- **Nyaa / acg.rip**：以這部作品的標題（與 `services/search.py` 同一份標題集合）組搜尋 feed 網址 → 建 Feed → 走票 11 的第一輪預覽。
- 已經有 RSS Series 綁在這部作品上時，詳情頁顯示它們（來源、字幕組、是否確認、最近一集），可以連到 `/rss`。
- 綁定走票 08 的同一個命令，凍結 `folder_name` 的規則相同。

## Done when

- [x] 從詳情頁訂閱一部 Mikan 作品 → Feed、RSS Series 已綁定、舊集已送單（整合測試）
- [x] 從詳情頁建 Nyaa 或 acg.rip 搜尋 feed → 出現第一輪預覽
- [x] 詳情頁列出已綁在這部作品上的 RSS Series
- [x] 只有 admin 看得到訂閱入口
- [x] playwright 實跑，1280 與 390，附結果
- [x] lint、type、test 綠燈

## References

- plan §7（Media 詳情）、§11.4；brief §13（Media 詳情的「RSS 訂閱」）、§15（「從 Media 頁訂閱」）

## Evidence

舊流程在 `dc409243`（2026-09-26）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

2026-09-26 實作。playwright 實跑 `rss-subscribe`（1280）與 `rss-subscribe-390`：詳情頁以原文標題搜 Mikan →
選番組 4009 → LoliHouse（370）→ 訂閱並補舊集，送出 12 集、列表多一列 `MIKAN · 喵萌奶茶屋&LoliHouse · 第一批待確認`；
再以英文標題建 acg.rip 搜尋 feed，第一輪就地預覽「會送出 30 · 綁定之後送 0」，選「只追之後的」；`/jobs` 12 筆。
兩種寬度各四張整頁截圖在 `web/test-results/rss-subscribe-*/`。

code-review（Standards / Spec）處理了：`subscribe_mikan` 就地綁定那一條的反向命令不是 `delete_feed`（改成不宣告單一
反向）；預先綁定漏了別的 Feed 先長出、還在待綁定的同鍵 Series（補測試與 `_waiting_series`）；完成那一句只給螢幕
閱讀器（改成看得見）；鎖住的字幕組說出綁在哪一部（作品 id）；README 的 project 數；brief 補「讀不到就拒絕」。

未處理（判斷題，留著）：
- `media/SubscribePanel.tsx` 的 `Options<T>` 與 `rss/WorkChoices.tsx` 的 `Choices` 同形；泛型化 `Choices` 要動 `/rss`
  兩處呼叫端，留到下一次再碰它時。
- 「資料夾名將定下來」那兩行是第三份（`SeriesBinder`、`OneshotSection`、這裡），同上。
- `_series_view` 每一列多兩個查詢（最近一筆 Item 與它的 Feed），`/rss` 的 Series 清單是 N+1；Series 數量是幾十個的量級。
- `subscribe_search` 依 `FeedKind` 分派到 adapter 是 `rss.py` 第三處 `match kind`。
- 預先綁定的 Feed 帶到**已經綁在別部作品上**的同鍵 Series 時不改綁：那是人或自動綁定做過的決定，Item 照它送。

## 舊流程的資料

- 舊編號：M3 票 19（`.scratch/m3/issues/19-subscribe-from-media.md`）
- 舊票的 Blocked by：11（三種來源）、12（Mikan 綁定時補舊集）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-26 | M3 19 從 Media 頁訂閱 | **詳情頁多一段「RSS 訂閱」（只有 admin）**：列出綁在這部作品上的 RSS Series（來源、字幕組、第一批、最近一集；`GET /rss/series?media=`，`SeriesOut` 多五欄）與就地展開的「新增訂閱」（`media/SubscribePanel.tsx`，`docs/specs/m3/subscribe-shape.md`）。**Mikan 由 Berth 代搜**（`services/bangumi.py`：`/Home/Search` 與番組頁左欄的字幕組，adapter `mikan.search_page` / `subgroups`，fixture 兩份）→ `rss.subscribe_mikan`：建單一 feed、當場長出那個 RSS Series 走 `bind_series`、整季照補舊集的規矩寫下送出；已在待綁定就地綁、讀不到就拒絕。**Nyaa / acg.rip** `rss.subscribe_search`：以標題建搜尋 feed 並當場讀一輪，Feed 記下作品、Route 與人（migration `f4b9d2e6a157`），長出的與別的 Feed 先長出還在待綁定的 Series 都預先綁上（`_prebind`），第一輪照樣預覽（`FirstRound` 就地重用）。新端點四支（plan §6）。e2e `rss-subscribe`（1280 / 390）。code-review 抓到反向命令宣告錯與預先綁定漏了既有的待綁定，已修；未處理的判斷題在票的 Comments。**票 19 done** | 開新 session；`/implement docs/tickets/093-m3-20-request-budget.md` |

### 這張票的決定與偏差

- 2026-09-26 M3 票 19：**Mikan 的番組由 Berth 代搜**（票面要 shape 時定，使用者拍板）：`/Home/Search` 英文、羅馬字、日文、繁中都搜得到（brief §20.12），搜尋框預填原文標題（Mikan 的番組名來自 bgm.tv）。
- 2026-09-26 M3 票 19：**Nyaa / acg.rip 的搜尋 feed 預先綁定它長出的每一個 RSS Series**（票面只說「建 Feed → 走第一輪預覽」，使用者拍板）：`rss_feeds` 多 `media_id` / `route_id` / `user_id`（migration `f4b9d2e6a157`）；綁不上（Route 之後停用）照一般的路去認作品。代價是搜到別部作品也會綁上，由第一輪預覽與 Series 第一批審核接住。
- 2026-09-26 M3 票 19：**Mikan 訂閱讀不到單一 feed 就當場拒絕**（`feed_unreachable`，什麼都不加）：與綁定時「讀不到不擋、下一輪補」不同——這裡人在場，而且 Series 的名字（`title_raw`）要從那一份讀。搜尋 feed 則照一般 Feed，讀不到記在 `last_error`。
- 2026-09-26 M3 票 19：**Mikan 的 RSS Series 已經在待綁定（聚合 feed 帶過）時就地綁它、不多開 Feed**：多開一條會讓同一集寫成兩個 Feed 的 Item。已經綁了是 `series_bound`，字幕組清單上那一組鎖住並說綁在哪。
- 2026-09-26 M3 票 19：**演練情境的 Mikan 搜尋頁是合成的**（只有結果那一格）：真的一頁上 MB；契約測試用的是錄下來的 `home-search.frieren.html`（裁掉 1000 筆發佈，README 有記）。
