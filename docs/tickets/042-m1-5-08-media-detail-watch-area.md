---
status: done
phase: 3
feature: 作品頁
needs: [038, 039, 041]
---
# Media 詳情重排與觀看區

探索與媒體庫點進的是同一個 `/media/:id`（brief §13）。作品已在 Jellyfin 裡、而且這位使用者看得到時，最上面是**觀看區**：

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

探索與媒體庫點進的是同一個 `/media/:id`（brief §13）。作品已在 Jellyfin 裡、而且這位使用者看得到時，
最上面是**觀看區**：

- 主動作：繼續看（有進度的那一集）或下一集，電影是這一部——深連結到 Jellyfin 的那一項。
- 選季選集：`/Shows/{id}/Seasons?userId=` 與 `/Shows/{id}/Episodes?userId=&seasonId=`（會套權限，研究 §4.1）；
  各集有劇照（票 04 的代理）、已看標記，可就地切換（票 05 的命令），點集深連結到 Jellyfin 的那一集。
- 這部作品的 NextUp 要帶 `seriesId`，而帶了就不套權限（研究 §2）——只能在確認這位使用者看得到這部作品之後才問。

搜尋 torrent 與「檔案與版本」收到下面。作品不在 Jellyfin、或這位使用者看不到時，版面維持「搜尋在前」，
而且頁面上不得透出任何 Jellyfin 的東西（item id、圖、觀看狀態）。

**整頁重新 shape**。票 15 的 critique 把這一頁的版面交給 M1.5（plan §11.2b）：動作沉底（1280×900 下「搜尋」在
y=984、390px 在第三屏）、全綠的搜尋纜繩佔 311px。觀看區、Berth 的季表（入庫狀態）與 Jellyfin 的選季選集是
並排、合併還是分層，在 shape 定。shape 同時是票 09（季表與清單不再整份攤開）與票 10（缺集一鍵搜）的版面契約，
那兩票往裡面填，不重排。

只支援 Jellyfin 12 以上，研究 §9 第 5 點給 10.11 的「回 0 時退回遞迴查詢」後備不需要做。

## Done when

- [x] 作品在 Jellyfin 裡且看得到時，觀看區在最上：主動作深連結到正確的那一集（或那一部電影）
- [x] 選季選集：季列、各集劇照與已看標記；各集可就地切換已看，標未看先確認（沿用票 05）
- [x] 搜尋 torrent 與「檔案與版本」在觀看區下面；不在 Jellyfin 的作品維持搜尋在前
- [x] 整合測試：作品在這位使用者看不到的媒體庫時沒有觀看區，回應裡沒有 Jellyfin item id、圖或觀看狀態；
      這部作品的 NextUp 只在可見性確認之後才問
- [x] 契約測試：Seasons、Episodes 的解析（票 01 的 fixture）
- [x] critique 的兩條（動作沉底、搜尋纜繩 311px）處理完，附 1280×900 與 390px 的前後量測
- [x] 整頁走 `/impeccable shape`（`docs/specs/m1.5/media-detail-shape.md`，替票 09、10 留位置）；playwright 實跑
      一部 Jellyfin 裡的劇集、一部電影、一部不在 Jellyfin 的作品，附結果
- [x] 對比 ≥ 4.5:1；390px 窄版可用；鍵盤可完成；zh-Hant 與 en 並列
- [x] lint / type / test 全綠並貼指令輸出

## References

- plan §11.2b（含 M1 帶過來的 critique 那一段）；brief §12、§13（Media 詳情）、§20.8（選季選集）；

## Evidence

舊流程在 `f56861fb`（2026-09-18）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-18 shape（`docs/specs/m1.5/media-detail-shape.md`）使用者拍板三件：分層、集用橫卡網格、看到一半的項目標為已看先確認
  （媒體庫牆一起改；整部劇一律確認是確認 brief 時同意的解讀）。build 定案在 shape §9。
