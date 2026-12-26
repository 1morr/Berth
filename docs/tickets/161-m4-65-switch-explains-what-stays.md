---
status: done
phase: 6
feature: 安裝精靈
needs: [155]
---
# 換台時說清楚留下了什麼：做種中的 torrent、白名單、移除的時機

- 換到另一台 qBittorrent 時，做種中的 torrent 留在舊那台，Berth 不再追蹤，也沒有任何提示；換台框只寫「berth-movies　1 個 torrent」，Job 仍是「已入庫」。
- 換台框列了 Berth 設的介面登入，但沒列 Berth 預置的免密白名單（套件內那一台的設定檔裡）。
- 「移除空的 berth- 分類」在確認換台**之前**就生效；之後取消換台會怎樣沒驗證（送單會重建分類，但使用者看不出來）。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼（審計實跑）

- 換到另一台 qBittorrent 時，做種中的 torrent 留在舊那台，Berth 不再追蹤，也沒有任何提示；換台框只寫「berth-movies　1 個 torrent」，Job 仍是「已入庫」。
- 換台框列了 Berth 設的介面登入，但沒列 Berth 預置的免密白名單（套件內那一台的設定檔裡）。
- 「移除空的 berth- 分類」在確認換台**之前**就生效；之後取消換台會怎樣沒驗證（送單會重建分類，但使用者看不出來）。

## Approach

1. 換台框對有 torrent 的分類說清楚：
   - 「這 N 個 torrent 會留在舊那一台繼續做種，Berth 換台之後不再追蹤它們；已經入庫的檔案不受影響。」
   - 舊那台關掉，做種就停。
2. 已入庫的 Job 詳情，在追蹤的 qBittorrent 已經換掉時說一句「做種的 torrent 在原本那一台」。
3. 套件內那一台的免密白名單也列進「留在那裡的東西」，說明它在哪裡、怎麼關（照票 53 的措辭）。
4. 「移除空分類」改成跟著「確認換台」一起做：換台框裡是勾選，不是立即執行的按鈕。取消換台就什麼都不動。
   - 換台框的寫入照票 47 的白名單閘門。

## Done when

- [x] 整合測試：取消換台不移除任何分類；確認換台才移除勾選的空分類（雙向）（`test_setup_leftovers.py::TestRemoveEmptyCategoriesOnSwitch`：勾了換台、沒勾、只開框、新那台測不過、同一台、確認前進來的 torrent、原本那台沒答上來；API 一輪含 502；白名單閘門的既有那一輪加上換台並勾選，`remove_categories` 第一次經真實路徑被記到）
- [x] vitest：換台框的新文案與勾選（zh-Hant 與 en）（`ServiceChoice.test.tsx` 換台那一組、`JobDetailPage.test.tsx`、`auditCopy.test.ts` 的白名單措辭）
- [x] 實跑：有做種中的 torrent 時換台 → 取消一次 → 確認一次，舊那台的分類與 torrent 狀態，附截圖（演練情境 `import`：`.playwright-mcp/t65-1-switch-box.png`、`t65-2-after-cancel.png`、`t65-3-switched.png`、`t65-4-job-detail.png`，目錄不進版控；限制見 Comments）
- [x] 全部檢查、test、前端 e2e 綠燈；brief §16.4 同步；progress.md 記一行

## References

- `docs/research/usability-audit-2026-10-07.md` §3 S4（qBittorrent 套件內 → 既有、做種中的那部電影）、§8 P1-4、P2-9；截圖 s4-06、s4-07、s4-10、s4-11；brief §16.4〈換一台 qBittorrent / Prowlarr 時〉；M4 票 47

## Evidence

舊流程在 `01a21173`（2026-10-14）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**實跑**（演練情境 `import`、設定 → qBittorrent）：送單入庫後 torrent 在 `berth-anime` 做種（`stalledUP`）。換台框列出 `berth-anime` 1 個 torrent、`berth-movies` / `berth-tv` 空的、免密白名單與關法、「這 1 個 torrent 會留在原本那一台…」、預設不勾的「換台時一併移除 2 個空的 berth- 分類」。勾了再取消：沒有任何非 GET 的 `/api` 請求，三個分類都在，重開時勾選已收回。勾了並以 `http://192.168.1.10:8080` 確認：請求帶 `remove_empty_categories: true`、200；之後那一台只剩 `berth-anime`（1 個 torrent，仍 `stalledUP`）；Job 的 `previous_client` 是 `http://qbittorrent:8080`，詳情頁說「做種的 torrent 在原本那一台」。**限制**：演練伺服器上新舊兩台是同一個替身物件，畫面分不出「舊那台」與新那台；「移除的是舊那台、新那台不動」由整合測試以兩個替身守（`qbittorrent_elsewhere`）。

