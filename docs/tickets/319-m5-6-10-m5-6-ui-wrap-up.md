---
status: done
phase: 10
feature: AI 助理
needs: [312, 313, 318]
---
# M5.6 UI 收尾

這個里程碑的 UI 改動都集中在確認卡上：依作品分組、全部套用、只有一條 Route 的列顯示名字、訂閱列的來源。照 `CLAUDE.md`〈UI〉，里程碑收尾前要跑 critique、audit、polish。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

這個里程碑的 UI 改動都集中在確認卡上：依作品分組、全部套用、只有一條 Route 的列顯示名字、訂閱列的來源。照 `CLAUDE.md`〈UI〉，里程碑收尾前要跑 critique、audit、polish。

## Approach

1. `/impeccable critique`、`audit`、`polish` 依序對確認卡跑一次（送單卡與訂閱卡都看），發現與處理記在 Comments。
2. 修掉發現的問題；不在這個里程碑範圍內的記在 Comments，不修。
3. playwright 實跑桌機與 390px：13 列同一部作品的送單卡、兩部作品可以全部套用的卡、Mikan 與關鍵字來源的訂閱卡。

## Done when

- [x] critique、audit、polish 的發現與處理列在 Comments
- [x] 三種卡在桌機與 390px 的截圖附上
- [x] 全部檢查、vitest、前端 e2e 綠；progress.md 已更新

## References

- spec〈共同規則〉；`PRODUCT.md`、`DESIGN.md`；票 03、04、09 的 Comments

## Evidence

舊流程在 `d27eccef`（2026-11-07）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 2026-11-07 開工先補的證據（票 03 留的「替身情境加第二部作品」）

- `agent` 情境多兩種卡：「下載整季 SPY×FAMILY」→ **13 列同一部作品**（`AGENT_SEASON_RELEASES`；模型帶
  `contains: ["CHT"]` 才拿得到那一組的每一集——給模型看的列只有前 10 列加上沒涵蓋到的集，13 集同一組
  要靠 `contains` 放寬到 20）；「下載 SPY×FAMILY 和芙莉蓮」→ **兩部作品的卡**（`AGENT_FRIEREN_RELEASES`，
  第二部也是電視，可選的 Route 有交集，所以有「全部套用」）。替身 TMDB 多芙莉蓮的詳情與季。
- 新 e2e 一條（`agent.spec.ts`〈整季的卡…〉）：13 列只有一個 Route 選擇、鍵盤 type-ahead 選、
  兩部作品兩個選擇加「全部套用」填滿；桌機與 390 都跑。**排在送單卡那一條之前**：那一條會確認 Anime，
  之後同一部作品就預選上次用的 Route，兩邊的斷言會撞。
- `docs/development/fake-backend.md` 的 `agent` 一列同輪更新。

### critique（dual-agent：A 設計審查、B 偵測器＋overlay）

- 目標 `web/src/agent/ConfirmCard.tsx`：**25/40**（Acceptable，Nielsen 十項都適用）。快照
  `.impeccable/critique/2026-11-07T09-15-44Z__web-src-agent-confirmcard-tsx.md`。
- 偵測器 **0 條**（加 `--no-config` 仍 0；入口用故意違規的替身檔驗過會回 8 條）。overlay 三張卡 × 兩個
  寬度都注入成功；唯一一條 `repeated-container-text`（「ACG.RIP」4 處）是**誤報**（一個是「來源」欄位，
  三個是選項上的來源標記）。
- **修掉的**
  - P1 規模與主要動作都不在該在的地方：抬頭下一行摘要「13 項 ‧ 共 510 KB ‧ 已勾 13/13 ‧ Route：還沒選」；
    五列以上的卡把決定那一區（被擋住的那一句、錯誤、確認／拒絕）貼在面板底端（`sticky bottom-0`），
    捲列時主要動作還在同一個位置。
  - P2 13 個黃勾太響：批次列的勾選框改中性（`Checkbox` 的 `tone="neutral"`，`accent-ink`），訊號黃留給
    「要你確認」與確認鍵；DESIGN.md〈Inputs / Fields〉同輪改。
  - P2 文案重複與說錯：`routeLead` 不再說「這部作品」「送單過」；「全部套用」的說明移到那個下拉底下、
    只在畫得出來時出現；訂閱卡第一輪的標題改「現在送出什麼」，兩段第一批說明只留一段；列上還沒選的
    Route 寫「還沒選」，不是讀起來像「沒有／壞了」的破折號。
  - P2 輔助技術：被擋住的那一句與結論收進**同一個**常駐 `role="status"`；Route 的下拉 `aria-invalid` +
    `aria-describedby` 指到它；「含已有的第 N 集」是那一列勾選框的 `aria-describedby`。
- **沒修（記在這裡）**，使用者這輪選了不動列的結構：
  - 依作品分組列（作品名、Route、資料夾一次），列只留發佈名／大小／已有的集——會推翻票 03 記下的
    「列裡重述 Route」，要改寫那一組 vitest 與 e2e。
  - 同集的重複列沒有標（要 preview 多帶「這一列蓋到哪幾集」，現在只有 `held`）；列也沒有照季集排序。
  - 全選／全不選、按作品收合；按過的卡收成摘要；拒絕時順手給原因；同一段對話兩張同名卡的 region
    名稱重複；「期限：24 小時後」是相對時間；字幕組的選項改 `role="radiogroup"`（`Options` 是共用
    元件，`/rss` 也在用）。
  - **第一輪在字幕組選定之後才展開**（critique P2 的一半）沒做，記在這裡。
  - **選中態加非顏色訊號**（同一個 P2）沒做；`Options` 的選中只有邊框重與底色，`/rss` 也在用同一個
    元件，改它要連那一頁一起看。