- 2026-09-18 **前後量測**（`fake_setup_server.py --scenario submit`，真的 TMDB，同一台機器同一套資料）：

  | | 改之前 | 改之後 |
  | --- | --- | --- |
  | 1280×900「搜尋」y（葬送的芙莉蓮 / 奧本海默） | 1027 / 953（第二屏） | 579 / 501（第一屏） |
  | 390×844「搜尋」y（同上） | 1757（第三屏）/ 1281（第二屏） | 999 / 862（第二屏） |
  | 搜尋結束後五條纜繩的高度（1280 / 390） | 287 / 315 px | 44 px（一行摘要） |

  390px 的頁首本身佔 245 px（四行），搜尋鍵落在第二屏頂端；頁首不在這一票的範圍。
- 2026-09-18 **實跑**（`--scenario library`，`deckhand`）：The Bear 主按鈕「繼續看 S01E04」連到 `http://127.0.0.1:8096/web/#/details?id=<那一集>`、
  描述「Episode 4 · 看到 18%」，六張劇照經代理載入；The Office 預設選 Season 1（主按鈕「看下一集 S01E05」）、換 Season 2 只多一支
  `episodes` 請求、Specials 那一格是「無圖」；Breaking Bad「在 Jellyfin 開啟」+「全部看完了」；Oppenheimer「繼續看」+「看到 42%」，
  標為已看的確認說「會清掉你看到 42% 的位置」；SPY×FAMILY（他看不到的 Anime）與 Severance（不在 Jellyfin）沒有觀看區、`h2` 從
  「搜尋 torrent」開始、`/api/media/{id}` 的回應裡沒有任何 32 位十六進位 id 或 `/api/jellyfin/`；`skipper` 開 SPY×FAMILY 有觀看區；
  `bosun` 開 The Bear 是「從 S01E01 開始看」。鍵盤：Tab 順序 頁首 → 主按鈕 → 立即重抓 → 在 Jellyfin 開啟 → 每一格（連結 → 切換鍵）；
  沒進度的 E05 Enter 標為已看、焦點留在那一顆（變成「標為未看」），再 Enter 進確認、Esc 回到鍵、Tab + Enter 確認之後焦點回到鍵。
  EN：`Watch`、`RESUME S01E04`、`First aired 2022`。1280 深 / 淺、390 深 / 淺 `scrollWidth == clientWidth`；新文字對比最低
  深 7.74:1、淺 5.71:1（主按鈕 12.35:1）。impeccable detector 0 findings。截圖 `.playwright-mcp/t08-*.png`（不進版控）。
- 2026-09-18 code-review **處理了的**：Standards——`title` 是 CONTEXT.md「Media」的禁用詞，改 `locate` / `tmdb_index` /
  `watch_area_queries`；前端 Jellyfin 共用的 API 搬到 `api/jellyfin.ts`；`watchLine` 共用；`PRIMARY_LINK`；兩個「一行字 + 重試」合一；
  `_watch` 抽出；替身不用 `getattr` 字串分派。Spec——集卡標為未看的確認補測試；shape 補「一季不畫季切換」與端點名；替身的
  `episodes` 不再發明劇季關係；劇集沒有下一集但沒看完時不說「全部看完了」；沒看過的電影切換鍵不指向不存在的描述；確認之後權限
  被收回回 `null` 不是 500（各補一條測試，前兩條做了變異驗證）。
- 2026-09-18 **沒處理**（判斷題 / 之後再量）：
  - `jellyfin_link`（帳本 → Jellyfin 作品 id）放在 `services/inventory.py`，Feature Envy 的判斷題；它依 Media 的類型選欄位，
    搬到 model 上要多帶一個 kind。
  - i18n 有 `watch.*` 與 `inventory.watch.*` 兩個命名空間：後者是標記與觀看那一行（牆、詳情共用），前者是觀看區自己的字；改名會動到
    所有牆的測試文案鍵，沒有做。
  - `WatchTarget`（`series` / `movie` / `episode`）與 `MediaKind`（`tv` / `movie`）兩套字，只在牆卡一處轉換。
  - 季與集的請求照 jellyfin-web 詳細頁送 `fields`（fixture 就是那一組參數錄的），`Overview` 等沒用到；註解已說明。
  - 一季上千集（名偵探柯南）整季照畫、劇照 lazy；由 TMDB id 找作品每次整份拿回來比（`/Items` 沒有 provider id 過濾）——兩者的代價
    都沒量，與票 03 的整份清單同一個待量。
  - 研究 §9 第 5 點給 10.11 的「回 0 時退回遞迴查詢」照票面不做（只支援 Jellyfin 12）。

