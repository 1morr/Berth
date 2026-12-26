---
status: done
phase: 6
feature: 安裝精靈
needs: [129, 135]
---
# 換一台 qBittorrent / Prowlarr 時列出 Berth 在舊那台留下的東西

- 換台之後，Berth 在舊那台建的分類、站、介面登入都留著，畫面只用文案說「不撤回」。
- **D6 拍板**：換台時列出 Berth 在舊那台建的東西，可以一鍵移除 Berth 建的空分類。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

- 換台之後，Berth 在舊那台建的分類、站、介面登入都留著，畫面只用文案說「不撤回」。
- **D6 拍板**：換台時列出 Berth 在舊那台建的東西，可以一鍵移除 Berth 建的空分類。

## Approach

1. 換 qBittorrent / Prowlarr 的確認框列出舊那台上 Berth 擁有的物件：`berth-*` 分類（各有幾個 torrent）、加入的站、Berth 設的介面登入。
2. 舊那台連不到時，列「Berth 記得建過的」，並說明沒辦法確認現況。
3. 一鍵移除只刪 Berth 建的、而且裡面沒有 torrent 的分類。站與登入只列出，不刪。
4. 移除是寫入命令：在 services 裡標 `@command`（M3 起的規則）。

## Done when

- [x] 整合測試：確認框的清單只含 Berth 擁有的物件；使用者自己的分類不出現
- [x] 整合測試（雙向）：空的 `berth-*` 分類會被移除；有 torrent 的、或不是 `berth-*` 的不會
- [x] vitest：確認框列出遺留物、移除鍵的狀態；連不到舊那台時的說明
- [x] playwright 實跑換 qBittorrent，附截圖（演練情境 `healthy`，設定頁 → qBittorrent 換既有：`.playwright-mcp/t47-switch-leftovers.png`、`t47-switch-leftovers-removed.png`，目錄不進版控）
- [x] 全部檢查（`pre-commit run --all-files`）、test、前端 e2e 綠燈

## References

- `docs/research/wizard-audit-2026-10-06.md`（S2「bad-qbittorrent 留下 `berth-shows`」、§B3、「Berth 精靈哪裡不統一」第 10 條、簡化方案 E-7、改進清單 P2-5）；brief §19「精靈審計後的八項」D6、§16.4；plan §9.3

## Evidence

舊流程在 `534700e5`（2026-10-07）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

code-review（2026-10-07）已處理：白名單 `remove_categories` 補雙向變異測試；`IRREVERSIBLE` 的註解改說為什麼回不去；Route 分類查詢共用 `qbittorrent.route_categories`；元件改名 `LeftoverList`；清單 `gcTime: 0`（換台後再開確認框不會先畫上一台的清單、移除鍵對錯台）；移除連不到改成 502、畫面說「沒有移除」。

未處理（記著）：

- **移除與送單之間沒有鎖**：`jobs` 剛 `ensure_category`、還沒 `torrents/add` 時分類被刪，qBittorrent 收 add 時可能自己建一個用預設路徑的同名分類（沒查證）。時間窗只在使用者於設定頁換台確認框按移除、同時有送單的那一刻；要擋得在送單與移除之間共用鎖。
- **Prowlarr 連得到時以 `definitionName` 比對**：使用者在 Berth 加過之後自己刪掉、又以同一個定義加回來，會被列成 Berth 加的。只列不刪，影響是多列一列。
- **連不到 qBittorrent 時列的是全部 Route 的分類**：換過台之後新那台若從沒跑過 Route 檢查，其實沒建過；文案說的是「Berth 記得建過、確認不了現況」。
- `choice.switchAway.prowlarr` 與 `choice.switchWarning.prowlarr` 現在同一句：`ServiceChoice` 以 `choice.switchAway.${kind}` 動態取鍵，收斂要改那一段，不在本票。
- 精靈頁 4 換台的判準仍是 `hasResults`（頁 4 的纜繩），頁 2 改成選過就確認：既有 Prowlarr 一連上就有纜繩，加站也記在纜繩，兩者實際上等價。

