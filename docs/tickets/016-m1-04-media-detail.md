---
status: done
phase: 2
feature: 作品頁
needs: [015]
---
# Media 詳情與追蹤

點探索頁的卡片進 Media 詳情：看得到 TMDB 資訊與各季各集；按「追蹤」把 Media 存進 `media` 表並**凍結 `folder_name`**；可指定預設 Route。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

點探索頁的卡片進 Media 詳情：看得到 TMDB 資訊與各季各集；按「追蹤」把 Media 存進 `media` 表並
**凍結 `folder_name`**；可指定預設 Route。

`folder_name` 一旦寫進去就只從那裡讀（plan §5）——之後 TMDB 改了標題也不會讓已入庫的資料夾對不上。

Media 詳情頁是決策中心，M1 會分三次長出來：本票做 TMDB 資訊與季集、票 08 加搜尋結果表、
票 13 加檔案與版本清單。本票先 `/impeccable shape` 把整頁的版面定下來，後兩票往裡面填。

## Done when

- [x] `GET /api/media/{id}` 回 TMDB 詳情與季集快照（各季各集的 number / name / air_date / runtime；
      episode groups 的 absolute 排序若存在）
- [x] `POST /api/media/{id}/track` 建立 Media 並依 plan §5 模板與 brief §7.5 的標題語言凍結 `folder_name`
- [x] `POST /api/media/{id}/refresh` 重抓快照且**不改** `folder_name`（有測試釘住）
- [x] 快照超過 24 小時自動刷新
- [x] 詳情頁顯示各季各集清單與追蹤狀態，可選預設 Route（只列 `collection_type` 相符的 Route）
- [x] 電影與劇集兩種 kind 都走得通，電影沒有季集區塊
- [x] 追蹤過的作品回到探索頁時卡片狀態是「已追蹤」
- [x] Media 詳情頁走 `/impeccable shape`（版面要留給票 08 的搜尋結果表與票 13 的檔案清單）
- [x] playwright 實跑；深淺兩主題文字對比 ≥ 4.5:1；390px 窄版可用
- [x] zh-Hant 與 en 並列；lint / type / test 全綠並貼指令輸出

## References

- plan §2.2、§5（`folder_name` 與 `title`）、§6（media 群組）、§8.3；brief §7.5、§13（Media 詳情）

## Evidence

舊流程在 `7f3d49ee`（2026-09-09）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- **本票的第 2、3、5、7 條驗收由票 04b 取代**（2026-09-09，勾選歷史照原樣留著；票 04b 的驗收
  漏列了第 3 條「refresh 不改 `folder_name`」，那條正是被反過來的那一條）：`media.tracked`
  與 `POST /media/{id}/track` 移除，凍結 `folder_name` 移到票 09 的送單成功那一刻，探索牆的
  卡片不再顯示「已追蹤」。理由是「追蹤」在 `CONTEXT.md` 本來就是**推導出來的結果**而不是一顆
  按鈕，而它在畫面上讀起來像訂閱。下面那幾條 Comments 是本票當時的判斷，其中關於 `tracked`
  與凍結時機的部分已經被推翻。
- **`tracked` 是欄位而不是「有沒有這一列」。** 點進詳情頁就會寫下一列（快照要有地方放），
  `tracked` 才是追蹤與否。連帶決定了 `folder_name` 的規則：**還沒追蹤時它跟著 TMDB 的標題走**
  （畫面上是「將會是」的預覽），追蹤那一刻凍結，之後 refresh 一律不動它。兩個方向各有一條測試。
- **季集只取英文那一輪。** 集名會進檔名（plan §5 的 `{episode_title}`），中文集名放進去等於讓
  磁碟上的檔名跟著 UI 的語言跑。所以詳情打兩輪（`en-US` 結構 + `zh-TW` 顯示用標題與簡介），
  季集只打 `en-US`：一部四季的作品是 2 + 4 + 1 = 7 個請求，24 小時一次。
- **絕對編號只是快照上的一欄，不是判定依據。** brief §20.3 已量過它不可靠（十部只有六部有、
  有的部有好幾個互相衝突）。這一票把它顯示出來，怎麼用是票 06 解析器的事。
- **這一票沒有「取消追蹤」。** plan §6 的 media 群組只有三支端點，而刪除範圍是 brief §9.2（M2）。
- **`GET /media/{id}` 順手回相符的 Route 清單。** 「只列 `collection_type` 相符的」是領域規則
  （`domain.collection_type_for`），放前端會變成第二份；也省掉一次 `GET /routes`。
- **季表在 1213 集的作品上沒有分頁。** 預設全收，展開是使用者自己要的（使用者拍板）。
  真的痛的時候再說——plan 沒要求虛擬捲動。
