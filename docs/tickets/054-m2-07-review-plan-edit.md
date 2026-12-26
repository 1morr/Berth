---
status: done
phase: 4
feature: 審核
needs: [053]
---
# Review Queue ⅔：低信心 Plan 逐列編輯 + 批次核准

M2 最重的一張。低信心的 Plan 停在 `review`，M1 給的是**一份唯讀的答案**；這一票讓人改得動並套用得下去。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

M2 最重的一張。低信心的 Plan 停在 `review`，M1 給的是**一份唯讀的答案**；這一票讓人改得動並
套用得下去。

**前置：Plan item 的理由改成封閉集合的 code + 參數**。現在是後端拼好的句子，翻不了譯也對不了
測試。這件事要先做——它是這一票的地基，不是收尾（票 06 的列已經照這個形狀走，這裡把 Plan item
自己的理由也收進同一套）。

**端點**：`PUT /plans/{id}/items`（逐列改季集與動作）、`POST /plans/{id}/approve`、
`POST /plans/{id}/reject`，核准之後走 `apply_plan`。

**`review` 的出邊**（§3.1）要在這一票走通：核准 → `importing`；拒絕 → 該往哪去（狀態機那一節
寫死了，照它做，不要自己發明）。

**逐列能改什麼**：季、集（起訖）、動作（正片 / extra / 忽略 / Unmatched）。改完的那一列要當場
看得到它會落在哪個目標路徑——命名是純函式（plan §5），前端不重算，由後端在回應裡給。

**批次核准**：整份 Plan 一次核准是常態；逐列改過之後仍然是同一顆按鈕。

**UI 先 `/impeccable shape`**：這一頁的 Plan 表格是 M2 最密的畫面（逐列可改 + 目標路徑預覽 +
理由），而且窄版要做得完（plan §7：審核、佇列、送單在手機上要做得完）。

## Done when

- [x] Plan item 的理由是封閉集合的 code + 參數，zh-Hant 與 en 兩份都有；後端拼句子的舊路徑刪掉
      （不留相容層）
- [x] 逐列改季集之後，那一列當場顯示新的目標路徑，且與 `apply_plan` 真的寫出來的一致
      （同一份命名函式，測試斷言兩者相同）
- [x] `PUT /plans/{id}/items` 對不合法的改動是拒絕而不是默默接受（至少：集數範圍反了、
      動作與檔案分類矛盾）
- [x] 核准 → Job 進 `importing` → 檔案真的入庫（整合測試走完整條）；拒絕 → 照 §3.1 的出邊
- [x] 批次核准與逐列改過之後的核准是同一條路徑（不是兩套）
- [x] `/review` 的 `plan` 那一類的列出現在最前面那一組（票 06 定的排序）
- [x] `user` 登入時 `/plans/{id}/items`、`approve`、`reject` 全是 403
- [x] `/impeccable shape` 產出留在 `.scratch/m2/`；窄版（390px）走得完整條審核，playwright 實跑
      附截圖或文字結果
- [x] lint、type、test 綠燈

## References

- plan §4（解析器階段與核心型別）、§5（命名引擎）、§6（plans 群組、review 群組）、§3.1（Job 狀態轉換，`review` 的出邊）；brief §6.5、§7.1–§7.4、§9.4

## Evidence

舊流程在 `36da58aa`（2026-09-23）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-23 code-review（Standards）：`PlanEditor` 的 `heavy` prop 名稱讀不出「置頂那幾列用粗左框」——
  **沿用**：`FileEntry` 早就用 `heavy` 表示同一件事（「這一列要人看一眼」，線變重不是變紅），換名字等於兩個詞說一件事。
- 2026-09-23 code-review（Standards）：`review_decided` 的 payload 用 `PlanStatus` 的值（`approved` / `rejected`），
  而按鈕的 enum 是 `PlanDecision`（`approve` / `reject`）——**不改**：事件是過去式的紀錄，說的是 Plan 變成了什麼狀態；
  前端的時間線以 `approved` 判斷。要換成事件自己的字面值時兩端一起改。
- 2026-09-23 code-review（Spec）：`target_exists` 的 Plan 不改那一列就核准會再撞一次、再停回 review——**不擋**：
  把媒體庫裡那個不是 Berth 鏈接的檔案移走之後原樣核准正是合法的下一步（計劃區那一句就這樣說）。
  要擋的話得先知道那個檔案還在不在，那是一次磁碟讀取，留給有 repro 的時候。
- 2026-09-23 code-review（Spec）：使用者略過的字幕，影片改回入庫時不會自動跟回來（要手動改回「字幕」）——刻意的
  （`parser.revise` 的註解）：人說略過就是略過。
- 2026-09-23 Plan 的 `summary_json` 在 audit 撤銷之後沒有重算（票 06 的 `_back_to_review` 只換 `review_reason`），
  佇列那一列的「要入庫 N 個 / 低 N」會比表格舊一格，逐列改一次就重算。沒有 repro 要修，記一行。

## 舊流程的資料