### audit（技術品質，20 分制）

- **17/20（Good）**：A11y 3、Performance 4、Theming 4、Responsive 3、Implementation Integrity 3。
- 量到的：文字對比最低 **5.71:1**（三張卡 108／56／59 個文字節點，低於 4.5 的 0 個）；卡與面板
  `scrollWidth == clientWidth`、`documentElement.scrollWidth == innerWidth`（1280/1280、390/390）；
  焦點環 2px＋雙環；select 354×42、確認鍵 224×43（390 時 330×43）；13 列的卡高 1563（1280）／1603（390），
  捲動在面板內。勾選框的 label 高 19.3px，靠 8px 的列距過 WCAG 2.5.8 的間距例外。
- **修掉**：live region／`aria-invalid`／`aria-describedby`（同 critique）；長卡的主要動作（sticky）；
  13 個訊號黃勾（改中性）。
- **沒修**：字幕組的 `Options` 是 `aria-pressed` 的按鈕群不是 radiogroup（共用元件）；同名卡的 region
  名稱重複；相對期限。
- 正向：原生控件、按過之後焦點交回標題、面板內沒有圖片、顏色全走 token、沒有新依賴。

### code-review（Standards／Spec 兩軸，對象 `4a49f525`）

- **修掉的**
  - Standards：結論的 live region 被搬進 `waiting` 的兩個分支，按下確認時會 unmount／remount——跟結果
    一起掛上去的 live region 多數閱讀器不念（DESIGN.md〈就地確認〉）。改回一個一直掛著的 `<p>`，
    貼底的那一區只是外框的 class 跟著變。
  - Standards：摘要的數字改 `.value`（The Tabular Rule）；`totalSize` 改用既有的 `isSubmit` guard，
    不再自己 cast；`FirstBatch` 的 `explain` 改名 `showConsequence`。
  - Standards（替身）：三個正則各自判一次、優先序還不一樣——收成 `_download_intent`；
    `_searched` 與 `_last_call_of` 共用新的 `_calls_of`。
  - Spec：摘要的「Route：」在兩部作品套同一條時會印「Anime、Anime」；只選一部時寫「還沒選」，
    與下一行「還有 1 部作品沒選 Route」打架。改成名字去重、只選一部分時寫「Anime（還有 1 部沒選）」，
    多部作品各自只有一條時全部列出；三種都有 vitest。
  - Spec：覆寫替身 TMDB 的 `translations` 時把預設的「海洋奇緣2」丟了，補回來。
  - Spec：鍵盤的證據只證明拿得到焦點——e2e 加上下拉在 Tab 順序裡（`tabIndex` 0），「全部套用」
    也改用鍵盤 type-ahead 填滿。
- **沒修／說明的**
  - Spec 指出「第一輪在字幕組選定之後才展開」與「選中態加非顏色訊號」沒做也該記：已補在上面。
  - Spec 說「現在送出什麼」在替身卡看不到（keyword 卡的 `first_batch` 是 false）：替身的
    `rss.subscribe` 卡本來就沒有第一輪這一格（伺服器只在關鍵字那一條給），vitest 用有
    `first_batch` 的卡驗到；不在替身情境硬造一個伺服器不會出的狀態。

### polish

- 依 critique 與 audit 修；DESIGN.md〈側面板〉的確認卡段與〈Inputs / Fields〉的 Checkbox 規則同輪更新。
- 實跑 1280 與 390 的三種卡（13 列、兩部作品、訂閱），選 Route 前後都看；鍵盤在下拉上用 type-ahead
  選到 Anime（e2e 斷言）。

### 驗證

- `uv run pre-commit run --all-files`：13 個 hook 全過（eslint 第一次自動修掉一處，重跑乾淨）。
- `uv run pytest`：**5804 passed、1 skipped、28 deselected**（6 分 26 秒）。
- `pnpm -C web exec vitest run`：**2448 passed**（133 檔）。
- 前端 e2e（整套 `pnpm -C web e2e`，48 個 project）：**100 passed、1 skipped、0 failed**（2.7 分）。唯一跳過的是 `schedule` 的窄版面板那一條（`test.skip`：390 時面板蓋滿視窗，設計如此）。確認卡那兩個 project 單獨看是 34 passed。
- 截圖（不進 repo）：`.playwright-mcp/t10-card-13-{1280,390}.png`、`t10-card-13-picked-{1280,390}.png`、
  `t10-card-two-{1280,390}.png`、`t10-card-subscribe-{1280,390}.png`、`t10-panel-13-picked-{1280,390}.png`；
  e2e 自己的在 `web/test-results/agent-整季的卡…/`。

## 舊流程的資料

- 舊編號：M5.6 票 10（`.scratch/m5.6/issues/10-m5.6-ui-wrap-up.md`）
- 舊票的 Blocked by：03、04、09

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-11-07 | M5.6 10 UI 收尾 | 替身加 13 列與兩部作品兩種卡；critique 25/40、audit 17/20、polish：摘要一行、長卡確認貼底、批次勾選改中性、文案與 aria 修正 | 新 session 下 `/implement docs/tickets/320-m5-6-10b-assistant-panel-resize.md` |
