---
status: done
phase: 4
feature: 問題與對帳
needs: [051]
---
# `issues` 表 + 最小 reconciler + `/issues` 頁

M0 / M1 等了兩輪的載體，**端到端的最小版**：刪掉一個 library 檔 → 按對帳 → 出現一條 Issue →按「重新鏈接」修好。迴圈這一輪**只做 `library_link_missing`** 一種檢查，其餘十種在票 09；形狀先立對，第二種才便宜。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

M0 / M1 等了兩輪的載體，**端到端的最小版**：刪掉一個 library 檔 → 按對帳 → 出現一條 Issue →
按「重新鏈接」修好。迴圈這一輪**只做 `library_link_missing`** 一種檢查，其餘十種在票 09；
形狀先立對，第二種才便宜。

**資料**：`issues` 表（§2.4 的欄位），`type` 是**十一種的封閉集合**——與 M1 `issue_detected`
事件用的 `IssueType` 共用同一份。冪等鍵 `(type, subject)`，`subject` 依型別取（§2.4 那一段逐型別
寫死了取哪一欄）：同一個 `(type, subject)` 只有一筆 `open`，再偵測到就更新 `detail_json` 與
`detected_at`。

**M1 的 `issue_detected` 事件改成同時寫一列 `issues`**。事件是歷史，Issue 是「要有人決定」的那一件，
四種管線型別（`missing_files` / `client_error` / `client_removed` / `jellyfin_item_unresolved`）
從這一票起兩邊都寫。

**端點**：`GET /issues`、`POST /issues/{id}/resolve`（`{action}`，動作是 brief §9.1 那一欄的封閉
集合）、`POST /issues/{id}/ignore`、`POST /reconcile`、`GET /reconcile`。

**一輪對帳是一個可觀察的工作**（§3.2）：`POST /reconcile` 回 **202** 並給這一輪的 id，
`GET /reconcile` 回上一輪與進行中的進度，上一輪還在跑時再按是 **409 `reconcile_running`**
——不排隊，排隊的那一輪看到的會是同一份磁碟。四方各自走完才寫下 Issue，任一方問不到
（qBittorrent 掛了、Route 目錄沒掛上）就跳過那一方並在這一輪的結果上說出來，**不把「問不到」
誤判成「不見了」**（brief §16.2）。

**`/issues` 是獨立頁**（決定 3），不是健康頁的一段：健康頁是唯讀診斷，issues 要按動作。新頁面，
所以先 `/impeccable shape` 再實作（專案 CLAUDE.md 的 UI 規則）——這一頁的清單與票 06 的 `/review`
是兩份不同的清單（issues 只有 Issue，review 是五類的統一佇列），但**一列一件事**的排法要一致，
shape 時把兩邊的關係說清楚。

**`ledger.status.target_missing` 與 `library_link_missing` 是同一件事的兩個角度**：帳本那一欄
是現況，Issue 是要有人決定的那一件；resolve 之後把帳本那一欄改回 `ok` 或刪掉那一列。

## Done when

- [x] 刪掉一個 library 檔 → `POST /reconcile` → `GET /issues` 有一條 `library_link_missing` →
      按「重新鏈接」之後檔案回來、Issue 是 `resolved`、帳本那一欄回 `ok`（整合測試走完整條）
- [x] 同一個破壞連跑兩輪對帳只有一筆 `open`（冪等鍵），第二輪更新 `detail_json` 與 `detected_at`
- [x] 三個 resolve 動作都到位：重新鏈接 / 承認刪除並清帳本 / 連 complete 一起刪（第三個走票 04
      的旗標，不是另一套刪除）
- [x] `POST /reconcile` 回 202 帶 id；跑的時候再按回 409 `reconcile_running`；`GET /reconcile`
      看得到進度（哪一方比到哪、幾筆）
- [x] qBittorrent 連不上時那一方**跳過並說出來**，沒有任何 Issue 被寫成「不見了」（整合測試）
- [x] M1 的四種管線 Issue 從這一票起同時寫進 `issues`，且與事件共用同一個封閉集合（加一個型別
      到事件而沒加到表會讓 type check 或測試紅）
- [x] `user` 登入時 `/issues/*` 與 `/reconcile` 全是 403
- [x] `/issues` 頁：一列一件事、按得到動作；playwright 實跑一次修復，附截圖或文字結果
- [x] lint、type、test 綠燈

## References

