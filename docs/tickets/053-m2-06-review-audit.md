---
status: done
phase: 4
feature: 審核
needs: [051, 052]
---
# Review Queue ⅓：佇列骨架 + audit 確認 / 撤銷

M2 驗收第三條（「medium 自動入庫的檔案可在佇列中一鍵撤銷」）本身就是一條 tracer bullet：它端到端穿過 `GET /review`、`/review` 頁、confirm / undo 與票 04 的刪除原語，而且不需要Plan 的逐列編輯。所以佇列的骨架跟著它一起立。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

M2 驗收第三條（「medium 自動入庫的檔案可在佇列中一鍵撤銷」）本身就是一條 tracer bullet：
它端到端穿過 `GET /review`、`/review` 頁、confirm / undo 與票 04 的刪除原語，而且不需要
Plan 的逐列編輯。所以佇列的骨架跟著它一起立。

**`GET /review` 是一支端點、一份清單、一列一件事**（決定 6）。每一列帶 `kind`
（`plan` / `audit` / `unmatched` / `duplicate` / `issue`）、指向它的物件（plan id / ledger id /
issue id）、**一句封閉集合的理由**與這一列能按的動作。排序是「需要人動手的排前面」
（`plan` 與 `unmatched` 先、`audit` 與 `duplicate` 次、`issue` 最後），同類之內舊的在前。
**不分頁**——超過 200 列時回前 200 並帶 `total`，那時候該修的是上游而不是分頁。

這一票的清單裡**只會出現 `audit` 與 `issue` 兩類**（其餘三類在票 07、08），但端點與元件一開始
就照五類的形狀做，後面兩票只是把列填進去。`issue` 那一類的動作**就地按**（打 `POST
/issues/{id}/resolve`），不跳頁。

**動作**：`POST /review/audit/{ledger_id}/confirm`（清掉 `ledger.audit` 與對應 `plan_items.audit`，
寫 event `audit_confirmed`）、`POST /review/audit/{ledger_id}/undo`（走 `delete_job` 的 `unlink`
旗標刪掉硬鏈接、帳本那一列刪掉、Job 回 `review` 並帶 `review_reason = audit_undone`，寫 event）。

**`/review` 是新頁面，先 `/impeccable shape`**。這個 shape 要一次涵蓋：五類列的共同骨架、
「需要人動手的排前面」怎麼看得出來、動作按鈕的位置與破壞性動作的確認。票 14 的媒體庫
「待審 / 對不到」清單用的是同一個元件，shape 時一併定（那一頁只放 `plan` 與 `unmatched` 兩類的
子集）。

**門禁**：`review/*` 整組 admin（決定 7）。`user` 送單之後碰到低信心 Plan 只能等，
**畫面上要說得出「等管理員審核」**——那句話在 `user` 看得到的地方（Media 詳情、`/jobs`），
不在 `/review`。

## Done when

- [x] `/impeccable shape` 的產出留在 `docs/specs/m2/review-shape.md`，涵蓋五類列與媒體庫那一份子集
- [x] `GET /review` 一支端點回兩類的列，排序照「需要人動手的排前面、同類舊的在前」；超過 200
      列時回前 200 並帶 `total`（測試造 201 列）
- [x] 每一列的理由是封閉集合的 code + 參數，不是後端拼好的句子（前端翻譯，zh-Hant 與 en 並列）
- [x] medium 自動入庫的一筆：佇列上看得到 → 按確認之後從佇列消失、`ledger.audit` 清掉、
      時間線有 `audit_confirmed`
- [x] 同一筆改按撤銷：硬鏈接沒了、帳本那一列沒了、Job 回 `review` 且 `review_reason = audit_undone`、
      時間線寫得出來（整合測試走完整條）
- [x] `issue` 那一類就地按得動作，按完那一列從佇列消失，不跳頁
- [x] `user` 登入時 `/review/*` 全是 403，前端看不到入口；`user` 的 Media 詳情與 `/jobs` 上
      低信心的那一筆說得出「等管理員審核」
- [x] playwright 實跑確認與撤銷各一次，附截圖或文字結果
- [x] lint、type、test 綠燈

## References

- plan §6（review 群組、plans 群組）、§7（路由與元件那兩條）、§11.3 的決定 6 與 7；brief §6.5（信心與門檻）、§11、§13

## Evidence

舊流程在 `78d641c5`（2026-09-23）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-23 實作（`/implement`）。playwright 實跑的文字結果在 progress.md 那一列；截圖只存在當次 session 的 scratchpad，沒有進 repo。
- code-review 已處理：兩個分頁同時按同一列會 500（確認沒拿 `job_lock`）→ `_deciding` + `TestTwoTabs`；`/review` 上 Issue 列的結果沒有 `aria-live` → `IssueRow.onDone`；分段假設同段連續 → 改按段名收；`ReconcileBanner` 的第三份時間格式化 → `queueText.whenText`；測試裡兩個裸 `# type: ignore` → 補原因。
- **未處理，留給後面的票**：
  - **票 07**：同一筆 Job 有好幾個 audit 時，撤銷其中一個就把整筆拉回 `review` / `pending_review`，其餘 audit 仍在媒體庫、仍在佇列上。票 07 的「核准重新套用」會把撤銷過那一列（`applied_at = None`）**再入庫一次**——那正是它該做的事，前提是人在那之前改了那一列的季集；票 07 要決定核准一份含撤銷列的 Plan 時要不要先要求改過那一列。
  - **票 07**：`AuditRow` 與 `IssueRow` 的動作列（一顆特例走 `ConfirmAction`、其餘 `GhostButton`、`busy` 換字）形狀相同。兩個案例語意不同先不抽；`PlanRow` 出現時一起看。
  - **票 10**：沒有 `job_hash` 的帳本列（重新入庫建的）確認或撤銷時**不寫任何事件**——事件掛在 Job 上，而那種列沒有 Job。重新入庫做出來之前沒有這種列，所以沒有測試；票 10 要決定它們的時間線在哪裡。
  - 撤銷之後 `AuditRow` 只重問 `['review']` 與 `['jobs']`，Media 詳情的 `awaiting_review` 不會即時更新。那一句只畫給 `user`，而按得了撤銷的只有 admin，所以沒有人看得到過期值；不改。
  - 驗收「造 201 列」只用 issue 類造；截斷是逐類共用的一段，`test_the_limit_counts_across_kinds` 蓋了跨類，不另造 200 個 audit。