## 舊流程的資料

- 舊編號：M4 票 47（`.scratch/m4/issues/47-switch-lists-leftovers.md`）
- 舊票的 Blocked by：33（「Berth 擁有的物件」定義定下來）、39（頁 4 換台也走 `POST /setup/services/{kind}` 那一條）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-07 | M4 47 換一台 qBittorrent / Prowlarr 時列出 Berth 在舊那台留下的東西 | **新模組 `services/leftovers.py`**：`read_leftovers`（`@command(READ)`，`GET /setup/services/{kind}/leftovers`）讀**現在存著的那一台**——確認框打開時它還是 Berth 在用的、按下就成了舊的；列 `berth-*` 分類與 torrent 數（`categories` + 全量 `sync` 數）、Berth 加的站、Berth 設的登入（只有記著雜湊的那一組）。連不到列 Berth 記得的：分類取自 Route、站取自新欄位 `SetupIndexer.added_sites`（加站時累積 `definitionName` → 站名，`remove_indexer` 拿掉、`_start_over` 清掉）。`remove_empty_categories`（`@command(IRREVERSIBLE)`，`DELETE /setup/services/qbittorrent/leftovers/categories`）按下時重數、只送空的 `berth-*`；adapter 新增 `remove_categories`（`torrents/removeCategories`，brief §20.2），白名單閘門只放行 `berth-*`。前端 `setup/LeftoverList.tsx` 長在 `ServiceChoice` 的兩個確認區（精靈與設定頁同一份），換台的兩句不再自己說留了什麼；頁 2 選過一台就先確認。`renderWithProviders` 改用 `wrapper`（`rerender` 保留資料層）。**實跑**：演練 `healthy`、設定頁換 qBittorrent，列出三個空的 `berth-*`、移除後清單清空並宣告。code-review 後補：白名單雙向變異、移除失敗回 502 並說「沒有移除」、清單 `gcTime: 0`（換台後不畫上一台的）、`qbittorrent.route_categories` 共用；未處理的記在票的 Comments。**檢查**：pre-commit 全綠；pytest 3552 passed（1 個 `test_plan_review_api` 在 fixture 收到 aiosqlite 的 `ResourceWarning`，單獨跑 8 passed、前一輪全跑沒出現，與本票無關）；vitest 1354 passed；前端 e2e 35 passed。 | 下一張票 |

### 這張票的決定與偏差

- 2026-10-07 M4 票 47：**移除鍵在確認框裡就生效，不等換台送出**（票面沒說時機）：取消換台也無妨——送單（`jobs` 的 `ensure_category`）與 Route 檢查都先建分類，照 Route 的路徑重建。做成換台的一部分要讓 `choose_service` 在測過新那台之後回頭連舊那台，既有表單測不過時又得保證沒刪。
- 2026-10-07 M4 票 47：**Prowlarr「Berth 加的站」改由 `SetupIndexer.added_sites` 記**（票面沒列資料來源）：頁 4 的纜繩每次加站整份換掉，記不住前一批；不寫 migration，票 47 之前加的站不列（CHANGELOG 記了）。
- 2026-10-07 M4 票 47：**頁 2 選過一台就先確認換台**（票面沒列）：原本看頁 2 的纜繩，既有 qBittorrent 自票 38 起沒有纜繩，換走時沒有確認框，清單也就沒地方出現；`choice.switchAway.qbittorrent` 那一句因此其實從票 38 起沒人看得到。
- 2026-10-07 M4 票 47：**只有換來源的確認框列遺留物，既有「改位址」不列**：票面點名的是確認框，改位址的表單沒有確認那一步；它同樣是換一台，要列的話另開票。
- 2026-10-07 M4 票 47：**分類的目錄不刪**：票面說的是分類；目錄在共用根目錄底下、可能有已完成的檔案或硬鏈接來源，Berth 不在這裡判斷。
