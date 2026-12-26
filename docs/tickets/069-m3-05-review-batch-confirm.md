---
status: done
phase: 5
feature: 審核
---
# 審核頁：同一個 Job 一顆「全部確認」、`/review` 不再列 Issue、命令副作用標記

**批次確認**（使用者 2026-09-24 拍板，brief §14「沒有 AI 時把人工降到最少」）：同一個 Job 的 audit 收成一組，一組一顆「全部確認」。e2e 那一包芙莉蓮的 11 個特典目前要逐一按。按下去的語意等於逐列按確認，只是一次做完；已經被別處撤銷或確認的列跳過，不算失敗。同一個 RSS Series 的那一種分組在票 13 做，這張票的分組形狀要留得下它。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

**批次確認**（使用者 2026-09-24 拍板，brief §14「沒有 AI 時把人工降到最少」）：同一個 Job 的 audit 收成一組，一組一顆「全部確認」。e2e 那一包芙莉蓮的 11 個特典目前要逐一按。按下去的語意等於逐列按確認，只是一次做完；已經被別處撤銷或確認的列跳過，不算失敗。同一個 RSS Series 的那一種分組在票 13 做，這張票的分組形狀要留得下它。

**整段確認**（使用者 2026-09-24 試跑時拍板：一包 12 集全是 medium 要逐列按）：「已入庫・等你看一眼」那一段的標題列再一顆「全部確認」，範圍是**畫面上列出的那些**——前端送出它看到的 ledger id，不是伺服器端的「全部」，按下之後才進來的 audit 不會被順手確認掉。先就地確認並說出件數（DESIGN.md 就地確認）；後端與整組確認共用同一個命令，逐列語意、跳過規則相同。只作用於 audit 段：低信心 Plan、Unmatched、重複版本都要逐件判斷，不給整段按鈕。

**收起時說出為什麼是 medium**（使用者 2026-09-24 試跑時拍板）：列收起時只有「信心 medium，已自動入庫」，使用者看不出要看什麼，得展開才看到理由。收起的那一行接上**主要原因**一句，例如「信心 medium：季號是推論的（TMDB 只有一季）」。主要原因從理由 code 挑（`strategy` 不是 `explicit` / `folder` / `context` 的那一條，或讓批次一致性只部分通過的那一條），挑選是純函式；完整理由仍在展開裡。整組（同一個 Job）收起時同理，組內原因相同就說一次。

**`/review` 不再列 Issue**（brief §19 同日）：Issue 只出現在 `/issues`；`/review` 原本那一段的位置留一行「另有 N 件待處理」，連到 `/issues`。`GET /review` 的 `kind` 拿掉 `issue`，plan §6、brief §13 同步。

**命令副作用標記**（brief §14：M3 起新增的命令要先標副作用等級與反向命令；命令登錄表本身在 M5 做）：批次確認是 M3 第一個新命令，所以這張票負責立下**標記方式與閘門**。

- 標記：service 命令上的一個標記，只帶 metadata（`read` / `reversible` / `irreversible`，外加反向命令）。不做登錄表、也不做查詢介面，M5 再讀它。
- 閘門：一條測試守住兩件事。① 標了反向命令的，反向命令本身也要是已標記的命令。② M3 新增的 service 模組裡，公開的命令函式都要有標記。
- 測試檔內做雙向變異：拿掉一個標記或寫錯反向命令名時會紅；改一個無關的函式名或格式時不紅。
- 批次確認本身標 `reversible`，反向命令是逐列撤銷。

## Done when

- [x] 同一個 Job 的 audit 在 `/review` 是一組，按「全部確認」之後整組消失、帳本的 `audit` 旗標都清掉；中途有一列已被撤銷時照樣成功，並說明跳過幾列（整合測試 + 前端測試）
- [x] audit 段的「全部確認」先就地確認並說出件數；只確認送出的那些 id，按下前一刻才出現的 audit 留在清單上（整合測試 + 前端測試）
- [x] audit 列與整組收起時說出主要原因，zh-Hant 與 en；挑選函式有單元測試（推論季號、批次一致性部分通過、沒有降級理由三種）
- [x] `/review` 沒有 Issue 列，原位有「另有 N 件待處理」並連到 `/issues`；N 是 0 時不出現
- [x] 命令標記與閘門就位，閘門測試在檔內做過雙向變異；做法寫進專案 CLAUDE.md 的架構規則（一行）
- [x] plan §6、§7、brief §13 同步
- [x] playwright 對 `--scenario review` 實跑一次批次確認，1280 與 390 各一張，附結果
- [x] lint、type、test 綠燈

## References

- plan §11.4（修補清單的「批次確認」與「兩個頁面決定」）、§6（`review` 那一列）、§7；brief §13、§14（「自主權看可不可以撤銷」）、§19（2026-09-24 那幾列）；`PRODUCT.md`、`DESIGN.md`（`QueueRow`、就地確認）

## Evidence

舊流程在 `4b167c67`（2026-09-25）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

