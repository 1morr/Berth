---
status: done
phase: 5
feature: RSS 訂閱
needs: [082]
---
# Nyaa 與 acg.rip adapter + 新 Feed 第一輪預覽

**兩個 adapter**：照票 07 的 fixture，Nyaa（搜尋 feed、使用者 feed）與 acg.rip（搜尋 feed）各一個 mapper，輸出同一種 Feed Item。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

**兩個 adapter**：照票 07 的 fixture，Nyaa（搜尋 feed、使用者 feed）與 acg.rip（搜尋 feed）各一個 mapper，輸出同一種 Feed Item。

**非 Mikan 的 RSS Series 鍵**：標題骨幹 + 字幕組（AutoBangumi 的做法，brief §15）。骨幹 = 去掉字幕組、集號、tags 之後的標題；正規化規則沿用解析器現有的，不另寫一份。同一部作品的兩個字幕組是兩個 RSS Series。自動綁定走票 09 的同一條路；這些來源沒有番組頁，所以候選只從標題來。

**新 Feed 的第一輪預覽**（brief §15）：搜尋類 feed 第一輪就帶著歷史，所以第一輪不直接下載，而是列成預覽，使用者選「全部下載」或「只追之後的」。選完之後寫 `primed_at`。預覽裡要看得到排除與重複（票 10）。Mikan 聚合 feed 沒有這個問題（只有最近的集數），是否也要預覽在 shape 時決定並寫進 plan。

## Done when

- [x] 兩個 adapter 各有契約測試（fixture → Feed Item 欄位）
- [x] 標題骨幹：同一部作品不同集數得到同一個鍵、不同字幕組得到不同鍵（單元測試，含 fixture 裡的真實標題）
- [x] 新增搜尋 feed → 第一輪不送單、出現預覽 → 「只追之後的」之後舊的不送、新的送；「全部下載」之後全送（整合測試，雙向）
- [x] acg.rip 搜尋 feed 裡的合集在預覽裡顯示為被排除（對應 M3 驗收「合集被排除」）
- [x] playwright 實跑預覽，1280 與 390，附結果
- [x] lint、type、test 綠燈

## References

- plan §2.4（`primed_at`、`rss_series.key`）、§8.5、§11.4；brief §15（「Feed」「RSS Series」「補舊集」最後一句）；`docs/research/rss-sources.md`

## Evidence

舊流程在 `517e9413`（2026-09-25）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-25 實作（`/implement`）。shape 在 `docs/specs/m3/preview-shape.md`（三題照建議拍板：頁首獨立一段、摘要 + 依結果分組、Mikan 不走預覽）。
- playwright `rss-preview` / `rss-preview-390` 通過：新 acg.rip feed（《上伊那牡丹》30 筆）→ 立即輪詢 → 頁首「會送出 0 · 綁定之後送 22 · 排除 8 · 重複 0」→ 打開「排除」看到 8 筆合集（`[01-12 合集]`、`[第01-12話]`、`[Vol.1]` 等，每筆「不是單集…」）→「只追之後的」→ 那一塊消失、Feed Item 清單 22 筆「略過」、8 筆「已排除」。截圖在 `web/test-results/rss-preview-*/{1-preview,2-excluded,3-passed}.png`。實跑改了一處：兩顆動作鍵原本在 22 筆清單之後，390 寬要捲好幾屏，搬到摘要下面（shape §3 已補）。
- 實跑抓到解析器漏認三種季包（`[Vol.1]`、`(Season 01) … (Batch)`、`S01 (Batch)`，研究檔 §6 列為要認得的寫法）：`release_kind` 對自己一格括號的 `(Batch)` / `[Vol.N]` 回 `batch`，紅 → 綠；`berth bench` 172 / 0 不變。
- code-review 修了：`prime_feed` 條件式寫 `primed_at`（兩個分頁同時選時後到的是 409，紅 → 綠）、還沒讀過的 Feed 不收「全部下載」（409 `feed_unread`，紅 → 綠）、`prime_feed` 改標 `irreversible`、`skeleton` 在組名後還有一格 tag 時退化（`[Group] [Other] Title - 01`，紅 → 綠）、`enclosure` 抽到 `feed.py`、`Group` 的 prop 改名 `folds`、`approx_bytes` 的測試搬到 `test_rss_feed.py`。
- 沒處理、記下：
  - **`prime_feed(later)` 裡的輪詢與背景 poller 同時寫同一批 guid** 會撞 `(feed_id, guid)` unique，冒成 500（「立即輪詢」本來就有同一個窗口）；重按一次就好。要修的話是 `_record` 用 `INSERT … ON CONFLICT DO NOTHING`。
  - **預覽沒有叫 `_sent_before`**：刪掉 Feed 再加回來時，同一個 RSS Series 自己送過的在預覽裡是「重複：同一個 torrent 已經送過」，真的送單時認回成已送單——兩者都不會重下，只是說法不同。acg.rip 不報 hash，那時已送過的會列在「會送出」，送單時由 `add_download` 認出是同一個 Job。
  - **「全部下載」不重讀 feed**：預覽到按下確認之間 poller 新寫入的幾筆也會一起送；確認區的數字可能少算。方向（多送近期的集數）可以接受。
  - **讀不出組名的發佈鍵尾是空的**：兩個都沒有組名的上傳者、同一部作品會併進同一個 Series。實測 fixture 裡沒有這種（guessit 讀得出結尾的 `-VARYG`、`-Tsundere-Raws`）。
  - **切集號的 `_TITLE_END` 是新寫的一份**：解析器既有的規則回的是集號的值，這裡要的是標題在哪裡結束；組名、播出檔期與正規化（`undecorate`、`normalize_cjk`、`normalize_title`）都重用解析器的。
  - **來源分支散在五處**（`_parse`、`_series_key`、`_NO_PREVIEW`、`_series` 的 `mikan:` 前綴、`_clues` 的番組 id）：加第四站（dmhy、generic）時一起收成一張表。
  - **`rss_items.torrent_url` 有時存 magnet**（Nyaa 的 `&m`）：`add_download` 兩種都收，欄位名沒改。
  - **「只追之後的」之後，只有擋下與略過的 Item 的 RSS Series 仍在待綁定、寫「留著 0 集」**（票 10 起的行為，搜尋 feed 讓它更常見）：它們之後的新集數仍要綁定才送，所以留著；要不要收起來留給 M3 收尾的 critique。
  - 前端 `Group` 的每一列與「最近的 Feed Item」那一列形狀相近，沒有抽共用元件。