- **票 08 與票 13 往這一頁的中間插。** 區塊序列與「整寬堆疊」的理由寫在
  `docs/specs/m1/media-detail-shape.md` §3，那份是三張票共用的版面契約。
- **`_missing()` 為認不得的 id 捏了 `tmdb_id=0` / `kind=tv`**（code review 的判斷題）。`/media/nonsense`
  的回應在那兩欄上說了謊，只是畫面在那條分支裡不讀它們。沒有改成 nullable 是因為那會讓每一個
  正常回應的消費者都要處理 `null`，代價落在常態路徑上。留給真的有 API 消費者（MCP）時再定。
- **每季一個請求是序列的**：一部四季的作品在一次 `GET` 裡打 7 支 TMDB。令牌桶本來就會排隊，
  而快照 24 小時才重抓一次，所以沒有併發化。真的痛的時候再說。
- **`image_base()` 自己讀一次設定**，所以 `_feed` 那一輪會多讀一次 `settings`。一個 SELECT，
  換掉的是「把設定沿著三層函式傳下去」的管線，接受。

## 舊流程的資料

- 舊編號：M1 票 04（`.scratch/m1/issues/04-media-detail.md`）
- 舊票的 Blocked by：03

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-09 | 04 Media 詳情 | `GET /api/media/{id}` + `track` + `refresh`：TMDB 詳情與各季各集快照（24 小時，過期自動重抓）、追蹤、預設 Route。**`folder_name` 在追蹤那一刻凍結**，之後 TMDB 改標題也不動它（兩個方向各有測試；拿掉守衛時凍結那條會紅）。TMDB adapter 補詳情四支端點，**7 份 fixture 對真 API 錄**；`NotFoundError` 讓「這個 id 不存在」與「TMDB 壞了」分得開。`/media/:id` 走 `/impeccable shape`（`docs/specs/m1/media-detail-shape.md`，使用者拍板三個問題），探索牆的每一格終於是連結。順手收掉兩處共用：`DiscoverProblem` → `TmdbProblem` + `TmdbNotice`、`Cutaway` 移進 `components/`。520 個後端測試 + 138 個前端測試綠燈；**對真的 `api.themoviedb.org` 實跑**：SPY×FAMILY 4 季 53 集、S02E01 的絕對編號是 #26，深淺兩主題 336 個文字元素最低 5.71:1，390px 無橫向捲動。實跑當場抓到兩個缺陷（集表撐寬整頁、資料夾名那一列的 term 用錯變體）並修掉 | `/implement docs/tickets/018-m1-05-parser-skeleton.md` |

### 這張票的決定與偏差

