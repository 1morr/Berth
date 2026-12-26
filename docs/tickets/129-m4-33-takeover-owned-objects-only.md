---
status: done
phase: 6
feature: 安裝精靈
needs: [128]
---
# 接管＝只管 Berth 擁有的物件：名詞表、brief 與寫入白名單閘門

- `CONTEXT.md` 的定義已經過時。它寫既有服務「只做檢查，不寫它的帳密、不改它的全域偏好、不替它加索引站，改動一律要按鈕確認」。
  實際上 Berth 會建 API key「Berth」、建 `berth-*` 分類、加 Berth 路徑；票 20 起也能加站；票 08 之後沒有獨立的確認鍵。
- **D1 拍板**：接管＝只建立與管理 Berth 擁有的物件，套件內與既有共用同一條。兩者只差在套件內由 Berth 讓服務有人登得進去：Jellyfin 管理員、介面登入、白名單、掛載的 key。
- 這條規則現在沒有閘門。票 05 的事故（覆寫使用者 Prowlarr 的登入）就是同一類錯。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼（2026-10-06 審計）

- `CONTEXT.md` 的定義已經過時。它寫既有服務「只做檢查，不寫它的帳密、不改它的全域偏好、不替它加索引站，改動一律要按鈕確認」。
  實際上 Berth 會建 API key「Berth」、建 `berth-*` 分類、加 Berth 路徑；票 20 起也能加站；票 08 之後沒有獨立的確認鍵。
- **D1 拍板**：接管＝只建立與管理 Berth 擁有的物件，套件內與既有共用同一條。兩者只差在套件內由 Berth 讓服務有人登得進去：Jellyfin 管理員、介面登入、白名單、掛載的 key。
- 這條規則現在沒有閘門。票 05 的事故（覆寫使用者 Prowlarr 的登入）就是同一類錯。

## Approach

1. 改寫 `CONTEXT.md` 的 Existing service 與 Bundled service，用報告 §B2 結尾的說法。
2. 改寫 brief §16.3 開頭的條列與 §16.4，把報告 §B3 的「物件 × 套件內 / 既有 × 能不能撤回」表收進 §16.4。
   一併修掉 brief:519（「偵測套件內…」）與 brief:123（「路徑字串可以是 `/data` 以外」）。頂端「待改寫」那句裡 D1 的部分拿掉。
3. README 各服務概述（BTH 1–3）照實作改寫：既有 Jellyfin 的 Berth 路徑併進「建立並檢查」、頁 1 會建 API key。
   BTH 4 的敘述留給 37 與 44。
4. **閘門**：整合測試跑完整個精靈（套件內與既有各一輪）。Fake 後端收到的每個寫入請求，都要落在一張白名單裡：
   Berth 擁有的物件，加上只限套件內的 bootstrap（Jellyfin 初始設定、介面登入）。既有那一輪的 bootstrap 只允許「那台 Jellyfin 還沒初始化」這一個例外。
   已有的前端 `existing.spec` 寫入清單若能涵蓋，沿用並擴充，不另起一份。

## Done when

- [x] `CONTEXT.md` 與 brief §16.3、§16.4 用同一套說法描述「Berth 只管自己擁有的物件」，兩者不互相矛盾
- [x] 寫入白名單閘門測試在測試檔內做雙向變異驗證：既有那一輪多送一個全域偏好要變紅，改無關命名不變紅
- [x] 報告「文件與實作不符」表中這張負責的四列（CONTEXT:110-112、brief:519、brief:123、README:28）都已改
- [x] progress.md「偏差與決定」記一行
- [x] 全部檢查（`pre-commit run --all-files`）、test 綠燈

## References

- `docs/research/wizard-audit-2026-10-06.md`（§B 全部、「文件與實作不符」的 `CONTEXT.md:110-112`、brief:519、brief:123、README:28 四列、改進清單 P1-1）；brief §19「精靈審計後的八項」D1、§16.3、§16.4；`CONTEXT.md` 的 Existing / Bundled service

## Evidence

舊流程在 `c67a16d9`（2026-10-06）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

2026-10-06 code-review（Standards 與 Spec 兩軸）沒有處理的發現：

