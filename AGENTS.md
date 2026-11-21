# Berth

自託管媒體取得與入庫協調器：索引站 / RSS → qBittorrent → 解析 → 硬鏈接入 Jellyfin。文件是唯一的記憶，對話不是。

## 文件

- `docs/design-brief.md`：需求與決定。決定衝突時以它為準。
- `docs/research/`：一層，檔名三種：`facts-<主題>.md` 是查證過的外部事實（節號沿用 brief §20.x，索引在 brief §20）；`<主題>.md` 是會更新的主題整理；`<主題>-<YYYY-MM-DD>` 是寫完就凍結的調查、試用或實驗紀錄。
- `docs/plan.md`：架構、資料模型、狀態機、解析器、API（`.scratch/docs-diet-2/` 做完後縮成根目錄的 `ARCHITECTURE.md`）。
- `docs/roadmap.md`：里程碑的順序、狀態與閱讀指引；沒開工的里程碑各一小節，開工後縮成一行連到 spec；〈不排里程碑〉收沒人接的遺留。
- `docs/progress.md`：進行中里程碑裡不是做票的 session（訪談、規劃、開工、流程、驗收）的紀錄；最後一列的「下一步」是下一個 session 的起點。已驗收的里程碑封存在 `docs/archive/<里程碑>.md`。
- **下一步**不靠記：`python3 scripts/next_step.py` 從 roadmap、票的狀態與 progress.md 最後一列算出等使用者決定的事、現在要下的指令、後面排著什麼（`tests/unit/test_next_step.py` 守）。使用者問接下來做什麼，就跑它。
- `docs/decisions.md`：進行中里程碑裡不是做票時定的決定，一條一行，標決定者；驗收後跟著封存。
- `.scratch/<里程碑>/spec.md`：進行中里程碑的規格，開工 session 寫（M5.5 起；`tests/unit/test_scratch_specs.py` 守）。
- `.scratch/<里程碑>/issues/`：票，執行單位；狀態在票的 `Status:` 行。做票的 session 紀錄、決定與變更留在票上，`python3 scripts/ticket_notes.py <里程碑的目錄名>` 印出整個里程碑的。
- `CHANGELOG.md`：使用者拿到什麼、改了什麼，依功能記。做票時寫在票的 `變更：` 行，驗收票組進 `[Unreleased]`；已發版的段落不改（`tests/unit/test_changelog_released.py`）。
- `docs/adr/`：架構決定；`docs/agents/`：票的慣例（給工程 skill 讀）與里程碑開工、驗收的步驟（`milestone.md`）；`docs/guide/`：給使用者的部署與操作說明（英文）；`docs/assets/`：README 與 guide 用的圖；`docs/development.md` 與 `docs/development/`：開發指令。
- 上面這些檔名與位置是固定的，別的 skill 靠它們找檔。`docs/` 第一層每多一個檔或資料夾，就在這一段加一行（`tests/unit/test_docs_layout.py` 擋）；不再維護的搬進 `docs/legacy/`。
- `GLOSSARY.md`：名詞表，唯一來源；命名一律用它的詞。
- `PRODUCT.md`、`DESIGN.md`：impeccable 維護的產品與設計脈絡（第一個 UI 票起）。

## 目錄

| 路徑 | 內容 |
| --- | --- |
| `berth/` | 後端（FastAPI、SQLAlchemy）；分層見〈架構規則〉，migration 在 `berth/migrations/` |
| `web/` | 前端（pnpm）；`web/gates/` 是守前端設定的測試 |
| `tests/` | `unit/`、`integration/`、`e2e/`；`tests/fixtures/` 是逐字錄下的服務回應，不重排格式 |
| `deploy/` | Dockerfile 與給使用者的 `docker-compose.yml` |
| `scripts/` | 文件、票與 commit message 的工具；設計實驗在 `scripts/experiments/` |
| `docs/` | 見〈文件〉 |
| `.scratch/` | 里程碑的 spec 與票 |
| `.github/` | CI、e2e 與 release workflow |

## 使用者確認

- brief、plan、ADR、`GLOSSARY.md` 裡的決定：草稿先給使用者看，確認後才寫入。
- 做票時要推翻已定的決定（brief、plan、ADR、spec、`docs/decisions.md` 裡的）：停下來問使用者。同意後，同一 commit 改文件，並記一條決定。
- 問使用者決定（對話裡，或 progress.md 的 `等使用者：`）：每題寫成沒讀過票也看得懂的話，依序是背景一句、選項、你的建議、不決定會卡住什麼；票號、函式名、章節號後面跟一句它是什麼。
- 使用者回「照建議」，只算同意這一則訊息裡列出來的那幾題。
- 每個決定佔一行並標**決定者**，做票時定的記在票上（見〈每個 session 的流程〉），其餘記在 `docs/decisions.md`（寫法在該檔〈寫法〉）：`（使用者定）` 使用者自己定的、`（使用者同意）` agent 提議而使用者同意的、`（Agent 定）` 使用者沒看過的。做票時在兩種做法之間選了一種，就是一個 `（Agent 定）` 的決定；協調者（`/1morr:ticket-coordinator`）代答的題也是，不算使用者的；里程碑驗收票會把它們拿給使用者追認。

