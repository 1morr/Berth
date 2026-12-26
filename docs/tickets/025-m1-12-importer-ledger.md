---
status: done
phase: 2
feature: 下載與入庫
needs: [024]
---
# importer、ledger 與 Jellyfin 反查

**M1 的驗收就在這一票**：Plan 套用 → 硬鏈接進 library → 寫 ledger → 通知 Jellyfin → 反查 item id→ 觸發 MergeVersions。做完之後，一部美劇一季、一部動漫一季、一部電影三者不經人工就入庫，並在Jellyfin 正確顯示。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

**M1 的驗收就在這一票**：Plan 套用 → 硬鏈接進 library → 寫 ledger → 通知 Jellyfin → 反查 item id
→ 觸發 MergeVersions。做完之後，一部美劇一季、一部動漫一季、一部電影三者不經人工就入庫，並在
Jellyfin 正確顯示。

硬鏈接的方向照 brief §4.4：來源在 complete，目標在 Route 的 `target_path` 之下。寫入 library 的
路徑一律要在某個 Route 的 `target_path` 底下，否則 fs adapter 丟 `PathEscapeError`（plan §8.6）。

Jellyfin 反查用 brief §20.1 的兩段查詢，**不要用 `parentId=<seriesId>` 或 `/Shows/{id}/Episodes`**
（10.11 第一次掃描後兩者都回 0，plan §8.2）。

## Done when

- [x] `ledger` 表與 migration，`target_path` unique
- [x] `importer` 事件驅動 + 每 60s 掃 `importing`；逐 item：建目錄 → `link()` → 寫 ledger → event；
      一次只處理一個 job
- [x] 目標已存在且 inode 相同 → 視為已完成並補上缺的 ledger；inode 不同 → item 標
      `target_unmanaged` 並進 review（plan §3.3；原文 `target_exists_foreign`，code-review 依
      CONTEXT.md 的 Unmanaged 改名）
- [x] 任一 item 失敗且不可跳過 → `import_failed`；重試時已完成的 item 跳過
- [x] 全部套用後 `POST /Library/Media/Updated` 通知 Jellyfin；失敗只記 event，不阻擋 `imported`
- [x] `jellyfin_resolver` 以 brief §20.1 的兩段查詢找 item id，重試 30s → 2m → 10m → 1h 共 6 次；
      耗盡記 event（`issues` 表在 M2）
- [x] MergeVersions 以 `settings.services.jellyfin` 存下的任務 Id 觸發；找不到只記 event
- [x] 硬鏈接後來源與目標的 inode 相同（測試實際比對，不是只看回傳值）
- [x] `EXDEV` 等 `OSError` 往上丟並帶 `errno`，訊息說得出是哪個掛載的問題
- [x] 寫入 library 的路徑不在任何 Route 的 `target_path` 之下時丟 `PathEscapeError`（有測試）
- [x] event 的去重規則（`(job_hash, type, payload hash)` 同一分鐘內）有測試，重啟不重複「completed」
- [x] **一部美劇一季、一部動漫一季、一部電影三者不經人工入庫，並在真的 Jellyfin 顯示正確的
      季集、標題與海報**（brief §17 M1 驗收），附證據
- [x] lint / type / test 全綠並貼指令輸出

## 驗證

```
$ uv run ruff check berth tests scripts && uv run ruff format --check berth tests scripts
All checks passed!
192 files already formatted

$ uv run mypy
Success: no issues found in 188 source files

$ uv run lint-imports
Contracts: 6 kept, 0 broken.

$ uv run pytest -q
11 failed, 1199 passed in 211.22s (0:03:31)

$ pnpm -C web lint && pnpm -C web typecheck && pnpm -C web test
Test Files  16 passed (16)
     Tests  222 passed (222)
```

那 11 條紅**全部是 `deploy/` 的 shell 腳本測試**（`test_entrypoint.py` 4 條、`test_qbittorrent_preseed.py`
7 條），原因是這台機器的 PowerShell 裡 `bash` 先解析到 WSL 的 `System32\bash.exe`（exit 127）。Git Bash
放到 PATH 最前面之後剩 `test_entrypoint.py` 兩條，而那兩條在乾淨的 HEAD worktree 上同樣紅——不是這一票
造成的，細節在 Comments。`pnpm gen:api` 重產後 `schema.d.ts` 雜湊不變。

