---
status: done
phase: 4
feature: 審核
needs: [051, 054]
---
# Review Queue 3/3：Unmatched 指派 + `rematch_file` + duplicate

佇列的最後兩類，加上 Media 詳情上的**修正**入口。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

佇列的最後兩類，加上 Media 詳情上的**修正**入口。

**`POST /files/rematch`**（`{ledger_id | job_file_id, action, season, episode_start, episode_end}`）：
**內部建一份單 item 的 Plan 並立刻套用**（決定 8，brief §9.4「一律經過 Plan」）——
`plans.job_hash = NULL`、`engine = user`、`source_path` 是那個檔案，走同一條 `apply_plan`
（建新鏈接 → 刪舊鏈接 → 改帳本 → 通知掃描）。對外是一支命令，UI 不必看到一份只有一列的 Plan，
但 Plan 歷史與 event 留得下紀錄。

**Unmatched 的三個動作**：指派為 SxxEyy / 標記 extra / 忽略。入口有兩個——`/review` 佇列的
`unmatched` 那一類，以及 Media 詳情的 Unmatched 區（brief §9.4 說的是「Media 頁對某個檔案」）。
兩邊打同一支 `rematch`。

**`duplicate`**（brief §7.8）：新 Plan item 與帳本既有 Entry 的（Media, 季, 集, tags）完全相同。
自動模式**跳過並記事件**；review 提供「取代舊版」「保留兩者」「跳過」。目前這種情況是撞同一個
目標路徑以 `target_exists` 停下——這一票讓它在佇列上成為一列說得出理由的 `duplicate`。

**多集檔與同起始集的單集**（brief §7.8 後半，2026-09-15 拍板）也在這一類：`S01E03-E04` 對
`S01E03` 起始集相同、結束集不同 → 送 review，理由要說出後果（Jellyfin 12 的版本分組鍵只有
季號與集號，會把它們併成同一集的兩個版本，後面那一集從集列表消失）。這條規則 M1 票 14b 已經
擋下來了，這一票是讓它在佇列上有一列能按。

## Done when

- [x] `rematch` 三個動作各走一次完整路徑：新鏈接建起來、舊鏈接刪掉、帳本改掉、Jellyfin 收到掃描
      通知（整合測試）
- [x] `rematch` 留得下紀錄：`plans` 多一份 `engine = user`、`job_hash = NULL` 的單 item Plan，
      event 說得出誰改的、從什麼改成什麼
- [x] Media 詳情與 `/review` 兩個入口打同一支命令（不是兩套邏輯）
- [x] `duplicate` 在佇列上是一列，三個動作各有整合測試：取代舊版 / 保留兩者 / 跳過
- [x] 多集檔對同起始集的單集出現在佇列上，理由說得出「Jellyfin 會併成同一集的兩個版本、後面
      那一集會從集列表消失」
- [x] `user` 登入時 `/files/*` 是 403，Media 詳情上看不到修正入口
- [x] playwright 實跑一次 Unmatched 指派與一次 duplicate 決定，附截圖或文字結果
- [x] lint、type、test 綠燈

## References

- plan §6（files 群組、review 群組）、§4.1（階段，Unmatched 從哪來）、§11.3 的決定 8；brief §7.4（Unmatched）、§7.8（重複版本）、§9.4（Rematch）

## Evidence

舊流程在 `eb365283`（2026-09-23）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-23 code-review（Spec）：`_duplicate_of` 的範圍衝突那一支**照樣比這一筆自己的鏈接**（same-version 那一支
  排除自己）——**刻意不對稱，不改**：同一個來源這一次讀成另一段範圍時，importer 不會把它當成同一條鏈接，
  而是多鏈一條、舊的留著，Jellyfin 把兩條併掉。交給人決定，「取代舊版」正好把它搬到新範圍。寫進
  `_against_ledger` 的 docstring。
- 2026-09-23 code-review（Spec）：取代舊版只鎖新的那一筆（修掉，兩把、照 hash 排序；`TestTheOldDownload`，
  只鎖一把會紅）；取代之後舊 Job 那一份 Plan 的那一列仍說已入庫（修掉，`Move.displaced`）；預估沒記
  `duplicate_of`（修掉）。
- 2026-09-23 code-review（Standards）：`Fix` / `Fixing` 違反 CONTEXT.md 的 Rematch 詞條（改名 `RematchEntry` /
  `Rematching`；按鈕文案「修正」照留）；帳本字幕查詢兩份收成 `rematch.sidecars_of`；路徑重算改用
  `rematch.full_path`；`RematchForm` 的 queryKey 改走 `reviewQueryOptions()`；布林 `follows` 改名 `following`。
- 對不到的字幕只能忽略（使用者拍板）：指派到某一集要選掛在哪一個版本旁邊，是另一道題，**沒有排進任何一張票**。
- 取代舊版時，被取代那一筆 Job 的時間線上沒有事件（新的那一筆有 `duplicate_decided`，帶 `replaced`）；
  它那一份 Plan 的那一列改成略過並多一條 `set_by_user`。沒有 repro 說需要，記一行。
- 同一集的兩份重複**同時下載完**時，規劃那一刻帳本上兩份都還沒有，所以都不算重複；後入庫的那一份在 importer
  撞到路徑，照舊以 `target_exists` 停在 review（規劃時的判斷看不到正在鏈接的東西）。沒有 repro，記一行。
- `review` 情境的 `UnmatchedRow` / `DuplicateRow` 展開區的來源路徑在 Windows 開發機上是反斜線（`fs.under`
  的 `Path` 呈現）；容器裡是 POSIX，不處理。

## 舊流程的資料