## 舊流程的資料

- 舊編號：M3 票 11（`.scratch/m3/issues/11-nyaa-acgrip-preview.md`）
- 舊票的 Blocked by：10（預覽要畫得出排除與重複）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-25 | M3 11 Nyaa 與 acg.rip adapter + 新 Feed 第一輪預覽 | **兩站的 Feed 進來了**：`adapters/rss/{nyaa,acgrip}.py`（fixture 契約測試；三站共用 `feed.entries`、`enclosure`、`approx_bytes`），`FeedItem` 多 `magnet` 與 `size`。**非 Mikan 的 RSS Series 鍵** `title:<骨幹>:<字幕組>`（`parser.binding.title_key`；骨幹取羅馬字那一個名字，同組简日、繁日是同一個 Series；四份真實 feed 每個組名一個鍵）；沒有番組頁，自動綁定只列候選、理由 `no_show_page`。**第一輪預覽**：`rss_feeds.primed_at`、`rss_items.size`、新狀態 `passed`（migration `c3e9a7f1b204`，既有 Feed 算選過）；`_submit_waiting` 只送選過的 Feed；`GET /rss/feeds/{id}/preview`、`POST /rss/feeds/{id}/prime`（`later` 當場重讀 feed，讀不到 502；條件式寫入，另一分頁先選 409；沒讀過的不收 `all`；標 `irreversible`）。**先 `/impeccable shape`**（`docs/specs/m3/preview-shape.md`，三題照建議拍板）再做頁首的「等你決定」段。解析器：`(Batch)` / `[Vol.N]` 是 `batch`（研究檔 §6 的三種季包原本漏認）。code-review 修了 7 條、9 條記在票的 Comments。ruff / format / mypy（318 files）/ lint-imports（6 kept）綠，`pytest` **2722 passed**（第一次全量有 3 個與本票無關的檔在 setup 報錯，單跑與重跑都過）、`berth bench` 172 / 0；tsc / eslint / prettier 綠、vitest **860 passed**、`pnpm -C web e2e --project rss-preview --project rss-preview-390 --project rss --project rss-exclusions` 4 passed | 開新 session：`/implement docs/tickets/084-m3-12-mikan-backfill.md` |

### 這張票的決定與偏差

- 2026-09-25 M3 票 11：**Mikan 不走第一輪預覽**（票面留給 shape，使用者拍板）：聚合 feed 只有最近的集數；單一 feed 的整季由票 12 的補舊集處理（預設勾選補下載）。`add_feed` 對 Mikan 當場寫 `primed_at`，migration 把既有 Feed 補成 `created_at`。
- 2026-09-25 M3 票 11：**「只追之後的」當場再讀一次 feed、讀不到就不決定**（票面只說「選完之後寫 `primed_at`」）：只看已經寫下的 Item 的話，第一輪沒讀到 feed 或預覽之後才出現的那幾筆，下一輪會被當成新的整批送出。「全部下載」不重讀，但沒讀過的 Feed 不收（`feed_unread`）。
- 2026-09-25 M3 票 11：**`prime_feed` 標 `irreversible`**（code review 提出）：選完就定了、`passed` 放不回來，「全部下載」一次送出整份歷史；M5 的 AI 不自己選。
- 2026-09-25 M3 票 11：**非 Mikan 的骨幹取羅馬字那一個名字**（brief §15 只說「標題骨幹 + 字幕組」）：北宇治、喵萌奶茶屋的简日與繁日發佈中文名不同、羅馬字相同，不這樣做一個組會長出三個 Series。brief §15、plan §2.4 已寫。
- 2026-09-25 M3 票 11：**解析器認 `(Batch)`、`[Vol.N]` 為季包**（票面沒寫，實跑 acg.rip fixture 時抓到 BD 單卷沒被排除）：只認自己一格括號的寫法；`release_kind` 的唯一讀者是排除條件。`berth bench` 不變。
- 2026-09-25 M3 票 11：**預覽裡兩顆動作鍵在清單之上**（推翻 shape 初稿「清單在前」的隱含順序，實跑 390 寬時改）。
