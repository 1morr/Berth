---
status: done
phase: 3
feature: 媒體庫
needs: [038]
---
# 繼續觀看與下一集

使用者打開 Berth 就接得上正在看的東西：繼續觀看與下一集。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

使用者打開 Berth 就接得上正在看的東西：

- **首頁 `/` 上方**兩列——這位使用者的繼續觀看與下一集，沒有內容就不出現；下面維持探索（brief §19 拍板）。
- **媒體庫頁上方**同樣兩列，只含這個媒體庫的（brief §13）。

權限上的差別（研究 §2）：Resume 與 NextUp **不帶** `parentId` / `seriesId` 時 Jellyfin 會照使用者的媒體庫限縮；
帶了就不會。所以首頁那兩列不帶；媒體庫頁那兩列只能在票 03 的閘門驗過媒體庫 id 之後才帶 `parentId`。
Resume 一定要帶 `mediaTypes=Video`，否則會混進 Season 與 Series（研究 §1.2）。

橫卡的圖沿用 jellyfin-web 的順序：`Thumb` → 劇的 `Thumb` → `Backdrop` → 劇的 `Backdrop`（研究 §7），經票 04 的
代理。繼續觀看的卡片帶進度。點下去**深連結到 Jellyfin 的那一集**（`#/details?id=<那一集>`，主機照票 13 的規則）——
Jellyfin 沒有直接開始播放的網址（研究 §8）。

## Done when

- [x] 首頁上方有繼續觀看與下一集兩列，各自沒有內容時不出現；探索牆照舊
- [x] 媒體庫頁上方有同樣兩列，只含這個媒體庫的（使用者拍板：只在第 1 頁、沒有篩選時畫，`docs/specs/m1.5/watching-shape.md`）
- [x] 卡片顯示作品名（Jellyfin 的名稱）、季集與集名；繼續觀看帶進度；圖依研究 §7 的順序取（完整順序見研究 §7.2，電影不取 Primary）
- [x] 點卡片深連結到 Jellyfin 的那一集
- [x] 契約測試：Resume 帶 `mediaTypes=Video` 之後不含 Season / Series；NextUp 的解析（改用票 07 加錄的 fixture，理由見 progress.md）
- [x] 整合測試：首頁兩列的請求不帶 `parentId` / `seriesId`；媒體庫頁那兩列對不在允許清單的媒體庫被拒且沒有轉發
- [x] Jellyfin 連不上時兩列不出現或說明原因，探索牆照樣畫得出來
- [x] `CONTEXT.md` 補上繼續觀看、下一集的名詞
- [x] playwright 實跑：有進度與沒有進度兩種使用者各看一次首頁，附結果；390px 與深淺兩主題；鍵盤可完成（後半段 playwright MCP 斷線，改用 chrome-devtools MCP）
- [x] lint / type / test 全綠並貼指令輸出

## References

- plan §11.2b；brief §12、§13（探索首頁、媒體庫）、§19（首頁上方放繼續觀看與下一集）、§20.8；

## Evidence

舊流程在 `b57256cb`（2026-09-17）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

code-review（2026-09-17，基準 `e736fec`，Standards 與 Spec 兩軸）

**處理了的**

- Spec：在牆上標為已看之後當場重問兩列 → 拿掉（牆會在指標底下移動），vitest 斷言不重問；只收集與電影的理由改準；
  `mediaTypes` 那條契約測試自己斷言請求參數；截圖檔名的主題改正；「電影不取 Primary」與改用新 fixture 記進 progress.md。
- Standards：替身的區域變數 `upcoming`（CONTEXT.md 避免的詞）→ `candidate`；i18n 註解位置、`api/jellyfin.py` 的 docstring；
  `episode` → `episode_start`（照帳本與計劃）；`watch.progress` → `shown_progress`；`_card` 分成集與電影兩個建構函式；
  `SessionEnded`、小一號按鈕共用一份；收起的斷點與 `WALL_GRID` 同一個檔案；client 兩支共用參數、閘門的 `page` 也走
  `_reachable`；演練情境的 Primary tag 用 `_demo_tag`。

