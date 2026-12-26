---
status: done
phase: 6
feature: 安裝精靈
---
# 換一台 qBittorrent 之後 Route 自動重查，健康頁不再假綠

- 換到另一台 qBittorrent 之後，健康頁 BTH 3 寫「已繫上 3 條 Route」，三條 Route 卻都是「尚未檢查」。新那一台一個分類都沒有，送單會失敗（審計沒有實測送單）。
- 要到「媒體庫路徑」逐條展開、按「重新檢查」，三條就是 6 次點擊；換台成功的畫面也沒有指路。
- 換回套件內之後，Route 是 5/6（探針那一條「尚未執行」），一樣算綠。
- 精靈剛完成就打開健康頁，四個泊位都是「尚未檢查」、「沒有紀錄」；但完成精靈時，明明已經照頁序再驗過一次。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼（審計實跑）

- 換到另一台 qBittorrent 之後，健康頁 BTH 3 寫「已繫上 3 條 Route」，三條 Route 卻都是「尚未檢查」。新那一台一個分類都沒有，送單會失敗（審計沒有實測送單）。
- 要到「媒體庫路徑」逐條展開、按「重新檢查」，三條就是 6 次點擊；換台成功的畫面也沒有指路。
- 換回套件內之後，Route 是 5/6（探針那一條「尚未執行」），一樣算綠。
- 精靈剛完成就打開健康頁，四個泊位都是「尚未檢查」、「沒有紀錄」；但完成精靈時，明明已經照頁序再驗過一次。

## Approach

1. **泊位的總狀態照 Route 的實際結論算**：任何一條 Route 是「尚未檢查」，或有纜繩「尚未執行」，BTH 3 就不能顯示「已繫上」。要用一個說真話的狀態，例如「要重新檢查」，並附一顆鍵。
2. **換 qBittorrent 成功之後，自動對每一條 Route 重跑檢查**（分類建在新那台），沿用頁 3 的逐條進度。換台成功的畫面說「正在重新檢查 N 條 Route」，結果出來前送單照現有規則擋下。
3. 「媒體庫路徑」設定頁加「全部重新檢查」。
4. **完成精靈時已經驗過的結論寫進健康紀錄**，健康頁一打開就有「上次檢查：剛才」。
5. 探針那一條從沒問過時，不算進「已繫上」。這會修正票 50 只處理了「沿用」的那一半；畫面照票 50 的寫法說明。

## Done when

- [x] 整合測試（雙向）：換台後總狀態不是「已繫上」，重查完才是；探針從沒問過時不是綠；完成精靈後健康紀錄有時間
- [x] vitest：健康頁與設定頁的狀態文字、「全部重新檢查」
- [x] 實跑（repo 外隔離環境）：套件內 → 既有 → 套件內各換一次，健康頁截圖；換台後直接送單，記下結果
- [x] 全部檢查、test、前端 e2e 綠燈；plan §9.5、brief §16.4 同步；progress.md 記一行

## References

- `docs/research/usability-audit-2026-10-07.md` §3 S4（換台那幾列）、S3〈完成後的健康頁〉、§8 P1-3、P2-17；截圖 s4-09、s4-12、s4-18；brief §16.4〈換一台時〉；plan §9.5；M4 票 50（沿用上一次結論）、票 43（頁 3 的進度輪詢）

## Evidence

舊流程在 `3dad82a5`（2026-10-08）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-08 實跑（repo 外 `C:\Users\Roxy\berth-t59`，專案 `berth-t59`、port 3xxxx、工作樹 image `berth:t59`；另起 `berth-t59-mine-qbittorrent` 當既有那一台，帳密在同目錄的 `CREDENTIALS.md`）：頁 1–4 真的走（套件內三台、頁 3 自動 6 / 6、頁 4 加 5 個推薦站）；**頁 5 沒有真的 TMDB key，在容器內把 `setup.tmdb` 寫成已驗證**（與本票無關，BTH 5 的「已驗證」因此不是真的）。截圖在 `.playwright-mcp/t59-*.png`（gitignored）。
  - 完成精靈立刻開健康頁：四格「已繫上」，「上次檢查 3 秒前」（t59-1）。
  - 套件內 → 既有（設定 → qBittorrent）：「正在重新檢查 3 條 Route」、逐條「第 3 / 6 條 · qBittorrent 讀得到 Berth 寫的檔案」，約 8 秒後「3 / 3 條 Route 通過」（t59-2、3）；新那台有三個 `berth-` 分類；健康頁全綠（t59-4）。
  - 既有 → 套件內：同上，3 / 3（t59-8）；健康頁全綠（t59-9）。
  - **換台後直接送單**（經 API 換台、不跑自動重查，馬上 `POST /api/jobs`，三條 Route 都是 `unknown`、明細清空）：200 `submitted`。把新那台的 `berth-*` 分類全刪掉再試一次：送單自己 `createCategory berth-movies` 後送出，torrent 落在 `berth-movies`、save path 與未完成目錄都對（Berth log 11:27:46）。送單規則因此不改（見 progress 偏差）。
  - 這時健康頁 BTH 3 與 Route 區塊是「要重新檢查」、管理員有「全部重新檢查」（t59-6）；按下去逐條進度，跑到一半時另兩條是迴圈剛跑過的「要重新檢查 · 5 / 6 通過」——探針沒問，不算綠——跑完全綠（t59-7）。
  - Route 設定頁三條「要重新檢查」→「全部重新檢查」→「3 條 Route 都重新檢查過了。」（t59-10、11）。
  - code-review 之後重建 image 再跑：換到另一台重查一次，同一台只改帳密不重查（`POST /routes/check` 計數 1 → 1）。