## 舊流程的資料

- 舊編號：M2 票 06（`.scratch/m2/issues/06-review-audit.md`）
- 舊票的 Blocked by：04（撤銷走 `delete_job` 的 `unlink` 旗標、admin 門禁）、05（`issue` 那一類的列要有 `issues` 表才畫得出來）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-23 | M2 06 Review Queue ⅓：佇列骨架 + audit 確認 / 撤銷 | **M2 驗收第三條端到端跑通**：medium 自動入庫的檔案在 `/review` 看得到 → 確認從佇列消失、兩處旗標清掉、時間線 `audit_confirmed`；撤銷真的拆掉硬鏈接、帳本那一列刪掉、Job 回 `review`、Plan 回 `pending_review` 帶 `review_reason = audit_undone`、時間線 `audit_undone`（`unlinked` 照實說拆到了沒）。`GET /review` 一支一份清單，列以 `kind` 區分形狀（pydantic discriminated union → 產出的 TS 聯集），`REVIEW_PRIORITY` 定五類的排序，逐類先數再照剩下的格子取最舊的，超過 200 回前 200 帶 `total`（造 201 列）。`review/*` 進 `ADMIN_PREFIXES`；`user` 在 `/jobs` 與 Media 詳情（`MediaOut.awaiting_review`）看得到「等管理員審核」。`/impeccable shape` 產出 `docs/specs/m2/review-shape.md`（使用者拍板三段抬頭、撤銷就地確認、票 14 子集同元件不分段）；`QueueRow` 從 `IssueRow` 抽出，兩頁的 Issue 列是同一個元件。新演練情境 `review`。code-review Spec 軸抓到**兩個分頁同時按同一列會 500**（確認沒拿 `job_lock`），修成確認與撤銷共用 `_deciding`（`TestTwoTabs` 三種組合，拿掉鎖會紅）；Standards 軸抓到 `/review` 上 Issue 列的結果沒有 `aria-live`，補上。ruff / mypy（242 files）/ lint-imports（6 kept）綠燈，`pytest` **1885 passed**（票 06 之後再跑受影響的 238 條綠）、前端 **519 passed**；playwright 對 `--scenario review` 實跑確認一次、撤銷一次（磁碟上 E02 鏈接沒了、兩個來源都在），`deckhand` 的 `/api/review/*` 三支都 403、`/review` 被送到 `/health?denied=true`、導覽沒有入口、`/jobs` 與詳情頁說「等管理員審核」；1280 / 390 無橫向捲動 | `/implement docs/tickets/054-m2-07-review-plan-edit.md` |

### 這張票的決定與偏差

- 2026-09-23 M2 票 06：**撤銷不呼叫 `delete_job` 本人**，票面寫「走 `delete_job` 的 `unlink` 旗標」。`delete_job` 的單位是整筆下載、終點是 `removed`，撤銷的單位是一個檔案、終點是 `review`；共用的是「拆一條鏈接」那一步與它的 Route 守衛（`deletion.remove_one`、`route_targets`，`_remove_all` 也改走它）。而且撤銷**先拆、拆成了才改紀錄**：`remove_one` 失敗會丟出來（`_remove_all` 吞掉、撤銷回 409 `unlink_failed`），否則拆不掉的那一次會留下一個沒有帳本的媒體庫檔案。plan §6 review 列已改。
- 2026-09-23 M2 票 06：**撤銷時那一列 Plan Item 的 `audit` 與 `applied_at` 一起清**，票面只說清帳本那一列。那個檔案已經不在媒體庫裡，Plan 上不該再說它「套用過、待確認」——下載列表的「N 個待確認」數的就是 `plan_items.audit`。
- 2026-09-23 M2 票 06：**`issue` 那一類的列整件帶著 `IssueOut`**，另外仍有共同骨架的 `ref` / `reason` / `actions` / `at`（兩份來自同一個 `IssueView`，分不了岔）。這樣 `/issues` 與 `/review` 畫的是同一個 `IssueRow`，不必在前端把一份形狀轉成另一份。
- 2026-09-23 M2 票 06：**`ReviewKind` 五種都在 domain，但前端的分段表以「列的聯集」為鍵**（`ReviewRow['kind']`，現在只有 `audit` / `issue`）：列以 `Literal` 區分，所以那個 enum 本身不進 OpenAPI；票 07 把 `plan` 加進聯集時 `SECTION_OF` 與 `Row` 的 switch 會在 `tsc` 紅。
- 2026-09-23 M2 票 06：**`/impeccable shape` 只問了三題就定稿**（三段抬頭、撤銷就地確認、票 14 子集同元件不分段，使用者逐題拍板），沒有另外停下來請使用者確認整份 brief——它在 `/implement` 裡跑，其餘項目都照 `/issues` 的前例。要改的話看 `docs/specs/m2/review-shape.md`。
