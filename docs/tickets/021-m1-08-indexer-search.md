---
status: done
phase: 2
feature: 搜尋與送單
needs: [017, 019]
---
# 索引站搜尋與結果表

在 Media 詳情頁按「搜尋」，索引站回一張結果表：大小、做種、來源、解析出的 Tags、預估季集（`S01 全季` / `E05` / 無法判斷）。這是使用者第一次看見解析器的判斷。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

在 Media 詳情頁按「搜尋」，索引站回一張結果表：大小、做種、來源、解析出的 Tags、預估季集
（`S01 全季` / `E05` / 無法判斷）。這是使用者第一次看見解析器的判斷。

兩個實作：`ProwlarrSearch`（REST `/api/v1/search`，Prowlarr 刻意不提供跨站聚合 Torznab）與
`TorznabSearch`（任意 Torznab 端點，依 `t=caps` 決定能不能用 tmdbid 搜）。搜尋詞由 Media 的多個
標題各發一次後合併去重。

## Done when

- [x] `IndexerSearch` 介面與兩個實作各有 `Fake` 與對錄製回應的契約測試（`tests/fixtures/http/`）
- [x] `TorznabSearch` 依 `t=caps` 決定是否可用 `tmdbid` 搜尋，不支援時退回 `q=`
- [x] 搜尋詞由英文標題、原文標題與各語言 alternative titles 各發一次，合併去重（infohash 或 link）；
      anime profile 另加 `第N季` / `Season N` 變體
- [x] `GET /api/search?media=&q=&route=` 回結果清單，每筆附 Tags 與預估季集
- [x] `route` 參數是**搜尋用的偏好，不是承諾**（票 04b）：它只影響這一輪搜尋（profile 決定
      anime 的查詢變體），不寫進 `media`，也不代表之後一定送到那條 Route
- [x] 結果表顯示大小、做種、來源、Tags、預估，可依做種與大小排序
- [x] 動漫、美劇、電影三種類型都搜得到並正確顯示 Tags（plan T1.2 驗收）
- [x] 索引站未設定（第 5 步跳過）或不可達時，結果表顯示可行動的說明而不是空清單
- [x] 單站逾時不拖垮整次搜尋，逐站成敗看得見
- [x] 結果表走 `/impeccable shape`（Media 詳情頁的新區塊，沿用票 04 定下的版面）
- [x] playwright 實跑；深淺兩主題文字對比 ≥ 4.5:1；390px 窄版可用（結果表要在手機上讀得完）
- [x] zh-Hant 與 en 並列；lint / type / test 全綠並貼指令輸出

## References

- plan §6（search 群組）、§8.4、§11.2（T1.2）；brief §13（Media 詳情）

## Evidence

舊流程在 `6e6d2a4b`（2026-09-10）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

實作與驗收字面不符的地方，以及留給後面幾票的發現。

### 與票的字面不同

- **「兩個實作各有 `Fake`」→ 一份共用的 `FakeIndexerSearch`。** 兩個實作對呼叫端是同一個介面，
  而 services 那一層要驗的（多標題展開、合併去重、逐查詢成敗）不認得協定。協定本身的差異由
  `tests/integration/test_indexer_search.py` 對錄製回應守著，兩個實作各有自己的契約測試。
  兩份 Fake 只會是同一段 stub 抄兩次。
- **「逐站成敗看得見」→ 逐查詢成敗看得見。** Prowlarr 的 `GET /api/v1/search` 聚合完就回，
  **不報逐站的成敗**（2026-09-10 查證），所以那個粒度拿不到。Berth 看得見的單位是「一個關鍵字
  一次請求」，纜繩畫的就是它；單一 Torznab 端點時兩者本來就是同一件事。
  逐站的資訊仍然在結果表的「來源」欄裡。
- **`tmdbid` 那一條分支沒有錄製回應。** 627 份 Cardigann 定義裡支援 tmdbid 的 93 份**全部是私站**，
  公開站錄不到。所以驗的是 `capability_of()` 這個純函式（輸入是 caps 的值），不偽造一份 XML
  當「錄製回應」。`supportedParams` 的解析本身有三份真的 caps 守著（`q` / `q,season,ep` / `q,imdbid`）。

### 留給後面的發現

