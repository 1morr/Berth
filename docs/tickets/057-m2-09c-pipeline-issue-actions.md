---
status: done
phase: 4
feature: 問題與對帳
needs: [056]
---
# 管線三種 Issue 的動作 + TVDB / 磁碟門檻變成 Issue

2026-09-23 票 09 開工時使用者拍板拆出來：票 09 的份量是一般票的兩倍，而這一半有兩件票 09 不需要的前置——qBittorrent adapter 要新增端點（brief §20.2 沒寫，v4 與 v5 有差異要先查），以及兩種新的 Issue型別（十一種 → 十三種，plan §2.4 / brief §9.1 / CONTEXT.md 都要改）。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼有這一張

2026-09-23 票 09 開工時使用者拍板拆出來：票 09 的份量是一般票的兩倍，而這一半有兩件票 09 不需要的
前置——qBittorrent adapter 要新增端點（brief §20.2 沒寫，v4 與 v5 有差異要先查），以及兩種新的 Issue
型別（十一種 → 十三種，plan §2.4 / brief §9.1 / CONTEXT.md 都要改）。

## Approach

**管線三種的 resolve 動作**（brief §9.1 那一欄）。票 05 起它們已經在寫 `issues` 表，現在只按得了「忽略」：

- `missing_files`：重新 recheck / 承認遺失
- `client_error`：重試 / 忽略
- `client_removed`：重新送單 / 承認移除

先查 qBittorrent 的 `torrents/recheck`、`torrents/start`（v5）/ `torrents/resume`（v4）在 4.4.5 與
5.2.3 的差異，結論補進 brief §20.2 並附來源（專案 CLAUDE.md 的「事實與查證」）。按下去之後 Job 回到
哪個狀態、poller 怎麼接手，照 plan §3.1 的轉換表；表上沒有的出邊要先補進 plan §3.1。

**M0 帶過來的兩條變成 Issue**（使用者 2026-09-23 拍板：由 `health_checker` 偵測，不由對帳）：

- **媒體庫掛了 TVDB 插件**：現在只是 Route 設定頁與精靈上的一行字（`uses_tvdb`）。
- **磁碟空間門檻**：現在只在 Route 的 `hardlink` 纜繩上以 `free=` 顯示實測值，沒有門檻判定。
  **門檻值寫在設定裡而不是常數**；先看成熟產品怎麼做（Sonarr 的 Minimum Free Space）再定形狀。

`health_checker` 每 5 分鐘本來就在量這兩件事；條件解除時那一件自動收掉（`resolved_by = system`），
因為它們沒有 Berth 按得了的修法——使用者在 Jellyfin 或磁碟上修好之後，Issue 不該還開著。
新型別要回答 `SUBJECT_OF`、`ISSUE_ACTIONS`、`ACTION_DELETES`（`tests/unit/test_issue_types.py` 守著）。

## Done when

- [x] 三種管線 Issue 的每一顆 resolve 動作按下去真的修好（各一個整合測試，對 qBittorrent 替身）
- [x] qBittorrent 新端點的版本差異寫進 brief §20.2，附來源；adapter 契約測試對錄下來的回應
- [x] TVDB 插件警告與磁碟空間門檻是 Issue 而不是健康頁上的一行字；門檻值寫在設定裡而不是常數
- [x] 兩種新型別的條件解除時 Issue 自動收掉（整合測試）
- [x] 十三種型別在 plan §2.4、brief §9.1、CONTEXT.md 的 Issue 詞條一致
- [x] 問不到 qBittorrent / Jellyfin 時按鈕說得出為什麼，Issue 留著 `open`
- [x] lint、type、test 綠燈

## References

- brief §9.1（`missing_files` / `client_error` / `client_removed` 三列）、§20.2（qBittorrent

## Evidence

舊流程在 `8cd18225`（2026-09-23）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-23 code-review 未處理的發現：
  - Spec：Job 被別的路徑推走之後（Job 頁上重試成功、另一個分頁按過），那件管線 Issue 會停在 `open`、
    按鈕歸零、只剩「忽略」。票只要求健康檢查那兩種自動收；要不要讓 poller 在 Job 離開壞掉狀態時一起收掉，
    留給之後有 repro 的時候決定。
  - Standards（判斷題）：`IssueRow.tsx` 對 `issue.type` 的分支散在四處（標題三元、`PATH_TERM`、`Measured`、
    `CONFIRM`）；`services/jobs._reachable` 與 `services/issues._restart` 的「sign_in → 呼叫 → aclose」形狀重複。
    都只有兩三處，沒有收。
  - 沒有實測到的：5.x 上對**停住的** torrent recheck → start 會不會被 `FilesChecked` 再停下來（實驗四包都是
    `missingFiles` 而不是停住的）。`client_error` 的重試只送 start，不受影響。

