# AI 功能參考實作調查：nanoclaw、openclaw、Python 生態對照

日期：2026-10-26

## 研究問題

Berth 要加 AI 功能：(1) 背景 AI 任務接管需要人工介入的點；(2) 側面板對話，AI 呼叫 tools，改狀態的操作以確認卡呈現、人按確認才執行；(3) 簡化版 claw：agent 自己決定呼叫 tools / skills / MCP、上下文自動壓縮、斜線指令；(4) 外部頻道（Discord 等）行為與側面板一致；(5) 可觀測性（token、prompt cache 命中率、工具呼叫紀錄）；(6) 防死循環與提示詞注入。

本文對 nanoclaw、openclaw、以及 Python 生態的對照（pydantic-ai、Claude Agent SDK Python）逐項回答：架構、tools / skills / MCP、上下文管理、斜線指令、頻道抽象、人在迴圈、失控防護、注入防護、可觀測性、授權與活躍度。最後給 Berth 的採用 / 不採用建議。

## 方法與可信度

- 原始碼與文件都是直接讀 repo：nanoclaw 是 `acc2b1c`（2026-10-26）的淺 clone，openclaw 是 `main`（2026-10-26）的 `docs/` 加上 raw 檔案，pydantic-ai 與 Claude Agent SDK 用 context7 取得官方文件（版本見各節）。
- 找不到的標「未找到」；只讀到文件、沒讀到實作的標「僅文件」。
- openclaw 的 `docs/` 非常大（單篇動輒數百行），本文只讀與問題直接相關的篇章；沒讀的部分不下結論。
- nanoclaw 的 repo 現在在 `nanocoai/nanoclaw`（`qwibitai/nanoclaw` 是舊路徑，clone 的 remote 仍是它，GitHub API 回傳新名稱）。
- openclaw 的更名史：Clawd / Clawdbot → Moltbot → OpenClaw，見 [docs/start 內的更名說明](https://github.com/openclaw/openclaw/tree/main/docs/start)（原文：2026 年 1 月因商標被要求改名；以 `grep -i clawdbot` 在 docs 內命中）。

---

## 1. nanoclaw

### 1.1 架構

- 宿主是單一 Node 程序，替每個 session 起一個 Docker 容器跑 agent；平台訊息經 channel adapter 進來，路由到 `users → messaging groups → agent groups → sessions`，寫進該 session 的 `inbound.db`，喚醒容器；容器內 agent-runner 輪詢 DB、呼叫 agent、把結果寫進 `outbound.db`，宿主再輪詢並經同一個 adapter 送出。"Everything is a message"，宿主與容器之間沒有 IPC、檔案監看或 stdin 管道。出處：[CLAUDE.md](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)「Quick Context」。
- 每個 session 兩個 SQLite 檔（`inbound.db` 宿主寫、容器讀；`outbound.db` 反之），一檔一個 writer，避免跨掛載鎖競爭；`journal_mode=DELETE` 是為了跨掛載可見性。出處：同上「Two-DB Session Split」「Container Runtime (Bun)」。
- agent loop 不是自己寫的：容器內用 `@anthropic-ai/claude-agent-sdk` 的 `query()`（Claude Code 的 loop），`container/agent-runner/src/poll-loop.ts`（約 1,385 行）只負責把待處理訊息餵進去、處理斜線指令與 mid-turn 訊息。出處：[providers/claude.ts](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/providers/claude.ts)（`import { query as sdkQuery } ...`、`resume: input.continuation`）。
- 容器跑在 Bun，宿主跑 Node，兩邊只共用 session DB，沒有共用模組。出處：[CLAUDE.md「Container Runtime (Bun)」](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)。
- 模型提供者：預設 `claude`，OpenCode / Codex / Cursor 以 skill 的 `payload/` 安裝。出處：CLAUDE.md「Channels and Providers」。
- 模型金鑰不進 agent：由「credential gateway」（`/add-onecli`、`/add-iron-proxy`）在網路邊界注入，沒有選定 gateway 宿主拒絕啟動。出處：[CLAUDE.md「Secrets / Credentials / Gateways」](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)。

### 1.2 tools / skills / MCP 與權限

- tools：容器內 MCP server（`container/agent-runner/src/mcp-tools/`：`core.ts` 的 `send_message` / `send_file` / `edit_message` / `add_reaction`、`interactive.ts` 的 `ask_user_question` / `send_card`、`agents.ts`、`cli`），工具說明在同目錄 `*.instructions.md`，由宿主組進 agent 的 CLAUDE.md。出處：[mcp-tools/](https://github.com/nanocoai/nanoclaw/tree/main/container/agent-runner/src/mcp-tools)。
- MCP：per-agent-group 的 `container_configs` 表存 MCP server 清單；agent 要加 server / 套件用 `add_mcp_server` / `install_packages`，需要 admin 核准，核准後重建映像並重啟容器。出處：[CLAUDE.md「Self-Modification」](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)。
- 權限：把 SDK 的 `allowedTools` / `disallowedTools` / `permissionMode` 交給 provider contract 的 `executionPolicy`；`settingSources: ['project','user','local']`。出處：[providers/claude.ts](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/providers/claude.ts)。
- 容器內 `ncl` CLI 有 `cli_scope`：`disabled` / `group`（預設，只能動自己 group）/ `global`。出處：CLAUDE.md「Container Config」。
- skills 有兩個層次，不要混：
  - 開發者用的 `.claude/skills/<name>/SKILL.md`（frontmatter `name` / `description`，例 [add-discord](https://github.com/nanocoai/nanoclaw/blob/main/.claude/skills/add-discord/SKILL.md)），內含 `nc:` directive fence，可由 `scripts/skill-apply.ts` 確定性套用（[docs/skill-directives.md](https://github.com/nanocoai/nanoclaw/blob/main/docs/skill-directives.md)）。
  - 執行期給 agent 的 container skills：`container/skills/`（`agent-browser`、`frontend-engineer`、`self-customize`、`welcome`…）唯讀掛載到每個 agent 容器。出處：[docs/SECURITY.md 掛載表](https://github.com/nanocoai/nanoclaw/blob/main/docs/SECURITY.md)。

### 1.3 上下文管理

- session 存放：Claude SDK 的 transcript（`~/.claude/projects/<dir>/<sessionId>.jsonl`，掛載在 session 資料夾下）；宿主在 resume 前會丟掉太大或太舊的 transcript（`claude-history.ts`）。出處：[providers/claude.ts](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/providers/claude.ts) 註解 "Pre-resume maintenance"、[upload-trace.ts](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/upload-trace.ts)。
- 壓縮：交給 Claude Code 的自動壓縮與 `/compact`；nanoclaw 自己只做兩件事。
  1. 註冊 `PreCompact` hook（`createPreCompactHook`），把自訂壓縮指令餵進摘要 prompt：要求保留訊息的完整 XML 結構與屬性、保留近期往返順序、並在摘要末尾逐字附上「投遞紀律」提醒。出處：[compact-instructions.ts](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/compact-instructions.ts)。
  2. 對沒有 pre-compaction hook 的 runtime，第一個 prompt 之後注入 `<system>The conversation was just compacted... Delivery instructions can be lost in that summary ...</system>`。出處：同檔 `buildPostCompactionReminder`。
- 啟示：壓縮會吃掉規則，nanoclaw 的解法是壓縮前後都重申規則。
- 記憶：每個 agent group 有 `groups/<folder>/CLAUDE.md` 與共享記憶樹（`memory/index.md`），由 SessionStart hook 讀；宿主把所有指令來源攤平組成一個 project document，每次 spawn 重生，唯讀掛載。出處：[docs/SECURITY.md](https://github.com/nanocoai/nanoclaw/blob/main/docs/SECURITY.md)、[CLAUDE.md 的 `project-doc-compose.ts` 列](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)。
- 壓縮觸發條件的數值：未找到（在 Claude Code / SDK 內，不在 nanoclaw repo）。

### 1.4 斜線指令

宿主端 `command-gate.ts` 在訊息進容器之前分類：filtered（靜默丟棄）、admin（查 `user_roles`，沒權限直接回 Permission denied）、其他放行。出處：[src/command-gate.ts](https://github.com/nanocoai/nanoclaw/blob/main/src/command-gate.ts)、[src/provider-contracts/claude.ts](https://github.com/nanocoai/nanoclaw/blob/main/src/provider-contracts/claude.ts)。

| 類別 | 指令 |
| --- | --- |
| admin（需 owner / admin） | `/clear`、`/upload-trace`、`/compact`、`/context`、`/cost`、`/usage`、`/stats`、`/files`、`/reset`、`/new` |
| filtered（對聊天頻道無意義，靜默丟棄） | `/start`、`/help`、`/login`、`/logout`、`/doctor`、`/checkup`、`/config`、`/settings`、`/remote-control`、`/rc` |
| 其餘 `/xxx` | 放行，交給 agent / SDK |

- `/upload-trace` 由 runner 直接處理，不經 LLM turn（把 transcript 推到使用者自己的 HF dataset）。出處：[upload-trace.ts](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/upload-trace.ts)。
- 實作細節：admin / passthrough 指令只有在一次 query 的第一個輸入時才會被 SDK 當指令執行，中途推入會變成純文字，所以 poll loop 偵測到待處理指令時 `query.abort()` 中止進行中的串流，由外層迴圈下一輪處理。出處：[poll-loop.ts L465-L490](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/poll-loop.ts)。
- 開發者用的操作技能（`/setup`、`/debug`、`/customize`…）是 Claude Code 的 skill，不是聊天指令。出處：CLAUDE.md「Skills」。

### 1.5 頻道抽象

- 介面 `ChannelAdapter`：`name`、`channelType`、可選 `instance`（同平台多 adapter）、`supportsThreads`、`setup()` / `teardown()` / `isConnected()`、`deliver(platformId, threadId, message)`（回傳平台訊息 id）；可選 `setTyping`、`syncConversations`、`resolveConversation`、`setThreadTitle`、`setSuggestedPrompts`。出處：[src/channels/adapter.ts](https://github.com/nanocoai/nanoclaw/blob/main/src/channels/adapter.ts)。
- `supportsThreads` 決定 session 粒度：Discord / Slack 等 thread 平台「一個 thread 一個 session」；Telegram / WhatsApp 把 thread id 在 router 丟掉。出處：同檔註解。
- 路由：`messaging_group_agents` 的 `session_mode`（`shared` / `per-thread` / `agent-shared`）、`engage_mode` / `engage_pattern`、`sender_scope`、`unknown_sender_policy`；使用者 id 是 `<channel>:<handle>`。出處：[CLAUDE.md「Entity Model」](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)、[docs/isolation-model.md](https://github.com/nanocoai/nanoclaw/blob/main/docs/isolation-model.md)。
- 不在主幹：具體 channel adapter 都在 `channels` 分支，用 `/add-<channel>` skill 複製進來（Discord、Slack、Telegram、WhatsApp、Teams、Matrix…）；多數透過 Chat SDK bridge（[chat-sdk-bridge.ts](https://github.com/nanocoai/nanoclaw/blob/main/src/channels/chat-sdk-bridge.ts)，約 1,300 行）。
- 確認按鈕：`ask_user_question` 是 agent 呼叫的阻塞 tool：寫一筆帶選項的 card 到 `messages_out`，輪詢 `messages_in` 等回覆，預設逾時 300 秒；`send_card` 只能放 link 按鈕。出處：[mcp-tools/interactive.ts](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/mcp-tools/interactive.ts)、[interactive.instructions.md](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/mcp-tools/interactive.instructions.md)。

### 1.6 人在迴圈

- 兩條獨立機制：
  - 給 agent 用的 `ask_user_question`（見上），純詢問。
  - 給特權動作用的 approvals：`requestApproval()` 建 `pending_approvals` 列，把卡片送到有權限的 admin DM，三顆按鈕 Approve / Reject / Reject with reason…（後者會抓 approver 下一則 DM 當理由回給 agent）；approver 依 `user_roles` 依序挑：scoped admin → global admin → owner；`registerApprovalHandler(action, handler)` 讓各模組註冊核准後的回呼。出處：[modules/approvals/primitive.ts](https://github.com/nanocoai/nanoclaw/blob/main/src/modules/approvals/primitive.ts)、[CLAUDE.md「Approvals」](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)。
  - `src/guard/`：`guard(action, input)` 回傳 `allow | hold | deny`，ncl 指令與投遞動作註冊時必須有 guard，核准後重放會把核准列當 grant 重新檢查。出處：CLAUDE.md Key Files `src/guard/`。
- 核准列有過期與 sweep（上次宿主遺留的列會被清）。出處：CLAUDE.md「Approvals」。

### 1.7 失控防護

- 步數上限 / 重複呼叫偵測 / 費用上限：在 nanoclaw repo 內 `grep maxTurns|max_turns` 無命中；未找到。agent loop 內的限制由 Claude Agent SDK 負責（見第 4 節）。
- 存活性：宿主 60 秒 sweep（`host-sweep.ts`）做 `processing_ack` 同步、stale 偵測，常數 `CLAIM_STUCK_MS` 與 `ABSOLUTE_CEILING_MS`（可由 `NANOCLAW_CLAIM_STUCK_MS` 等環境變數覆寫）；容器以 `/workspace/.heartbeat` 檔案 touch 當心跳；`kill + on-wake respawn`。出處：[CLAUDE.md「Two-DB Session Split」「Key Files」](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)、[src/config.ts](https://github.com/nanocoai/nanoclaw/blob/main/src/config.ts)。
- 容器層限制：非 root、唯讀掛載設定、掛載白名單。

### 1.8 注入防護

- 威脅模型明說：所有進來的訊息都是 user input，即使發送者是成員也可能含注入；主防線是容器隔離而非應用層權限檢查。出處：[docs/SECURITY.md「Trust Model」「Container Isolation」](https://github.com/nanocoai/nanoclaw/blob/main/docs/SECURITY.md)。
- 具體措施：非 root、專案根目錄不掛載、設定與 `CLAUDE.md` 以巢狀唯讀掛載疊在可寫目錄上、額外掛載走 allowlist（預設無 allowlist 檔則全部封鎖，blocked pattern 含 `.ssh`、`.env`、`credentials` 等，`realpath` 解析 symlink）、宿主對 agent 可寫目錄的檔案 I/O 一律走 `AnchoredDir`（以 fd 開啟並拒絕 symlink）、憑證不進 agent（gateway 注入）、pnpm `minimumReleaseAge: 4320`（供應鏈）。出處：[docs/SECURITY.md](https://github.com/nanocoai/nanoclaw/blob/main/docs/SECURITY.md)、[CLAUDE.md「Supply Chain Security」](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)。
- 對「提示詞注入內容本身」做標記或包裝：未找到。

### 1.9 可觀測性

- token / 費用 / cache 的結構化統計：未找到。只有透過 SDK 轉出的 admin 指令 `/cost`、`/usage`、`/context`。
- 工具呼叫紀錄：`PreToolUse` / `PostToolUse` / `PostToolUseFailure` hook 用來維護 `container_state`（in-flight tool），不是持久化紀錄；排錯靠 `logs/nanoclaw.log` 與兩個 session DB，容器 log 隨 `--rm` 消失。`/upload-trace` 可匯出 transcript。出處：[providers/claude.ts L144-L150, L305-L309](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/providers/claude.ts)、[CLAUDE.md「Troubleshooting」](https://github.com/nanocoai/nanoclaw/blob/main/CLAUDE.md)。

### 1.10 授權與活躍度

- MIT（[LICENSE](https://github.com/nanocoai/nanoclaw/blob/main/LICENSE)）。star 約 31,020；建立於 2026-01-31；最近 push 2026-10-26（[GitHub API](https://api.github.com/repos/nanocoai/nanoclaw)）。
- 規模：`src/` 加 `container/agent-runner/src/` 的非測試 `.ts` 約 46,000 行（本機 `git ls-files` 計數）；另有大量 setup / scripts / skills 碼。v2 是整個重寫，不能與 v1 合併（CLAUDE.md 開頭警告）。

---

## 2. openclaw

### 2.1 架構

- 單一長駐的 Gateway 程序（Node）承載 agent runtime、channel plugin、session 與 control UI；agent 以 RPC `agent` / `agent.wait` 或 CLI `openclaw agent` 觸發，`agent` 回傳 `{ runId, acceptedAt }` 後非同步執行。出處：[docs/concepts/agent-loop.md](https://github.com/openclaw/openclaw/blob/main/docs/concepts/agent-loop.md)。
- 自己擁有 agent runtime：`packages/agent-core`（`@openclaw/agent-core`：agent loop、harness 型別、compaction、skills、session 儲存契約）、`src/agents/embedded-agent-runner/`（內建 attempt loop、compaction、provider 正規化）、`src/llm/`（模型 provider registry 與串流實作）。文件明說「不再有外部 agent framework 套件」，舊 runtime id `pi` 是別名。出處：[docs/agent-runtime-architecture.md](https://github.com/openclaw/openclaw/blob/main/docs/agent-runtime-architecture.md)。
- harness 可插拔：內建 `openclaw` 之外，plugin 可註冊 `codex` 等 harness（同檔「Runtime Selection」）。
- 同一 session 的 turn 由 session controller 序列化，並用 SQLite 的 `activeWriterRunId` 做 writer claim，過期 run 無法寫入 transcript。出處：[agent-loop.md「Queueing and concurrency」](https://github.com/openclaw/openclaw/blob/main/docs/concepts/agent-loop.md)。
- 容器：沙盒是可選項（預設關），`host=auto` 在沙盒關閉時直接落在 gateway 主機。出處：[docs/gateway/security/prompt-injection.md](https://github.com/openclaw/openclaw/blob/main/docs/gateway/security/prompt-injection.md)。
- 計算密集工作（compaction 規劃、檔案工具規劃）用 `WorkerTaskPool` 的 worker threads。出處：agent-runtime-architecture.md「Compute workers」。

### 2.2 tools / skills / MCP 與權限

- tools：`src/agents/agent-tools*.ts` 定義工具、參數 schema、tool policy 與 before / after 轉接；呼叫前以 schema 驗證參數，失敗的參數驗證也記為失敗呼叫（見 3.7）。出處：agent-runtime-architecture.md、agent-loop.md「Tool execution」。
- plugin hooks（程序內，型別化）：`before_tool_call`（回 `{block:true}` 即終止）、`after_tool_call`、`before_prompt_build`（可用 `toolsAllow` 縮小本輪的工具面）、`before_compaction` / `after_compaction`（只觀察、不能否決）、`tool_result_persist`、`message_received` / `message_sending` / `message_sent`、`session_start` / `session_end`。出處：[agent-loop.md「Plugin hooks」](https://github.com/openclaw/openclaw/blob/main/docs/concepts/agent-loop.md)。
- skills：`<dir>/SKILL.md` 加 YAML frontmatter 與 markdown body；載入優先序由高到低為 workspace `skills/`、`.agents/skills/`、`~/.agents/skills`、managed、workshop、bundled、extra dirs；載入時依環境、config、binary 是否存在過濾；另有 agent allowlist（`skills.*`）。出處：[docs/tools/skills.md](https://github.com/openclaw/openclaw/blob/main/docs/tools/skills.md)。
- Skill Workshop / `/learn`：agent 從對話學到的流程可寫成 skill，有變更歷史與 undo（`/learn undo <id>`）。出處：[docs/tools/slash-commands.md](https://github.com/openclaw/openclaw/blob/main/docs/tools/slash-commands.md)。
- MCP：`mcp.servers`（Streamable HTTP / SSE / stdio），可從 Settings UI 或 `openclaw mcp` 加；server 的 `instructions` 會進 system prompt，每個 server 最多保留 2,000 字；工具數多時可延後載入（Tool Search / Code Mode，用 `tool_describe`）。也能反向把 openclaw 當 MCP server（`openclaw mcp serve`）。出處：[docs/tools/mcp.md](https://github.com/openclaw/openclaw/blob/main/docs/tools/mcp.md)。
- 權限分層：tool policy / profile（例：`tools.profile: "messaging"`）、elevated 模式、每個 agent 的沙盒與工具限制、exec 的 `deny / allowlist / ask / auto / full` 五種 mode（見 2.6）。出處：[docs/tools/permission-modes.md](https://github.com/openclaw/openclaw/blob/main/docs/tools/permission-modes.md)。
- 技能系統細節（是否漸進式載入 body）：僅讀到「載入並注入 prompt 與 env」，漸進式揭露的實作未驗證。

### 2.3 上下文管理

- session：SQLite transcript（writer claim 見上）；完整歷史永遠留在磁碟，壓縮只改變下一輪模型看到的內容。出處：[docs/concepts/compaction.md](https://github.com/openclaw/openclaw/blob/main/docs/concepts/compaction.md)。
- 觸發（內建 runtime）：預設開啟自動壓縮，在 session 接近 context 上限、或模型回傳 context-overflow 錯誤時（壓縮後重試）觸發；原生 ChatGPT 登入走 V2，門檻為「保留額度推算的 prompt 預算」與「context 的 90%」取小者；識別數十種 provider 的 overflow 錯誤字串。可用 `agents.defaults.compaction.enabled: false` 關掉主動壓縮，overflow 恢復與手動 `/compact` 仍可用。出處：同上「Auto-compaction」。
- 方法：把較舊的 turn 用一次模型請求摘要成一筆 compaction entry，保留近期訊息原樣；選切點時讓 assistant 的 tool call 與對應 `toolResult` 保持成對；單次請求輸入上限 160,000 字元；被輸出 token 上限截斷的摘要一律拒收（自動壓縮重試一次）；失敗則保留原歷史、不寫入 compaction entry；摘要逾時且無可重用摘要時，會「無摘要」提交，保留近期訊息原樣。預設 `mode: "safeguard"`：檢查摘要結構、待辦、精確識別符，失敗只給設定次數的修正機會，最後退而求其次並標 `qualityDegraded`、顯示警告。壓縮前會先提醒 agent 把重要筆記存進 memory 檔。出處：[compaction.md](https://github.com/openclaw/openclaw/blob/main/docs/concepts/compaction.md)。
- 摘要 prompt（原文結構）：system prompt 是「You are a context summarization assistant... Do NOT continue the conversation. Do NOT respond to any questions ... ONLY output the structured summary.」並要求保留 `sender={...}` 的作者歸屬；輸出格式固定為 `## Goal`、`## Constraints & Preferences`、`## Progress`（`### Done` / `### In Progress` / `### Blocked`）、`## Key Decisions`、`## Next Steps`、`## Critical Context`，並要求「Preserve exact file paths, function names, and error messages」。出處：[summarization-prompts.ts](https://github.com/openclaw/openclaw/blob/main/packages/agent-core/src/harness/compaction/summarization-prompts.ts)、[summary-checkpoint-prompt.ts](https://github.com/openclaw/openclaw/blob/main/packages/agent-core/src/harness/compaction/summary-checkpoint-prompt.ts)。
- 另有 `session-pruning`（修剪舊的 tool result）與 `context-engine`（可換的 context 引擎）等概念頁，本文未深讀。
- 記憶：workspace 的 bootstrap 檔（`AGENTS.md`、`SOUL.md`、`USER.md`、`MEMORY.md` 等）注入 system prompt，單檔上限 `bootstrapMaxChars` 預設 20,000、總量 `bootstrapTotalMaxChars` 預設 60,000；另有 memory 搜尋與 `dreaming`（背景整理記憶）。出處：[docs/concepts/context.md](https://github.com/openclaw/openclaw/blob/main/docs/concepts/context.md)、[agent-workspace.md](https://github.com/openclaw/openclaw/blob/main/docs/concepts/agent-workspace.md)。

### 2.4 斜線指令

三類：Commands（必須單獨成一則訊息，由 Gateway 處理）、Directives（`/think /fast /verbose /trace /reasoning /elevated /exec /model /queue`，在模型看到之前解析並從文字剝除，單獨發送時持久化到 session）、Inline shortcuts（`/help /commands /status /whoami`，立即執行並剝除）。`! <cmd>` 或 `/bash` 執行宿主 shell（需 `commands.bash: true`）。出處：[docs/tools/slash-commands.md](https://github.com/openclaw/openclaw/blob/main/docs/tools/slash-commands.md)。

逐條（同檔「Core commands」表，逐字摘要）：

- Sessions 與 runs：`/new [model]`、`/reset [soft [message]]`、`/name <title>`、`/compact [instructions]`、`/stop`、`/session idle|max-age ...`、`/export-session [path]`（owner）、`/export-trajectory [path]`。
- 模型與執行控制：`/think`、`/verbose`、`/trace`、`/fast`、`/reasoning`、`/elevated`、`/exec host=... security=... ask=...`、`/login`、`/model [name|default|list|status] [-s|-a|-g]`、`/models`、`/queue <mode>`、`/followup <message>`、`/steer <message>`（別名 `/tell`）。
- 探索與狀態：`/help`、`/commands`、`/tools`、`/status`、`/goal`、`/dashboard`、`/diagnostics`、`/openclaw`、`/context [list|detail|map|json]`、`/whoami`、`/usage off|tokens|full|reset|cost`。
- Skills / 自動化 / 審批：`/skill <name> [input]`、`/learn`、`/loop [interval] <prompt>`（owner）、`/allowlist`、`/approve <id> <decision>`、`/btw <question>`（旁支提問，不改 session context）、`/subagents`、`/acp ...`、`/session unbind`、`/agents`。
- 管理（需設定開關，多為 owner）：`/config`、`/mcp`、`/plugins`、`/debug`、`/restart`、`/update`、`/send`、`/tts`、`/activation`、`/bash`。
- 外掛指令：`/dreaming`、`/pair`、`/codex`。

### 2.5 頻道抽象

- `ChannelPlugin` 是大型能力契約，由許多可選 adapter 組成：`config`、`pairing`、`security`、`groups`、`mentions`、`outbound`、`status`、`gateway`、`auth`、`approvalCapability`、`elevated`、`commands`、`lifecycle`、`allowlist`、`doctor`、`streaming`、`threading`、`message`、`messaging`…。出處：[src/channels/plugins/types.plugin.ts](https://github.com/openclaw/openclaw/blob/main/src/channels/plugins/types.plugin.ts)。官方 README 說支援 Discord、iMessage、Slack、Teams、Telegram、WhatsApp 等 20 多個頻道（[README](https://github.com/openclaw/openclaw/blob/main/README.md)）；repo `extensions/` 下有 189 個頂層項目。
- 路由：回覆固定回到來源頻道，模型不選頻道；`SessionKey` 是儲存 context 與控制併發的 bucket。DM 預設全部收斂到 `agent:<agentId>:main`，`session.dmScope` 可改成 `per-peer` / `per-channel-peer` / `per-account-channel-peer`；群組是 `agent:<agentId>:<channel>:group:<id>`。`webchat` 是內部 UI 頻道。出處：[docs/channels/channel-routing.md](https://github.com/openclaw/openclaw/blob/main/docs/channels/channel-routing.md)。
- 外部 DM 即使共用 main 的對話歷史，沙盒與工具政策仍用「每帳號每 DM」的衍生 runtime key，所以頻道來的訊息不當成本機 main-session 執行。出處：同上。
- 佇列模式（`steer / followup / collect / interrupt`）決定 agent 忙碌時新訊息怎麼處理，另有 `debounceMs`。出處：agent-loop.md「Queueing」、types.plugin.ts `defaults.queue`。
- 結構化問題：`ask_user` 工具只在主 session 且該表面支援問題輸入時提供（Discord、Slack、Telegram、WebChat）；其他頻道（iMessage、Signal、WhatsApp…）則 agent 退回用純文字問。1 到 3 個結構化問題。出處：[docs/tools/ask-user.md](https://github.com/openclaw/openclaw/blob/main/docs/tools/ask-user.md)。
- 確認按鈕：`ChannelApprovalCapability` 讓每個頻道宣告「誰有權核准」（`authorizeActorAction`）、「此表面能否呈現核准」（`getActionAvailabilityState`）、`/approve` 的行為（`resolveApproveCommandBehavior`）；沒有按鈕的頻道退回文字指令 `/approve <id> <decision>`。出處：[types.adapters.ts](https://github.com/openclaw/openclaw/blob/main/src/channels/plugins/types.adapters.ts)。按鈕的實際渲染實作：未讀。

### 2.6 人在迴圈

- exec approvals：政策 = security（`deny / allowlist / full`）x ask（`off / on-miss / always`），`tools.exec.mode` 把它們收斂成 `deny / allowlist / ask / auto / full`；核准會綁定確切的 cwd、argv、env 與解析後的可執行檔身分，檔案在核准後被改動則拒絕執行；核准只能讓政策變嚴，不能放寬。`auto` 模式有自動 reviewer 對 miss 判 `allow / deny / ask`。出處：[exec-approvals.md](https://github.com/openclaw/openclaw/blob/main/docs/tools/exec-approvals.md)、[permission-modes.md](https://github.com/openclaw/openclaw/blob/main/docs/tools/permission-modes.md)。
- 核准請求有三種來源：exec、plugin、OpenClaw 變更（`/approve` 處理三者）。出處：slash-commands.md。
- 官方自己註明：核准降低意外執行風險，但不是每使用者的授權邊界。出處：exec-approvals.md「Trust model」。

### 2.7 失控防護

- 一律開啟：同一 tool、同參數、同錯誤結果連續三次，就結束該 turn 並記錄錯誤；結果、參數改變或成功呼叫會重置計數；新的使用者訊息重新計數。出處：[docs/tools/loop-detection.md](https://github.com/openclaw/openclaw/blob/main/docs/tools/loop-detection.md)。
- 預設關閉（`tools.loopDetection.enabled`）：滾動歷史偵測重複模式與未知工具重試；先警告（在工具結果後附系統提示讓模型換做法），持續後封鎖；第一次 critical 會封鎖整批工具並給模型再一次回應，同一 run 第二次 critical 結束 run。比較時用正規化的結果 hash（忽略 duration、PID、時間戳與外部內容的 nonce），避免「變動的雜訊」被當成進展。
- post-compaction guard（`enabled` 非明確 `false` 即啟用）：壓縮重試後的短視窗內，若同一 `(toolName, argsHash, resultHash)` 重複過多次，以 `compaction_loop_persisted` 中止。目的是打斷「overflow → 壓縮 → 同樣迴圈」。
- 逾時：agent 執行預算 `agents.defaults.timeoutSeconds` 預設 172,800 秒（48 小時），每次模型 attempt 計，fallback 各給新預算；模型 idle timeout（雲端 120 秒、自架 300 秒）；provider HTTP 逾時；`agent.wait` 30 秒只是等待、不停止 run。出處：[agent-loop.md 逾時表](https://github.com/openclaw/openclaw/blob/main/docs/concepts/agent-loop.md)。
- 另有 `packages/agent-core/src/repetition-guard.ts` 與 `assistant-repetition-guard.ts`（檔名見 repo 樹，內容未讀）。`agent-loop.ts` 內 `grep maxTurns|maxSteps|MAX_` 無命中，沒有找到固定的步數上限或費用上限；用量只做「顯示與統計」，不做硬停。
- `/stop` 中止進行中的 run，取消也會停掉該 run 的 overflow / timeout 恢復。出處：[compaction.md](https://github.com/openclaw/openclaw/blob/main/docs/concepts/compaction.md)。

### 2.8 注入防護

出處：[docs/gateway/security/prompt-injection.md](https://github.com/openclaw/openclaw/blob/main/docs/gateway/security/prompt-injection.md)。

- 明確承認「內容本身是攻擊面」：web 結果、頁面、email、附件、貼上的 log 都可能帶指令。
- 外部內容用邊界標記包裝（`<<<EXTERNAL_UNTRUSTED_CONTENT ...>>>` 加 `Source: External` 中繼資料與一行資料邊界說明），並從包裝內容剝除常見 chat template 特殊 token（ChatML、Llama、Gemma、Mistral 等）；對模型輸出另有 sanitizer，在最終頻道投遞邊界剝除洩漏的 `<tool_call>`、`<function_calls>`、`<system-reminder>` 等內部標記。
- 縱深：dm 配對與 allowlist、群組 mention gating 與 `contextVisibility`、高風險工具（`exec`、`browser`、`web_fetch`、`web_search`）限定給受信 agent、沙盒、secrets 不放在 agent 可及的檔案系統、`strictInlineEval`、用唯讀或無工具的「reader agent」先摘要不可信內容再交給主 agent。
- 模型選擇：文件主張帶工具的 agent 要用最新、最強的模型，弱模型更容易被劫持（引用 2026 年眾包攻擊競技場的數字，來源在該頁，本文未獨立驗證）。
- 連 openclaw 自己的文件都說「不取代 allowlist、exec approvals、沙盒」，此為單一繞過路徑的封堵。

### 2.9 可觀測性

- `/usage off|tokens|full` 每則回覆附用量頁尾；`/usage cost` 從 session log 彙總本機費用；`/status` 顯示 session token、估算費用（僅 API key 模型）、`Compactions: <count>`；Control UI 的 Usage 頁有 token / 費用分析（依日期、依 session 建立者），並可匯出 JSON；`openclaw status --usage` 列出 provider 額度。出處：[docs/concepts/usage-tracking.md](https://github.com/openclaw/openclaw/blob/main/docs/concepts/usage-tracking.md)。
- 回補：`/status` 在 live snapshot 缺 token 資料時，從 transcript log 補 token / cache 計數。同檔。
- 工具呼叫紀錄：`/export-session`（HTML）、`/export-trajectory`（JSONL）、`/verbose`、`/trace`；另有 Prometheus 與 OpenTelemetry 的 gateway 頁（`docs/gateway/prometheus.md`、`opentelemetry.md`，只確認存在，未深讀）。
- prompt cache 命中率的專用呈現：只確認 token 計數含 cache 計數器，沒有找到「命中率」欄位的定義。

### 2.10 授權與活躍度

- MIT（[LICENSE](https://github.com/openclaw/openclaw/blob/main/LICENSE)，著作權 OpenClaw Foundation）。star 約 393,000；建立於 2025-11-24；最近 push 2026-10-26（[GitHub API](https://api.github.com/repos/openclaw/openclaw)）。
- 規模：repo 樹約 62,700 個路徑，`src/` 下約 28,000 個 `.ts` 檔（含測試）；文件單篇可達數百行。以 Berth 的規模看是「參考其概念、不可能整套採用」。

---

## 3. Python 生態對照

### 3.1 pydantic-ai（v2.0.0）

MIT，約 20,900 star，最近 push 2026-10-26（[GitHub API](https://api.github.com/repos/pydantic/pydantic-ai)）。以下出處皆為 context7 取得的 v2.0.0 官方文件。

- 架構：純 Python、單程序、程序內 agent loop（`Agent.run` / `run_sync`），不需要 Node 或容器；模型 provider 為內建多家（含 `anthropic:`）。
- tools：`@agent.tool` / `@agent.tool_plain`、toolsets、MCP client（`MCPServerStreamableHTTP` 等，[docs/mcp/client.md](https://github.com/pydantic/pydantic-ai/blob/v2.0.0/docs/mcp/client.md)）。
- 人在迴圈（Deferred tools）：工具標 `requires_approval=True`，或在工具內 `raise ApprovalRequired(metadata=...)`（可依參數條件化，`ctx.tool_call_approved` 表示已核准）；run 以 `DeferredToolRequests` 作為輸出型別結束（`approvals` / `calls` / `metadata`），呼叫方把決定包成 `DeferredToolResults`（核准 `True`，拒絕 `ToolDenied('原因')`）連同 `message_history` 再呼叫一次 run 繼續。也可用 `HandleDeferredToolCalls(handler=...)` capability 在同一次 run 內處理；toolset 層有 `approval_required(lambda ctx, tool_def, args: ...)`。出處：[docs/deferred-tools.md](https://github.com/pydantic/pydantic-ai/blob/v2.0.0/docs/deferred-tools.md)、[docs/toolsets.md](https://github.com/pydantic/pydantic-ai/blob/v2.0.0/docs/toolsets.md)。這個「先結束 run、持久化請求、之後帶結果恢復」的形狀最適合 SQLite + 多入口（側面板 / Discord / 重啟）。
- 失控防護：`UsageLimits(request_limit=..., tool_calls_limit=..., ...)`，超過丟 `UsageLimitExceeded`；`request_limit` 限制模型回合數，`tool_calls_limit` 限制成功執行的工具呼叫數。出處：[docs/agent.md](https://github.com/pydantic/pydantic-ai/blob/v2.0.0/docs/agent.md)。
- 上下文：`ProcessHistory(fn)` capability 可在送模型前改寫歷史（官方範例是保留最後 5 則）；摘要式壓縮需自己寫（本次未找到內建的摘要壓縮）。出處：[docs/message-history.md](https://github.com/pydantic/pydantic-ai/blob/v2.0.0/docs/message-history.md)。
- 可觀測性：`result.usage` 含 `cache_read_tokens` / `cache_write_tokens`（Anthropic 頁）；`logfire.instrument_pydantic_ai()` 產生每次 run 的 trace，含模型呼叫與工具執行 span（Logfire 是 Pydantic 自家服務，OTel 相容，是否可純本機用本次未驗證）。出處：[docs/models/anthropic.md](https://github.com/pydantic/pydantic-ai/blob/v2.0.0/docs/models/anthropic.md)、[docs/logfire.md](https://github.com/pydantic/pydantic-ai/blob/v2.0.0/docs/logfire.md)。
- skills：社群套件 `pydantic-ai-skills` 標榜實作 Agent Skills 規範（context7 描述）；非官方核心，本次未驗證。
- 對 Anthropic prompt caching 的細節（`CachePoint`、自動 cache 設定）只確認 `CachePoint` 存在於 Bedrock 範例。

### 3.2 Claude Agent SDK for Python

MIT，約 8,350 star，最近 push 2026-10-25（[GitHub API](https://api.github.com/repos/anthropics/claude-agent-sdk-python)）。

- 架構：Python 套件管理一個隨附的 Claude Code CLI 子程序（`cli_path` 預設用 bundled executable），agent loop 在那個子程序裡，不在 Python 內。出處：[_autodocs/configuration.md](https://github.com/anthropics/claude-agent-sdk-python/blob/main/_autodocs/configuration.md)，DeepWiki 描述同（"managing the bundled Claude Code CLI subprocess"）。
- tools：`@tool` + `create_sdk_mcp_server()` 把 Python 函式變成程序內 MCP server；亦可混用外部 stdio MCP server。出處：[sdk-mcp-tools.md](https://github.com/anthropics/claude-agent-sdk-python/blob/main/_autodocs/api-reference/sdk-mcp-tools.md)。
- 權限：`allowed_tools`、`disallowed_tools`、`permission_mode`、`can_use_tool` 回呼（回 `PermissionResultAllow` / `PermissionResultDeny(message, interrupt)`，只在規則評為 ask 時觸發）、`hooks`（`PreToolUse` 可回 `permissionDecision: deny`）。
- 失控防護：`max_turns`（超過以 `error_max_turns` 結束）、`max_budget_usd`（`error_max_budget_usd`）。
- 可觀測性：`ResultMessage` 帶 `usage`、`total_cost_usd`、`num_turns`、`model_usage`、`permission_denials`。出處：[types.py](https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py)。
- 斜線指令：由 CLI 處理；選項 `verbatim_prompts` 可讓送出的使用者訊息不展開 `@path`、不做斜線派發。
- 對 Berth：只能綁 Anthropic、依賴 Node 系 CLI 子程序、會帶入 Claude Code 的內建檔案 / shell 工具面（要靠 `allowed_tools` 明確收斂），與「單一 Python 程序、不想有 Node 程序」衝突。

---

## 4. 對照總表

| 面向 | nanoclaw | openclaw | pydantic-ai | Claude Agent SDK (Py) |
| --- | --- | --- | --- | --- |
| loop 位置 | Claude Agent SDK（容器內） | 自有 `agent-core`（Gateway 程序內） | 程序內 Python | Claude Code CLI 子程序 |
| 程序模型 | Node 宿主 + 每 session Docker | 單 Gateway 程序 + worker threads | 單 Python 程序 | Python + CLI 子程序 |
| 確認機制 | `pending_approvals` + 卡片 + 角色挑 approver | exec approvals + `/approve` + 頻道 capability | Deferred tools（結束 run、帶結果恢復） | `can_use_tool` 回呼（run 內阻塞） |
| 壓縮 | 靠 SDK + PreCompact hook 注入規則 | 自有摘要、固定段落、overflow 重試、品質檢查 | `ProcessHistory` 自寫 | CLI 自動 |
| 步數 / 費用上限 | 未找到 | 無硬上限；identical-error x3、迴圈偵測、逾時 | `UsageLimits` | `max_turns`、`max_budget_usd` |
| 注入防護 | 容器隔離、不碰內容 | 內容包裝 + 沙盒 + 工具政策 + reader agent | 無（框架不管） | 權限 + hooks |
| 用量統計 | 未找到 | `/usage`、`/status`、Usage 頁 | `usage` 含 cache 計數 | `ResultMessage.usage` / `total_cost_usd` |

---

## 5. 對 Berth 的建議

前提（Berth 限制）：單一 Python 程序、SQLite、已有 services 命令層與 `@command(Effect, inverse=)` 標記、已有 Discord 通知 adapter、不想把 agent 跑在另一個容器或 Node 程序、使用者多是自架 NAS 用戶。

以下「建議」是依本調查得出的設計傾向，不是已核可的決定；進 brief / plan 前需使用者確認，標「待驗證」的要先用最小實驗確認。

### 5.1 採用

1. **採用 pydantic-ai 的 Deferred tools 形狀（先結束 run、持久化待核准請求、帶結果恢復），不採用 Claude Agent SDK `can_use_tool` 的 run 內阻塞回呼。** 理由：確認卡可能由側面板或 Discord 任一邊按、可能隔很久、可能中間重啟；阻塞在程序內的協程撐不住重啟，也無法在多入口間交接。Deferred 的「請求 = 資料列」天然對應 SQLite 表。這也和 nanoclaw 的 `pending_approvals` 列（含過期與 sweep）同構。
2. **loop 的選型：優先評估直接依賴 pydantic-ai（MIT、純 Python、程序內、有 `requires_approval`、`UsageLimits`、MCP client、usage 含 cache 計數）。** 理由：使用者偏好「專案已有依賴 → 成熟維護中的套件 → 自己寫」，且它與單一 Python 程序相容。待驗證：(a) Anthropic prompt cache 的斷點是否能控制到足以達到高命中率；(b) 用 `ProcessHistory` 掛自寫摘要壓縮是否順手；(c) 不用 Logfire 時能否把 usage 與工具呼叫乾淨地寫進自己的 SQLite；(d) 與 FastAPI async 的整合。若 (a) 到 (c) 任一不成立，退而用 Anthropic SDK 自寫薄 loop（工具迴圈本身很小），但仍沿用 Deferred 的資料形狀。
3. **tools 直接從 services 命令登錄表產生，Effect 決定確認策略。** 唯讀 Effect 自動執行；會改狀態的 Effect 一律走確認卡；有 `inverse` 的在卡上顯示「可還原」，執行後提供一鍵還原。理由：Berth 已有的 `@command(Effect, inverse=)` 就是 openclaw 的 tool policy 與 nanoclaw 的 `guard(action) → allow | hold | deny` 的 Berth 版，不需要再發明第二套權限模型。工具集只暴露命令，不給 shell、檔案系統、任意 HTTP。
4. **確認卡的內容由伺服器依實際參數產生，不用模型寫的描述；核准時綁定參數 hash。** 理由：採用 openclaw exec approvals 的「核准綁定確切 argv 與 env，事後被改則拒絕」概念，防止模型在核准後換參數；卡片文字若由模型生成，注入內容可以把它寫成無害的樣子。
5. **確認卡的互動：Approve / Reject / Reject with reason 三顆，approver 必須是已綁定的 Berth 使用者。** 採用 nanoclaw 的三按鈕與 reason-capture（拒絕理由回給 agent，讓它改方案而不是重試同一件事）。理由：實務上「為什麼拒絕」是最好的防死循環資訊。
6. **頻道 adapter 沿用 nanoclaw 的小介面形狀，不是 openclaw 的大契約。** 在現有 Discord 通知 adapter 上補：`deliver(target, message)`（message 可含 card + actions）、`on_interaction`（按鈕 / 訊息回呼）、`supports_threads`、可選 `set_typing`。理由：nanoclaw 的 `ChannelAdapter` 只有約 6 個必要方法，仍涵蓋十幾個平台；openclaw 的 `ChannelPlugin` 有 20 多個 adapter 欄位，是為 20 多個平台與多帳號 gateway 準備的。
7. **session 路由：`session_key = (channel_type, platform_id, thread_id?)`，側面板當一個內部頻道（`webchat`）。** 採用 openclaw 把 webchat 當內部頻道、與外部頻道共用同一套 session / 指令 / 確認流程，這正是需求 (4)「行為與側面板一致」的實作方式；thread 平台一 thread 一 session（nanoclaw `supportsThreads` 慣例）。陌生發送者預設丟棄（nanoclaw `unknown_sender_policy`），Discord 使用者 id 要先在 Berth 設定綁定。
8. **斜線指令在進模型之前由伺服器攔截。** 採用 nanoclaw `command-gate` 與 openclaw「Commands 必須單獨成訊息、Directives 在模型看見前剝除」的慣例。理由：指令不花 token、不被注入內容觸發（只有人類訊息的開頭 `/` 才算，工具結果與外部內容裡的 `/xxx` 一律不是指令）。最小集合建議：`/new`、`/compact [指示]`、`/stop`、`/status`（含 token、cache 命中率、壓縮次數）、`/context`、`/usage`、`/help`；`/model` 和 skill 指令列為後續。權限：改設定類（模型、MCP）僅 owner。
9. **壓縮：觸發條件與摘要格式採用 openclaw 的作法。** 具體：接近 context 上限，或收到 context-overflow 錯誤時壓縮並重試；切點保持 tool call 與 tool result 成對；完整 transcript 留在 SQLite，只改變送給模型的視圖；摘要失敗就保留原歷史；摘要拒收被截斷的輸出；摘要用固定段落（Goal / Constraints / Progress / Key Decisions / Next Steps / Critical Context）並保留精確識別符；摘要 prompt 用「不要延續對話，只輸出結構化摘要」的 system prompt。再加兩點 Berth 專屬：把「待處理的確認卡 id」放進 Critical Context（不能因壓縮而遺失待核准項）；採用 nanoclaw 的教訓，規則放在 system prompt 而不是對話歷史，壓縮後重申關鍵規則。`/compact [指示]` 直接把指示附加進摘要 prompt。
10. **失控防護三層。** (a) 硬上限：每個 run 的 `request_limit`、`tool_calls_limit`、牆鐘逾時與費用上限（採用 pydantic-ai `UsageLimits` 與 Claude Agent SDK `max_budget_usd` 的概念；openclaw 沒有硬上限、預設逾時 48 小時，這兩點不學）。(b) 重複偵測：採用 openclaw 一律開啟的「同工具、同參數、同錯誤連續 3 次就結束 turn」，比較時用正規化 hash（排除時間戳、duration、request id），再加壓縮後視窗內 `(tool, args_hash, result_hash)` 重複就中止。(c) 觸發後的行為：結束 run、狀態標 `blocked`、通知人（背景任務進「需要人工介入」佇列），不自動重試；被拒絕的確認也算一次失敗證據。
11. **注入防護：能力邊界優先，內容標記為輔。** 採用 openclaw 的外部內容包裝（邊界標記加來源中繼資料，剝除 chat template 特殊 token）套在一切不可信文字上；對 Berth 來說最大的不可信來源不是網頁，而是索引站標題、RSS 內容、種子名稱、字幕組備註、qBittorrent 的檔名；這些都要包裝後才進模型。再加上：模型輸出送頻道前剝除內部標記（openclaw 的 outbound sanitizer）；背景任務的工具集比側面板更窄（採用 openclaw 的 `toolsAllow` 與 reader agent 概念，由「只讀 + 摘要」的 run 處理不可信內容，由受限工具集的 run 做決策）。理由：Berth 沒有沙盒，也不打算有，所以守住「模型能做的事 = 登錄表裡的命令 + 確認卡」這個邊界比任何文字過濾都重要。nanoclaw 也走同樣哲學（安全邊界在能做什麼，不在判斷訊息內容）。
12. **可觀測性：兩張表，LLM 呼叫與工具呼叫分開記。** `llm_call`：run id、session、模型、input / output / cache_read / cache_write tokens、延遲、stop_reason、是否壓縮請求；`tool_call`：run id、工具名、Effect、args hash 與（脫敏）參數、approval id、結果狀態、耗時。快取命中率 = `cache_read / (input + cache_read + cache_write)`，在 `/status` 與 UI 顯示。採用 openclaw 的 `/usage off|tokens|full` 回覆頁尾與 `/status` 的壓縮次數；要加「最近一次 LLM 呼叫的 cache_read 為 0」的警示，因為這幾乎一定代表 prompt 前綴被動到了（時間戳、工具順序）。匯出一個 run 的 JSONL（對照 openclaw `/export-trajectory`、nanoclaw `/upload-trace`），不做外部 telemetry。
13. **skills：採用 `<name>/SKILL.md` + YAML frontmatter（`name`、`description`）格式。** nanoclaw 與 openclaw 都用這格式。v1 只支援純指令型 skill（markdown，不帶可執行腳本），目錄放在資料夾內；system prompt 只放 name + description，模型需要時再用一個唯讀工具載入 body（待驗證，openclaw 的實際載入策略沒讀到）。理由：避免上下文膨脹，也避免把 skill 變成程式碼執行入口。
14. **MCP：先不做或只做唯讀 client。** 若做：server 由人在設定頁新增（採用 nanoclaw「agent 加 MCP server 要 admin 核准」的精神，在 Berth 乾脆只允許人加），每個 server 要有工具 allowlist，MCP 工具預設視為「會改狀態」走確認卡，server 的 `instructions` 設字數上限（openclaw 取 2,000 字）。

### 5.2 不採用

1. **不採用 nanoclaw 的「每 session 一個 Docker 容器 + 雙 SQLite 檔 + 輪詢」。** 理由：它的隔離是為了讓 agent 能跑任意 shell 與檔案操作；Berth 的 agent 沒有這種工具，不需要容器；NAS 使用者也不想多一個容器 runtime 與 Node / Bun 工具鏈。容器隔離換成「工具 = 命令登錄表」這條能力邊界。
2. **不採用 Claude Agent SDK Python 作為 loop。** 理由：它背後是 Claude Code CLI 子程序（等於 Node 程序），預設工具面是檔案與 shell，只綁 Anthropic，且斜線指令與壓縮是 CLI 內部行為，Berth 無法自訂摘要格式與觀測。只借用它的 `max_budget_usd`、`ResultMessage.usage` 的設計概念。
3. **不採用 `can_use_tool` 這類 run 內阻塞核准，也不採用 nanoclaw `ask_user_question` 的輪詢阻塞（預設 300 秒逾時）。** 理由：見 5.1 第 1 點；阻塞式在重啟、跨入口、長時間未回應時都脆弱。
4. **不照抄 openclaw 的整套 Gateway：多 agent、sub-agent、ACP、`dreaming`、Skill Workshop 自學、`/bash`、`/elevated`、24+ 頻道的 `ChannelPlugin` 契約、plugin hooks 全集。** 理由：規模不符（repo 約 62,700 個路徑），而且「agent 自己改自己的 skills / 設定」會擴大注入影響面。需要的 hook 點只有三個：工具呼叫前（核准與政策）、工具呼叫後（紀錄）、壓縮前後。
5. **不採用 openclaw 的預設值：滾動迴圈偵測預設關、agent 逾時 48 小時、沒有硬性費用上限。** 理由：這些預設對「自己監督的個人助理」可以，對無人值守的背景任務會燒錢。Berth 預設就開，且每個 run 必有上限。
6. **不依賴 Logfire 作為可觀測性前提。** 理由：自架 NAS 使用者不應被要求註冊外部服務；pydantic-ai 的 usage 物件夠用，寫進自己的表即可。若日後要 OTel，可作為選配。
7. **不採用「靠模型自己判斷訊息是否為指令」。** 理由：`/compact` 這類指令在 nanoclaw 需要特殊處理（只有作為一次 query 的第一個輸入才會被 SDK 當指令）才不會變成純文字；Berth 在伺服器端先攔截就完全避開這個問題。
8. **不把提示詞注入防護寄託於「用更強的模型」。** 理由：openclaw 文件自己引用的數字也顯示適應性攻擊成功率仍高；模型選擇只能是第一道減災，不是邊界。

### 5.3 開放問題（需要使用者決定或做最小實驗）

- 背景任務遇到「需要人工介入的點」時，AI 是「接管並自動執行（受限工具集、可還原）」還是「只產生建議並排進人工佇列」？本調查中只有 nanoclaw 的排程任務有近似做法（隔離的 task run，最終輸出不投遞，成為 `tasks/<id>.md` 的自動摘要，要通知人必須明確呼叫 `send_message`，見 [compact-instructions.ts](https://github.com/nanocoai/nanoclaw/blob/main/container/agent-runner/src/compact-instructions.ts)）。建議預設「建議 + 一鍵核准」，自動執行僅限有 `inverse` 且 Effect 低風險的命令。
- 對 pydantic-ai 的四個待驗證項（5.1 第 2 點）建議當成一張最小實驗票（`scripts/experiments/`），結論寫回 brief §20。
- 費用上限的單位與預設值（每 run、每日）需要依實際模型價格決定，本調查沒有查價。