- **`Season 3 / … Season 3 - 46` 被讀成 `S03E03–E46`**（`_LOOSE_RANGE` 把 `3 - 46` 當成集號區間）。
  已確認是票 05 就有的行為，不是這一票造成的。修法要動 `_LOOSE_RANGE` 的前後文判斷（季號詞之後的
  數字不是區間起點），需要自己的語料 fixture 與一輪 `berth bench`。**留給票 05/06 的後續**。
- **TMDB 別名的順序是隨機的，而查詢上限是五個。** 顯示用標題已經明確排到第三（票 08 修），但第四、
  第五個名額仍然由 TMDB 的 `alternative_titles` 順序決定：實跑看到 `Agent x Ailə`（亞塞拜然語）與
  `Разделяне`（保加利亞語）各佔一個名額而實搜 0 筆。要再改就得有「哪些語言值得問」的規則，
  而那需要自己的量測。
- **同名不同作品會通過粗篩。** `mentions()` 是純字串包含，所以搜劇集 Severance 時 2006 年的同名
  電影也進得了結果表。它們的預估是「判斷不出來」（`map_episode` 的年份比對擋下了），所以畫面沒有
  說錯話，但它們佔了名額。要收緊就要在粗篩之後、取一百筆之前再跑一次精確比對，而那要先解決
  `parse_release` 每筆 14 毫秒的成本。
- **窄版上五條纜繩把結果表推到第二屏。** 390px 實跑量到搜尋列 + 五條纜繩約佔 700px。全部成功時
  那五條的資訊量只有「各問到幾筆」；失敗那幾條才是要看的。全綠時收成一行是可能的改法。

## 舊流程的資料

- 舊編號：M1 票 08（`.scratch/m1/issues/08-indexer-search.md`）
- 舊票的 Blocked by：04b（Media 詳情頁的版面與 Route 語意）、06（Tags 與預估季集）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-10 | 08 索引站搜尋 | `IndexerSearch` 介面加 `ProwlarrSearch` / `TorznabSearch` 兩個實作、`services/search.py`、`GET /api/search` 與 `GET /api/search/queries`、Media 詳情頁的搜尋區塊與結果表。fixture 對真的 Prowlarr 2.5.2.5491 + 五個公開站錄製。實跑（`--scenario search`，TMDB 與索引站都是真的）驗過動漫 / 美劇 / 電影三種類型：SPY×FAMILY 1726 筆去重後逐站各取 25 筆，98/100 筆有正確的季集預估與 Tags；深淺兩主題各 894 個文字節點對比全過（最差 5.71:1），390px 無頁面層級橫向捲動。920 個後端測試 + 162 個前端測試綠燈 | `/implement docs/tickets/022-m1-09-add-download.md` |

### 這張票的決定與偏差