## 每個 session 的流程

工作單位是**票**：`.scratch/<里程碑>/issues/NN-slug.md`，由里程碑開工的 session 產生（見〈Skills〉）。一個 session 只做一張票，在自己的分支上做。

1. 讀 `docs/progress.md`、`docs/decisions.md`、該里程碑的 `spec.md`，跑 `python3 scripts/ticket_notes.py <里程碑的目錄名>` 看先前的票定過什麼，再讀票；只讀票列出的 plan / brief 章節，其他按需讀。
2. `/implement <票路徑>`：tdd、定期 typecheck、結尾 `/code-review <開工時的 commit>`、commit。
3. 驗證：`docs/development.md`〈全部檢查〉（`pre-commit run --all-files`：lint、type 與檔案衛生）加 test；貼指令輸出。
4. 要推翻已定的決定照〈使用者確認〉；新 ADR（0017 起）寫一行 `決定者：使用者定`、`使用者同意` 或 `Agent 定`（`tests/unit/test_adr_rules.py` 守）；票內的取捨記在票的 `## Comments`。
5. 票的 `Status:` 改為 `done`、勾掉驗收條件、code-review 未處理的發現記到票的 `## Comments`；Comments 最後加一行 `Session 紀錄：<YYYY-MM-DD> <做了什麼，一句>`，做票時定的每個選擇各加一行 `決定：<一句>（<決定者>）`（≤ 160 字），使用者看得到的每個改動各加一行 `變更：<分類>｜<功能>｜<使用者看得懂的一句>`（分類是 Added、Changed、Deprecated、Removed、Fixed、Security 之一；`<功能>` 沿用 `CHANGELOG.md` 與 `GLOSSARY.md` 已有的名字；沒有這種改動寫 `變更：無`；`tests/unit/test_doc_formats.py` 守格式）；commit。票就是這些紀錄唯一的來源：做票的分支不改 progress.md、decisions.md 與 `CHANGELOG.md`，平行的票才不會互撞。
6. 合併由**開這個 session 的人**做：使用者自己開的 session，做完在 main `git merge --no-ff <票分支>`（訊息 `merge: ticket NN <slug>`）；`/1morr:ticket-coordinator` 開的 session 只在自己的分支 commit，合併與 push 留給協調者。
7. 全專案遞增的號（事實編號 §20.x、ADR 編號）票在分支上先用當時的下一號，合併時撞號，合併的人把後合併的那張改成下一個空號，連同引用它的地方；兩張票各加一支 migration 時，後合併的那支 `down_revision` 改接先合併的，`alembic heads` 只剩一個。
8. 驗收票被其他所有票擋、不會平行：它自己改 progress.md 與 decisions.md，封存時把各票的紀錄組進封存檔與 `CHANGELOG.md`（`docs/agents/milestone.md`〈驗收票〉）。

完成標準：票上每個驗收條件打勾、全部檢查與 test 綠燈、Comments 有帶日期的 `Session 紀錄：` 與至少一行 `變更：`、已 commit。缺一就還沒完成。

**所有 session 的結尾**（做票、訪談、寫 plan、里程碑開工都算），依序：

1. 不是做票的 session 在 progress.md 加一列，「下一步」寫下一個 session 要下的完整指令（`tests/unit/test_progress_rules.py` 守最後一列）：下一張票是 `/implement <票路徑>`，里程碑驗收票（同輪完成偏差對帳、`Agent 定` 追認與封存）結束後直接寫下一個里程碑開工 `/to-tickets docs/roadmap.md 拆 <下一個里程碑> 的票`（或排在後面的佇列指令）。
2. 要使用者先決定才能繼續：做票的 session 在票的 `## Comments` 加一行 `等使用者：<要決定什麼>`，票留著不改 `done`；其他 session 把它寫進 progress.md 的「下一步」。使用者回答後，接手的 session 在那一行下面記 `決定：<一句>（使用者定）`，那一題就結了。
3. commit 之後跑 `python3 scripts/next_step.py`，照它的結果告訴使用者下一步：等使用者決定的每一題用你的話講（寫法照〈使用者確認〉），下一條指令照它印的放進 code block；它說的和你剛做的對不上時，說明差在哪。協調者開的 session 只回報做完了，下一步由協調者報。

## 事實與查證

- 外部服務的端點、參數、版本行為只信兩處：`docs/research/facts-*.md`（節號 §20.x），以及 context7 / OpenAPI 現查。沒寫的先查再用，查到的補進對應主題的檔、接著編號、附來源，並在 brief §20 的索引加一列。
- 程式庫 API 用 context7 查，或寫最小測試驗證。
- 現況以指令與原始碼為準：`git log`、`git status`、測試輸出；查證程式碼現況必附 `檔案:行`。progress.md 與 repo 不符時以 repo 為準並修 progress.md；發現設計文件／ADR 與程式不符時，單獨列出「文件與程式對不上」詢問修哪邊，不自行挑一邊當真。

## 上下文紀律