- code-review（兩軸 opus）處理掉的：同一台改帳密也觸發全部重查（會白問探針、觸發「完成時執行外部程式」；改成只在來源或位址變了時，與後端 `moved` 同一條）；全部停用的 Route 被說成「要重新檢查」（改看啟用中的）；「都接上新的這一台了」在有 `unknown` 時說錯；一般使用者看到「要重新檢查」沒有指路（補「請管理員來看」）；`_check_routes` 炸了的行為改變沒有測試（補）；`record_setup_results` 的 docstring 說成「再問了一次」；前端「探針從沒問過」兩處各自推導（收成 `probeUnasked`）、`needsRecheck` 與文案條件重複（`routesNeedRecheck`）、兩頁各寫一次的按鈕（`RecheckAllButton`）。
- 未處理（判斷題，留著）：`record_setup_results` 讀 `SetupSettings` 的內部欄位（Feature Envy）——改由 setup 組好 `ServiceHealth` 要讓 setup 認得健康紀錄的形狀，兩邊一樣多知識；`complete_setup` 先寫健康紀錄再寫完成，後者失敗時健康紀錄已寫（它說的是真的結論，無害）；換台畫面每條 Route 只畫 `CheckTally` 而不是頁 3 的整份纜繩清單——頁 3 的「逐條進度」就是這一行（票 43），整份清單在「媒體庫路徑」。

## 舊流程的資料

- 舊編號：M4 票 59（`.scratch/m4/issues/59-health-tells-the-truth-after-switch.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-08 | M4 59 換一台 qBittorrent 之後 Route 自動重查，健康頁不再假綠 | **Route 的總結照實算**：`routes._verdict` 有一條紅就紅、每一條都問到結論才綠，健康迴圈沿用不到探針結論（從沒問過、換台作廢）的 Route 是 `unknown`，畫面「要重新檢查」（`routeHealthLabel` / `probeUnasked`）；`HealthSettings.routes` 拿掉，總結每次從 `routes` 表算（`read_health`、匿名 `GET /health`），換台之後 BTH 3 不再停在「已繫上」。**新端點 `POST /routes/check`**（全部重新檢查、探針也問，admin）：設定 → qBittorrent 換了一台（來源或位址變了，與後端 `moved` 同一條）而新那台測過就自動送一次，`RouteRecheck` 說「正在重新檢查 N 條 Route」、逐條 `CheckTally`、跑完說幾條過了；套件內還在啟動時等之後的重新測試轉綠（`armed`）。Route 設定頁與健康頁（總結要重新檢查時、admin）有同一顆 `RecheckAllButton`，一般使用者看到「請管理員來看」。**完成精靈時把各頁存下的測試抄進健康紀錄**（`health.record_setup_results`，不連服務，迴圈比較新的那一格留著），健康頁一打開就有時間；迴圈因此一個間隔之後才跑第一輪。整合測試新檔 `test_health_truth.py`（換台雙向、從沒探過、完成精靈、炸掉的那一輪）、`test_routes_api.py` 兩條；vitest 新檔 `RouteRecheck.test.tsx` 14 條（判定各自做過變異）。實跑 repo 外 `berth-t59`（套件內 → 既有 → 套件內、換台後直接送單、全部重新檢查，票的 Comments；頁 5 在 DB 標成已驗證）。code-review 兩軸 opus，處理與留著的在票的 Comments。plan §2、§3.2、§6、§9.3、§9.5，brief §16.4，CHANGELOG 同步。全部檢查綠；pytest 3634、vitest 1402、前端 e2e 35 | 下一張 M4 票 |

### 這張票的決定與偏差

- 2026-10-08 M4 票 59：**「結果出來前送單照現有規則擋下」照現有規則做，不擋**：`jobs.check_route` 一直放行 `unknown`、只擋 `failed`（精靈剛跑完的五分鐘要能送單）；實跑確認換台後直接送單在空的新那一台照樣成功（送單自己 `ensure_category`）。票面的「擋下」是假設現有規則會擋，照字面改成擋 `unknown` 會讓探針從沒問過的 Route 收不了單；畫面照實說「還沒檢查完的放行，紅了的才擋」。
- 2026-10-08 M4 票 59：**自動重查只在設定頁、只在換了一台時**：精靈裡換台（頁 2）不跑，頁 3 本來就是閘門（`routes_ready`）；同一台只改帳密不跑——後端不作廢檢查，重查卻會白問探針、觸發「完成時執行外部程式」（code-review spec 軸抓到）。
- 2026-10-08 M4 票 59：**Route 檢查那一輪炸了不再把總結記成紅**（`HealthSettings.routes` 拿掉之後沒有地方記）：例外記 log，各條 Route 留著已 commit 的結論與時間，下一輪重跑。原本那一盞紅說的是 Berth 自己的 bug，不是 Route；`test_health_truth.py` 守著現在的行為。
- 2026-10-08 M4 票 59：**完成精靈算一次檢查**：「上次檢查」是完成那一刻、每一格是那一頁測的時間，`health_checker` 因此在完成之後一個間隔才跑第一輪（原本 30 秒內）。`test_health_checker.py` 改成一個間隔之前完成精靈。
