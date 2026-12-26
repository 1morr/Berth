---
status: review
phase: 11
feature: RSS 訂閱
---
# 把訂閱那一段從 `rss.py` 搬到自己的檔

現在：輪詢、綁定、排除規則和訂閱擠在一個 3,516 行的檔裡，改訂閱很容易漏看別處，0.5.2 的止血版因此審了四輪。做完：訂閱有自己的檔，你用起來完全一樣。票 324 要在它上面改「哪些下載可以送」。

## Request

> 好，都照建議

（指 0.5.2 回顧的改進第 2 條：先把訂閱那一段從 `rss.py` 搬到自己的檔，單獨一張票，排在 324 之前，只搬不改行為。）

## Done when

- 助理訂閱、作品頁訂閱（Mikan 與關鍵字）、RSS 頁的畫面和結果都和之前一樣。
- 升級前就在對話裡、還沒按的訂閱卡，升級後照樣按得成。

## Approach

1. 先畫出訂閱用到 `rss.py` 的哪些東西、`rss.py` 又用到訂閱的哪些，定出兩邊的介面。
2. 把訂閱的函式與型別搬到新的模組，一行邏輯都不改。
3. 命令的名稱與 API 保持不變，並用機器比對搬移前後的命令登錄表和 OpenAPI。

## References

- `docs/retros/2026-12-26-season-picker-0-5-2.md`：為什麼要搬。
- `docs/tickets/324-m6-01-subscribe-picks-season.md`：接著要在新檔上改什麼，介面要替它留位置。

## Notes

- **命令名稱不能變**：登錄表用模組名組出 `rss.subscribe`、`rss.subscribe_mikan`、`rss.subscribe_search`、`rss.search_subgroups`、`rss.list_subscriptions` 這類名字，存著的確認卡（`proposals`）、給模型的工具清單、`Depends(Command("rss.…"))` 與 `inverse=` 都認它。搬完名字要一樣，做法由做的人定，但不能靠改寫資料庫。
- 只搬不改：不順手改邏輯、命名、文案或資料表。看到該改的記在回報裡。
- 不留轉手的舊匯入：呼叫端與測試改成從新模組匯入。`rss.py` 與新模組不互相 import（現在 `rss` 與 `bangumi` 有一處延後 import，能順著解開就解開，解不開就照舊並說明）。
- 搬移前後各印一份命令登錄表（名稱、輸入 schema、效果、旗標、inverse、about）和 OpenAPI，要逐字相同；差異檔放證據。
- 審查時拿 `git diff --color-moved` 對：移動以外的改動要逐行說得出原因。
- 動手前先把兩個模組的介面寫下來問大腦（`docs/WORKFLOW.md`〈程式碼的結構〉）。

## Evidence
