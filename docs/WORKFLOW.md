# 這個項目怎麼做事

```mermaid
flowchart TD
  A[想法或回報的問題<br/>使用者] --> B{有不知道答案的事？}
  B -- 有 --> S[探路票：量過、試過才定<br/>worker] --> D
  B -- 沒有 --> D[問完決定，切票，對過程式碼<br/>大腦]
  D --> E{使用者確認票單}
  E -- 要改 --> D
  E -- 可以 --> F[在自己的 worktree 做<br/>先寫會紅的測試<br/>worker]
  F --> G[pre-commit、全部測試<br/>機器]
  G -- 紅 --> F
  G -- 綠 --> H[獨立審查：實跑加讀程式碼<br/>審查者]
  H -- 打回 --> F
  H -- 高風險的票 --> I[第二位審查者專看那一塊<br/>審查者]
  I -- 打回 --> F
  I -- 核准 --> J
  H -- 核准 --> J[合併並更新紀錄<br/>大腦]
  J --> K[使用者在試用機上試<br/>使用者]
  K -- 不對 --> A
  J --> L{要發版？使用者同意}
  L -- 可以 --> M[推 tag：CI 加真服務 e2e 都綠才推 image<br/>機器]
```

使用者會在四個地方發現 Berth 壞掉，檢查就放在那裡：**下載了不要的東西**、**媒體庫裡的集數或檔名不對**、**畫面在桌機或手機上走不通**、**升級或安裝之後起不來**。

## 1. 想法怎麼變成票

- 外部服務的行為先查 `docs/research/facts-*.md`，沒有就現查官方文件或實測，寫回那裡並附來源（skill：`research`；沒有它時：每一條附打開過的連結）。
- 要跑過才知道的事開探路票，腳本留在 `scripts/experiments/`（skill：`prototype`；沒有它時：先寫下要量什麼，再寫最小的腳本）。
- 切完票先拿每一張對一次現在的程式碼：票寫的函式還在嗎、要改的地方有沒有別人也在用。找到的問題改進票裡，才給使用者看。
- 會送出下載、刪檔或取代檔案的票，動手前先在票裡寫好「不確定時怎麼辦」和要對的組合（入口 × 來源 × 選擇 × 外部服務的狀態）。寫「什麼時候可以送」，沒列到的一律不下載、不刪，或問人。
- 票寫清楚使用者做完能試到什麼。畫面、名詞（`GLOSSARY.md`）與推翻舊決定的草稿，使用者看過才定。

## 2. 一張票怎麼算做完

- 先寫會紅的測試，再改到綠；修 bug 先重現（skill：`tdd`、`diagnosing-bugs`；沒有它們時：commit 裡看得到那條測試在修之前會紅）。
- 每一條驗收都從真實的入口走過一次，輸出或截圖附 commit。
- 動到這些時加驗：

| 動到 | 還要驗 |
| --- | --- |
| 解析、命名、季集對應 | `berth bench`，`auto_wrong` 不得上升，貼數字 |
| 畫面 | playwright 在 1280 與 390 兩種寬度實跑，附改之前與之後的截圖；zh-Hant 與 en 都有文案 |
| 資料表 | migration 在一份舊版資料的副本上跑過；`alembic heads` 只剩一個 |
| 精靈、compose、qBittorrent 或 Jellyfin 的接法 | 真服務 e2e（`docs/development/e2e.md`） |
| 助理或背景 AI | 用真模型跑相關情境，記下花費；背景 AI 的每種任務先過 AI 評估才開放 |

## 3. 誰檢查、看多深

- 每張票由一個沒參與實作的新 session 審查：親自跑驗收，再對照 `AGENTS.md` 與 `docs/ARCHITECTURE.md` 看寫法。
- 下面幾類多一位審查者專看那一塊，試著把它弄壞：
  - 會送出下載、刪檔或取代檔案的路徑：送出的 torrent 收不回，刪掉的檔案回不來。
  - migration 與已存資料的形狀。
  - 登入、角色、token、API key，以及任何外部來的內容（RSS、網頁、模型輸出）。
- 開審前在任務書寫好哪幾類問題會擋合併。會下載或刪檔的票至少這三類：動到不該動的作品或季、沒同意就下載或刪除、畫面說的和實際做的不一樣。其餘能重現的照報，合併前開成票或寫進〈Unverified〉，讓使用者看過。
- 重審只看上次審過之後的差異，和上次的每個問題修好了沒有。
- 同一張票第三次被打回，停下來問使用者。

## 4. 機器擋什麼

- 每次 commit：格式、lint、型別、依賴方向、沒人用的前端程式碼、文件格式（`scripts/docs_check.py`）、commit 標題。
- 每次 push：同一組檢查，加後端測試、前端測試與前端 e2e。
- 每晚與發版前：真的 qBittorrent、Jellyfin、Prowlarr 走一遍。
- 還沒有：密鑰掃描、依賴漏洞、依賴更新（票 346）。

## 5. 程式碼的結構

- 模組與依賴方向在 `docs/ARCHITECTURE.md`，import-linter 強制。
- 新增 adapter、解析階段、services 的命令邊界或背景迴圈，或一張票要動到三個以上模組時，動手前先寫下介面，大腦看過再實作（skill：`codebase-design`；沒有它時：寫出呼叫端看得到的函式、它藏起什麼、誰會用）。

## 6. 畫面

- 風格定案在 `DESIGN.md`，審查者拿它對。
- 新頁面或改版面先出版面草稿給使用者看，存在 `docs/specs/`；一個階段的畫面做完後整體再走查一次（skill：`impeccable` 的 `shape`，收尾用 `critique`、`audit`、`polish`；沒有它時：做出真的頁面給使用者看，再照 `DESIGN.md` 逐頁檢查兩種寬度與鍵盤操作）。

## 7. 怎麼交到使用者手上

- 合併用合併 commit（`--no-ff`），結尾 `Ticket: NNN`，同一個 commit 更新票、`docs/STATUS.md`、`docs/ARCHITECTURE.md` 與 `CHANGELOG.md`。
- 隨時試最新版：`docs/development/fake-backend.md` 的替身，不需要真服務。
- 發版照 `docs/development/release.md`，push 與 tag 每次先問使用者，問的時候列出已知會誤下載、誤刪的問題，由使用者決定要不要帶著發。推出去的 tag 不移動；壞了就發下一個修正版，使用者可把 image 釘回上一版（`docs/guide/upgrading.md`）。改了資料表的版本退不回去，發版說明要寫先備份。
- 一個階段做完：使用者試一遍、追認還沒看過的決定，才算結束。

## 8. 用哪個 skill

寫在上面各節：`research`、`prototype`、`tdd`、`diagnosing-bugs`、`codebase-design`、`impeccable`。沒裝的照同一條的後半句做。
