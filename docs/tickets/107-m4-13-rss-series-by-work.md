---
status: done
phase: 6
feature: RSS 訂閱
---
# RSS 頁以作品呈現 Series；完結的自動收起

- Series 那一列寫「自動綁定 · 入庫到 Anime · Mikan 3985 × 583」——後面是 Mikan 的番組 id × 字幕組 id，內部編號。
- 標題顯示的是**長出這個 Series 的那一筆 Item**（`rss_series.title_raw`），看起來像「最新的下載」，其實不是。
- 看不到這個 Series 下載了什麼；下方「最新的 Feed Item」看不出來自哪個 Feed、哪個 Series。
- 當季播完之後 Series 永遠留在清單上。
- Series 層有排除條件，使用者多半只想要 Feed 層的。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼（2026-09-26 使用者試跑）

- Series 那一列寫「自動綁定 · 入庫到 Anime · Mikan 3985 × 583」——後面是 Mikan 的番組 id × 字幕組 id，內部編號。
- 標題顯示的是**長出這個 Series 的那一筆 Item**（`rss_series.title_raw`），看起來像「最新的下載」，其實不是。
- 看不到這個 Series 下載了什麼；下方「最新的 Feed Item」看不出來自哪個 Feed、哪個 Series。
- 當季播完之後 Series 永遠留在清單上。
- Series 層有排除條件，使用者多半只想要 Feed 層的。

使用者拍板：**Series 保留**（它是「番組 × 字幕組 → 綁定、Route、季號與 offset、第一批」的記憶，拿掉就得每筆 Item 重認作品、
修正沒地方存；AutoBangumi 也是每個番組 × 字幕組一筆紀錄），**但以作品呈現、完結自動收起、Series 層排除收進進階**。

## Approach

1. Series 段以作品分組：作品名（Berth 的顯示語言）、字幕組名、來源（Mikan 的番組與字幕組**名稱**，連到 Mikan 的頁面）、
   Route、「已入庫 x / 下載中 y / 排除 z」、「最近 E12 · 3 天前」（最近一筆**發佈**的 Item，不是 `title_raw`）。
   第一批待確認照 m4/11 的一句話。
2. 每個 Series 展開看它所有的 Item：發佈名、集數、狀態（送出 / 排除 / 重複 / 等待）、對到的 Job。
3. 「最新的 Feed Item」每一列標出 Feed 與 Series（沒綁的寫待綁定）。
4. **已完結**：TMDB 標為完結而且對得到的集數都入庫了，或超過一段時間沒有新 Item（門檻寫進 plan §2.4，拆票時量試跑資料定），
   收進預設收起的「已完結」。紀錄不刪（去重與重新出現時的綁定都要它）；有新 Item 出現就回到清單。
5. Series 層的排除條件收進「進階」，Feed 層的放在明處。
6. Mikan 番組名與字幕組名的來源：已經抓過的番組頁（`_clues`）與 feed 本身帶的；沒有的就不顯示，不為了顯示多打 Mikan。

## Done when

- [x] 畫面上不再出現 Mikan 的數字 id（vitest 斷言 + playwright 文字結果）
- [x] 「最近」是最近發佈的那一筆（整合測試：Item 發佈順序與長出順序不同時）
- [x] 完結的規則寫成純函式、雙向測試；有新 Item 時回到清單（整合測試）
- [x] Series 展開的 Item 清單、Feed Item 的來源欄（vitest + playwright，1280 與 390）
- [x] brief §15、plan §2.4、§6 同步；`pnpm gen:api` 同一個 commit
- [x] lint、type、test、前端 e2e 綠燈——收尾時前端 e2e 33 條過 31（`rss-subscribe` 與 `rss-subscribe-390` 紅在 acg.rip 第一輪預覽，開工時的 `23ad00e` 上同樣紅）；票 13b 修好之後整套 33 條連跑三次都綠（見 `13b-rss-subscribe-e2e-preview.md` 的 Comments）

## References

- brief §15、§19 2026-09-26「RSS Series 保留、以作品呈現」那一列；plan §2.4（`rss_series`、`rss_items`）、§6 rss 群組、§7；`docs/specs/m3/rss-shape.md`；開工先 `/impeccable shape` RSS 頁的 Series 段與 Feed Item 段

## Evidence

舊流程在 `877c56c9`（2026-09-27）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-27 收尾：**`rss-subscribe`（1280 / 390）在開工前就紅**：作品頁建 acg.rip 搜尋 feed 之後，第一輪預覽的
  `GET /rss/feeds/{id}/preview` 5 秒內沒回（trace 裡 status -1），「只追之後的」沒出現。把這一票的改動 stash 掉在
  `23ad00e` 上重跑，紅在同一步；票 12 的 session 紀錄那時是綠的（只記了 `rss-preview-390` 的 flake）。沒有在這一票修：
  需要另外的重現與原因，建議開一張票。
