---
status: done
phase: 4
feature: 問題與對帳
needs: [052]
---
# reconciler 其餘十種 + 重新反查

票 05 只做了 `library_link_missing`。這一票把 brief §9.1 那張表的其餘十種補齊——同一支命令的十個分支，四方（帳本 / qBittorrent / complete / library）各走一次。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

票 05 只做了 `library_link_missing`。這一票把 brief §9.1 那張表的其餘十種補齊——同一支命令的
十個分支，四方（帳本 / qBittorrent / complete / library）各走一次。

**對帳的六種**：`source_missing`、`inode_mismatch`、`orphan_complete`、`unknown_torrent`、
`unmanaged_library_file`、`job_without_files`。每一種的判定與**預設建議動作**照 brief §9.1 那一欄，
不自己發明。`unmanaged_library_file` **只列出、永不自動刪**。

**管線的四種**（`missing_files` / `client_error` / `client_removed` / `jellyfin_item_unresolved`）
票 05 已經在寫表了，這一票補上它們的 resolve 動作。

**重新反查**：`jellyfin_item_unresolved` 的「重新反查 / 重新掃描媒體庫」要真的按得動。順手把
兩件跟反查有關的做掉：

- **`jellyfin_series_id` 回填**：票 13 之前反查完的劇集，卡片一直說「還在掃描」且不會自己更新。
- **Jellyfin 12 合併之後 `jellyfin_item_id` 可能不再是主條目**（brief §20.9）：反查到的 item
  被合併走了，帳本那一欄要跟著更新。

**M0 帶過來的兩條，這一票變成 Issue**（它們現在只是健康頁上的一行字，按不了動作）：

- 媒體庫掛了 TVDB 插件的警告
- 磁碟空間門檻（§3.2：目前只在 Route 的 `hardlink` 纜繩上以 `free=` 顯示實測值，沒有門檻判定。
  門檻要變成一個 Issue 才有用）

## Done when

- [x] brief §9.1 那張表的**十一種**都偵測得出來，每一種有一個整合測試造出那個破壞並斷言 Issue
      的 `type` 與 `subject`
- [x] 每一種的 resolve 動作都是 brief §9.1 那一欄寫的那幾個，按下去真的修好（各一個整合測試）
      ——**範圍再拆之後的那幾顆**：認領類三顆在票 10、管線三種在票 09c（見 Comments）
- [x] `unmanaged_library_file` 沒有任何自動刪除的路徑（測試斷言：resolve 的動作集合裡沒有「刪除」）
- [x] 每一種的冪等鍵照 §2.4 取 `subject`，同一個破壞連跑兩輪只有一筆 `open`
- [x] `jellyfin_series_id` 回填之後，原本說「還在掃描」的劇集卡片會自己更新（測試斷言那一欄
      從空變成有值，且畫面跟著變）
- [x] Jellyfin 12 合併之後主條目換掉時，帳本的 `jellyfin_item_id` 跟著更新（整合測試以替身
      Jellyfin 造出合併）
- [ ] ~~TVDB 插件警告與磁碟空間門檻是 Issue 而不是健康頁上的一行字；門檻值寫在設定裡而不是常數~~
      → **移到票 09c**（2026-09-23 使用者拍板）
- [x] 四方任一方問不到時跳過那一方並說出來（票 05 立的規則，這一票的十種都遵守）
- [x] lint、type、test 綠燈

## References

- plan §3.2（`reconciler` 與 `jellyfin_resolver` 兩列）、§2.4（十一種型別與各自的 `subject`）；brief §9.1（那張表逐列）、§20.1、§20.9

## Evidence

舊流程在 `b2ce180e`（2026-09-23）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- **範圍再拆**（2026-09-23 開工時使用者拍板，三題都照建議）：認領類三顆（`orphan_complete` 重新入庫、
  `unknown_torrent` 認領、`unmanaged_library_file` 認領進帳本）移到票 10——它們用的就是目錄版 `reimport`
  與 `rebuild-ledger` 的反查；管線三種（`missing_files` / `client_error` / `client_removed`）的動作與
  TVDB / 磁碟門檻兩種 Issue 移到新開的票 09c，TVDB / 磁碟由 `health_checker` 偵測。這幾種這一票只按得了
  「忽略」（`ISSUE_ACTIONS` 是空 tuple）；`test_issue_types.py::test_what_each_type_offers_this_round`
  是刻意會過期的那一條。
- **「畫面跟著變」驗到 API 那一層**：`read_wall` 的那一張卡從 `searching` 變成 `found`、連結是 Series id
  （`test_reconcile_checks.py::TestTheSeriesIdIsFilledIn`）。前端照 `presence` 畫，沒有另外的前端測試。
- **對帳第五方 Jellyfin、`source_missing` 的帳本語意、`job_without_files` 的兩個例外、「有主」的三個來源**：
  理由都在 progress.md「偏差與決定」與 plan / brief 的同步段落。

