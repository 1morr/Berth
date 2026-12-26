---
status: done
phase: 9
feature: 新番與追更
needs: [285, 286, 287, 288, 289, 290, 291, 292, 293, 294, 295, 296, 297, 298, 299, 300, 301, 302, 303, 304, 305, 306, 307]
---
# M5.5 UI 收尾

`CLAUDE.md`〈UI〉：每個里程碑 UI 收尾前跑 `critique`、`audit`、`polish`，設計系統定稿後 `document`。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

`CLAUDE.md`〈UI〉：每個里程碑 UI 收尾前跑 `critique`、`audit`、`polish`，設計系統定稿後 `document`。

## Approach

1. 對這個里程碑動到的面跑 `/impeccable critique`、`audit`、`polish`：
   - 頁首與帳號選單、待處理分頁
   - 時間表（含時刻與評分）、追更頁
   - Issue 頁的 `episodes_overdue`、RSS Series 表單的門檻欄
   - 設定頁的 key 提示、模型清單、推理程度
   - 側面板的搜尋結果、推理區塊、對話清單；步驟頁的工具名
2. 每個面在桌機與 390px、深淺兩色實量對比，表格記在 Comments。
3. `/impeccable document`：`DESIGN.md`〈Navigation〉〈Layout〉與新元件（下拉選單、週曆、分頁）定稿。

## Done when

- [x] 每個面跑過三步，發現與處理記在 Comments
- [x] 對比全部 AA 以上（實量表在 Comments）
- [x] `DESIGN.md` 已更新
- [x] 全部檢查、vitest、前端 e2e 綠；progress.md 已更新

## References

- spec〈共同規則〉；`.scratch/m5.5/*-shape.md`；`PRODUCT.md`、`DESIGN.md`；`docs/tickets/259-m5-22-m5-ui-wrap-up.md`（上一次收尾的做法）

## Evidence

舊流程在 `dbbc8875`（2026-11-04）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### critique / audit（2026-11-04）

dual-agent：A 設計審查 + audit（opus）、B 偵測器 + 實量（sonnet），兩邊互不相見；快照 `.impeccable/critique/2026-11-04T02-38-56Z__web-src-pages.md`。替身：`tracking`（追更、Issue）、`agent`（側面板、AI 設定、步驟頁）、`schedule`、`rss-sweep`（門檻欄）、`healthy`（沒設定的 AI、一般使用者頁首），都在 8611–8615（e2e 範圍外）。

| 面 | Nielsen | Audit |
| --- | --- | --- |
| 頁首、帳號選單、區塊分頁 | 24/32（H9、H10 n/a） | 15/20 |
| 時間表 | 27/40 | 14/20 |
| 追更頁 | 29/36（H5 n/a） | 19/20 |
| Issue `episodes_overdue` + RSS 門檻欄 | 26/40 | 17/20 |
| 設定 AI | 26/40 | 16/20 |
| 側面板 + 步驟頁 | 31/40 | 16/20 |

B：`impeccable detect` 13 個檔案／目錄 0 條；overlay 注入三頁（`/issues`、`/schedule`、`/settings/ai`）都是 `No anti-patterns found`。polish 後對改過的 11 個檔再跑一次 0 條。

使用者定（AskUserQuestion）：P1、P2 全修，P3 只做便宜的；票 16 票外加的「思考中」色塊**留著、修條件**。

**替身**：`episodes_overdue` 沒有任何情境演得出來（票 11 之後 `rss-sweep` 的 SPY×FAMILY 過了 60 天視窗），`tracking` 情境起來時多跑一輪 `sweep_once`，`/issues` 上是要你動手那兩部（`fake-backend.md` 同步）。

### 處理（polish）