- code-review（Standards / Spec）處理掉的：DESIGN.md 的 `BoundRow` 一節改寫成 `SeriesSection`；字幕組名一份規則
  （`groupName`，第一批那一句也用它）；`workTitle`、`SeriesRules` 不再各寫一份；「下載中」改成 `/jobs` 的「在路上」
  （同一份 `FILTER_STATES`，停在審核的不再說成下載中）；TMDB 完結那條路多「最近一筆發佈滿 7 天」，被排除或重複的
  新一筆也把它帶回清單；番組名也讀單一 feed 的 channel 標題（票面「feed 本身帶的」），訂閱請求不再帶番組名；
  「先寫名字再問 TMDB」補了寫鎖閘門，閘門順帶抓到自動綁定握著寫交易問 TMDB（快取寫了不 commit），一起修了。
- code-review 沒處理、留著的：
  - Feed 段的網址照舊印（使用者貼的設定值，shape §4「不碰 Feed 段」）；從作品頁訂閱建的單一 feed 網址帶著
    `bangumiId=…&subgroupid=…`。要連它也藏的話另開。
  - `latest_episode` 與 Item 的集數是發佈名讀的，不套 Series 的 offset：split-cour 的第二輪會說 E25 而不是 E12。
  - 安靜門檻看所有 Item（排除的也算），列上的「最近」不算排除的：前者問「這部還在出嗎」，後者問「下到哪了」。
  - `_clues` 回 `(SeriesClues, 字幕組名)`，兩支實驗腳本跟著改了呼叫；`subscribe_mikan` 就地綁定那一條在綁定之後
    再讀一次 Series 組 view（名字在綁定之後才寫）。

## 舊流程的資料

- 舊編號：M4 票 13（`.scratch/m4/issues/13-rss-series-by-work.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-27 | M4 13 RSS 頁以作品呈現 Series；完結的自動收起 | **綁好的 Series 作品一塊、字幕組一列**（shape 先問使用者三題，`docs/specs/m4/rss-series-shape.md`：作品一塊、完結門檻 30 天、「已完結」在段尾預設收起）：列上說 Mikan 的番組名 × 字幕組名（連番組頁，數字 id 只在 `href`）、已入庫 / 在路上 / 排除（`_tally`，「在路上」與 `/jobs` 同一份 `FILTER_STATES`）、最近**發佈**的那一集（`latest_episode`）；展開才讀 `GET /rss/series/{id}/items`，Series 層排除條件、季號 / offset、解除綁定收在「進階」。「最近的 Feed Item」多一行來自哪個 Feed、屬於誰（前端用已有的兩份清單對）。名字：`rss_series.mikan_bangumi_name` / `mikan_subgroup_name`（migration `d5c8e2a7f391`），來自自動綁定讀的番組頁（`_clues` 多回字幕組名，記完先 commit 再問 TMDB）、單一 feed 的 channel 標題（`mikan.parse_single_feed`，補舊集與補漏時補上）與作品頁訂閱送來的 `subgroup_name`。**完結**是純函式 `parser.series_finished`、不存欄位：TMDB `status` 是 `Ended` / `Canceled`（快照多 `ended`，brief §20.3 補來源）且入庫過的那幾季都在帳本、沒有在等或在路上、最近一筆滿 7 天，或 30 天沒有新的一筆。code-review 兩軸的處理與留下的記在票 Comments；**`test_write_discipline` 新閘門抓到自動綁定握著寫交易問 TMDB**（快取寫了不 commit），`_candidates` 每問完一次 commit。驗證：ruff、ruff format（532 files）、mypy（365 files）、import-linter（6 kept）綠；pytest 3191 passed；eslint / prettier / tsc 綠，vitest 978；前端 e2e 33 條過 31——`rss-subscribe`（1280 / 390）紅在 acg.rip 第一輪預覽，`23ad00e` 上同樣紅（stash 對照），另開票——**票 13b 修好後補勾**：整套 33 條連跑三次都綠 |

### 這張票的決定與偏差

- 2026-09-27 M4 票 13：**TMDB 完結那條路多「最近一筆發佈滿 7 天」**（code-review，票面只寫「TMDB 完結而且對得到的集數都入庫」）：票面另一句「有新 Item 出現就回到清單」只靠「沒有在等或在路上」做不到——被排除或重複的新一筆（v2）不會讓它回來。`SETTLED_AFTER` 一週，照每週一集的節奏。
- 2026-09-27 M4 票 13：**件數說「在路上」不說「下載中」**（票面寫「下載中 y」）：數的是 `/jobs` 預設那一組的狀態，停在審核、失敗的也在裡面，叫下載中會把第一批停在審核的集數說錯。
- 2026-09-27 M4 票 13 收尾時修的（不在票面）：**自動綁定握著寫交易問 TMDB**。`search_media` / `read_snapshot_checked` 寫快取不 commit，下一個搜尋詞與每一部候選的詳情都在寫交易裡打 TMDB——M4 票 01 那一型。重現與閘門：`tests/integration/test_write_discipline.py::test_auto_binding_asks_tmdb_after_the_names_are_written`（拿掉記名字那一步的 commit 會紅）。
- 2026-09-27 M4 票 13：**前端 e2e `rss-subscribe` 在票 13 開工前就紅**（acg.rip 搜尋 feed 的第一輪預覽 5 秒內沒回）：沒有在這一票修，待另開票。票 13b 查明是產品的問題（預覽對同一個發佈名反覆跑 guessit），`parse_release` 加快取後修好。
