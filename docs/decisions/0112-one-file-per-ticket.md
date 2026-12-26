---
status: accepted
decided-by: together
---
# 每張票、每個決定各一個檔，現況只看一頁

原本票在隱藏目錄、進度在一個長表、決定集中在一個檔再按里程碑封存，流程靠點名的外部 skill 跑。換成 `docs/STATUS.md`、`docs/tickets/`、`docs/decisions/` 與 `docs/WORKFLOW.md`：打開 repo 一分鐘內看得到現在做到哪、下一步、什麼在等使用者。

放棄的做法：維持舊格式。它要靠專用腳本與十來個測試才讀得出下一步。

舊票與舊決定全部搬過來，原文不改；程式碼註解裡的「M4 票 34」與「ADR 0008」照樣找得到。之後想換回去，還原那一個 commit。