- **P1 時間表開著側面板溢出**（1280 寬一欄 106px，季集與評分疊進隔壁欄 7–22px）→ 頁面 `@container`，七欄改 `@min-[60rem]`，以下一次一天；季集 `wrap-anywhere`。DESIGN.md 新增 The Column Decides Rule。e2e `schedule` 一條：開面板後是一次一天、卡片裡沒有東西超出卡框（量到 0）、助理鍵留在第一列。
- **P1 取得的模型看不到**（datalist 被欄位裡的 `demo-model` 濾光）→ 底下畫成一排 `FILTER` 鍵、按一顆填進模型欄、與欄位相同的 `aria-pressed`；文案改「點一個填進模型欄」。vitest 一條（改前紅）、e2e `settings` 按一顆讀回欄位。
- **P2 頁首開面板折成兩三列** → 頁首 `@container`、導覽 `@4xl` 才併回第一列；英文面板抬頭改 Chats / New chat，一列放得下（實跑 1280 開面板：頁首 138px 兩列、抬頭 57px 一列）。
- **P2 遲到兩件收著是同一句** → 一句話帶值（「S01E05 晚 4 天，下載停滯」「S01E04 起 2 集晚了，最早的晚 7 天」，換輪接「，可能是下一輪」）；下一步照卡在哪說，「忽略」的後果搬到鍵上方；字串 `·` 換 `Dot`。vitest 兩條（改前紅）、e2e `tracking` 一條。
- **P2 時間表窄版回上一頁丟掉選的那天** → `?day=`、`?subscribed=true` 進網址（`replace`），不在這一週的日子退回今天。vitest 兩條（第一條改前紅）。
- **P2 改了 base URL，key 欄要按了才說** → 照 `effective_base_url` 同一條規則比，網址一不同 placeholder 換「貼上這個網址的 key」、提示說存著的那把只送到哪；沒存過 key 不提「沿用」；被拒時不重講。vitest 兩條（改前紅）。
- **P2 帳號選單的語言鍵看起來選反** → 前面 `.label`「語言」、鍵墊 `hull` 底 `p-1`（實跑深色截圖讀回）。
- **P2 對話清單 Tab 順序** → 打開時焦點交給目前這段（沒有就第一段），`/history` 那一份不搶。vitest 一條（改前紅）。
- **「思考中」**：只在這一輪還在答、是最後一則時畫（前端按停止中止時那一段會停在 `streaming`）。vitest 一條（改前紅）。
- **P2 一般使用者的 `TmdbNotice`**（先叫他自己去申請 key、又叫他找管理員；原文裸露在 `.value` 一行）→ 怎麼申請只對管理員說（`credentialMissingAdmin` 一整句），服務的原文收進技術細節。起初記成「沒做」，code-review 指出與「P2 全修」不符，補做。vitest 兩條（改前紅）。
- **P3 做了的**：時間表片名拿掉 `line-clamp-2`（換行不截斷）；導覽方塊 `min-h-11` 與助理、帳號同高；追更窄版欄名 `grid-cols-[auto_1fr]`、表格欄寬讓給狀態；取得模型失敗改中性 `Notice`。

**沒做（記下）**
- 今天那一欄的「今天」字塊在窄欄換行、那一欄比別欄低約 19px（P3）。
- 「對話」打開時不換漆，只靠 `aria-expanded`；「助理」打開是 `NAV_BOX_ACTIVE`（P3）。
- 門檻欄打字時 `aria-invalid` 立刻生效、錯誤可能逐字念（P3）；網搜結果 `target="_blank"` 沒說開新視窗（P3）。
- 步驟頁每次模型呼叫重列同一份工具名（P3）；對話清單同名只能看時間分（P3）；AI 設定頁兩個 password 欄被瀏覽器當登入表單（P3）。
- 時間表不能換週、追更頁不能排序（shape 明說不做）。

### 實量（B，polish 前全量；polish 後只重量改過的面的溢出，對比沒有新顏色、沒重量）

`documentElement.scrollWidth` 對 `innerWidth`，側面板、對話紀錄、對話清單的 `scrollWidth` 對 `clientWidth`；對比是每個可見文字節點的前景對合成背景，取最低。