- 2026-09-09 票 04：**`media.tracked` 是欄位，不是「有沒有這一列」**。點進詳情頁就會寫下一列——快照要有地方放，而 `tmdb_cache` 是探索牆的一小時快取、規則完全不同（plan §8.3）。連帶把 `folder_name` 的凍結點定死在**追蹤那一刻**：還沒追蹤時它跟著 TMDB 的標題走（畫面上是「將會是」的預覽，PRODUCT.md 原則 2「動手前先給看」），`tracked` 一旦是 true 就再也不動。plan §2.2 已補；兩個方向各有一條測試，拿掉那個 `if not row.tracked:` 守衛時凍結那條會紅。
- 2026-09-09 票 04：**季集只取英文那一輪**，詳情才打兩輪。理由是集名會進檔名（plan §5 的 `{episode_title}`），中文集名放進去等於讓磁碟上的檔名跟著 UI 的語言跑。所以一部四季的作品是 2（詳情兩種語言）+ 4（每季一次）+ 1（absolute group）= 7 個請求，24 小時一次。plan §8.3 已補。
- 2026-09-09 票 04：**TMDB 詳情的 append 拿掉 `external_ids` 與 `release_dates`**，推翻 plan §8.3 原本列的兩個。理由是快照裡沒有任何欄位讀它們，而 `release_dates` 每部電影是一百多筆各國上映日（2026-09-09 實測 138 筆）。要用時再加回來，plan §8.3 已同步。
- 2026-09-09 票 04：**絕對編號要從 0-based 的 `order` 推**，不是 episode group 裡的 `episode_number`——後者保留播出序原值，所以 SPY×FAMILY 的 S02E01 在 group 裡仍然是 `episode_number: 1`，而它是絕對第 26 集（對真 API 實測並錄成 fixture）。同一部作品有五個 episode group，只有 `type: 2` 是絕對編號。brief §20.3、plan §8.3 已補。
- 2026-09-09 票 04：`DiscoverProblem` 更名 `TmdbProblem` 並新增 `not_found`，訊息塊收成共用的 `TmdbNotice`（`discover/DiscoverNotice.tsx` → `components/TmdbNotice.tsx`，i18n 鍵 `discover.problem.*` → `tmdb.problem.*`）。理由是兩頁問的是同一台服務、四種理由的下一步也一樣；`not_found` 不給重試（那個 id 上面就是沒有作品）。`Cutaway` 也從 `setup/` 移到 `components/`——DESIGN.md 早就把它列為設計系統的元件，只是一直住在精靈底下。
- 2026-09-09 票 04：`GET /media/{id}` 順手回**相符的 Route 清單**，不要前端另外打 `GET /routes` 再自己過濾。「劇集只進得了 tvshows 媒體庫」是領域規則（`domain.collection_type_for`），放前端會變成第二份實作；型別不符擋在 track 那一支回 422，而不是等送單才發現。
- 2026-09-09 票 04 實跑：**展開的集表把整頁撐寬**（390px 實測 560px）。`<details>` 是 grid 項目而 grid 項目的 `min-width` 預設是 `auto`，所以它不肯縮到比 `min-w-[32rem]` 的表格窄，`overflow-x-auto` 那一層因此永遠沒事做。補 `min-w-0` 之後整頁 375 = 375、表格自己捲（327 / 512）。shape brief §7 本來就寫「該捲的是集表自己」，這是實跑才看得到的違反。
- 2026-09-09 票 04 實跑：`CutawayRow` 的 `code` 變體是給 **term 本身就是機器字串**的那種列（`tmdb_id`），資料夾名那一列的機器字串在 dd（dd 本來就是 `.value`），所以 term 要走 `.label`。一度兩者都給了 `code`，畫面上「Folder (frozen)」與旁邊四個大寫模板字對不齊。
- 2026-09-09 票 04 code-review：**`sanitize()` 只做 `strip()` 是這一票的缺陷，不是票 07 的欠債**。理由是 `folder_name` 在**這一票**就凍結進資料庫——`Mission: Impossible` 現在被寫成非法路徑的話，票 07 補規則時那幾列已經改不掉了。plan §5 的完整規則（移除 `/ \ : * ? " < > |` 與控制字元、連續空白合一、去尾端 `.` 與空白、≤ 200 UTF-8 位元組且不切半個字）連同八條邊界測試補在本票；票 07 接手其餘五種模板，共用同一支。
- 2026-09-09 票 04 code-review：**絕對編號一度是「這一筆排第幾」而不是 `order + 1`**，與 plan §8.3、brief §20.3 自己寫的規則相反。單一連續的 group 兩種算法一樣，所以 fixture 測不出來；group 缺號時位置會編出一個 TMDB 沒說過的號碼。已改成直接用 `order + 1`，並補一條刻意給缺號、亂序 group 的測試。
- 2026-09-09 票 04 code-review：**季數與集數把 Specials 算進去了**（顯示「4 季 53 集」，而 TMDB 自己的 `number_of_seasons` / `number_of_episodes` 是 3 / 50）。總數改成只算 `season_number > 0`；季集**清單**仍然列出 S00——那一季是真的存在，只是不進總數。
- 2026-09-09 票 04 code-review：**「快照是舊的」不可以用 `blocked`**（The One Meaning Rule：紅色只代表「在你動手之前走不下去」，而這一格的前提正是頁面照樣畫得出來）。改用 `assigned`，順帶讓掉 `blocked` 會帶的 `role="alert"`——舊快照不該打斷螢幕閱讀器。
- 2026-09-09 票 04 code-review：**快照新鮮度那一塊一度自己一個區塊，正好佔住票 08 搜尋結果表的位置**，而 shape brief §3 自己寫著「後兩票往中間插，不重排前面」。收進身分帶。同一輪把「立即重抓」的 `disabled={pending}` 拿掉（票 02b：按鈕永遠按得下去）。
- 2026-09-09 票 04 code-review：三處逐字複製的 ghost 連結類名收成 `GHOST_LINK`，兩處「admin 給連結／否則叫管理員」收成 `SetupHint`——後者正是這一輪自己說「各寫一份遲早會走樣」卻又抄了一次的那條規則。保序去重也寫了兩份（adapter 與 services），收成 `adapters.tmdb.unique_titles`。
- 2026-09-09 票 04 code-review：Route 下拉用 `useState(media.default_route_id)` 只取初值，追蹤成功或 refresh 之後會停在舊值。改成「使用者這一輪動過就用他的選擇，沒動過就跟著資料走」。
- 2026-09-09 票 04 code-review：識別欄位的標籤說「首播 / 上映」而值只有年份。`first_air_date` 早就在快照裡，補進 `MediaOut` 並顯示整個日期。