**沒處理的**

- Standards：`services/watch.py` 與 `services/watching.py` 名字相近（判斷題）。前者是牆上的觀看狀態（CONTEXT.md 的
  **Watch State**），後者是 **Watching** 兩列，名字各自對得上名詞表，不改。
- Spec：Jellyfin 連不上沒有實跑（演練情境沒有讓替身 Jellyfin 失聯的開關），由 vitest 覆蓋；票 11 的 e2e 對真的 Jellyfin 時可以補。
- 票 01 的 `useritems-resume.restricted.json`、`shows-nextup.restricted.json` 沒有測試引用（這一票之前就是），留作權限實測的證據。

## 舊流程的資料

- 舊編號：M1.5 票 07（`.scratch/m1.5/issues/07-resume-next-up.md`）
- 舊票的 Blocked by：04
`docs/research/library-browsing.md` §1、§2（Resume 與 NextUp 那幾列）、§7（繼續觀看、下一集、卡片圖）、§8；
`docs/specs/m1/discover-shape.md`；`docs/specs/m1.5/library-shape.md`

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-17 | M1.5 07 繼續觀看與下一集 | **首頁 `/` 在搜尋列之上、媒體庫頁在切換列之下各有兩列**：這個人在 Jellyfin 看到一半的集與電影、每部看過的劇的下一集。`/impeccable shape` 使用者拍板三件（`docs/specs/m1.5/watching-shape.md`）：一行放不下時收起、「全部 N 項」就地展開（不做橫向捲動）；媒體庫頁只在第 1 頁、沒有篩選時畫；Jellyfin 連不上時首頁說一行 + 重試。**後端**：adapter `resume` / `next_up`（`library_id` 是 `None` 時不帶 `parentId`），`JellyfinAccess.resume` / `next_up` 在建立請求之前驗媒體庫，`services/watching.py` 照 jellyfin-web 取橫圖、只收集與電影；`GET /api/jellyfin/watching`（整個帳號）與 `GET /api/inventory/{id}/watching`；圖片代理多開 `Thumb`、`Backdrop` 與 `wide`（342×192）。**查證**：研究子代理讀 jellyfin-web v10.11.11 與 jellyfin v12.0（取圖完整順序、NextUp 預設與演算法、Resume 排序），`resume.ts` 的 12 / 24 項自己讀；一次性 12.1.0 以 `--record --only` 加錄六份 fixture（dummy 媒體樹多 `landscape.jpg` / `fanart.jpg`），`mediaTypes`、`parentId`、`nextUpDateCutoff` 各一份對照；研究 §7.2、brief §20.8 已補。閘門的兩條變異驗證：拿掉媒體庫檢查 5 條紅、首頁帶媒體庫 3 條紅。演練情境 `library`：劇有集號與橫圖、`deckhand` 有看到一半的集、多一個什麼都沒看過的 `bosun`。**實跑**：playwright 對 `--scenario library` 以 `deckhand` 看首頁 1280 亮色、390 深色（鍵盤：skip link → 開關 → 展開 → 第一格，焦點環可見；對比深色最低 7.74、亮色 5.71:1；無橫向捲動），請求不帶參數、六張橫圖經代理 200；之後 playwright MCP 斷線，改用 chrome-devtools MCP 跑媒體庫 TV / Movies（1280 深色，TV 的繼續觀看只剩 TV 的那一集）、第 2 頁與待審不問、排序照畫、牆上標為已看、`bosun` 首頁 390 亮色（兩列不畫、不留空白）、EN 390 深色。Jellyfin 連不上沒有演練開關，由 vitest 覆蓋。code-review 兩軸處理完（票的 Comments）。1515 個後端 + 381 個前端測試綠燈 | 提醒使用者開新 session；`/implement docs/tickets/042-m1-5-08-media-detail-watch-area.md` |

### 這張票的決定與偏差