- plan §2.4（`issues` 那一段，含十一種型別與冪等鍵）、§3.2（`reconciler` 那一列）、§6（issues 群組）、§7（路由清單）、§11.3 的決定 3 與 5；brief §9.1、§9.5

## Evidence

舊流程在 `e2f32eae`（2026-09-23）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- **`missing_files` 的冪等鍵改成 `job_hash`**（plan §2.4 原本列在「用路徑」那一組）。`SUBJECT_OF` 那條
  閘門在實作時當場抓到：它有**兩條偵測路徑**——Berth 自己比 complete 底下的檔案時知道少了哪幾個，
  而 qBittorrent 報 `missingFiles` 時手上一條路徑都沒有（多半正是因為它看不到那個掛載）。同一種型別
  的 subject 不可以看呼叫端而定。plan §2.4 與 progress.md 已同步。
- **`subject` 是一個存下來的欄位**，plan §2.4 的欄位表上沒有它：取出來的值要落在某處，partial unique
  index 才守得住冪等鍵。plan §2.4 已同步。
- **「連 complete 一起刪」四個旗標全勾，含 `purge`**。不 `purge` 的話帳本那幾列會讓下一輪對帳再開一批
  `library_link_missing`——使用者剛決定過的那一件會自己回來。拿掉 `purge` 讓兩條測試變紅（實跑確認）。
- **每日 04:00 的排程做了**（plan §3.2 的 `reconciler` 那一列），票上沒有它的驗收條件。它與
  `POST /reconcile` 按的是同一個 `ReconcileRunner`，所以「一次只有一輪」只有一份判斷。
- **留給票 09**：其餘十種檢查、它們的 `ISSUE_ACTIONS`（現在是空 tuple），以及
  `tests/unit/test_issue_types.py::test_the_only_type_with_actions_this_round_is_the_missing_link`
  ——那一條是**刻意會過期的**，票 09 加第二種型別時要跟著改，而改它的人正好會看到「新的那一種也要
  決定按得了什麼」。
- **留給票 06**：`/review` 做出來之後，把 `IssueRow` 與 `ReviewRow` 共用的那一列抽成 `QueueRow`
  （使用者 2026-09-22 拍板：先自建，有兩個真實案例再抽）。

### `/code-review` 的發現

兩軸各跑一次（Spec 與 Standards）。**修掉的六條**：

1. **`opened` / `updated` 數錯**（Spec）。原本從帳本的舊狀態推，而被 `ignore` 過的那一列仍然是
   `target_missing`——下一輪 `record_issue` 開的是新的一筆，報告卻說「更新 1 件」。改成由
   `record_issue` 回報它真的做了什麼（`Recorded.opened`），補 `TestWhatTheRunCounts` 兩條；
   把舊邏輯放回去會讓其中一條紅（`assert (0, 1) == (1, 0)`，實跑確認）。
2. **型別色塊塗紅**（Standards，硬性違規）。型別是**分類**不是狀態，DESIGN.md 的 The Role Is Not
   A State Rule 要中性色塊，而 The One Meaning Rule 說紅只代表阻擋。改成 `deck` 底 `ink` 字。
3. **render 期 `invalidateQueries`**（Standards）。`ReconcileBanner` 在 component body 裡失效查詢，
   會 refetch → 重繪 → 再失效地一直打 `/issues`。改成 `useEffect` 認「`last` 換了一輪」——
   每日 04:00 那一輪沒有人按，它開出來的東西一樣要出現。
4. **「Berth 的 torrent」判準寫了兩份**（Standards）。poller 與對帳問的是同一個問題（plan §3.2 的
   兩道篩子的聯集），抽成 `services/qbittorrent.managed()`，兩邊都改走它。
5. **整張帳本一輪讀兩次**（Standards）。`_countable` 與 `_check_library_links` 各跑一次
   `_entries_under`，連 `fs.is_within` 都算兩遍。問媒體庫那一方時讀一次，存進 `_Survey`。
6. **閘門宣稱指到不存在的檔案**（Spec）。`SUBJECT_OF` 與 `ISSUE_ACTIONS` 的註解寫
   `tests/unit/test_issue_subjects.py`，實際是 `test_issue_types.py`——不準的宣稱會讓下一個人
   不去檢查。順手把 `unknown_torrent` 的歸屬講清楚（brief §9.1 算它對帳七種，但今天寫它的是
   poller；票 09 之後兩個生產者共用同一個冪等鍵）。

