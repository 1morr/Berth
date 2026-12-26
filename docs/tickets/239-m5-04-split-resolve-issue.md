---
status: done
phase: 7
feature: 問題與對帳
needs: [236]
---
# 拆開 `issues.resolve_issue`：一種動作一個命令

一個函式吞了 17 種 `IssueAction`，可逆性差很多：有重新鏈接、recheck，也有刪 complete、刪孤兒目錄。只有一個標記，登錄表與確認卡就分不出哪些要人。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

一個函式吞了 17 種 `IssueAction`，可逆性差很多：有重新鏈接、recheck，也有刪 complete、刪孤兒目錄。只有一個標記，登錄表與確認卡就分不出哪些要人。

## Approach

1. 每一種 `IssueAction` 一個命令函式，各自標記。刪東西的標 `IRREVERSIBLE`，「忽略」類也要人（brief §14：藏起問題）。
2. 共用的前置與收尾（找 Issue、檢查狀態、記事件、收掉 Issue）抽成私有函式，不在每個命令裡重寫。
3. **API 形狀不變**：`POST /issues/{id}/resolve` 照 `action` 分派到對應的命令，前端不用改。分派表與 `ISSUE_ACTIONS` 對得上，用測試守。
4. 從豁免表移掉 `issues`（`resolve_issue` 以外的命令由票 03 標）。

## Done when

- [x] 每一種 action 都有自己的命令與標記；`ACTION_DELETES` 裡的都是 `IRREVERSIBLE`
- [x] 分派表與 `ISSUE_ACTIONS` 一一對應（測試）
- [x] 現有的 Issue 測試不改行為照樣綠
- [x] 全部檢查與 pytest 綠；progress.md 已更新

## References

- plan §11.6〈分段〉第 1 段；`docs/research/m5-ai-direction-2026-10-27.md` A3 的 R8、A5 的 B3、C1 的 Issue 那兩列；`berth/services/issues.py`；`berth/domain/enums.py` 的 `ISSUE_ACTIONS`、`ACTION_DELETES`；`berth/api/issues.py`

## Evidence

舊流程在 `11fdf59b`（2026-10-27）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-27（票 03 留）：`issues` 已經不在豁免表（做什麼第 4 條已完成）。`resolve_issue` 暫標 `IRREVERSIBLE`，拆開時換成各動作自己的標記；`issues.ignore_issue` 標 `IRREVERSIBLE`（沒有收回忽略的命令，brief §14 要人），拆「忽略」類時一起看。
- 2026-10-27（實作）：命令名是按鈕值（`issues.relink` …），`adopt` 例外叫 `issues.reimport`（`CONTEXT.md`〈Claim〉禁止函式叫 adopt）。分派表 `BUTTONS` 與 `Press` 放在 `services/issues.py`，API 與測試共用（票面寫「API 照 action 分派」，分派由 API 呼叫）。票 07 把路由搬進執行器時可以改成以命令名分派、拿掉這張表。
- 2026-10-27（實作；合併票 03 後改寫）：`issues` 另外四支非按鈕的命令由票 03 先標、先合進 `main`，這張票各自做出的判斷與它一致：`record_issue`、`close_settled` 是 `reversible` + `internal`，`list_issues` 是 `read`，`ignore_issue` 是 `irreversible`（brief §14：忽略會藏起問題，沒有命令重開；不另立旗標）。合併時拿掉票 03 對 `resolve_issue` 的暫標，`NAMED` 兩邊合起來，另外釘上 `record_issue`、`close_settled`、`list_issues`。
- 2026-10-27（實作，待使用者確認的標法）：`forget`（承認刪除並清帳本）不在 `ACTION_DELETES`、研究 C1 兩列都沒列它，標 `irreversible`：它只 purge 一列帳本，brief §14 把 purge 列在不可逆；來源還在的話重新入庫長得回來，但那是另一條路。`mark_sourceless`、`accept_loss`、`accept_removal` 照 C1 標 `irreversible`。`recheck`、`retry` 不帶 `downloads`（請 qBittorrent 重新開始已有的 torrent，不是送出新的）；`resubmit` 帶。
- 2026-10-27（code-review 未處理）：每個命令把同一個 `IssueAction` 寫兩次（`_pressable` 與 `_settle`），寫成不同值會記錯 `detail_json.action`，目前沒有測試抓；`recheck` / `retry`、`accept_loss` / `accept_removal` 兩對幾乎一樣；加一顆按鈕要改 enum、`ISSUE_ACTIONS`、命令、`BUTTONS`、`NAMED` 五處（以前由 `assert_never` 擋漏接，現在靠 `test_issue_commands`）。都是判斷題，登錄表（票 06）定下命令形狀後再看要不要收。
- 2026-10-27（push 後 CI 紅，協調者回報）：改了 `POST /issues/{id}/resolve` 的 docstring 卻沒重跑 `pnpm -C web gen:api`，CI 的 api-types（`git diff --exit-code -- src/api/schema.d.ts`）抓到 `@description` 不同；`77bb2964` 重產。本機沒紅是因為 `tests/unit/test_openapi_contract.py` 只比 `schema.d.ts` 裡封閉集合的成員與 model 的欄位名，不比描述；改到路由 docstring 也要重跑 `gen:api`。閘門不改。

## 舊流程的資料

- 舊編號：M5 票 04（`.scratch/m5/issues/04-split-resolve-issue.md`）
- 舊票的 Blocked by：02

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-27 | M5 04 拆開 `issues.resolve_issue`：一顆按鈕一個命令 | `resolve_issue` 拆成 17 個命令，名字是按鈕值（`issues.relink` …，`adopt` 照名詞表叫 `issues.reimport`），各自標記：刪東西的三顆與 `forget`、`mark_sourceless`、`accept_loss`、`accept_removal` 是 `irreversible`，`resubmit` 帶 `downloads`，其餘可逆。共用的前後段是 `_pressable`（找 Issue、確認按得了、認領類要作品）與 `_settle`（記 resolved、commit、叫醒規劃器、log）。分派表 `BUTTONS` + `Press` 在 `services/issues.py`，`POST /issues/{id}/resolve` 查它，API 形狀不變。合併 `main`（票 03 已先合進，`c7d98280`）時拿掉 03 對 `resolve_issue` 的暫標；`issues` 另外四支沿用 03 的標記（兩張判斷一致），按鈕 17 支與 `record_issue`、`close_settled`、`list_issues` 釘進 `NAMED`。新閘門 `tests/unit/test_issue_commands.py`（標記、刪東西不可逆、分派表一一對應且每格叫自己的命令），雙向變異過。既有 Issue 測試只改呼叫點。驗證：pre-commit 全過、pytest 4449 passed / 1 skipped；合併 `main` 後 pre-commit 全過、`pytest -m "not e2e"` 4503 passed / 1 skipped | `/implement` 03b、09 任一張（新 session）；`forget` 的標法待使用者確認（票 Comments） |

### 這張票的決定與偏差

- 2026-10-27 M5 04：Issue 按鈕的命令名照按鈕值，`adopt` 例外叫 `reimport`（`CONTEXT.md`〈Claim〉）；分派表放 `services/issues.py`（API 與測試共用），票面原寫 API 分派。票 03 對 `resolve_issue` 的暫標隨拆分拿掉；「忽略」不另立旗標，`ignore_issue` 維持 03 標的不可逆。`forget` 標 `irreversible`（只 purge 一列帳本，brief §14 的 purge），研究 C1 沒列它。
