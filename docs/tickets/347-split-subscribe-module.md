---
status: done
reviewed: 0f37ac65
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

1. 訂閱搬到 `berth/services/subscriptions.py`，函式除了兩處延後匯入之外逐字相同；匯入只有一個方向：`subscriptions → bangumi → rss`，import-linter 擋反方向。
2. 兩邊共用的 14 個輔助函式改成公開並標 `INTERNAL`，不進登錄表。
3. 命令名稱維持 `rss.*`：模組宣告 `COMMAND_GROUP`，登錄表照它組名字，同名就失敗。原本沒打算到這一步，是因為名字由檔名組出來。
4. 等著的集數只由 `rss.submit_waiting` 送出；RSS 頁的放行除外，照舊直接送。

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

- [搬移前後的比對與全部檢查](../evidence/347/README.md)：在 `712ac7ae` 上驗，177 個命令與 OpenAPI 逐字相同；送審前與審查後補的各一節，分別在 `2e8a7ba5`、`0f37ac65` 上驗。
- 0.5.2 格式的三種確認卡，搬完仍核准得成（`test_a_card_stored_before_the_commands_moved_still_runs`）。
- 畫面：[助理](../evidence/347/after-agent-1280.png)、[作品頁 Mikan](../evidence/347/after-mikan-1280.png)、[作品頁關鍵字](../evidence/347/after-keyword-1280.png)，390 寬的在同一個資料夾。

## Review

沒參與實作的新 session 核准 `2e8a7ba5`：用自己的 AST 比對、拿搬移前的程式出卡再用新程式按下去逐字相同、全部檢查通過（pytest 5883、vitest 2469、前端 e2e 102）。找到 `test_command_marks` 的一個漏洞，補好後核准 `0f37ac65`；文件裡的舊名稱在合併時改。
