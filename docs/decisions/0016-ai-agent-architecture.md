---
status: accepted
decided-by: you
---
# AI agent 架構：內建 agent 加匯出的 MCP，pydantic-ai，沒有月預算上限

2026-10-27 重寫 M5 時的方向（上一輪因設計太簡單被撤銷，分支 `backup/m5-attempt-1-20261024`）：

- **架構**：內建 agent 加之後匯出的 MCP。內建的 loop 用 pydantic-ai（prototype 不過就自己寫），不用 Claude Agent SDK、不用 LiteLLM。
- **拿掉月預算上限**，改成防護加只提醒的花費可見性（brief §6.10）。
- **provider 兩種都做**：Anthropic 與 OpenAI 相容，各自設 base URL 與 key。
- **外部資料**：AniList + Fribb + Bangumi；網路搜尋預設 Anthropic `web_search`，Tavily 可選。2026-10-28 縮小：Fribb 與 AniList 的標題搜尋、系列走圖拿掉，AniList 只留當季清單、Bangumi 放送表照留（新番推薦要它們）；整部系列改用網搜集數表加 TMDB 季集表，沒有網搜時照 TMDB 播出日切段、每一季都標「請確認」（`docs/research/agent-sources-ab-2026-10-28.md`）。
- **卡住而沒有 Issue 的三種 Job**（重試用完的 `submit_failed`、`import_failed`、停滯）開 Issue；一般使用者可以用側面板，但只能讀取與處理自己的送單。
- 對話裡哪些動作出確認卡見 brief §14。

來源：brief §19 舊列「M5 的方向」（原文在 `docs/archive/m5.md`）；`docs/research/m5-ai-direction-2026-10-27.md`、brief §20.24。

## 當時的決定原文

- **M5 的方向（2026-10-27，使用者拍板；`docs/research/m5-ai-direction-2026-10-27.md`）**：① 上一輪 M5（2026-10-24 撤銷，分支 `backup/m5-attempt-1-20261024`）**設計太簡單**：很多情況沒考慮，沒有搜尋、skills、上下文壓縮；這一輪重寫，舊程式碼只稍微參考。② **架構**：內建 agent 加之後匯出的 MCP；內建的 loop 用 pydantic-ai（prototype 不過就自己寫），不用 Claude Agent SDK、不用 LiteLLM。③ **拿掉月預算上限**，改成防護加只提醒的花費可見性（§6.10）。④ **里程碑**：M5 AI 地基與對話 agent → M6 人工接管開關 → M7 Discord 與 MCP（推翻 2026-09-24 的 M5 核心 / M6 Issue 與側面板 / M7 外部對話）。⑤ 對話裡哪些動作出確認卡（§14）。⑥ 外部資料：AniList + Fribb + Bangumi；網路搜尋預設 Anthropic `web_search`，Tavily 可選。**2026-10-28 改（使用者決定，M5 票 23d）**：Fribb 與 AniList 的標題搜尋、系列走圖拿掉，AniList 只留當季清單、Bangumi 放送表照留（新番推薦要它們）；整部系列改用網搜集數表加 TMDB 季集表，沒有網搜時照 TMDB 播出日切段、每一季都標「請確認」（`docs/research/agent-sources-ab-2026-10-28.md`）。⑦ 卡住而沒有 Issue 的三種 Job（重試用完的 `submit_failed`、`import_failed`、停滯）**開 Issue**；一般使用者**可以用側面板**，但只能讀取與處理自己的送單。⑧ **provider 兩種都做**：Anthropic 與 OpenAI 相容，各自設 base URL 與 key。⑨ prototype 與 e2e 的 TMDB、模型金鑰由使用者填進 `.env`。⑩ 三個備份分支留著當參考（§6.10、§14、§17、§20.24；plan §11.6–§11.8 在 M5 拆票時改寫）
