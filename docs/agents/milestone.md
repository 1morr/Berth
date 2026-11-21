# 里程碑：開工與驗收

里程碑開工的 session 與做驗收票的 session 照這份做。其餘的票照 `AGENTS.md`〈每個 session 的流程〉。

## 開工

入口是使用者在新 session 下 `/to-tickets docs/roadmap.md 拆 <里程碑> 的票`。依序做完四步，第 4 步 commit 後才算完成：

1. **spec**：把 roadmap 裡它的那一節，依最新的 brief、plan 與上一個里程碑的結果細化成 `.scratch/<里程碑>/spec.md`，段落為〈目標〉〈範圍〉〈共同規則〉〈驗收〉〈票序〉。動筆前照 `AGENTS.md`〈視覺化〉出一頁計劃，使用者在頁上作答、貼回來之後才寫。roadmap 那一節的內容搬進 spec，標題留著，內文縮成一行連結，里程碑表的狀態改成「進行中」；別的列還有票沒做完時，問使用者哪一批先做，另一批的狀態寫明排在誰之後（roadmap 檔頭）。文件不足以寫出 spec 時，問使用者並補進文件。
   - 〈驗收〉分兩組，各用 `###` 標題：**Agent 驗**是測試、指令輸出、截圖對得到的；**使用者試**是使用者親手用才知道的（看不看得懂、手機上按不按得到、試用機上的實際結果），每條寫明怎麼啟動、試什麼。沒有就寫「無」和理由。
2. **票**：照 `/to-tickets` 提出切法，使用者同意後寫票，每張票照 `docs/agents/ticket-template.md` 寫明 `讀: plan §x；brief §y` 與 `## 驗收` 的勾選框。最後一張固定是驗收票 `NN-<里程碑>-acceptance`，被其他所有票擋。
3. **對程式碼**：拿 spec 和每張票對現在的程式碼，找出已經不成立的前提。票上講到現有程式碼的每一樣（路徑、函式、型別、列舉值、資料表欄位、設定、數字、「現在怎麼運作」的描述）逐一查：在不在、現在的行為和票假設的一不一樣、這個改動還會牽動哪些票沒提到的地方（呼叫端、登記表、斷言舊行為的測試）。票多就分給子代理，只回報對不上的，每條附票的原句和程式碼的 `檔案:行`；要拿給使用者的那幾條，你先自己開程式碼核對。每條附修法，照 `AGENTS.md`〈視覺化〉做成一頁給使用者接受或拒絕。接受的改進 spec 和票，各記一條決定；修法會改掉 brief、plan 或 ADR 已經寫定的事時，連同那一條原文一起給使用者看。
4. **收尾**：票序寫回 spec〈票序〉，progress.md 加一列 session 紀錄，「下一步」寫第一張票的指令，commit。

完成條件：票上講到現有程式碼的每一樣都查過，對不上的每一條使用者都接受或拒絕了。`tests/unit/test_scratch_specs.py` 守：spec 的五段與「使用者試」、roadmap 那一節縮成一行連到 spec、驗收票存在。

## 驗收票

依序做，前一步成立才做下一步：

1. 從里程碑開工的 commit 起跑 `mattpocock-skills:code-review`。
2. 用 `git log --first-parent`（排除並行分支雜訊）核對主線實際變更與計畫（brief、plan、ADR、spec）的偏差；查證程式碼現況必附 `檔案:行`，發現設計文件／ADR 與程式不符時單獨列出「文件與程式對不上」詢問使用者修哪邊，不自行挑一邊當真。spec〈驗收〉的 Agent 驗逐條對到一條測試或一次實跑，對照表記在票的 Comments，缺的補上；在乾淨的 checkout 跑全部檢查。
3. 各票 Comments 沒處理的發現逐條歸位：修掉、延後（寫進 roadmap 接手的那個里程碑的小節，沒人接的進〈不排里程碑〉）或不做。
4. **使用者試與決策追認**：彙整本段所有 `（Agent 定）` 決策（`docs/decisions.md`、各票 `決定：`——跑 `python3 scripts/ticket_notes.py <里程碑的目錄名>` 或 `1morr-skel notes <里程碑的目錄名>` 檢視——以及標 `Agent 定` 的新 ADR）、計畫偏差與未接手遺留，在請使用者試用時連同啟動方式與 spec `### 使用者試` 清單同輪呈交追認或推翻；progress.md 的「下一步」寫 `等使用者：試用 <里程碑>`，結束 session。使用者回覆後在新 session 接著做這張票：
   - 不滿意的項目或被推翻的決定，要改程式的各開一張修復票（`NNb-<slug>`，排在驗收票之前），修完再請使用者試。
   - 追認或推翻改定的決策與偏差定案寫回正式文件（brief、plan、ADR、`docs/decisions.md` 等）並標決定者，定案後才封存。
   - 使用者要 agent 代測：照做，並在 `docs/decisions.md` 記一條（使用者定），寫明哪幾項沒有人親手試過。
   - 使用者說可以了才往下。
5. **封存**：建 `docs/archive/<里程碑>.md`，三段：
   - `## Session 紀錄`：progress.md 裡這個里程碑的列連表頭搬過來，後面接 `python3 scripts/ticket_notes.py <里程碑的目錄名> --archive` 印的列。
   - `## 決定`：`docs/decisions.md` 裡標著這個里程碑的條目搬過來，後面接同一個指令印的條目。
   - `## 使用者試`：spec 的使用者試清單逐項寫結果；代測的寫誰測、哪幾項沒有人親手試過。

   commit 之前跑 `python3 scripts/docs_moved_lines.py HEAD docs/progress.md docs/decisions.md -- docs/archive/<里程碑>.md`。同一個 commit 把 roadmap 里程碑表的狀態改成「已驗收（日期），封存於 `docs/archive/<里程碑>.md`」；session 紀錄加一列 `<下一個里程碑> 準備`，「下一步」寫 `/to-tickets docs/roadmap.md 拆 <下一個里程碑> 的票`（若有已拆好排在後面的佇列則寫該佇列的指令）；沒有下一個里程碑就留空，只在對話告訴使用者。票檔留在 `.scratch/` 不動。
6. **CHANGELOG**：`python3 scripts/ticket_notes.py <里程碑的目錄名> --changelog` 印的條目併進 `CHANGELOG.md` 的 `## [Unreleased]`，同一個分類的接在一起；同一個功能在這個里程碑裡先 Added 又 Changed 的，併成一條 Added。要不要發版、push 先問使用者。

完成條件：spec〈驗收〉每一條都有證據或使用者的回覆；所有 `（Agent 定）` 決策都已追認且定案寫回正式文件，每個發現都歸了位；`docs_moved_lines.py` 印「遺失 0」；`ticket_notes.py --archive` 印的每一行都在封存檔裡，`--changelog` 印的每個功能都在 `CHANGELOG.md`；progress.md 與 decisions.md 只剩下一個里程碑的。