**M1 驗收實跑**（2026-09-15，brief §17 M1 那一列）：`deploy/docker-compose.yml` 加一份覆寫——berth 用這個
工作目錄 build 的 image、`/data` 是 Docker Desktop VM 的 ext4 named volume（發佈名太長，Windows bind mount
的 260 字元路徑放不下）、多一台只送 `.torrent` 的 http.server。服務全是真的：qBittorrent 5.2.3、
Jellyfin **12.0.0**（`lscr.io/linuxserver/jellyfin:latest`）、Prowlarr、真的 TMDB。精靈八步全走 API。
三包的檔案清單取自 benchmark 語料（`tests/fixtures/parser/`），影片是 330 秒的真 MKV / MP4，`.torrent` 由
那些位元組算出來；Berth 自己抓 torrent、自己送單。**下載的替身**：問 qBittorrent 它的下載路徑、把檔案放
過去、`recheck`——沒有 peer，這一步取代的只是「位元組到了」。

- 07:06:28 → 07:06:38：The Bear S03（10 集）、Frieren S01（28 集 + 11 集 Specials）、Oppenheimer 三筆
  **不經人工**走到 `imported`，時間線是 `created → submitted → metadata_received → (preplan) → completed →
  plan_generated → linked ×N → jellyfin_scan_requested`。
- 硬鏈接（容器內 `stat -c '%i %h %n'`）：`88164 2 …/complete/tv/The.Bear…S03E01….mkv` 與
  `88164 2 /data/library/tv/The Bear (2022) [tmdbid-136315]/Season 03/The Bear (2022) - S03E01 - Tomorrow
  [WEB][1080p][SuccessfulCrab].mkv`；帳本 50 筆正片 `source_inode == target_inode` 全部成立。
- Jellyfin（API 與 playwright 截圖）：大熊餐廳 (2022) `Tmdb=136315` S3 10 集（S3E1 翌日 … S3E10 永遠）、
  葬送的芙莉蓮 (2023) `Tmdb=209867` Specials 11 集 + 第 1 季 28 集、奧本海默 (2023) `Tmdb=872585`，
  三部的 `/Items/{id}/Images/Primary` 都是 200 `image/jpeg`，詳情頁的海報、季卡片與集縮圖都畫出來了。
- 07:29:21：Berth 反查到全部 50 個 item（`jellyfin_item_resolved` 10 / 39 / 1）並觸發 MergeVersions
  （劇集任務 ×2、電影任務 ×1，Jellyfin 回 204）。
- **實跑抓到的缺陷**：入庫之後 Jellyfin 一個 item 都沒出現——路徑通知對從沒掃到過內容的媒體庫無效（brief
  §20.1）。修成 resolver 第二次沒找到就跑 `RefreshLibrary`；換 image 重起 berth 之後，07:19:21 由 Berth
  自己觸發掃描，十分鐘後那一次反查全部找到。診斷時手動打過一次 `POST /Items/{id}/Refresh`（沒有效果），
  沒有手動改帳本、沒有手動觸發掃描。
- 下載列表的展開區（playwright）：計劃「已套用 · 10 個檔案要入庫 · 信心 high 10」、10 行「已鏈接」各帶目標
  路徑、「已通知 Jellyfin · 通知了 10 個檔案的路徑」，沒有任何原樣的型別字串或 i18n key。

## References

- plan §3.1（importing 段）、§3.2（importer / jellyfin_resolver）、§3.3、§8.2、§8.6、

## Evidence

舊流程在 `6baef14e`（2026-09-15）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

這一票**沒有做**、或做法與票上字面不同的地方（每一條都記在 `docs/progress.md` 的「偏差與決定」）：

- **「不可跳過」定義為正片**：字幕與特典鏈接不成只記在那一列上、不擋 `imported`。
- **目標上有別人的檔案時走 `importing` → `review`**（plan §3.1 的表原本沒有這一條），其餘不衝突的
  檔案照樣鏈接。M1 沒有審核佇列，所以下一步是「把那個檔案移走、按重新規劃」——計劃那一塊說得出來。
- **`jellyfin_resolver` 不是事件驅動**：每 15 秒醒一次，排程存在帳本上（`resolve_after`）。
- **MergeVersions 在反查成功之後觸發**，不是入庫當下；用精靈存下的任務 Id。
- **反查也比 `MediaSources[].Path`**：`/Items` 因此帶整份 MediaSources（含串流資訊），媒體庫大的時候
  那一支很重。M2 的對帳會把整個媒體庫走一遍，那時候再決定要不要分兩段取（先 `Path`、對不上的
  才要 MediaSources）。