| 面 | 深 1280 | 深 390 | 淺 1280 | 淺 390 |
| --- | --- | --- | --- | --- |
| 頁首 + 帳號選單（/issues） | ✓ · 7.74 | ✓ · 7.74 | ✓ · 5.71 | ✓ · 5.71 |
| 待處理分頁（/review） | ✓ · 7.74 | ✓ · 7.74 | ✓ · 6.44 | ✓ · 6.44 |
| 一般使用者頁首 + 選單 | ✓ · 6.53 | ✓ · 6.53 | ✓ · 5.71 | ✓ · 5.71 |
| 時間表 | ✓ · 7.74 | ✓ · 6.53 | ✓ · 5.71 | ✓ · 5.71 |
| 追更（斷更很久展開） | ✓ · 7.74 | ✓ · 7.74 | ✓ · 5.71 | ✓ · 5.71 |
| Issue `episodes_overdue`（展開） | ✓ · 7.74 | ✓ · 7.74 | ✓ · 5.71 | ✓ · 5.71 |
| RSS Series 門檻欄 | ✓ · 6.53 | ✓ · 6.53 | ✓ · 5.71 | ✓ · 5.71 |
| AI 設定（已設定、取得模型後） | ✓ · 7.74 | ✓ · 7.74 | ✓ · 6.44 | ✓ · 6.44 |
| AI 設定（沒設定） | ✓ · 7.74 | ✓ · 7.74 | ✓ · 6.44 | ✓ · 6.44 |
| 側面板：網搜結果展開 | ✓ · 7.74 | ✓ · 7.74 | ✓ · 5.71 | ✓ · 5.71 |
| 側面板：推理展開 | ✓ · 7.74 | ✓ · 7.74 | ✓ · 5.71 | ✓ · 5.71 |
| 側面板：對話清單 | ✓ · 6.53 | ✓ · 6.53 | ✓ · 5.71 | ✓ · 5.71 |
| 步驟頁 | ✓ · 6.53 | ✓ · 6.53 | ✓ · 5.71 | ✓ · 5.71 |

全部 AA 以上，最低的都是 `ink-dim` 小字（深 rgb(177,184,191) 對 rgb(28–39,…)，淺 rgb(79,86,93) 對 rgb(222,226,229)）。焦點外框實際 Tab 量：深 11.95–16.2、淺 13.31–16.89。polish 新加的元素沿用既有色票（`FILTER` 鍵、`ink-dim` 標籤、`hull` 底），沒有新顏色。polish 後實跑：1280 開面板時時間表卡片溢出 0、頁首助理鍵在第一列；390 淺色 `/issues` 與英文追更頁沒有橫向捲動。B 的截圖在 session scratchpad（不進 repo）。

### document

`DESIGN.md`：〈Layout〉外框改看頁首自己的寬、新增 The Column Decides Rule；〈Navigation〉導覽 `min-h-11`、帳號選單的語言列；時間表（container query、片名不截斷、日子進網址）、追更（欄寬）、側面板（對話清單焦點、英文抬頭、「思考中」的條件）、工作清單列（遲到的一句話與下一步）；新增〈AI 設定頁〉；Known contradictions 記 `▾` 與 M5.5 的對比下限。sidecar `.impeccable/design.json` 加 Account Menu、Section Tabs、Schedule Week 三個元件。下拉、週曆、分頁三個新元件在 DESIGN.md 已有段落，這次定稿補上上面幾點。

### code-review（`58f6e6f7` 起，工作區未 commit）