- 讀大檔案、查文件、跑實驗交給子代理回摘要。
- brief 與 plan 只讀任務指到的章節。新寫的程式碼與測試不引用它們的章節號、它們也不新增票號：現有的數量只能減（`tests/unit/test_doc_ratchets.py`）；要指向文件就引 ADR 編號或寫出理由。
- 對話已長或一個任務碰了十幾個檔案：把進度與下一步寫下來，結束 session。做票時寫在票的 `## Comments`，其他 session 寫進 progress.md。

## 公開 repo

repo 是公開的。commit、文件、票、fixture、log 摘錄與截圖：

- 不含個人資訊：使用者名稱、email、手機號、帳號名稱。
- cookie、token、API key、簽名網址的值寫成 `***`。
- 本機路徑用代稱：`<資料目錄>`、`<暫存目錄>`、`<repo>`。

## 架構規則（細節在 plan §1）

- 依賴方向 `api → services → domain / parser / naming / adapters / models`；`pipeline → services`；`parser` 與 `naming` 是純函式；`adapters` 不 import `services`。import-linter 強制。
- 改狀態的操作都是 `services` 內的命令函式；API 與 pipeline 只呼叫 services。`services` 裡每一支公開的 `async def`（含 `@asynccontextmanager` 包過的）都要標 `@command(Effect..., inverse=..., flags={Flag...})`（brief §14，M5 的命令登錄表讀它；旗標、inverse 的三種寫法與「要不要人」的唯一規則 `needs_person` 在 `services/commands.py`；`tests/unit/test_command_marks.py` 守有沒有標、inverse 指不指得到，以及判斷過的那幾支命令的標記；沒有豁免）。非 `internal` 的命令進命令登錄表（`services/registry.py`），簽名要推得出 pydantic 輸入：收 ORM 列或函式的改成注入或標 `internal`（`tests/unit/test_command_registry.py` 守）。
- 解析器改動必跑 `berth bench`，`auto_wrong` 不得上升。
- 檔名 token、log、識別符英文；UI 文案一律走 i18n key，zh-Hant 與 en 並列（plan §7、`PRODUCT.md`）。

## UI

- UI 改動用 playwright 實跑驗證，附截圖或文字結果。
- 做會新增畫面或改版面的票、里程碑的 UI 收尾之前，先讀 `docs/agents/ui.md`（impeccable 的流程）。

## 視覺化

這個專案用 `visual-explainer` 把圖和要使用者選的事做成一頁，用在四處：寫架構的草稿、里程碑開工的計劃、開工時票對程式碼找到的問題、要畫出來才看得懂的二選一。到了這四處先讀 `docs/agents/visual.md`。

## Skills

- 里程碑開工（使用者在新 session 下 `/to-tickets docs/roadmap.md 拆 <里程碑> 的票`）、做驗收票 `NN-<里程碑>-acceptance`：先讀 `docs/agents/milestone.md`，照它的步驟做。
- 之後的里程碑留在 roadmap，開工時才有 spec。
- 做票：一張票一個 session，`/implement`；整批跑票：`/1morr:ticket-coordinator`。
- 里程碑、票、決定的總覽頁：`uvx --from <skills-repo> 1morr-skel dashboard --serve .`。
- `parser`、`naming`、`domain`、`services` 的新功能與修 bug：`mattpocock-skills:tdd`（紅 → 綠 → 重構，benchmark fixture 就是紅燈）。
- 設計 adapter 介面、解析器階段、services 命令的邊界：`mattpocock-skills:codebase-design`。
- 用實驗回答設計問題（T0.3 的 Jellyfin 命名實測這類）：`mattpocock-skills:prototype`，結論寫回 brief。**實驗腳本留在 `scripts/experiments/`**（plan §10：一次性但保留腳本，下一次換版本要重量），UI 原型不留。
- 查證外部事實：`mattpocock-skills:research`，輸出放 `docs/research/`，結論寫成對應 `facts-*.md` 的一節。
- 每張票收尾與里程碑收尾：`mattpocock-skills:code-review`（Spec 軸讀票，Standards 軸讀本檔）；難 bug 或效能退化：`mattpocock-skills:diagnosing-bugs`。
- 改本檔或 progress.md 的流程段：`mattpocock-skills:writing-for-agents`。

## 指令

開發指令的單一來源是 `docs/development.md` 與 `docs/development/`（子檔，索引在主檔）。README 只給使用者：英文為主，`README.zh-Hant.md` 是同內容的繁中版，改一份就同輪改另一份（兩份的標題層級與連結要一致，`tests/unit/test_readme_docs.py` 守）；部署與操作的細節在 `docs/guide/`（英文）。

## Agent skills

### Issue tracker

Local markdown：票與 spec 以檔案存在 `.scratch/<里程碑>/`，票在 `issues/`。See `docs/agents/issue-tracker.md`.

### Triage labels

五個預設角色標籤，字串與角色名相同。See `docs/agents/triage-labels.md`.

### Domain docs

Single-context：根目錄 `GLOSSARY.md` + `docs/adr/`。See `docs/agents/domain.md`.