另外移掉三個沒有呼叫端的東西：`_Survey.report()`、`services/issues.read_issue()`、
`ReconcileReport.running`（產品端用 `finished_at`，只有測試讀它）。

**看過但沒改的兩條**：

- **五種型別還沒有 producer**（Standards 列為硬性違規）：`source_missing` / `inode_mismatch` /
  `orphan_complete` / `unmanaged_library_file` / `job_without_files` 只出現在兩張表與 i18n。
  **保留**：十一種是票面要求（驗收第 6 條要「加一個型別而沒加到表就紅」），而那兩張表的涵蓋閘門
  正是為票 09 立的。i18n 那 20 條字串一起留——型別是封閉集合而畫面照它挑句子，票 09 補檢查時
  少一句會在畫面上露出一條 i18n key。
- **`unknown_torrent` 也寫進 `issues`**（Spec 列為範圍蔓延）：票面說「四種管線型別」，但它同樣是
  M1 已經在寫的 `issue_detected` 事件，而票面那一句是「M1 的 `issue_detected` 事件改成同時寫一列
  `issues`」。留著；`test_issue_types.py` 的兩個集合已改成照 brief §9.1 分。

## 舊流程的資料

- 舊編號：M2 票 05（`.scratch/m2/issues/05-issues-reconciler.md`）
- 舊票的 Blocked by：04（`library_link_missing` 的「連 complete 一起刪」走 `delete_job` 的旗標；
`/issues`、`/reconcile` 的 admin 門禁沿用票 04 立起來的規則）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-22 | M2 05 `issues` 表 + 最小 reconciler + `/issues` 頁 | **M0 / M1 等了兩輪的載體端到端跑通**：刪掉一個 library 檔 → 按「立刻對帳」→ 出現一條 `library_link_missing` → 按「重新鏈接」修好（playwright 對新的 `issues` 情境實跑：檔案回來且與來源**同一個 inode**，不是複製）。`issues` 表的冪等鍵 `(type, subject)` 由**資料庫**守著——partial unique index 只蓋 `status = 'open'`，所以決定過的留著當歷史，而同一條路徑第二次出問題仍然問得到人。**一輪對帳先把四方各自問完才寫 Issue**：任一方問不到就跳過那一方並在結果上說出來，而媒體庫那一方**逐 Route** 問得到——一條沒掛上不讓其餘幾條停擺，也不會把整個媒體庫報成失蹤（brief §16.2；這是整張票最容易靜靜壞掉的地方，兩條整合測試釘著它）。三顆按鈕都走既有原語：重新鏈接走 `fs.link` 與 Route 守衛，「連 complete 一起刪」走票 04 的 `delete_job` **四個旗標全勾**（含 `purge`，否則帳本那幾列會讓下一輪再開一批同樣的 Issue——拿掉 `purge` 讓兩條測試變紅，實跑確認過）。M1 的四種管線 Issue 從這一票起兩邊都寫（事件是歷史，Issue 是要有人決定的那一件），共用同一個 `IssueType`。`POST /reconcile` 回 202、`GET /reconcile` 可輪詢、跑的時候再按是 409；每日 04:00 的排程在 `pipeline/reconciling.py`，「一次只有一輪」的判斷住在 `services`（`api` 不可以 import `pipeline`，import-linter 當場抓到）。`/issues` 是獨立頁（決定 3），`/impeccable shape` 寫在 `docs/specs/m2/issues-shape.md`，使用者拍板三件事：列元件先自建、票 06 再抽共用；對帳控制項放頁首橫幅；破壞性動作就地確認並說清楚單位是**整筆下載**。**後端 1843 + 前端 502 測試綠燈**；`user` 登入時導覽沒有入口、`/issues` 轉去 `/health?denied=true`、兩支 API 都是 403（瀏覽器實跑）。`missing_files` 的 subject 與 plan 原文不同，見下方偏差。**`/code-review` 兩軸各抓到真缺陷**：Spec 抓到 `opened` / `updated` 是從帳本舊狀態推出來的——被 `ignore` 過的那一列仍是 `target_missing`，下一輪開的是新的一筆而報告說「更新」（改由 `record_issue` 回報，補兩條測試，把舊邏輯放回去會紅）；Standards 抓到型別色塊塗紅違反 The Role Is Not A State Rule（型別是分類不是狀態）與 render 期 `invalidateQueries` 會一直打 `/issues`（改 `useEffect`，瀏覽器實測 6 秒內停在 2 次請求）。另外把 poller 與對帳重複的「Berth 的 torrent」判準抽成 `services/qbittorrent.managed()`、帳本一輪只讀一次、移掉三個沒有呼叫端的東西 | 提醒使用者開新 session；`/implement docs/tickets/053-m2-06-review-audit.md` |