## 舊流程的資料

- 舊編號：M2 票 09c（`.scratch/m2/issues/09c-pipeline-issue-actions.md`）
- 舊票的 Blocked by：09（十一種的動作表、`ACTION_DELETES`、Issue 列的確認總表）
Web API）、§16.4（TVDB 警告）；plan §3.1（`missing_files` / `client_error` / `client_removed` 的出邊）、
§3.2（`health_checker` 的磁碟空間那一條）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-23 | M2 09c 管線三種 Issue 的動作 + TVDB / 磁碟門檻 | **管線三種的五顆按鈕做完**：重新校驗（`recheck` + `start`）、重試（只送 `start`）讓 Job 回 `metadata_ready`（沒有 `job_files` 的回 `submitted`）交給 poller；重新送單（`jobs.resubmit_job`）先問 Route、下載連結（要拿回同一個 hash）與 qBittorrent 才動 Job，被拒落在 `submit_failed` 且那件 Issue 仍開著可再按；兩顆承認＝`delete_job` 四旗標全不勾。按鈕只在 Job 還停在那個壞掉的狀態時給（`_BROKEN_BY`）。**qBittorrent 先查再用**：原始碼對 4.4.5 / 5.2.3 逐行核對（子代理），再起兩版容器實測（新腳本 `qbittorrent_recovery.py`：刪資料 + 重啟 → 真的 `missingFiles`，兩種順序都救得回來），五份 fixture 與契約測試，5.2.3 上 `resume` 是 404 的變異測試。brief §20.2 補表。**兩種新 Issue**（`services/health_issues.py`，`health_checker` 每輪四項之後量）：`library_uses_tvdb`（一條 Route 一件）與 `low_disk_space`（`settings.disk.min_free_gb`，預設 10 GB，服務設定頁可改、改了立刻重量）；條件解除時 `resolved_by = system`、問不到不算解除、忽略在條件持續期間有效（使用者拍板四題）。十一種 → 十三種，plan §2.4 / §3.1 / §3.2 / §6、brief §9.1 / §16.4、CONTEXT.md 一致。實跑抓到管線 Issue 的列只顯示 hash，`detail` 補 `name`。演練 `--scenario issues` 多造三筆壞下載與一件 TVDB，chrome-devtools 實跑（playwright MCP 被別的 session 佔著）：三顆按鈕按完 Job 離開壞掉狀態、兩輪 poller 不再開；TVDB 忽略之後「立即重測」不重開；門檻調高 `/issues` 當場多一件、調回當場收掉；中英文、390px 無橫向捲動。code-review：Standards 一條硬性（`type: ignore` 缺理由）與一個死 key 已修，其餘判斷題與 Spec 的 stale open issue 記在票的 Comments。ruff / mypy（262 files）/ lint-imports 綠燈，`pytest` **2107 passed**、前端 **562 passed** | 提醒使用者開新 session；`/implement docs/tickets/058-m2-10-reimport-rebuild-ledger.md` |

### 這張票的決定與偏差

- 2026-09-23 M2 票 09c：**「承認遺失」「承認移除」＝刪除範圍四個旗標全不勾**（使用者拍板）：Job 進 `removed`，磁碟與 qBittorrent 都不動。torrent 還留在 qBittorrent 上時它仍有 Job，所以不會變成 `unknown_torrent`。
- 2026-09-23 M2 票 09c：**磁碟門檻照 Sonarr 的 Minimum Free Space 形狀、單位改 GB、預設 10**（使用者拍板）：Berth 硬鏈接入庫不佔空間，吃空間的是下載。量 complete 與 incomplete 兩個根目錄、同一個檔案系統只量一次（complete 先），Route 目標不另外量（`hardlink` 纜繩保證它與 complete 同一個檔案系統）。
- 2026-09-23 M2 票 09c：**健康檢查那兩種的「忽略」在條件持續期間有效**（使用者拍板），與其餘十一種「下一次偵測就開新的」不同：5 分鐘量一次的東西照舊語意等於忽略無效。條件解除過一次記在那一筆 ignored 的 `detail_json.cleared_at`，之後再發生才重開。
- 2026-09-23 M2 票 09c：**重新送單不走 `retry_job`**：後者先進 `requested` 再試（起點是 `submit_failed`，失敗只是回原地）；這一顆的起點是 `client_removed`，所以 Route、下載連結、qBittorrent 先問完才動 Job，問不到的話 Job 一步都不動。
- 2026-09-23 M2 票 09c：`scripts/experiments/compose.yml` 的子網與這台機器上別的 docker network（`fx-net`）撞了，實驗用一份改子網的副本跑（沒有動別人的網路），做法寫進 `scripts/experiments/README.md`。