- **事件去重是查最近一分鐘的同型別事件**，沒有 payload hash 欄位；使用者按下的重試是界線。
- **resolver 每一輪把還沒找到的路徑再通知一次**：入庫當下那一次通知可能沒送到。
- **沒找到兩次以上就跑 Jellyfin 的「重新掃描媒體庫」排程任務，之後最晚 10 分鐘再看**（票面寫的是
  「30s → 2m → 10m → 1h 共 6 次」）。實跑抓到：路徑通知對從沒掃到過內容的媒體庫無效（Jellyfin 12.0.0，
  brief §20.1），而套件內的媒體庫一開始一定是空的。代價是媒體庫大的時候那一次掃描要走完整棵樹。
- **MergeVersions 合併之後，帳本上的 `jellyfin_item_id` 可能不再是主條目**（第二個版本在合併前是
  一個重複的 Episode，反查存下的是它的 id）。這一輪的驗收沒有多版本資料，驗不到；M2 的對帳重新
  反查時處理。
- **`jellyfin_item_resolved` 一筆 Job 一行、只帶 `count`**，不是 brief §5.2 的 `(item_id)`。
- **`tests/unit/test_entrypoint.py` 與 `test_qbittorrent_preseed.py` 在這台機器上紅**，與這一票無關：
  PowerShell 裡的 `bash` 先解析到 WSL 的 `System32\bash.exe`（不認 `C:/…` 腳本路徑，exit 127）；
  Git Bash 放到 PATH 最前面之後剩 `test_entrypoint.py` 兩條，而乾淨的 HEAD worktree 上同樣是這兩條紅。
  留給票 15 的收尾。

## 舊流程的資料

- 舊編號：M1 票 12（`.scratch/m1/issues/12-importer-ledger.md`）
- 舊票的 Blocked by：11
§11.2（T1.6 後半）；brief §4.4、§5.3、§7.7、§20.1

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-15 | 12 importer、帳本與 Jellyfin 反查 | `ledger` 表與 migration、`importer`（逐檔建目錄 → `link()` → 帳本 → 事件、一個檔案 commit 一次；目標已存在比 inode：同一個補帳本、不同就 `target_unmanaged` 進 review；正片鏈接不成是 `import_failed`、「再試一次入庫」從沒做完的接著做）、`jellyfin_resolver`（兩段查詢都以媒體庫為 parent、也比 `MediaSources`；30s → 2m → 10m → 1h 共 6 次，排程存在帳本上；找到之後觸發 MergeVersions）、事件一分鐘內去重（使用者按下的重試是界線）、時間線六種新事件。**對真的一套做 M1 驗收**（berth image 由工作目錄 build、qBittorrent 5.2.3、Jellyfin **12.0.0**、真的 TMDB，`/data` 是 Docker Desktop VM 的 ext4 named volume）：The Bear S03、Frieren S01（28 集 + 11 集 Specials）、Oppenheimer 三包由 Berth 自己抓 torrent、送單，資料到位之後 **10 秒內不經人工走到 `imported`**；50 個正片硬鏈接在容器內 `stat` 同一個 inode、link count 2；Jellyfin 顯示正確的季集、標題與海報（API 與 playwright 截圖兩邊都有）；Berth 反查到全部 50 個 item 並觸發 MergeVersions。**實跑抓到一個真缺陷**：Jellyfin 的路徑通知對從沒掃到過內容的媒體庫無效（204 但什麼都不做，查核原始碼確認），套件內的第一次入庫一定踩到——resolver 改成第二次沒找到就跑 `RefreshLibrary` 排程任務（brief §20.1）。code-review 兩軸的發現大多修掉（`target_unmanaged` 改名、「再試一次入庫」不撞 Reimport、`link_failed` 只有阻擋才紅、resolver 重送通知與逐筆略過、去重以重試為界、EXDEV 訊息分得出 mergerfs）。`/Items` 對 12.0.0 錄了三份 fixture。1199 個後端測試 + 222 個前端測試綠燈；11 條 `deploy/` shell 腳本測試在這台機器上紅（`bash` 解析到 WSL，其中 2 條在乾淨 HEAD 上同樣紅），記在票的 Comments | `/implement docs/tickets/026-m1-13-library-page.md` |