## 舊流程的資料

- 舊編號：M1.5 票 08（`.scratch/m1.5/issues/08-media-detail-watch-area.md`）
- 舊票的 Blocked by：04、05、07
`docs/research/library-browsing.md` §2、§4.1、§5、§7（詳細頁列季、列集）、§8；票 01 的結論（由 TMDB id 找作品）；
`docs/specs/m1/media-detail-shape.md`、`docs/specs/m1/search-results-shape.md`、`docs/specs/m1/library-shape.md`；
`.impeccable/critique/2026-09-17T06-17-18Z__web-src-pages.md`

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-18 | M1.5 08 Media 詳情重排與觀看區 | **作品在 Jellyfin 裡、這個人看得到時，詳情頁最上面是觀看區**：身分帶裡一顆主按鈕（「繼續看 S01E04」「看下一集 S01E05」「從 S01E01 開始看」，電影「在 Jellyfin 看 / 繼續看」）開 Jellyfin 那一集，下面「觀看」是 Jellyfin 的季切換加那一季的集（16:9 劇照、已看 / 看到幾 %、就地標記）；搜尋 → 季集與入庫 → 檔案與版本收到下面。`/impeccable shape` 使用者拍板三件（`docs/specs/m1.5/media-detail-shape.md`）：**分層**、集用橫卡網格、看到一半的項目標為已看先確認（媒體庫牆一起改、整部劇一律確認）。**後端**：`GET /api/media/{id}/watch`（不在或看不到是 `null`）與 `GET /api/jellyfin/shows/{id}/episodes?season_id=`；閘門 `JellyfinAccess.locate` 不帶 `parentId` 找作品（帳本的 id 先比、再比 TMDB id）、以 `/Items/{id}?userId=` 確認之後 **`series_next_up` 才肯問**（帶 `seriesId` 不套權限，研究 §2），`seasons` / `episodes` 由 Jellyfin 查可見性。**查證**：研究子代理讀 jellyfin v12.0 與 jellyfin-web v10.11.11（帶 `seriesId` 截止日不套、`enableResumable` 預設 true、沒看過回 S01E01、`/Items/{id}` 不必 `fields`，研究 §7.3、brief §20.8）；一次性 12.1.0 以 `--record --only` 加錄六份 fixture。契約測試 13 條（含票 01 的 Seasons / Episodes 與三種 404），閘門的變異驗證：拿掉「確認過才問」兩條紅。**前後量測**（`submit` 情境、真的 TMDB）：1280×900「搜尋」y 1027 → 579（芙莉蓮）、953 → 501（奧本海默），390px 第三屏 → 第二屏（1757 → 999）；五條纜繩 287 / 315 px → 44 px（有回應的收成一行，垮的不收）。**實跑**：playwright MCP 中途斷線，改用 `uv run --with playwright` 一次性腳本對 `--scenario library` 以 `deckhand` 跑 The Bear（繼續看 S01E04、劇照）、The Office（兩季 + Specials、換季只多一支請求）、Breaking Bad（看完了）、Oppenheimer、他看不到的 SPY×FAMILY 與不在 Jellyfin 的 Severance（沒有觀看區、`/api/media/{id}` 沒有 Jellyfin id）、`bosun` 與 `skipper`；鍵盤 Tab 順序照 shape、就地確認焦點進出；EN；1280 / 390 × 深淺無橫向捲動、新文字對比最低 7.74 / 5.71:1；detector 0。code-review 兩軸處理完（票的 Comments）。1550 個後端 + 400 個前端測試綠燈 | 提醒使用者開新 session；`/implement docs/tickets/043-m1-5-09-long-lists.md`（票 10 也可開工） |