### 這張票的決定與偏差

- 2026-09-22 M2 票 05：**`issues.subject` 是一個存下來的欄位**，plan §2.4 的欄位表上原本沒有它。那一段說的是「`subject` 依型別取哪一欄」，而「取」這個動作要有結果落在某處，唯一索引才守得住冪等鍵；算在 Python 裡再查一次的話，兩個呼叫端同時偵測到同一件事就會寫出兩筆 `open`。取哪一欄仍然只有一份定義（`domain.SUBJECT_OF`）。plan §2.4 已同步。
- 2026-09-22 M2 票 05：**`missing_files` 的 subject 改成 `job_hash`**（plan §2.4 原本把它列在「用路徑」那一組）。實作時 `SUBJECT_OF` 那條閘門當場抓到：它有**兩條偵測路徑**——Berth 自己比 complete 底下的檔案時知道少了哪幾個，而 qBittorrent 報 `missingFiles` 時 Berth 手上一條路徑都沒有（多半正是因為它看不到那個掛載）。同一種型別的 subject 不可以看呼叫端而定，否則「同一件事」會有兩種定義；而它的下一步（重新 recheck / 承認遺失，brief §9.1）本來就是整包 torrent 的事。少了哪幾個放在 `detail_json.missing`。plan §2.4 已同步。
- 2026-09-22 M2 票 05：**Issue 的「連 complete 一起刪」四個旗標全勾，含 `purge`**（brief §9.2 只說走同一組旗標，沒說哪幾個）。不 `purge` 的話帳本那幾列留著說「媒體庫裡該有這些檔案」，而它們剛被 `unlink` 掉——下一輪對帳會照著它們再開一批 `library_link_missing`，使用者剛決定過的那一件會自己回來還多帶四個兄弟。`unlink` 也要勾，否則其餘還在媒體庫裡的檔案變成沒有來源的孤兒（票 09 的 `unmanaged_library_file`）。所以這一顆的單位是**一筆下載**而不是一個檔案，UI 的確認文案明說這件事。把 `purge` 拿掉會讓 `test_issue_actions.py` 兩條變紅（實跑確認過，不是空閘門）。
- 2026-09-22 M2 票 05：**「一次只有一輪」的判斷住在 `services/reconcile.ReconcileRunner`，不在 `pipeline`**。第一版把它寫進 `pipeline/reconciling.py`，`api/deps.py` 只在 `TYPE_CHECKING` 下 import 它的型別——import-linter 照樣判違規（`api` 不可以 import `pipeline`，plan §1.3），而那是對的：`POST /reconcile` 與每日排程按的是同一顆按鈕，那個判斷本來就該住在兩邊都到得了的那一層。`pipeline` 只留「什麼時候該按」。
- 2026-09-22 M2 票 05：**`GET /issues` 只回 `open`**（plan §6 沒說）。這是一份工作清單不是歷史——決定過的留在資料庫裡（`resolved_by` 與 `detail_json.action` 說得出當時按了哪一顆），但不該再佔著使用者的注意力。這一頁最好的狀態是空的。
- 2026-09-22 M2 票 05：**對帳的進度活在記憶體裡**（`ReconcileRunner`），重啟之後 `GET /reconcile` 說的是「還沒跑過」。「哪一方比到哪」是那一輪的事，而真正要留下來的是 `issues` 表。每日排程的第一次從啟動那一刻的前一個 04:00 起算——不這樣的話每次重啟都會立刻跑一輪，而一輪要走過整個媒體庫；代價是剛好在 04:00 前重啟的那一天會跳過（那一天按得到按鈕），量完大媒體庫的成本之後（票 10）會重新看這個排程。
- 2026-09-22 M2 票 05：**`ignore` 與 `forget` 對下一輪的意思不同**，所以是兩個動作而不是一個。`ignore` 之後那個檔案仍然不在，下一輪對帳會再開一筆新的（忽略的是「這一次不想處理」）；要它真的安靜下來，按的是「承認刪除並清帳本」——沒有帳本那一列就沒有那個宣稱。兩條測試各釘一邊。