### `/code-review` 的發現

兩軸各跑一次。**修掉的五條**：

1. **dispatch 的 `else` 會靜靜跑 `_rescan`**（Standards）：加一顆新的 `IssueAction` 進 `ISSUE_ACTIONS` 而沒
   接上實作時會跑到別顆。改成 `elif RESCAN` + `assert_never`，拿掉一支分支 mypy 紅（實跑確認）。
2. **「無主 torrent」判準寫了兩份**（Standards）：poller 與對帳各寫一次 `managed` + 查 Job。收成
   `services/qbittorrent.unknown_torrents`，內容也是同一份 `unknown_torrent_detail`。
3. **plan §3.1 缺 `imported → completed`**（Spec）：「重新規劃」開了一條表上沒有的出邊。已補。
4. **`job_without_files` 的兩個例外只在程式註解裡**（Spec）：brief §9.1 已補。
5. **走訪到一半讀不到會讓整輪垮掉**（Spec）：complete 的 Route 子目錄在 `is_dir()` 之後讀不到、媒體庫
   `rglob` 途中讀不到。前者整方標成問不到（`orphan_complete` 的下一步是刪除，少看一條就少認一個主），
   後者那一條 Route 跳過並說出原文。兩條測試紅 → 綠。

**看過但沒改的**：

- **forget 例外會漏報**（Spec）：「那一筆有任何一件 resolved 且按的是 forget」就永久不報
  `job_without_files`，所以很久以前 forget 過一個檔案、之後帳本整個消失的那一筆抓不到。精確的判準要數
  「forget 掉的帳本列」是否涵蓋整份 Plan，這一票沒有 repro 說值得；記著。
- **`detail_json.action` 一鍵兩義**（Spec）：偵測時是那一列帳本的 `PlanAction`（`import`），resolve 時被
  覆寫成按下的 `IssueAction`。票 05 就是這樣，forget 例外靠的是覆寫之後的那個值。改鍵名會動到票 05 的
  前端與測試，另開。
- **動帳本的按鈕沒有拿鎖**（Spec）：`_replace_with_link` 在 stat 與 `replace_link` 之間有一個 `await`，
  那一瞬間 audit 撤銷可能拆掉目標。票 05 的重新鏈接也是同一個形狀；單程序 asyncio 下窗口很小，沒有 repro。
- **`RELOOK` 的命名**（Standards）：CONTEXT.md 的 Resolve 詞條避開 `lookup`；識別符往 `resolve` 靠又會撞上
  `resolve_issue`。畫面文案是「重新反查」，合規。
- `_relook` 與 `_rescan` 尾部兩行重複（Standards，判斷題，不動）。

## 舊流程的資料

- 舊編號：M2 票 09（`.scratch/m2/issues/09-reconciler-rest.md`）
- 舊票的 Blocked by：05（`issues` 表、對帳的一輪與冪等鍵）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-23 | M2 09 reconciler 其餘 + 重新反查（範圍再拆） | **開工時使用者拍板拆票**：認領類三顆（`orphan_complete` 重新入庫、`unknown_torrent` 認領、`unmanaged_library_file` 認領進帳本）移到票 10（同一組原語），管線三種的動作與 TVDB / 磁碟門檻兩種 Issue 移到新開的票 09c（要先查 qBittorrent 新端點，TVDB / 磁碟由 `health_checker` 偵測）。**對帳的其餘六種都偵測得出**，逐種一個整合測試造出破壞、斷言 `type` 與 `subject`、連跑兩輪只有一筆 `open`（`test_reconcile_checks.py`）；每一種檢查只用它需要的那幾方、缺一方就整種不做，complete 只看每一條 Route 的子目錄，走訪到一半讀不到時那一方（complete）或那一條（媒體庫）跳過並說出來。**六顆新按鈕**（標記為已無來源、以硬鏈接取代、刪除孤兒目錄、重新規劃、重新反查、重新掃描媒體庫）各有整合測試證明按下去真的修好、下一輪對帳什麼都沒有（`test_issue_repairs.py`）；會刪東西的三顆按下去那一刻重問它依據的事（`services/complete.claimed` 與對帳同一份判準、重量大小），前端就地確認（`CONFIRM` 總表，漏一顆 `tsc` 紅）。`unmanaged_library_file` **沒有任何會刪的路徑**：`ACTION_DELETES` 涵蓋整個 `IssueAction`，檔內雙向變異；直接打每一顆都被擋、檔案一位元組不動。**對帳第五方 Jellyfin**：`resolver.refresh_resolved` 補上票 13 之前沒有的 Series id（媒體庫卡片從「還在掃描」變成找到，以 `read_wall` 斷言）、Jellyfin 12 合併之後換成主條目（替身造出合併）。`scan_libraries` 移進 Jellyfin adapter（同 `ensure_category`），「無主 torrent」判準與內容收成 `services/qbittorrent` 一份給 poller 與對帳共用。code-review：Standards 無硬性違規，dispatch 改 `assert_never`（拿掉一支分支 mypy 紅，實跑確認）、unknown 判準收成一份；Spec 抓到 plan §3.1 缺 `imported → completed` 出邊、`job_without_files` 兩個例外沒進文件、complete / 媒體庫走訪途中讀不到會讓整輪垮掉（兩條測試紅 → 綠），都修了，其餘記在票的 Comments。七條關鍵行為做過變異（大小重量、孤兒重問、forget 例外、linkable 例外、`path_key`、client down、sourceless 跳過），全部轉紅。playwright 對 `--scenario issues`（多造三種破壞）實跑：一輪開出四件、按鈕照型別給，以硬鏈接取代之後兩端同 inode、nlink 2，刪除孤兒目錄真的整棵刪掉，再對帳一輪只剩兩件；390px 無橫向捲動。ruff / mypy（258 files）/ lint-imports（6 kept）綠燈，`pytest` **2065 passed**、前端 **555 passed** | 提醒使用者開新 session；`/implement docs/tickets/057-m2-09c-pipeline-issue-actions.md` 或照票序 `10-reimport-rebuild-ledger.md` |