- **Standards**：①新寫的 The Column Decides Rule 與追更頁、Job 詳情、搜尋面板仍照 `lg` 不符 → 規則下記「還沒換的」，追更頁開著面板實量放得下（1280：表格 816 / 頁面 864，深淺都沒有溢出），其餘改到時再換。②遲到天數照瀏覽器、追更頁照伺服器，文件卻寫「同追更頁」→ 註解與 DESIGN.md 改成照實說（跨時區可能差一天；Issue 不存天數）。③中文句用 `{' '}` 接 → 新的 `i18n/list.ts` `sentenceGap`（中文空字串、英文一格），vitest 斷言整段沒有多的空白。smell 改了的：`overdueEpisodes` 帶 `jobs`、`OverdueLine` 收解析好的那一集（不再解析兩次），排序不用哨兵字元；`pick` → `updateSearch`、`trimmed` → `normalized`；`?subscribed=true` 的字串也收（同 `/login`）；對話清單的焦點改 `autoFocus`（只在掛上時）。沒改：`effectiveBaseUrl` 與後端 `effective_base_url` 兩種語言各一份（`OFFICIAL_BASE_URL` 本來就兩份；後端 `_key_for` 才是守門的，前端只決定提示，差了只是提示早晚）。
- **Spec**：①`TmdbNotice` 的 P2 沒做卻標「待使用者看」，與「P2 全修」不符 → 補做（見上）。②polish 新加的元素沒重量對比 → 重量（深 / 淺）：模型鍵 14.18 / 15.02、「語言」6.53 / 7.25、ZH 11.95 / 16.89、EN 8.84 / 5.71、遲到那一句 8.84 / 5.71、「忽略」提示 8.84 / 5.71、key 提示最低 7.74 / 6.44，全部 AA。③語言列與英文抬頭只有截圖、沒有測試：偏視覺，沒補（語言鍵的行為由 `LanguageToggle.test.tsx` 守）。④「60rem 時一欄約 129px」照算是 127px（129 是 1440 寬開面板量的）→ 註解與 DESIGN.md 改。⑤`tracking` 情境多跑的巡檢會不會動到既有 e2e 的件數 → 完整 e2e 驗。

### 驗證

- `uv run pre-commit run --all-files`：全部 Passed（ruff、mypy、import-linter、prettier、eslint、knip 與檔案衛生）。
- pytest（`-m "not e2e"`）：5709 passed、1 skipped、28 deselected（7 分 2 秒）；之後只改了前端與文件。
- vitest：133 檔 2436 passed。
- 前端 e2e：`pnpm -C web build` 一次後完整跑 `pnpm -C web e2e`，**100 passed、1 skipped**（2.9m；skip 是 `schedule-390` 的開面板那一條，面板在窄版蓋滿視窗，只在桌機跑），開跑前 8484–8534 沒人用。第一次跑全紅是共用快取又少了 `chromium_headless_shell-1243`，`playwright install chromium-headless-shell` 補回；第二次 98 passed、2 failed，是新加的 Issue e2e 點了標題而不是「展開」，改了之後兩個 project 6 passed，再完整跑一次是上面的數字。
- 實跑（playwright，替身 8611–8615，跑完已停）：時間表 1280 開面板一次一天、卡片溢出 0、頁首助理鍵在第一列；AI 設定改網址時 placeholder 換成「貼上這個網址的 key」；`/issues` 兩件遲到的一句話；英文開面板時抬頭一列（57px）；追更 1280 開面板表格 816 / 頁面 864、深淺都沒有溢出；390 淺色 `/issues` 與英文追更沒有橫向捲動。
- `impeccable detect` 對改過的 11 個 UI 檔：0 條。

## 舊流程的資料

- 舊編號：M5.5 票 19（`.scratch/m5.5/issues/19-m5.5-ui-wrap-up.md`）
- 舊票的 Blocked by：01–18、12b、17b

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-11-04 | M5.5 19 UI 收尾 | critique/audit 六面：偵測 0、對比最低 6.53/5.71；開面板時時間表溢出與頁首折行改看那一欄的寬，取得的模型畫成鍵，遲到收著說集數與天數，key 提示提前說；思考中留著 | 新 session 下 `/implement docs/tickets/309-m5-5-20-m5-5-acceptance.md` |