- 2026-09-17 M1.5 票 07 shape（使用者拍板）：**一行放不下時收起、「全部 N 項」就地展開**（不做橫向捲動列）、**媒體庫頁那兩列只在第 1 頁且沒有篩選時畫**（待審、Unmatched、類型、年份都算；排序不算）、**Jellyfin 連不上時首頁說一行 + 重試**（媒體庫頁不另外說）。build 定案：開關在標題列不在清單下方（拍板時的預覽畫在下方），展開之後下一個 Tab 才從第一格往下走。`docs/specs/m1.5/watching-shape.md`、DESIGN.md 橫卡一節已記。
- 2026-09-17 M1.5 票 07：**橫卡取圖多兩步，而且電影不取 Primary**。票面的「Thumb → 劇的 Thumb → Backdrop → 劇的 Backdrop」是研究 §7 的摘要；jellyfin-web v10.11.11 `getCardImageUrl` 的完整順序是自己的 Thumb → `SeriesThumbImageTag` → `ParentThumb*` → 自己的 Backdrop → `ParentBackdrop*`（只有集）→ 自己的 Primary → 劇與季的 Primary……。Berth 取到集自己的 Primary（劇照）為止；**電影的 Primary 不取**，偏離 jellyfin-web：那是 2:3 海報，Jellyfin 照 16:9 填滿裁切只剩中間一條，卡片印「無圖」。研究 §7.2、brief §20.8 已改。
- 2026-09-17 M1.5 票 07：**契約測試用新錄的六份 fixture，不是票面寫的票 01 那兩份**。票 01 的 Resume / NextUp 沒帶 Berth 送的參數（`limit`、`imageTypeLimit`、`enableImageTypes`、`enableResumable`、`nextUpDateCutoff`），dummy 媒體樹也沒有橫圖，驗不到取圖的欄位。票 01 那兩份（`useritems-resume.restricted.json`、`shows-nextup.restricted.json`）這一票之前就沒有測試引用，是權限表的實測證據，留著。**12.1.0 沒有回 `SeriesThumbImageTag`**，劇的 Thumb 從 `ParentThumbItemId` 來。
- 2026-09-17 M1.5 票 07：**NextUp 送 `enableResumable=false` 與 `nextUpDateCutoff=一年前`**，照 jellyfin-web 的預設（伺服器預設是 `true`、沒有截止日）；`enableRewatching` 不送（伺服器與 jellyfin-web 預設都是 false）。截止日有對照錄製；`enableResumable` 的效果只讀原始碼：dummy 樹沒有「看過上一集、下一集看到一半」的劇，加一部會改掉票 01 的量測結果。
- 2026-09-17 M1.5 票 07：**卡片只收 Episode 與 Movie**，其餘在 services 丟掉：第一行是季集代號或 `MOVIE` 與年份，別的型別說不出自己是什麼，而 `mediaTypes=Video` 仍可能回家庭影片與音樂錄影帶（首頁不分媒體庫）。不送 `includeItemTypes`：它在 dummy 樹上證明不了有作用。
- 2026-09-17 M1.5 票 07 code-review：**在牆上標為已看 / 未看之後不當場重問兩列**。原本做了（票面沒要求），Spec 軸指出兩列一換、整面牆就在指標底下移動（剛按的那格與確認區跑離滑鼠），也違背研究 §7.1「就地改那一格、不重抓」。兩列沒有快取期限，下一次打開頁面或切回視窗時自己重問；vitest 斷言標記之後沒有重問。
- 2026-09-17 M1.5 票 07 code-review：`JellyfinItem` 的集號欄位叫 `episode_start` / `episode_end`（照帳本與計劃，`WatchingCardOut` 同名，前端直接給 `formatEpisode`）；`services/watch.progress` 改名 `shown_progress`；收起用的斷點與 `WALL_GRID` 搬進同一個檔案（`web/src/discover/wallGrid.ts`，元件檔不能匯出函式）；`SessionEnded` 與小一號按鈕（`COMPACT_BUTTON`）共用一份。
- 2026-09-17 M1.5 票 07：**playwright MCP 在 session 中途斷線**，實跑的後半段（媒體庫頁、`bosun`、EN）改用 chrome-devtools MCP；截圖在 `.playwright-mcp/t07-*.png`（不進版控）。