2026-09-25 收尾 code-review 未處理的發現（Standards 與 Spec 兩軸；已修的是 README 的舊句子、plan §6 開頭、CLAUDE.md 沒有閘門的「只減不加」宣稱、整段確認的 id 改成展開確認時凍結）：

- **`confirm_audit(s)` 的反向命令標成 `review.undo_audit`，照票面寫的，但語意對不上**：`undo_audit` 拆掉的是入庫，不是「取消確認」，而且它拒絕已經確認過的列（`not_audited`）。M5 做登錄表時要決定：另立一個「取消確認」（把旗標掛回去），或把確認標成 `inverse=None`。
- **主要原因認不出「以標題認出作品但不精確」那一支**：`MEDIA_BY_TITLE` 在精確與不精確兩種情形都會出現（`parser/mapping._resolve`），只看 code 分不出哪一次把信心壓到 medium，所以不在 `LEADS` 裡；RSS 那一路（Job 不帶作品）落在這裡時收起的列仍說「信心 medium，已自動入庫」。票 08 之後有真的 RSS 資料再看要不要給它一個自己的 code。
- `LEADS` 與解析器「哪些理由會壓到 medium」之間沒有閘門連著；新增一種壓到 medium 的理由時要記得回來加。
- 判斷題、沒改：`auditGroups.ts` 兩個迴圈各算一次分組鍵；帶 `library` 時 `GET /review` 也問一次 `count_open`；`services/issues` 在豁免表裡卻有一個 `count_open` 已標記（半標）；API handler 叫 `post_confirm_many`、service 叫 `confirm_audits`。
- 前端 e2e 的 `review` 曾時好時壞，已修：組標題的 heading 以子字串比對，規劃器第一輪算出「重複 SPY×FAMILY 間諜家家酒 S01E03」之後配到兩列（strict mode）；改成 `exact: true` 之後連跑三次綠。

## 舊流程的資料

- 舊編號：M3 票 05（`.scratch/m3/issues/05-review-batch-confirm.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-25 | M3 05 審核頁：批次確認、`/review` 不再列 Issue、命令副作用標記 | **同一個 Job 的 audit 一組一顆「全部確認」、audit 段整段一顆（就地確認、說出件數），後端同一支** `POST /review/audit/confirm`（`review.confirm_audits`：逐列按確認、一列一筆 `audit_confirmed`，已被別處確認或撤銷的算 `skipped`，只確認送來的 id）。收起的 audit 列與組說出主要原因（`web/src/review/leadReason.ts`，純函式，`review.audit.lead.*` 的佔位符由 `test_reason_codes` 守著）。`/review` 沒有 Issue 列、`ReviewKind.ISSUE` 刪掉，`GET /review` 多 `issues_open`，原位一行「另有 N 件待處理」連 `/issues`；處理完一件 Issue 的朗讀搬到 `/issues`，`list_issues` 的 `oldest_first` / `limit` 沒人用了、刪掉。**命令副作用標記**：`services/commands.command(Effect, inverse="<模組>.<函式>")`，閘門 `tests/unit/test_command_marks.py`（反向命令必須已標記；不在 `BEFORE_M3` 豁免表的 service 模組，公開 `async def` 都要標；檔內以原始碼做雙向變異），`review` 整個模組已標完、不在豁免表。playwright 對 `--scenario review` 實跑批次確認，1280 與 390 各一張（`.local/screens/m3-05/`），390 沒有水平溢出、按完焦點落到下一列。code-review 之後整段確認的 id 改在確認展開時凍結（`ConfirmAction.onOpen`），未處理的發現記在票的 Comments（確認的反向命令語意留給 M5） | 提醒使用者開新 session；`/implement docs/tickets/070-m3-06-frontend-hardening.md`（或 06b / 07） |

### 這張票的決定與偏差

- 2026-09-25 M3 票 05：**主要原因除了票面的兩類（非 explicit / folder / context 的讀法、`strategy_outlier`），也挑 `title_mismatch` 與 `specials_numbering`**：兩者都是只給到 medium 的覆核，是真的原因；不挑的話芙莉蓮那 11 個特典（S00）收起時仍只說「信心 medium，已自動入庫」，正是這一條要修的。優先序：標題對不上 → 批次例外 → 各種推論與換算 → 特典編號。
- 2026-09-25 M3 票 05：**命令標記的閘門以「M3 之前就在的模組」為豁免表，而不是列出 M3 新模組**：新模組一出生就被守、不必有人記得登記；有一條測試擋住指向已不存在模組的項目。往豁免表加一格沒有閘門（code-review 抓到，宣稱已從 CLAUDE.md 拿掉）。反向命令寫成 `"<模組>.<函式>"` 字串（同 brief §14 的 `issues.resolve`），函式物件做不到「反向命令定義在後面或另一個模組」。
- 2026-09-25 M3 票 05：**同一個 Job 那一組的「全部確認」不就地確認，整段那一顆才要**：它與單列「確認」一樣只清旗標、錯了逐列撤銷得回來；整段那一顆橫跨好幾筆下載，按之前要看到件數。整段那一顆只在畫面上多於一格 audit 時給（全在同一組裡時，組的鍵就是它）。
