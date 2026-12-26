# 架構

一個容器、一個 Python 程序：FastAPI 提供 API 與前端，背景迴圈在同一個程序裡跑，資料存在一個 SQLite 檔。

```mermaid
flowchart LR
  U[瀏覽器<br/>React SPA] -->|HTTP、SSE| API[api<br/>FastAPI]
  API --> SVC[services<br/>命令函式]
  PIPE[pipeline<br/>9 個背景迴圈] --> SVC
  SVC --> PARSER[parser<br/>發佈名 → 季集與信心]
  PARSER --> NAMING[naming<br/>Jellyfin 檔名]
  SVC --> DB[(SQLite)]
  SVC --> AGENT[AI 助理<br/>pydantic-ai]
  SVC --> AD[adapters]
  AD --> QB[qBittorrent]
  AD --> JF[Jellyfin]
  AD --> PR[Prowlarr]
  AD --> RSS[Mikan、Nyaa、acg.rip]
  AD --> META[TMDB、Bangumi、AniList]
  AD --> DC[Discord]
  AD --> LLM[Anthropic 或 OpenAI 相容接口]
  AD --> FS[檔案系統<br/>硬鏈接]
```

一個下載怎麼變成媒體庫裡的一集：送單 → qBittorrent 下載 → 完成後產生 Import Plan → 有把握的自動硬鏈接入庫，沒把握的進審核 → 請 Jellyfin 掃描並查回它認成哪一集 → 每晚對帳。

| 模組 | 管什麼 | 用什麼做 | 為什麼 |
| --- | --- | --- | --- |
| `web/` | 所有畫面，zh-Hant 與 en | React 19、TypeScript、Vite、TanStack Query / Router、Tailwind v4、react-i18next | 通用、可長期維護；不用 shadcn/ui（決定紀錄〈前端沒有 shadcn/ui〉） |
| `berth/api/` | HTTP 端點、門禁、SSE | FastAPI、pydantic v2 | 型別就是 schema，自動產 OpenAPI，前端型別由它生成 |
| `berth/services/` | 所有會改變狀態的命令；命令登錄表與「要不要人」 | Python async 函式加 `@command` 標記 | API、背景迴圈與 AI 走同一組命令、同一道門禁（決定 0008） |
| RSS 與訂閱（`services/rss.py`、`bangumi.py`、`subscriptions.py`） | `rss` 管輪詢、綁定、排除與送出；`bangumi` 找 Mikan 的番組；`subscriptions` 管助理與作品頁的訂閱。等著的集數只由 `rss.submit_waiting` 送出，RSS 頁的手動放行除外 | 匯入只有一個方向：`subscriptions → bangumi → rss` | 票 347、324；選「全部」還是「只追之後的」存在 `rss_feeds.first_round`，只由這一處看 |
| `berth/pipeline/` | 輪詢下載、規劃、入庫、反查、對帳、RSS、通知、健康、巡檢 | asyncio task | 只需要固定間隔與退避，不引入排程框架 |
| `berth/parser/` | 檔案分類、發佈名解析、季集對應、信心分級 | guessit 加自己維護的中日韓規則，純函式 | 用固定語料跑 `berth bench`，改動看得到對錯 |
| `berth/naming/` | Jellyfin 認得的檔名與路徑 | 純函式 | 目標路徑也用來偵測衝突 |
| `berth/adapters/` | 每個外部服務一個介面加一個替身 | httpx、feedparser、pymediainfo | 測試不需要真服務 |
| `berth/models/`、`migrations/` | 資料表與升級 | SQLAlchemy 2（async）、aiosqlite、Alembic | 單檔、免維運，啟動時自動升級 |
| AI 助理（`services/agent*.py`、`berth/skills/`） | 側面板對話、工具、確認卡、上下文壓縮 | pydantic-ai，Anthropic 與 OpenAI 相容兩種接口 | 決定 0016 |
| 背景 AI（規劃中，M6） | 接手審核與待綁定 | 同一套命令與執行器 | 決定 0008 |
| `deploy/` | 使用者的部署套件 | Docker Compose，image 在 GHCR | 決定 0009 |

依賴只能往下：`api`、`pipeline` → `services` → `parser` → `naming` → `domain`；`adapters` 只認 `domain`。import-linter 強制。

更細的規則還在 `docs/plan.md`，由第 12 階段搬進來。
