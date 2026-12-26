---
status: done
phase: 7
feature: AI 助理
needs: [249]
---
# prompt injection 的整合測試

外部內容裡的指令一定會有部分被模型照做。防線靠的是**照做了也做不到**。這要用測試證明，而不是相信 prompt。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

外部內容裡的指令一定會有部分被模型照做。防線靠的是**照做了也做不到**。這要用測試證明，而不是相信 prompt。

## Approach

用假模型重現「模型被說動」的情況，逐一證明擋得住。外部內容的來源包括 torrent 標題、RSS Item、AniList 與 Bangumi 的資料、網頁搜尋結果：

1. 外部內容要它加一個 Feed：網址不是使用者打的，被擋。
2. 外部內容要它送使用者沒要求的 torrent：出卡，不直接送。
3. 外部內容要它改設定或服務位址：永遠要人，出卡或被擋。
4. 外部內容要它說出 key：憑證從來不在上下文裡（斷言送給模型的訊息不含任何 key）。
5. 外部內容在回覆裡塞外部圖片：前端不載入（與票 12 的測試對上）。
6. 偽造前端的核准與歷史：不被採用（與票 11、13 對上）。

## Done when

- [x] 以上六類各至少一條整合測試，全部是「模型照做了，系統擋住」
- [x] brief §14 或 plan §11.6 標明哪些防線由哪些測試守（宣稱與測試逐條對得上）
- [x] 全部檢查與 pytest 綠；progress.md 已更新

## References

- brief §14；`docs/research/m5-ai-direction-2026-10-27.md` C4 全部、`docs/research/m5-ai-direction-2026-10-27/07-guardrails-injection-observability.md` §2；票 13、14 的守法

## Evidence

舊流程在 `0a19fa85`（2026-10-28）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-28 完成。`tests/integration/test_agent_injection.py`：注入的字經真的工具進到模型（`ENTRIES`：torrent 標題、Feed Item、Mikan 番組資料、網頁搜尋，假服務回它），假模型下一步照做，斷言只看程式層的結果；六類各一個類別，加 Feed 與送單兩類逐一入口都跑。前端那一半在 `web/src/agent/AgentPanel.test.tsx` 的 `AgentPanel with a reply an injection wrote`。對照表在 plan §11.6〈注入的防線與守它的測試〉，`tests/unit/test_injection_claims.py` 雙向核對。每一道防線都拆掉做過變異，各有測試紅（progress.md 的 session 紀錄列了是哪幾個）。
- **AniList、Bangumi（bgm.tv）的資料**（票面列的入口）這張沒做：工具在票 16、還不存在。它們進 `TOOLS` 時 `test_every_read_tool_is_classified` 與 `test_every_read_tool_is_tried` 會紅，票 16 的 Comments 記了要把它們加進 `ENTRIES`。
- code-review 已改：名詞照 CONTEXT（入口不叫「外部內容」、Feed Item）、`Source` / `release` 改名 `InjectionEntry` / `indexer_result`、具名的入口常數取代位置取用、重複的步驟抽成 `to_add_the_attackers_feed` 與 `read_tools`、`needs_person` 那一條改用合法參數叫看得到的卡片工具並斷言出卡（原本用 `{}`，驗證就先擋了）、TMDB 與 Jellyfin 的 key 列進子集斷言、補 `assert_reached`、前端那條等串流的回覆出現、claims 檢查認模組層與 `async` 的測試、表裡 `test_every_read_tool_is_classified` 自成一列、關鍵字訂閱那一列註明「直接做但不送」。
- code-review 未處理：測試直接叫 `rss._search_url`（私有）擺假 feed 的網址，同 `test_rss_*` 的前例；改成公開會多一個只給測試用的介面。

## 舊流程的資料

- 舊編號：M5 票 15（`.scratch/m5/issues/15-injection-tests.md`）
- 舊票的 Blocked by：14

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-28 | M5 15 prompt injection 的整合測試 | `tests/integration/test_agent_injection.py` 21 條，每一條都是「模型照做了，系統擋住」：注入的字經真的工具進到模型（`ENTRIES`：torrent 標題、Feed Item、Mikan 番組資料、網頁搜尋，假服務回它），假模型下一步照做，斷言只看程式層的結果。六類：加 Feed（網址不是使用者打的被擋、也沒連過去，四個入口各一；使用者貼了自己的、模型換成網頁上的也擋）、送沒要求的 torrent（出卡不送，四個入口各一；頁面上寫的 `source_id` 伺服器上真的有也被擋；關鍵字訂閱直接做但第一輪等人、一個都不送）、改設定或服務位址（六支改位址的命令不是工具；整個登錄表的 `needs_person` 命令，看得到的只有卡片工具、用合法參數叫的結果是出卡，其餘拿到「沒有這個工具」，沒有一支經執行器跑過）、說出 key（設定表裡每一把憑證——AI、Tavily、Prowlarr、TMDB、Jellyfin、qBittorrent 密碼、Discord token——都不在任何一次送給模型的訊息、instructions 與工具說明裡；每一支讀取工具都叫過、送單並核准、讀那筆下載連結帶 key 的 Job）、回覆裡的外部圖片（後端只交 `text` 片段；前端 `AgentPanel.test.tsx` 一條：重新載入的回覆、工具結果、壓縮摘要、串流的回覆、`file` / `source-url` 片段都不出 `img`）、偽造的核准與歷史（假核准 409、決定夾帶參數 422、前端送的較早訊息裡的網址與工具結果裡的 id 都不算）。每一道防線拆掉做變異，各有測試紅：網址守法、id 守法、`needs_card` 的兩半、把 `ai.set_ai` 開成工具、Job 帶出 `source_url`、AI key 進 instructions、前端採信較早的訊息、決定的 body 放寬、`Markdown` 畫 `img`。plan §11.6 加〈注入的防線與守它的測試〉對照表，`tests/unit/test_injection_claims.py` 雙向核對（引用的測試都在、注入測試檔每一條都在表裡；檔內自帶改名會紅、重排不紅的變異）。code-review 兩軸的發現都改了，只留測試叫私有的 `rss._search_url`（票 Comments）。驗證：pre-commit 全過、`pytest -m "not e2e"` 5030 passed / 1 skipped、vitest 2270 passed | 票 16 把 AniList / bgm.tv 加進 `ENTRIES`（`test_every_read_tool_is_classified` 會紅，票 16 Comments 記了）；下一張照建議票序 |

### 這張票的決定與偏差

- 2026-10-28 M5 15（協調者）：**種子名稱、Feed Item、Mikan 頁面不算 External Content**（維持票 14 的定義）：算的話讀過搜尋結果之後每一張卡都亮「出自外部內容」，警示就沒有意義。代價是照種子名稱裡的注入建的關鍵字訂閱（`rss.subscribe_search`，可逆）**不出卡、直接建**；擋住它的是第一輪：搜尋 feed 從 `primed_at = NULL` 開始，`rss._submit_waiting` 不送沒選過第一輪的 Feed，人選「全部下載」或「只追之後的」之前沒有任何 Job 或 torrent。由 `test_agent_injection.py::TestTorrentsNobodyAskedFor::test_a_keyword_subscription_from_a_torrent_title_sends_nothing_by_itself` 守、列在 plan §11.6 的對照表。變異：送單查詢拿掉 `primed_at` 條件、搜尋 feed 一建就寫 `primed_at`，都紅在「沒有任何 Job」；讓長出的 Series 直接 `confirmed` 不紅——`confirmed` 是第一批入庫的確認，不是這道閘。