- 舊編號：M2 票 07（`.scratch/m2/issues/07-review-plan-edit.md`）
- 舊票的 Blocked by：06（佇列端點、清單元件與 `/review` 頁）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-23 | M2 07 Review Queue ⅔：低信心 Plan 逐列編輯 + 批次核准 | **`review` 的兩條出邊走通**：`PUT /plans/{id}/items`、`POST /plans/{id}/approve`（`review → importing`，叫醒 importer）、`POST /plans/{id}/reject`（`review → completed`，叫醒規劃器整份重算），三支只有 admin（`ADMIN_ROUTES`）。**前置：Plan Item 的理由改成封閉集合**（`ReasonCode` 42 種 + 參數），句子在前端 zh-Hant / en；每一種帶哪幾個參數寫死在 `REASON_PARAMS`，`why()` 組的那一刻核對，兩份語言的佔位符由 `tests/unit/test_reason_codes.py` 逐句比對（雙向變異在檔內）；拼句子的舊路徑刪掉，migration `b58e3d1f7a20` 清空舊的英文句子（使用者拍板）。**核准＝照提案入庫**（`/impeccable shape` 四題使用者全照建議，`docs/specs/m2/plan-edit-shape.md`）：`pending_review` 的 Plan 每一列的 `target_path` 是核准後的落點（`parser.promote` + `parser.revise`，與規劃同一份 `_target_of` / `_subtitle`），核准寫下的就是那一份；沒提案的列與撞路徑擋住核准。不合法改動是 11 種 `PlanRefusal`。`/review` 的 `plan` 那一類排最前、表格就地展開、逐列「改 → 套用」、核准一顆、拒絕就地確認；`/jobs` 上 admin 多一條到 `/review` 的路。新服務模組 `services/plan_view.py`（讀 + 落點）與 `services/plan_review.py`（三支命令）。**這一輪抓到兩個真缺陷**：拒絕之後重算出來的 `review_required` 被事件去重吞掉（`review_decided` 補成界線，時間線測試紅 → 綠），以及 API 測試在背景迴圈半途結束造成的 aiosqlite 連線洩漏（全量跑才看得到，改成等迴圈那一輪做完）。**code-review**：Spec 軸抓到 audit 撤銷之後原樣再核准會把剛拆掉的鏈接鏈回去（撤銷那一列改回沒有提案，測試紅 → 綠）與同一次 PUT 重複 id 被後者蓋掉（422）；Standards 軸抓到 CONTEXT.md 漏了 Landing（補詞條）與兩條小 smell（修掉），其餘寫進票的 Comments。ruff / mypy（140 files）/ lint-imports（6 kept）綠燈，`pytest` **1942 passed**、前端 **531 passed**、`berth bench` 172 / 0；playwright 對 `--scenario review`（多一筆規劃器真的算出來的低信心 `- 05`）實跑：390px 改季集 → 路徑當場換成 S02E05、焦點回到「改」、無橫向捲動 → 核准 → 媒體庫裡那一條路徑真的是來源的硬鏈接（同 inode、nlink 2）；1280 深色表單四欄對齊、不合法改動就地說理由、拒絕後時間線有第二筆待審核；`deckhand` 的 PUT / approve / reject 都 403、GET 200、`/review` 送到 `/health?denied=true` | 提醒使用者開新 session；`/implement docs/tickets/055-m2-08-review-unmatched-rematch.md` |

### 這張票的決定與偏差

- 2026-09-23 M2 票 07：**核准＝照提案入庫**（使用者拍板，`docs/specs/m2/plan-edit-shape.md`）。票面只說「整份 Plan 一次核准」，沒說待審核的列怎麼處置；決定是季集完整就照提案入庫，沒有提案的列（光碟、推不出季集）與兩列撞同一條路徑擋住核准。為了讓「按之前就看得到會寫到哪裡」成立，`pending_review` 的 Plan 在 `GET /plans/{id}` 上的 `target_path` 是核准後的落點而不是存下來的那一格（plan §4.2 的「只有會被寫出去的檔案有值」在這裡再讓一步）。
- 2026-09-23 M2 票 07：**拒絕照 plan §3.1 走 `review → completed`，規劃器整份重算**——意思是「丟掉這一份（連同改過的列）、重來」。票面要求照狀態機做、不自己發明，所以沒有「只拒絕但保留」的第三種；確認區的那一句照實說出會丟掉改過的列。
- 2026-09-23 M2 票 07：**`record_event` 的去重界線多了 `review_decided`**（原本只有 `retried`）。拒絕之後重算出來的 `review_required` 與第一份一字不差，在一分鐘窗口內會被當成重複吞掉——時間線停在「已拒絕」而那一筆已經又停回待審核。
- 2026-09-23 M2 票 07：**audit 撤銷時那一列 Plan Item 回到沒有提案**（`review`、季集與路徑清空），推翻票 06 只清 `audit` 與 `applied_at` 的做法。核准是照提案入庫，提案留著的話原樣按一次就把剛拆掉的鏈接鏈回同一條路徑（code-review 的 Spec 軸抓到）。解析器當時的理由留著。
- 2026-09-23 M2 票 07：**逐列能改的處置由後端依分類給**（`EDITABLE_ACTIONS`）：影片與特典可互換、字幕只能跟著影片或略過、光碟結構只能對不到或略過、其餘只能略過。票面的「動作與檔案分類矛盾」就是不在這張表上的組合。已經鏈接進媒體庫的列在這裡改不動（409 `item_applied`），那是票 08 rematch 的事。
- 2026-09-23 M2 票 07：**舊格式的英文理由由 migration 清空、不轉換**（使用者拍板）。沒有相容層：`reasons_json` 裡不再有字串。