- 舊編號：M2 票 08（`.scratch/m2/issues/08-review-unmatched-rematch.md`）
- 舊票的 Blocked by：07（佇列的第三、四類要接在 Plan 編輯之後才有清單可放）、04（`rematch` 的舊鏈接刪除走同一組旗標）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-23 | M2 08 Review Queue 3/3：Unmatched 指派 + `rematch_file` + duplicate | **Review Queue 五類齊了，M2 的修正走通**。`POST /files/rematch`（`ledger_id` 或 `job_file_id` 恰好一個）改一個檔案成「指派到某一集 / 標記為特典 / 忽略」，內部建一份 `job_hash = NULL`、`engine = user` 的單列 Plan 並立刻套用：走 importer 抽出來的同一步（`link_into` / `record_link` / `notify_jellyfin`），**磁碟先、紀錄後**，帳本那一列改寫而不是刪了再建，字幕跟著影片走，Job 那一份 Plan 的那一列改成現況；拆掉的路徑也通知 Jellyfin（查了 master 原始碼：`PostUpdatedMedia` 不看 `UpdateType`，補進 brief §20.1）。**重複版本改在規劃時判斷**（使用者拍板四題，見偏差）：同一集同一組 Tags、或與帳本起始集相同而結束集不同的那一列略過並記 `duplicate_skipped`，其餘照常入庫，`plan_items.duplicate_of`（新 migration，Alembic 的 `add_column` 遇到外鍵會丟 `NotImplementedError`，改一句 SQL）；三顆決定 `POST /review/duplicate/{id}/{decision}`：取代（同路徑用新的 `fs.replace_link` 一步換過去）、保留兩者（完全相同時加 `[2]`）、跳過。佇列的 `unmatched`（要你決定，表單攤在列上）與 `duplicate`（等你看一眼，句子說出 Jellyfin 會併掉後面那一集）；Media 詳情 Unmatched 區與檔案列展開區各一個「修正」，與佇列同一個 `RematchForm`、打同一支，已入庫的先就地確認。`SETTLED_PLANS` 進 domain（放 services 會循環 import）。**code-review**：Spec 軸抓到取代舊版只鎖新的那一筆（舊 Job 上同時按撤銷會拆到剛換上去的鏈接）與舊 Job 的 Plan 列沒跟著改，兩條紅 → 綠、鎖那條做過變異；Standards 軸抓到 `Fix` 違反 CONTEXT.md 的 Rematch 詞條，其餘四條判斷題一併收掉（票的 Comments）。ruff / mypy（242 files）/ lint-imports（6 kept）綠燈，`pytest` **2009 passed**（前一輪全量 `test_watch_area_api` 一條偶發失敗，這一票沒碰它，單獨 3/3 綠、重跑全量綠）、前端 **550 passed**、`berth bench` 172 / 0；playwright 對 `--scenario review`（多一筆 S01E03 + OVA）實跑：佇列上「對不到」在要你決定、「重複」在等你看一眼；OVA 指派 S00E02 → 媒體庫那一條與來源同 inode、nlink 2；重複按取代 → 就地確認、焦點進確認區 → 媒體庫 S01E03 那個名字指向新的來源；Media 詳情把 S00E02 改成特典 → 搬進 `extras/`、`Season 00` 空資料夾收掉，390px 無橫向捲動；`deckhand` 的 `/files/rematch` 與重複決定都 403、Media 詳情 0 顆「修正」 | 提醒使用者開新 session；`/implement docs/tickets/056-m2-09-reconciler-rest.md` |

### 這張票的決定與偏差

- 2026-09-23 M2 票 08：**重複版本在規劃時判斷，不在入庫時**（使用者拍板），推翻 plan §4.1 原本那一句「那個判斷屬於 importer」。規劃時就知道的話，重複的那一列略過、其餘照常入庫；等到鏈接那一刻才撞上路徑，只能把整筆停下來（舊的 `target_exists`）。plan §4.1、brief §7.8 已改。
- 2026-09-23 M2 票 08：**與帳本起始集相同而結束集不同的那一列，不再把整份 Plan 擋在 review**（使用者拍板），改成略過、佇列上一列 `duplicate`。M1 票 14b 的規則不變（仍然不自動入庫），處置改了；同一包之內互撞的那一種照舊整份送 review。
- 2026-09-23 M2 票 08：**「保留兩者」遇到 Tags 完全相同時，新的檔名多一個序號標籤**（`[2]`、`[3]`…，存在 `Tags.edition`，使用者拍板）。brief §7.8 只說「保留兩者」，而同一組 Tags 的檔名一模一樣，不改名放不進同一個資料夾。
- 2026-09-23 M2 票 08：**對不到的字幕只能忽略**（使用者拍板）：指派到某一集要選掛在哪一個版本旁邊。`REMATCH_ACTIONS` 對字幕與光碟只給 `skip`。
- 2026-09-23 M2 票 08：**plan §6 說的「走同一條 `apply_plan`」沒有那一支函式**：importer 是逐檔一個工作單元，所以共用的是那一步——從 `_place` 抽出 `link_into`（鏈接 + 比 inode）、`record_link`（帳本那一列說出現況）、`notify_jellyfin`。plan §6 files 列已改。
- 2026-09-23 M2 票 08：**佇列的 `unmatched` 那一類不列光碟結構**：一包 BDMV 每個檔案都是 `disc`，會把佇列塞滿幾百列而它們只能忽略。Media 詳情的 Unmatched 區照舊列。
- 2026-09-23 M2 票 08：**全是重複的那一包不再是 `nothing_to_import`**：它不是送錯 torrent，是媒體庫裡已經有了；那一份自動落地（沒有檔案要鏈），重複的那幾列各自在佇列上等人。