- 2026-09-10 票 08：`IndexerSearch` 改成**一次呼叫一個查詢**（`search(query)` + `capabilities()`），推翻 plan §8.4 的 `search(queries, categories)`。多標題展開、併發、合併去重與逐查詢逾時要看 `MediaSnapshot` 與 Route 的 profile 才決定得了，留在 adapter 等於兩個實作各抄一份。已改 plan §8.4。使用者拍板。
- 2026-09-10 票 08：**分類碼不送給索引站**（plan §8.4 原本寫 `search(queries, categories)`）。實測 dmhy 對 `cat=5000`、`cat=5070` 與不帶 `cat` 都回同樣 80 筆，而它一筆帶 5070 / 100002 / 2020 卻沒有 5000——分類在這一層不是可靠的篩子。分類仍然收進 `SearchResult` 當顯示資料。已改 plan §8.4、brief §20.7。
- 2026-09-10 票 08：結果表只送**前 100 筆**（`RESULT_LIMIT`），而且是**逐站輪流取**不是取做種前 100 筆。plan / brief 都沒寫上限。理由是實測一次搜尋去重後 1726–1854 筆（1–2 MB JSON），而純做種排序會讓 100 筆全部來自 The Pirate Bay——公開中文站的做種數是個位數，TPB 的 scene 發佈是 28–86。使用者拍板 100 筆。已改 plan §8.4、brief §20.7。
- 2026-09-10 票 08：搜尋結果**先用標題粗篩**，名字對不上這部作品的丟掉並回報 `discarded`。plan / brief 都沒寫這一步。理由是實跑發現 **The Pirate Bay 對搜不到的關鍵字會回它自己的熱門清單**（搜 SPY×FAMILY 時前六筆是 Spider-Man、Ted Lasso、Reacher，做種四千到六千）。使用者自己打關鍵字時不篩——那時他要的是那一串字，不是這部作品。粗篩用新的 `parser.title.mentions`（純字串），因為 `parse_release` 實測每筆 14 毫秒，一兩千筆會把事件迴圈卡住半分鐘。已改 plan §6、§8.4、brief §20.7。
- 2026-09-10 票 08：新增 `GET /api/search/queries?media=&route=`，plan §6 的 search 群組原本只有一支。理由是「按下搜尋之前先給看會問哪幾個名字」（PRODUCT 原則 2）需要 `search_titles` 的答案，而那條規則要看快照與 Route profile——前端重算一份遲早會與後端分岔。順帶讓 `route` 這個參數看得見自己做了什麼。已改 plan §6。
- 2026-09-10 票 08：`search_titles` 把**顯示用標題明確排第三**（英文、原文之後），不跟著 `snapshot.titles` 走。實跑發現 TMDB 的 `alternative_titles` 沒有順序可言，它把 `Agent x Ailə`（亞塞拜然語，實搜 0 筆）排到中文標題前面，而中文標題是使用者索引站上最值錢的那一個。已改 plan §8.4。
- 2026-09-10 票 08：Route 下拉從身分帶**搬進搜尋區塊**，推翻 `docs/specs/m1/media-detail-shape.md` §3 的「後兩票不動身分帶」。理由是它到票 08 才真的驅動一件事（anime profile 的查詢變體），留在身分帶等於一個按了沒反應的控制項。區塊序列不變。已改該 shape brief。使用者拍板。
- 2026-09-10 票 08：修了票 05 的解析器缺陷 `[01-13Fin]` 被讀成「第 1 集」（`_BRACKET_EPISODE` 不認得黏在集號後的 `Fin` / `END`）。跨票修是因為它讓這一票交付的結果表對一整類中文季包顯示錯的預估，而修法是一個正則 token；`berth bench` 的 `auto_wrong` 仍是 0。
- 2026-09-10 票 08：`TorznabCaps.search_available: bool` 換成 `search: TorznabSearchMode`，並多了 `tv` / `movie` 兩個同型別欄位。理由是 `t=caps` 的 `supportedParams` 決定得了能不能用 tmdbid 搜，而精靈與搜尋讀的是同一份 XML——解析寫兩份其中一份會先過期。內部型別，直接改掉舊形狀不留相容層。
- 2026-09-10 票 08 code-review：`_season_variants` 只對**季數 ≥2 的最新一季**產生 `第N季` / `Season N`，plan §8.4 只寫「anime profile 另加變體」。單季動漫零變體是刻意的——第一季的發佈幾乎不寫季號，而每多一個變體就是每個追蹤站再被問一次。已補進 plan §8.4。
- 2026-09-10 票 08 code-review：`SearchResult` 這個名字原本給了 adapter 那一層的原始列，但 `CONTEXT.md` 的 Search Result 指的是「**附解析出的 Tags 與預估季集**」那一筆。已對調：adapter 那一層改叫 `IndexerResult`（新詞，已進 CONTEXT.md），services / API / 前端的那一筆才是 `SearchResult`。
- 2026-09-10 票 08 code-review：`SearchResult` 拿掉畫面不畫的四欄（`leechers`、`published_at`、`confidence`、`release_kind`）。它們是替票 09 先鋪的，違反「不為想像中的未來需求加東西」。索引站真的回的那兩個（`leechers`、`published_at`）留在 adapter 的 `IndexerResult` 上——那一層的職責是忠實翻譯協定，而契約測試釘的就是它們。
- 2026-09-10 票 08 code-review：發佈名**不截斷**，推翻自己的 shape brief §6「最多兩行後省略」。它是這一列的證據——解析器讀的就是同一串字，截掉之後使用者看不出「為什麼判成 S03E13」。已記進 `docs/specs/m1/search-results-shape.md` §8。