### 這張票的決定與偏差

- 2026-09-18 M1.5 票 08 shape（使用者拍板）：**分層**（觀看區在上，Berth 的搜尋 → 季集與入庫 → 檔案與版本在下；兩份季集不合併，合併要以季集號對齊兩個來源）、**集用橫卡網格**（首頁兩列的同一種）、**看到一半的項目標為已看先確認**（位置歸零找不回來；媒體庫牆同一顆鍵一起改，整部劇標為已看一律確認——劇集的紀錄看不出底下有沒有看到一半的集，這一條是確認 brief 時使用者同意的解讀）。build 定案記在 shape §9。
- 2026-09-18 M1.5 票 08：**推翻 M1 的 Media 詳情 shape §3**：身分帶的五列 `Cutaway` 剖面收成標題下一行識別值，資料夾名搬進搜尋區塊，區塊序列換成觀看 → 搜尋 → 季集與入庫 → 檔案與版本（原本季集在搜尋之前）。原因是票 15 critique 的「動作沉底」；DESIGN.md「提單」與 Media 詳情一節已改。
- 2026-09-18 M1.5 票 08：**主按鈕那一集（Carry On）用 NextUp 帶 `seriesId` 的伺服器預設**（`enableResumable` true：看到一半的那一集照樣回），與首頁 Next Up 送 `false` 不同——首頁那一列看到一半的在 Resume，這一顆只有一格。文字照那一集的進度挑（繼續看 / 看下一集 / 從 S01E01 開始看），偏離 jellyfin-web 劇集頁「幾乎永遠是 Play」。CONTEXT.md 加 **Watch Area** 與 **Carry On**。
- 2026-09-18 M1.5 票 08：**集的劇照只取集自己的 `Primary`**，偏離 jellyfin-web（退回劇的 2:3 海報）：放進 16:9 只剩中間一條，而整季一模一樣的圖沒辦法用來挑集。研究 §7.3 已記。
- 2026-09-18 M1.5 票 08：**找作品一律走一段法**（不帶 `parentId` 的 `/Items?hasTmdbId=true`，每次都整份拿回來比），帳本的 id 只在那份結果裡比，不直接打 `/Items/{帳本 id}`：看不到的那一份（兩條 Route 分屬兩個媒體庫）不該被帳本帶出來。大媒體庫的代價沒量（與票 03 的整份清單同一個待量）。
- 2026-09-18 M1.5 票 08 code-review：`title` 是 CONTEXT.md「Media」的禁用詞 → 閘門 `locate`、adapter `tmdb_index`、替身 `watch_area_queries`；前端 `markPlayed` / `accessRefusal` / `WatchState` / `JellyfinWeb` / `retryUnlessRefused` 從 `api/inventory.ts` 搬到 `api/jellyfin.ts`（詳情頁與共用元件去媒體庫借是邊界錯）；觀看那一行共用 `components/watchLine.ts`；主按鈕的連結外觀 `PRIMARY_LINK`；替身的 `episodes` 不再自己發明「劇與季不同部就 404」（真的 Jellyfin 沒量過，測試原本把它說成可見性）；確認之後權限被收回（問季 404）回 `null` 不是 500；劇集沒有下一集但沒看完（只剩 Specials 或缺片）時不說「全部看完了」。
- 2026-09-18 M1.5 票 08：**playwright MCP 又在 session 中途斷線**（票 07 也是），實跑改用 `uv run --no-project --with playwright` 的一次性腳本（瀏覽器用 MCP 已裝好的那一份），腳本放 session 暫存目錄、不進版控；截圖在 `.playwright-mcp/t08-*.png`（不進版控）。之後 MCP 重連，最後一輪複驗用它。
