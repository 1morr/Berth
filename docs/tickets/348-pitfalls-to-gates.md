---
status: todo
phase: 11
feature: 開發基礎
needs: [324]
---
# 三個常踩的坑改成機器擋

現在：前端的型別錯誤 commit 時不會擋、開著 proxy 的電腦跑測試會整批失敗、跑一次畫面測試就會改到文件裡的截圖，都靠人記得。做完：這三件事由機器處理，`AGENTS.md` 少三行。

## Request

> 好，都照建議

（指 0.5.2 回顧的改進第 4 條：把 `AGENTS.md` 的三個坑改成機器擋。）

## Done when

- 在 `web/` 放一個型別錯誤再 commit，會被擋下；只改後端時不多跑。
- 設著 `ALL_PROXY=socks5://…` 跑後端測試，結果和沒設時一樣。
- 跑完全部前端 e2e，`git status` 是乾淨的。

## Approach

1. pre-commit 加一道前端型別檢查，只在動到 `web/` 時跑（約 10 秒）。
2. 測試開始時清掉 proxy 環境變數，真服務 e2e 也一樣。
3. 週報那條 e2e 的截圖改寫進測試輸出的資料夾，不再覆蓋 `docs/evidence/232/`。
4. 刪掉 `AGENTS.md`〈踩過的坑〉的三行。

## Notes

- 每一道都要先看它擋得住：把當初的錯放回去，要變紅。

## Evidence