code-review（2026-10-14）已處理：CHANGELOG 補一條（含刪掉的 `DELETE …/leftovers/categories`）；brief「測不過什麼都不動」只對換成既有成立（套件內照舊先存再測）；做種文案涵蓋下載中的 torrent（「做種的照樣做種、下載中的照樣下載」）；移除了哪幾個寫進 log；`JobOut.previous_client` 註解寫明每個狀態都填、畫面只對已入庫說。

未處理（記著）：

- **設定頁「改位址」從一台既有換到另一台既有**：後端照樣算換台（Route 檢查作廢），但不走換台框，看不到做種說明、也勾不了移除。票 47 起就是這樣。
- **換台後還在下載中的 Job**：torrent 留在原本那一台，新那一台上找不到，poller 會開 `client_removed`；換台框只說「下載中的照樣下載」，沒說那幾筆之後會變成待處理。
- **「改位址」到同一台 qBittorrent 的另一個位址**（IP 換了）：Berth 也當成換台，Job 詳情會說「在原本那一台」——與 Route 檢查作廢是同一個判斷。
- 判斷題沒動：`ServiceChoice` 收起換台區的三處重設（各帶不同的額外狀態）；`categories_not_removed` 在 `ExistingForm` 排除、在換台區接住兩處判斷；`seeding_*` 與 `seedingUnknown` 後半句相同。

## 舊流程的資料

- 舊編號：M4 票 65（`.scratch/m4/issues/65-switch-explains-what-stays.md`）
- 舊票的 Blocked by：59（換台後自動重查那一段先做好，這張只管換台框與舊那台）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-14 | M4 65 換台時說清楚留下了什麼：做種中的 torrent、白名單、移除的時機 | **後端**：`choose_service(..., remove_empty_categories=)` / `ChoiceIn.remove_empty_categories`——新那一台測過之後、存下之前呼叫 `leftovers.remove_empty_categories`（確認時重數，回移除了哪幾個、寫 log）；沒換台不作數，不是 qBittorrent 422；原本那一台沒答上來是 `ChoiceRefusal.CATEGORIES_NOT_REMOVED` 502、不換台。刪 `DELETE /setup/services/qbittorrent/leftovers/categories`。`JobView/JobOut.previous_client`：最後一次 `submitted` 事件的 `client` 與現在的 `QbittorrentSettings.base_url` 不同時是它（`_related` 多一次批次查詢，筆數不變）。**前端**：`LeftoverList` 的移除鍵改成預設不勾的 `Checkbox`（由 `ServiceChoice` 持有、跟著確認換台送、取消收回），加做種一句（連不到時不說數目）、原本那一台是套件內時列免密白名單與 WebUI 關法（`auditCopy.test.ts` 守票 53 的措辭）；`categories_not_removed` 在換台區就地說；Job 詳情對已入庫的那一筆說做種的 torrent 在原本那一台。**閘門**：`test_setup_owned_writes.py` 既有那一輪加上換台並勾選，`remove_categories` 第一次經真實路徑被記到（審計 R1 G5）。替身工廠多 `qbittorrent_elsewhere`（不同位址是不同台）。brief §16.4、plan §6、CHANGELOG 同步。**實跑**：演練 `import`，送單入庫後換台 → 取消（零寫入、分類都在）→ 勾選確認（只剩 `berth-anime` 與做種中的 torrent，Job 詳情那一句），截圖 `.playwright-mcp/t65-*.png`；新舊兩台在演練伺服器是同一個替身，限制記在票的 Comments。code-review 已處理的與未處理的記在票。**檢查**：pre-commit 全綠；pytest 3969 passed；vitest 1818 passed；前端 e2e 35 passed。 | 下一張票 |

### 這張票的決定與偏差

- 2026-10-14 M4 票 65：**推翻票 47 的「移除在確認框裡就做」**：移除空分類改成換台框的勾選、跟著 `POST /setup/services/qbittorrent` 一起做（審計 P2-9），舊的 `DELETE` 端點刪掉（CHANGELOG 記為刪除）。
- 2026-10-14 M4 票 65：**勾了移除而原本那一台沒答上來，整個換台不做**（票面沒說失敗時怎麼辦）：502 `categories_not_removed`，畫面說取消勾選再換一次就只換台——一起做的就一起不做，不留「換了但沒移除」的半套。
- 2026-10-14 M4 票 65：**Job 詳情的「在原本那一台」不加欄位、不寫 migration**：開工時問使用者選了「Job 加一欄」，之後查到 `submitted` 事件從 M1 起就記著 `client`，讀它更準（換回原本那一台就不說、舊的 Job 也涵蓋），改用它。
- 2026-10-14 M4 票 65：**做種那一句也說下載中的**（code-review Spec 軸）：分類裡的 torrent 不一定都下載完，文案改成「做種的照樣做種、下載中的照樣下載」。