- README〈選「既有」的條件〉仍寫「同一個容器路徑（例如三個都是 `/data`）」，比 brief §4.4 的「固定 `/data`」寬。那一段的改寫屬於審計 P1-6，留給那張票。
- README 服務表下新加的總述說既有 Prowlarr 也能加「你勾選加入的站」（票 20 起的實際行為），表裡 BTH 4 既有那一欄仍是「用你已經有的站」。BTH 4 的敘述照票面留給 37、44。
- `ok`、`under`、`methods` 這幾個測試 helper 名字偏短（Mysterious Name，判斷題）：只在這個檔案裡用、用法一眼看得出，不改。
- 測試從 `test_setup_api.py` 匯入 `_choose`、`_seen`、`_set_paths` 這幾個私有 helper：鄰近的測試檔已有同樣做法，不算違規。

## 舊流程的資料

- 舊編號：M4 票 33（`.scratch/m4/issues/33-takeover-owned-objects-only.md`）
- 舊票的 Blocked by：32（套件內 qBittorrent 不寫全域鍵之後，這條定義才對兩種來源都成立）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-06 | M4 33 接管＝只管 Berth 擁有的物件：名詞表、brief 與寫入白名單閘門 | **定義**（brief §19 D1）：`CONTEXT.md` 的 Existing / Bundled service 改成「只建立與管理 Berth 擁有的物件」，套件內同一條、只多讓服務登得進去的 bootstrap；brief §16.3 開頭的條列與 §16.4 同一套說法，§16.4 收進審計 §B3 的「物件 × 套件內 / 既有 × 能不能撤回」表（qBittorrent 全域偏好那一列照票 32 改成兩種都不寫）。順手修審計「文件與實作不符」的四列：CONTEXT:110-112、brief:519（精靈頁序，不再寫偵測）、brief:123（容器路徑固定 `/data`）、README BTH 1–3（既有 Jellyfin 頁 1 建 API key、Berth 路徑併進「建立並檢查」），README 服務表下加一段兩種來源的總述。**閘門** `tests/integration/test_setup_owned_writes.py`：整個精靈經 API 跑套件內一輪、既有兩輪（Jellyfin 初始化過與還沒），三台替身上 `WRITES` 列的方法換成先記一筆再照做（丟例外的也記），每一筆對白名單 `ALLOWED`；`unclassified` 守著三個 adapter 介面的每個方法都歸了讀或寫。測試檔內變異：既有那一輪頁 2 多送 `save_path` 要紅、已初始化的既有 Jellyfin 收到初始設定要紅、Jellyfin 還沒初始化的例外不延伸到 Prowlarr 登入、介面多一個沒分類的方法要紅；改媒體庫與擁有者名字、位址多一個結尾斜線、同一個方法改排版不紅。code-review 的發現大多當場修（撞名的 `Round` / `Ledger` 改 `Premise` / `Made`、判斷式不帶副作用、CONTEXT 的例外補上初始設定），其餘記在票的 Comments。全部檢查綠；pytest 3495 | `/implement docs/tickets/129-m4-33-takeover-owned-objects-only.md` |

### 這張票的決定與偏差

- 2026-10-06 M4 票 33：**白名單閘門在替身 adapter 那一層，不沿用前端 `existing.spec` 的寫入清單**（票面「若能涵蓋」）：那份清單記的是瀏覽器對 Berth 的 `/api/setup/*`，看不到 Berth 對服務送了什麼。範圍因此只到三個服務 adapter 上的寫入，預置的白名單、掛載的 key 不在裡面（brief §16.4 那一句寫明）。
- 2026-10-06 M4 票 33：**「Berth 擁有的物件」比 D1 列的四樣多三樣**：套件內清單上的媒體庫（只在套件內；既有那一台只加 Berth 路徑）、檢查用的探測 torrent 與探測檔（校驗、移除只對 Berth 剛加的那一個）、套件內移除的站（只能是 Berth 加的）。都是實作本來就做、而且不動使用者原有東西的，名詞表與 brief §16.4 一起寫進去。
- 2026-10-06 M4 票 33：**既有服務的例外是「建管理員並跑完初始設定」**，不只建管理員（D1 原文只列套件內的 bootstrap）：還沒初始化的那台 Jellyfin，語言、地區、遠端存取在畫面上問了才設（M4 票 18），CONTEXT 與 brief §16.3、§16.4 同一句。
- 2026-10-06 M4 票 33：**brief §4.4 推翻「路徑字串可以是 `/data` 以外的任何值」**：三個根目錄是固定值、沒有設定可改（`models.setting.PathSettings`），既有服務也要把共用父目錄掛在 `/data`。