### 這張票的決定與偏差

- 2026-09-15 票 12：**`ledger` 比 plan §2.3 多三欄**——`action`（review 之後重新規劃會把 `plan_items` 整份換掉，帳本要自己記得當時鏈接的是什麼，`plan_item_id` 因此是 `SET NULL`）、`resolve_attempts` / `resolve_after`（`jellyfin_resolver` 的排程要活過重啟）。**inode 與 device 存 TEXT**：Windows 的 `st_dev` 實測 `11550084160259632778`（票 09），超過 SQLite INTEGER 的有號上限。plan §2.3 已回寫。
- 2026-09-15 票 12：**`importing` → `review`** 是 plan §3.1 表上原本沒有的轉換（§3.3 只寫了「進 review」）：目標上有別人的檔案時，其餘不衝突的檔案照樣鏈接，整筆停下來並寫 `review_required(target_exists)`。`ReviewReason` 多一種。plan §3.1 已補。
- 2026-09-15 票 12：**「不可跳過」定義為正片**（票面只寫「不可跳過」）。字幕與特典鏈接不成只記在那一列上、不擋 `imported`——那一集仍然看得了，整季擋下來換不到任何東西。plan §3.1 已補。
- 2026-09-15 票 12：**Jellyfin adapter 只加 `items(library_id, item_types)`**，推翻 plan §8.2 的 `find_series` / `find_episodes`。兩段查詢的比對要看 Route 與帳本，adapter 不認得它們（與票 08 把多標題展開搬出 `IndexerSearch` 同一個理由）。plan §8.2 已改。
- 2026-09-15 票 12：**MergeVersions 以存下的任務 Id 觸發**（票面寫法），推翻 plan §8.2 原本的「每次 `GET /ScheduledTasks` 找名稱含 Merge 的任務」；而且**放在反查成功之後**而不是入庫當下：合併要 Jellyfin 已經看得到那些檔案，入庫那一刻它多半還沒掃完。plan §8.2、§3.2 已改。
- 2026-09-15 票 12：**反查也比 `MediaSources[].Path`**（brief §20.1 只寫比 `Path`）：多版本合併之後第二個版本的檔案不是 item 自己的 `Path`（brief §7.7）。代價是 `/Items` 帶整份 MediaSources，媒體庫大的時候那一支很重——記在票的 Comments，M2 對帳時再看要不要分段取。
- 2026-09-15 票 12：**`jellyfin_resolver` 不是事件驅動**，每 15 秒醒一次看有沒有到時間的帳本，推翻 plan §3.2 的「事件驅動」。第一次反查本來就排在入庫 30 秒後，importer 那一刻叫醒它也只會看到「還沒到」。plan §3.2 已改。
- 2026-09-15 票 12：**迴圈之間的提示一個接收者一份**（poller → planner；planner 與入庫重試 → importer）。`JobHints` 裡是 `asyncio.Event`，而它是所有等待者一起清的——共用一份時，正在忙的那一個醒來清掉訊號，另一個就漏了。
- 2026-09-15 票 12：**事件去重在 `record_event` 裡查最近一分鐘**（比鍵排序後的 payload），沒有加一欄 payload hash。**使用者按下的重試是界線**：重試之後發生的事就算與之前一模一樣也照寫（code-review 抓到：不設界線的話，重試之後又同樣失敗的那一筆會被吞掉，時間線停在「重試」而狀態是入庫失敗）。
- 2026-09-15 票 12：`guarded`（一筆 Job 的一輪爆掉不拖累同一輪的其他人）從 `services/plan.py` 搬到 `services/jobs.py`，planner 與 importer 共用；`_counts` 改名 `plan_counts`（importer 停下來時寫的 `review_required` 帶同一組計數）。
- 2026-09-15 票 12：fs adapter 的 **`link()` 會建目標那幾層資料夾**（守衛之後才建），**`EXDEV` 的訊息多說兩邊各在哪個掛載上**（仍是同一個 `errno` 的 `OSError`）。目標已存在時照樣丟 `FileExistsError`，由 importer 比 inode——不先 `exists()` 再鏈接，否則守衛會被繞過。plan §8.6 已補。
- 2026-09-15 票 12：`tests/unit/test_entrypoint.py` 與 `test_qbittorrent_preseed.py` **在這台機器的 PowerShell 裡紅**，與這一票無關：`bash` 先解析到 WSL 的 `System32\bash.exe`，它不認 `C:/…` 形式的腳本路徑（exit 127）。把 Git Bash 放到 PATH 最前面之後 9 條綠、剩 `test_entrypoint.py` 的兩條（chown 替身沒有記錄到呼叫）——**在乾淨的 HEAD worktree 上同樣是這兩條紅**。記在票的 Comments，留給票 15 的收尾。
- 2026-09-15 票 12 code-review：**`target_exists_foreign` 改名 `target_unmanaged`**（plan §3.3、票上驗收的原文）。`foreign` 在 CONTEXT.md 的 **Unmanaged** 的 _Avoid_ 裡，而「媒體庫裡不是 Berth 建立的檔案」正是 Unmanaged 的定義。同一輪：入庫失敗的重試按鈕叫「再試一次入庫」而不是「重新入庫」——後者是 CONTEXT.md 的 **Reimport**（M2）；`link_failed` 只有擋住入庫時才是紅字，擋不擋由後端寫進 payload 的 `blocking`（DESIGN.md 的 The One Meaning Rule）。
- 2026-09-15 票 12 code-review：**resolver 每一輪把還沒找到的路徑再通知 Jellyfin 一次**。plan §3.3 寫「Jellyfin 通知失敗只記 event……resolver 之後會再嘗試」，而原本的 resolver 只重試查詢、從不重送通知——入庫當下那一次沒送到，或 Berth 在狀態落地與通知之間被關掉，Jellyfin 就根本不知道要去掃，6 次查詢只是在等它自己的排程掃描。路徑級通知是冪等的。plan §3.2 已補。
- 2026-09-15 票 12 code-review：**`jellyfin_item_resolved` 一筆 Job 一行、只帶 `count`**，推翻 brief §5.2 的 `jellyfin_item_resolved(item_id)`：一季 24 集的時間線不該被 24 行「找到了」淹沒，item id 在帳本上。
- 2026-09-15 票 12 code-review：resolver 一輪只 commit 一次，所以 `ServiceError` 以外的例外會把整輪回滾、`resolve_attempts` 不長，那一批每 15 秒重問一次永遠用不完 6 次。唯一會在比對時丟例外的 `relative_to` 改成逐筆略過。`EXDEV` 的訊息在兩邊掛載點相同時改說「掛載底下的檔案系統把它們分開了」（mergerfs、btrfs 子卷、ZFS dataset），不再叫已經只掛一個父目錄的人去掛同一個父目錄。入庫完成的推播移到通知 Jellyfin 之前。
- 2026-09-15 票 12：下載列表時間線的六種新事件、兩個理由與「再試一次入庫」是這一票做的前端（票面沒寫 UI）。不做的話後端一寫這些事件，時間線就只剩原樣的型別字串。沒有新頁面、沒有新元件，所以沒有走 `/impeccable shape`；實跑時以 playwright 對真的那一套看過時間線。
- 2026-09-15 票 12 實跑：**Jellyfin 的路徑通知對從沒掃到過內容的媒體庫無效**（`lscr.io/linuxserver/jellyfin:latest` 已經是 **12.0.0**；實測加查核原始碼，brief §20.1）。套件內的三個媒體庫一開始一定是空的，所以第一次入庫一定踩到，而原本的 resolver 會把 6 次反查白白用完、寫出一筆假的 `jellyfin_item_unresolved`。resolver 改成**沒找到兩次以上就跑 Jellyfin 的 `RefreshLibrary` 排程任務，之後最晚 10 分鐘再看**——推翻 plan §3.2 字面的「1h ×3」，只在請了掃描之後。不用 `POST /Library/Refresh`（在請求裡等整次掃描做完），也不用 `POST /Items/{id}/Refresh`（master 沒有 `Recursive`）。plan §3.2、§8.2 已補。
- 2026-09-15 票 12 實跑：診斷時**手動對 TV 媒體庫打過一次 `POST /Items/{id}/Refresh`**（204、沒有任何效果：兩分鐘後仍是 0 個 item、log 沒有一行），它不是入庫流程的一部分。修好 resolver 之後停掉 berth、換 image 再起來，讓已經過期的反查由新程式碼接手——沒有手動改帳本、沒有手動觸發掃描。