### 這張票的決定與偏差

- 2026-09-23 M2 票 09：**票再拆一次**（使用者拍板）。三顆「認領」移到票 10：它們用的正是目錄版 `reimport` 與 `rebuild-ledger` 的反查，先做一份會變成兩條入庫路徑。管線三種（`missing_files` / `client_error` / `client_removed`）的動作與 TVDB / 磁碟門檻兩種 Issue 移到新開的票 09c：前者要先查 qBittorrent 的 `recheck` / `start` 在 v4 / v5 的差異，後者要把十一種改成十三種；TVDB / 磁碟由 `health_checker` 偵測（每 5 分鐘本來就在量），不由對帳。
- 2026-09-23 M2 票 09：**對帳多一方 Jellyfin**（brief §9.1 說四方）。它不開 Issue，只把反查過的正片照 Jellyfin 現在的樣子重對一次：票 13 之前沒有 Series id 的補上、合併之後不再是主條目的換掉。放進同一輪而不是另一個迴圈，是因為它與其餘四方一樣「定期比一次、問不到就說」；找不到的不動（可能在重掃、可能被刪，檔案在不在是媒體庫那一方的事）。`GET /reconcile` 的 `sides` 因此多一個值（`ReconcileSide.JELLYFIN`）。
- 2026-09-23 M2 票 09：**`source_missing` 的帳本那一欄在按下「標記為已無來源」之後才改**，與 `target_missing` / `inode_mismatch`（偵測時就改）相反。帳本上的 `source_missing` 是使用者決定過的現況（刪除範圍只勾「刪 complete 檔案」也是這樣），對帳看到它就不再問；偵測時就改的話，「忽略」之後下一輪再也不會開。plan §2.4 已同步。
- 2026-09-23 M2 票 09：**`job_without_files` 有兩個例外**：那一份 Plan 本來就沒有要鏈的檔案（全是重複的那一包，票 08）、使用者對那一筆按過「承認刪除並清帳本」。後者用的是「有任何一件 resolved 且 `detail_json.action == forget`」，所以很久以前 forget 過一個檔案、之後帳本整個消失的那一筆不會被抓到（code-review Spec 軸指出，記在票的 Comments）。brief §9.1 已同步。
- 2026-09-23 M2 票 09：**`orphan_complete` 的「有主」看三個來源**：qBittorrent 上**任何**一個 torrent（不只掛 Berth 記號的）、Berth 的任何一筆 Job（torrent 已不在、帳本也清掉的那一包是 `reimport` 的材料）、帳本的來源。brief §9.1 只寫前一個與帳本；Job 那一個是這一票加的，理由同上。complete 那一方只看每一條 Route 的子目錄，不看整個 complete root（可能與 Sonarr 共用，brief §16.4）。
- 2026-09-23 M2 票 09：**「以硬鏈接取代」算會刪東西**（`ACTION_DELETES`），前端就地確認：兩份一樣大，但被換掉的那一份複製品就沒了。大小不同時不給這一顆（brief §9.1「否則列出等人決定」），而按下去那一刻重量一次，偵測後被轉碼覆蓋的回 409 `size_differs`。
- 2026-09-23 M2 票 09：**`job_without_files` 的「重新規劃」不經 `replan_job`**，自己走 `imported → completed`（plan §3.1 已補這一條出邊）：`REPLANNABLE` 是 Job 頁那一顆的規則，加進 `imported` 等於每一筆入庫完的 Job 都多一顆會重鏈的按鈕。
