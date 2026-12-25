# AI 功能的供應商、SDK、工具與資料來源查證

查證日期：2026-10-26（除非另註）。目的：Berth 要加 AI（背景任務、側面板對話、Discord 頻道、可觀測性），先把外部事實查清楚再做設計。本檔只陳述事實與建議，不替專案拍板。

## 研究問題

1. LLM 供應商與 Python SDK：(a) `anthropic` SDK 自寫 tool-use loop；(b) Claude Agent SDK；(c) 多供應商抽象（pydantic-ai、LiteLLM、OpenAI-compatible）。各自的版本、tool calling、streaming、prompt cache 與 cache 命中回報、授權、依賴重量。
2. 模型選擇與價格：Anthropic 當前模型（ID、價格、cache 價格、context window）；背景任務與互動對話各一個建議；OpenAI / Google 便宜模型對照。
3. 網路搜尋工具：Tavily、Brave、Exa、SearXNG、DuckDuckGo、Anthropic 伺服器端 `web_search` / `web_fetch`、Jina Reader；哪個適合「自架、使用者自帶 key、最好有免費選項」。
4. 推薦與作品資料來源：TMDB（trending / discover / recommendations / 季集 / collections）；AniList、Bangumi、MyAnimeList、Jikan；誰能回答「Re:Zero 全系列有哪些季、劇場版、OVA」。
5. MCP 客戶端：Python `mcp` SDK 現況；單一程序掛使用者自訂 MCP server 的風險。
6. Discord 互動：discord.py 或 REST + Gateway、Button 確認卡、intents、長度上限。

## 讀法與來源規則

- 一手來源優先：Anthropic 官方文件、各家定價頁、PyPI 的 JSON API（版本、授權、依賴）、各 API 的實際回應（AniList、Bangumi 我直接打過）。
- 二手來源（第三方部落格、比較文）只在一手查不到時使用，並註明「二手」。
- 查不到或打不開的標「未找到」或「未驗證」，不以記憶補。
- Discord 的互動通道、webhook、DM 權限等已在 [discord-notifications.md](./discord-notifications.md)（2026-10-21）查過，本檔第 6 節只補它沒有的部分，不重複。
- 價格單位一律 USD / 百萬 token（MTok）。

---

## 1. LLM 供應商與 Python SDK

### 1.1 版本與依賴總表

版本、授權、依賴取自 PyPI JSON API（查證 2026-10-26）：`https://pypi.org/pypi/<package>/json`。

| 套件 | 版本（發佈日） | 授權 | Python | 基礎依賴重點 |
|---|---|---|---|---|
| `anthropic` | 2.3.0（2026-10-23） | Apache-2.0 | >=3.10 | anyio、httpx2、jiter、pydantic、docstring-parser、opentelemetry-api 等 8 個，輕 |
| `claude-agent-sdk` | 0.2.174（2026-10-24） | MIT（使用另受 Commercial Terms 規範，見 1.3） | >=3.10 | anyio、jsonschema、mcp<3、sniffio；**wheel 約 115-129 MB**（平台別 wheel，內含 Claude Code 執行檔） |
| `pydantic-ai` / `pydantic-ai-slim` | 2.61.0（2026-10-24） | MIT | >=3.11 | slim 基礎：pydantic、pydantic-graph、httpx2、opentelemetry-api、genai-prices 等；各供應商走 extras |
| `litellm` | 1.106.4（2026-10-25） | MIT | >=3.10,<3.15 | 基礎依賴就含 `openai`、`boto3`、`tiktoken`、`tokenizers`、`huggingface-hub`、`aiohttp`、`jinja2`、`click` 等，重 |
| `openai` | 3.37.0（2026-10-22） | Apache-2.0 | >=3.10 | — |
| `mcp` | 2.3.0（2026-10-02） | MIT | >=3.10 | 見第 5 節 |

與 Berth 現況的關係（`pyproject.toml`）：Berth 是 Python >=3.13，依賴 `httpx>=0.28.1`。`anthropic` 2.x、`mcp` 2.x、`pydantic-ai` 2.x 都改用 **`httpx2`**（`anthropic` README 也明說 1.x 起建在 `httpx2` 上，傳 `httpx` 的物件會被拒絕）。這表示引入任何一個都會讓環境裡同時有 `httpx` 與 `httpx2`；Berth 自己的 adapter 與測試（`respx`）不受影響，但要知道有兩套 HTTP 庫並存，且測試 `anthropic` 呼叫要用能 mock `httpx2` 的方式（`respx` 對 `httpx2` 是否可用：未查）。

### 1.2 (a) `anthropic` SDK 自寫 tool-use loop

- 版本：2.3.0（見上表）。
- Tool calling：Messages API 的 `tools` / `tool_use` / `tool_result`。一次 assistant 訊息可含多個 `tool_use`，要在同一個 user 訊息回傳全部 `tool_result`。`strict: true` 可保證 `tool_use.input` 符合 schema。來源：[Claude API skill 的 Tool Use Patterns]（本機 skill 內容，源自官方文件）。
- Tool runner：`client.beta.messages.tool_runner(...)` + `@beta_tool`，**仍是 beta**。官方 [Tool runner 文件](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner)寫：需要 human-in-the-loop 核可、自訂 logging、條件式執行時，改用 [manual loop](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)。Berth 的「改狀態要確認卡」正是這種情況，所以對話 agent 用 manual loop 較合官方建議。（Claude API skill 則說 runner 的 per-turn hook 也能做核可閘；兩者說法不同，以官方文件頁為準，實作前用最小測試確認。）
- Streaming：`client.messages.stream(...)`，`.get_final_message()` 取完整訊息。對有 client tools 的串流請求，官方 skill 建議在 tool 上設 `eager_input_streaming: true`，此時 SDK 的寬鬆 parser 可能回傳被截斷的 input，必須自己用 schema 驗證後才執行工具。來源：Claude API skill（本機）。
- Prompt caching：兩種寫法。(1) 頂層 `cache_control={"type":"ephemeral"}` 自動把 breakpoint 放在最後一個可快取 block 並隨對話前移；(2) 區塊級 `cache_control`。最多 4 個 breakpoint；TTL 預設 5 分鐘，`"ttl":"1h"` 寫入成本 2x（5 分鐘是 1.25x）。最低可快取長度：Opus 5.5 / Sonnet 5.5 / Haiku 5.5 都是 **512 token**（Opus 4.6 / Haiku 4.5 是 4096）。來源：[Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)。
- Cache 命中回報：`response.usage.cache_read_input_tokens`、`cache_creation_input_tokens`、`cache_creation.ephemeral_5m_input_tokens` / `ephemeral_1h_input_tokens`、`input_tokens`（僅最後 breakpoint 之後的未快取部分）。總輸入 = 三者相加。同一來源。命中率可用 `read / (read + creation + input)` 自算。
- Token counting：`client.messages.count_tokens(...)`，**免費**，rate limit 依 tier 為 5,000 / 10,000 / 20,000 RPM，與建立訊息的限額獨立；不支援 server tools、MCP connector、url/file 來源的 image/document；回傳是估計值。Claude 4.7 以後的 tokenizer 對同文字多約 30% token。來源：[Token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting)。
- Context 管理（長對話）：
  - 伺服器端 compaction：[總覽](https://platform.claude.com/docs/en/build-with-claude/compaction)列出兩種 beta。「Compaction on demand」（beta header `compact-2026-09-04`，頂層 `compaction` 參數，由你決定何時摘要，可保留近期 turns、可背景執行）；「Compaction at a token threshold」（header `compact-2026-01-12`，`context_management.edits=[{"type":"compact_20260112"}]`，預設門檻 150K，由 API 在請求中自動觸發，必須把 `response.content` 整個 append 回去，否則 compaction 狀態遺失）。總覽建議能用 on demand 就用 on demand。門檻預設值取自 Claude API skill（本機），官方 threshold 頁未逐字查。
  - Context editing：beta `context-management-2025-06-27`，`clear_tool_uses_20250919` 清舊 tool result、`clear_thinking_20251015` 清 thinking。這是「清除」不是「摘要」。
- Preserved thinking 約束：Fable 5.1、Opus 5.5、Sonnet 5.5、Haiku 5.5 的 thinking block 綁定產生它的 prefix；改動 system、tools 或較早的 messages 可能 400（`prefix_mismatch_behavior: 'error'|'drop_block'`）。對 Berth 的意義：對話 history 必須 append-only，且不要在中途改 tool 清單或 system prompt；想注入每輪變化的上下文，用 mid-conversation system message（Opus 5.5 / Sonnet 5.5 / Haiku 5.5 支援，無 beta header）。來源：pydantic-ai Anthropic 頁、Claude API skill。
- 其他會咬人的點（Claude API skill，已與官方文件一致處）：Opus 5.5 / Sonnet 5.5 / Fable 5.1 **強制 `tool_choice: any|tool` 回 400**，要用 `auto` + prompt 指示或 structured outputs；`temperature` / `top_p` / `top_k` 在 2026-10-21 起所有模型回 400，別傳；Opus 5.5 與 Sonnet 5.5 不能 `thinking: {type:"disabled"}`（Sonnet 5.5 要關用 `{type:"between_tools"}`，Opus 5.5 只能靠 `effort: low`）。
- 可觀測性：SDK 依賴 `opentelemetry-api`，有 OpenTelemetry 整合頁（`shared/opentelemetry.md` 於 skill）；Berth 若不想引入 OTel 後端，只記錄每次回應的 `usage` 即可。

### 1.3 (b) Claude Agent SDK（Python）

- 版本 0.2.174（0.x，仍在快速變動），MIT，PyPI 套件 `claude-agent-sdk`。
- 本質：官方 [overview](https://code.claude.com/docs/en/agent-sdk/overview) 把它描述為「A library that runs the Claude Code binary」，即以子行程驅動 Claude Code 的 agent loop。Python 文件稱「the CLI bundled with those SDK versions」，加上 PyPI wheel 為 115-129 MB 的平台別 wheel，推論**執行檔已隨 wheel 內附**；文件頁**沒有明說**是否需要另外裝 Node（未找到明文），選項 `cli_path` 可指定自備的 CLI。
- 可嵌入 FastAPI：可（`ClaudeSDKClient` 為 async，可多輪、可 `interrupt()`；`query()` 每次新 session）。但每個對話是一個 CLI 子行程；Docker image 會多 ~120 MB；子行程管理、session 檔寫入檔案系統（設定來源可用 `setting_sources=[]` 關掉對 `~/.claude` 與專案設定的讀取）。
- 自訂工具：`@tool` + `create_sdk_mcp_server` 做行程內 MCP 工具；內建 Read/Write/Edit/Bash 等可用 `tools` / `disallowed_tools` 排除。核可：`can_use_tool` callback，只在權限流程落到「詢問」時才呼叫；要攔截每一次呼叫須用 `PreToolUse` hook。來源：[Python SDK 參考](https://code.claude.com/docs/en/agent-sdk/python)（頁面超過 100K 字元，後半未讀）。
- 授權與部署限制：使用受 [Anthropic Commercial Terms](https://www.anthropic.com/legal/commercial-terms) 規範，包含用它做給自己客戶的產品。**「未經事先核准，Anthropic 不允許第三方開發者在其產品（含以 Agent SDK 建的 agent）提供 claude.ai 登入或其速率限制；請用 API key。」** 另有品牌規定：不得稱 "Claude Code"。來源：overview 同頁。
- 供應商：只限 Claude（文件提到 Bedrock、Google Cloud 等雲供應商路徑，設定細節頁面未載）。與 Berth「使用者可接 OpenAI / Gemini / Ollama」的目標不相容。
- 對 Berth 的判斷（推論）：Agent SDK 的價值在內建的檔案 / shell 工具與 Claude Code 的 harness；Berth 的 agent 工具全是自己的領域命令（搜尋、綁定、改狀態），用不到那些，卻要背 ~120 MB、子行程、0.x API 與單一供應商。

### 1.4 (c) 多供應商抽象

**pydantic-ai 2.61.0**（[文件](https://pydantic.dev/docs/ai/models/overview/)）
- 供應商：model 目錄涵蓋 OpenAI、Anthropic、Google、Mistral、xAI；雲（Bedrock、Vertex、Azure）；推論平台（Groq、Cerebras、Together）；閘道（OpenRouter、Vercel AI Gateway、自家 Gateway）；本機（Ollama、vLLM）。以 `<provider>:<model>` 選取。
- Prompt caching（[Anthropic 頁](https://pydantic.dev/docs/ai/models/anthropic/)）：`cache=True` 統一設定；`anthropic_cache`（頂層自動）、`anthropic_cache_messages`、`anthropic_cache_instructions`、`anthropic_cache_tool_definitions`、`CachePoint()`；最多 4 個 cache point，超出從最舊訊息裁掉。
- 命中回報：`usage.cache_read_tokens`、`usage.cache_write_tokens`、`cache_write_1h_tokens`，原始值在 `usage.details`。是跨供應商統一欄位，這點對「可觀測性」有用。
- Thinking：支援 `anthropic_effort` 與 adaptive thinking；對綁定 thinking block 的新模型會在 400 時以 `drop_block` 重試一次並發警告；強制 `tool_choice` 在 thinking 開啟時直接 `UserError`（與 1.2 的限制一致）。
- Streaming：框架層支援（本次未逐頁讀 streaming 文件）；human-in-the-loop 的工具核可：未查（pydantic-ai 有 deferred tools 概念，本次未驗證，**未找到**我讀過的頁面佐證，不寫入結論）。
- 依賴：slim + 需要的供應商 extra，比 LiteLLM 輕得多；Python >=3.11，Berth 是 3.13 可用。
- 風險：2.x 剛大版本，且框架抽象會蓋住供應商專屬功能（compaction、`mid-conversation system message`、server tools `web_search` 等需確認是否暴露，未查）。

**LiteLLM 1.106.4**（[prompt caching 文件](https://docs.litellm.ai/docs/completion/prompt_caching)）
- 以 OpenAI 格式為共同語言；快取支援 OpenAI、Anthropic、Google AI Studio / Vertex、Bedrock、DeepSeek、xAI。`cache_control` 標記對 Anthropic、Bedrock、Gemini/Vertex 生效，其他供應商忽略。
- 命中回報：`usage.prompt_tokens_details.cached_tokens`（命中）、`usage.cache_creation_input_tokens`（僅 Anthropic）；`completion_cost()` 會算快取價；proxy 以 header `x-litellm-response-cost` 回報成本。
- 重量：基礎依賴即含 `boto3`、`tokenizers`、`huggingface-hub`、`tiktoken`、`openai`、`aiohttp` 等（見 1.1 表）。以 SDK 形式嵌入單一程序，等於把整個多雲 SDK 堆進 NAS 容器。也可獨立跑 LiteLLM proxy，讓使用者自己部署，Berth 只打 OpenAI-compatible 端點。
- 抽象漏水：Anthropic 專屬欄位（thinking blocks、compaction、server tools）透過 OpenAI 格式難以完整呈現（具體缺口：未查）。

**OpenAI-compatible 端點直連**
- Anthropic 官方明說其 [OpenAI SDK 相容層](https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk)「主要用於測試比較，不建議作為長期或 production 方案」；限制包含：**不支援 prompt caching**、`strict` 被忽略、thinking 不回傳、`usage.prompt_tokens_details` 永遠是空。所以「用 OpenAI 格式打 Claude」會丟掉 cache 與可觀測性，不要走這條。
- 反過來，OpenAI / Gemini / OpenRouter / Ollama 都提供 OpenAI-compatible chat completions 端點，用 `openai` SDK（3.37.0，Apache-2.0）加 `base_url` 即可；Ollama 與 OpenRouter 各自的 cache 回報欄位：**未查**（不同後端差異大）。OpenAI 自己：自動快取，`prompt_cache_key` / `prompt_cache_retention` 可調（取自 LiteLLM 文件的轉述，二手）。

### 1.5 建議

- 預設做法：**核心走 `anthropic` SDK 的 manual loop**，自己定義一層很薄的 `LLMClient` 介面（`complete(messages, tools, system) -> 統一的 Response + Usage`），Claude 是第一個也是唯一完整支援的實作。理由：核可閘需要 manual loop（官方建議）、cache 與 compaction 需要原生欄位、依賴輕（8 個基礎依賴）、SDK 穩定在 2.x。
- 需要「使用者接 OpenAI / Gemini / OpenRouter / Ollama」時，第二個實作用 `openai` SDK 直打 OpenAI-compatible 端點，只支援 tool calling 與 streaming 的最小集合，cache 命中欄位各自映射（缺的記為 `null`，不要猜）。不要為此引入 LiteLLM（依賴過重）；pydantic-ai 是「想少寫 loop」時的備選，但它會取代你想自己掌控的 loop。
- 不採用 Claude Agent SDK：單一供應商、~120 MB、子行程、0.x、內建工具用不到；而且核可模型以 CLI 權限為中心，與 Berth 的確認卡不對應。
- 開工前先寫最小驗證：(1) `respx` 能否 mock `httpx2`（決定測試策略）；(2) 在 tool loop 中用頂層 `cache_control` 驗證 `cache_read_input_tokens` 真的 >0；(3) manual loop 下 preserved thinking 的 append-only 約束。

---

## 2. 模型選擇與價格

### 2.1 Anthropic 當前模型

來源：[Pricing](https://platform.claude.com/docs/en/about-claude/pricing)（查證 2026-10-26）；model ID 與 context window 取自 Claude API skill 的 cached 表（2026-10-06）。

| 模型 | ID | Context | 輸入 | 5m 寫入 | 1h 寫入 | Cache 讀取 | 輸出 |
|---|---|---|---|---|---|---|---|
| Fable 5.1 | `claude-fable-5-1` | 1M | $10 | $12.50 | $20 | $0.25 | $50 |
| Opus 5.5 | `claude-opus-5-5` | 1M | $4 | $5 | $8 | $0.20 | $20 |
| Sonnet 5.5 | `claude-sonnet-5-5` | 1M | $2 | $2.50 | $4 | $0.10 | $10 |
| Haiku 5.5（prompt ≤100K） | `claude-haiku-5-5` | 1M | $0.10 | $0.125 | $0.20 | $0.01 | $0.50 |
| Haiku 5.5（prompt >100K） | 同上 | — | $0.50 | $0.625 | $1 | $0.05 | $2.50 |

- 備註：Haiku 5.5 依「單次請求的 prompt 長度」分級計價，長度含 cache 讀寫的 token。Batch API 輸入輸出各 5 折；Batch 與 prompt caching 折扣可疊加。
- Fable 5.1 另需 30 天資料保留，不適用 ZDR；Opus 5.5 / Sonnet 5.5 的 Priority Tier 不支援（Claude API skill）。
- Haiku 5.5 的 refusal 沒有伺服器端 fallback；Opus 5.5 / Sonnet 5.5 / Fable 5.1 可用 `fallbacks: "default"`（beta `server-side-fallback-2026-07-01`，僅 Claude API）。Claude API skill 建議這幾個模型預設加上。
- Haiku 5.5：thinking 預設開、effort 預設 `medium`；`temperature` 等非預設值回 400。

### 2.2 對照：OpenAI 與 Google 便宜主力

- OpenAI（一手：[developers.openai.com/api/docs/pricing](https://developers.openai.com/api/docs/pricing)，經 tavily-extract 取得；`openai.com/api/pricing` 對我回 403）：`gpt-6-luna` 輸入 $0.10、快取輸入 $0.01、輸出 $0.50；`gpt-6.1-sol` $2.00 / $0.10 / $10.00。數字與 Haiku 5.5 / Sonnet 5.5 完全同價位。
- Google（一手：[ai.google.dev 定價](https://ai.google.dev/gemini-api/docs/pricing)）：`Gemini 3.1 Flash-Lite` 輸入 $0.25、輸出 $1.50、快取輸入 $0.025（另收儲存 $1.00 / 百萬 token / 小時）；**免費層**：3.1 Flash-Lite 輸入輸出免費（免費層資料可能用於改進 Google 產品）。`Gemini 3.8 Flash` 促銷價 $0.75 / $3.75，至 2026-12-31，2027-01-01 起 $1.50 / $7.50。速率限制數字：該頁未列，指向另一頁（未查）。Gemini 的明確快取需付儲存費，與 Anthropic / OpenAI 的模型不同。

### 2.3 成本粗估（我的計算，非查得的數字）

假設背景任務一次：輸入 3,000 token（皆未快取）、輸出 300 token。
- Haiku 5.5：3,000×$0.10/M + 300×$0.50/M = $0.00045
- Sonnet 5.5：3,000×$2/M + 300×$10/M = $0.009

假設對話一輪：prompt 20K token，其中 18K 命中 cache，輸出 500 token。
- Sonnet 5.5：18K×$0.10/M + 2K×$2/M + 500×$10/M ≈ $0.0108
- Haiku 5.5：18K×$0.01/M + 2K×$0.10/M + 500×$0.50/M ≈ $0.00063
- Opus 5.5：18K×$0.20/M + 2K×$4/M + 500×$20/M ≈ $0.0216

未計 thinking token（以輸出價計費，可能顯著增加）與 compaction 的額外請求。

### 2.4 建議

- **背景任務**（解析失敗猜集數、綁定作品）：`claude-haiku-5-5`，`effort: low` 或 `medium`，輸入保持在 100K 以內以免跳到高價級；用 structured outputs（`output_config.format`）拿 JSON，不要強制 `tool_choice`。信心不足或結果與解析器不符時，再升級重試 `claude-sonnet-5-5` 一次。背景任務輸入多為固定模板，開頂層 `cache_control` 即可。
- **互動對話**：`claude-sonnet-5-5`（$2 / $10，cache 讀 $0.10），`effort: medium` 起跳（官方 skill 建議 agentic 多步 tool 使用從 medium 開始），對話 history 開 cache。Opus 5.5 只留給使用者明確選「更強」的情況（約 2x 成本）；Fable 5.1 不建議預設（5x，且 ZDR 限制）。
- 使用者要自己選模型：設定裡存 model ID 字串，價格表不要寫死在程式碼；成本顯示用 `genai-prices` 之類資料集或讓使用者自填（`genai-prices` 是 pydantic-ai 的依賴，是否適合直接用：未查）。
- 上線前以 `count_tokens`（免費）量實際 prompt 大小，尤其是 Haiku 5.5 的 100K 分級與 512 token 最低快取長度。

---

## 3. 網路搜尋工具

### 3.1 事實表

| 方案 | 免費額度 / 價格 | 備註 | 來源 |
|---|---|---|---|
| Tavily | 免費 1,000 credits/月，免信用卡；search basic 1 credit、advanced 2；extract 每 5 個成功 URL 1 credit；超出 $0.008/credit；付費 Project $30 / 4,000 credits | 自帶 key；`tavily-python` 0.8.5 | [api-credits](https://docs.tavily.com/documentation/api-credits) |
| Brave Search API | $5 / 1,000 requests；每月含 $5 免費 credit（約 1,000 次），需要信用卡（二手）；舊免費方案使用者保留 2,000 次/月（二手） | 官方定價頁與 brave.com/search/api 對免費額度的描述不一致：dashboard 寫「$5 free credits every month」，brave.com 另寫「Up to $20 in free calls every month」。以註冊當下頁面為準 | [brave.com/search/api](https://brave.com/search/api)、[dashboard 定價](https://api-dashboard.search.brave.com/documentation/pricing)；二手：[Firecrawl 比較文](https://www.firecrawl.dev/blog/brave-search-api-alternatives)、[scrapegraphai](https://scrapegraphai.com/blog/brave-search-api) |
| Exa | 搜尋 $7 / 1,000 requests（10 筆結果）；免費額度各頁不一致（$10/月、$20、$5/月 都出現） | 自家索引，計價是多因子（Exa 自己的比較文也承認） | [Exa blog](https://exa.ai/blog/best-web-search-tools-for-ai-agents)（廠商自述） |
| SearXNG（自架） | 免費，自架 | 預設 `search.formats` 只有 `html`，要在 `settings.yml` 加 `json` 才有 JSON API；上游引擎可能被 CAPTCHA 或 429 暫停（文件有 suspend 設定）；Docker 版需掛載 `/etc/searxng` | [SearXNG 文件](https://docs.searxng.org/admin/installation-searxng.html) |
| DuckDuckGo（非官方） | 免費，無 key | `ddgs` 是爬 DDG 的 HTML 端點的函式庫，常見 `202 Ratelimit`；官方 Instant Answer API 只有維基式摘要，不是搜尋結果 | 二手：[link.sc](https://link.sc/blog/duckduckgo-search-api-guide)、[apiserpent](https://apiserpent.com/blog/scrape-duckduckgo-serp-for-free) |
| Anthropic `web_search` | **$10 / 1,000 searches** + 一般 token 費；錯誤不計費 | 只能用在 Claude；組織預設啟用，除非管理員在 Console 停用，停用時請求回 400；版本 `web_search_20250305` / `_20260209`（dynamic filtering）/ `_20260318`（`response_inclusion`）；需要 Claude 4.6 以後才有 dynamic filtering；`allowed_domains` / `blocked_domains` 擇一；結果必須原樣帶回下一輪（`encrypted_content`） | [web-search-tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool) |
| Anthropic `web_fetch` | 無額外費用，只收 token | 只能抓對話中已出現的 URL（Claude API skill） | [Pricing](https://platform.claude.com/docs/en/about-claude/pricing) |
| Jina Reader | `r.jina.ai/<url>` 可免 key 使用；每個新 API key 附 10M 免費 token；有 key 的 rate limit：Free 100 RPM，Paid 500 RPM | 只負責「把 URL 轉成 markdown」；`s.jina.ai` 是搜尋；官網現已掛 Elastic 版權 | [jina.ai/reader](https://jina.ai/reader)、[jina.ai](https://jina.ai) |

### 3.2 讀法

- Berth 的搜尋是低頻（一次對話用 1-5 次），1,000 次/月免費額度足夠大多數使用者；成本不是主要考量，**「使用者怎麼拿到 key」與「結果是否含可直接餵 LLM 的內容」才是**。
- Anthropic 內建 web_search 最省事（不用接任何外部服務），但綁死 Claude，且對非 Claude 供應商無效；也與「使用者自帶 key 且可選供應商」的方向衝突。Berth 本來就有 Prowlarr / TMDB 等專用資料源，通用網搜是補充角色。
- SearXNG 對自架族群友善，但要求使用者多跑一個容器並改 `settings.yml`；結果品質受上游引擎封鎖影響（二手經驗，官方文件只證實有 suspend 機制）。

### 3.3 建議

- 做成可插拔的 `web_search` 工具，後端用設定選：**預設 Tavily**（免費 1,000/月、免卡、search + extract 同一個 key），次選 Brave（需卡）與 SearXNG（使用者填自己的 URL，要求 `formats` 含 `json`）；供應商為 Claude 時可額外提供 Anthropic 內建選項（選了就不走外部 key）。
- 不把 DuckDuckGo 非官方爬取列為預設或內建選項（會被限流，且屬爬取）；若要提供，標示「不保證穩定」。
- 抓內文用 Tavily extract 或 Jina Reader（`r.jina.ai`，免 key）當 `fetch_url` 工具的後端；使用者提供的任何 URL 都要做 SSRF 防護（拒絕私有 IP 與 localhost），因為 Berth 跑在 NAS 內網。
- 搜尋結果當作不受信任的資料，在 system prompt 與工具回傳格式中標明，避免網頁內容的 prompt injection 觸發改狀態命令（改狀態本來就要確認卡，這是第二道防線）。

---

## 4. 推薦與作品資料來源

### 4.1 TMDB

來源為 [TMDB 開發者文件](https://developer.themoviedb.org)，Berth 已有 TMDB adapter，故只列新增能力。

- Trending：`GET /3/trending/all/{time_window}`，`time_window` 為 `day` 或 `week`；有 `language` 參數；回應含 `page`、`total_pages`、`total_results`，是否能傳 `page` 該頁規格沒定義，**未確認**。來源：[trending-all](https://developer.themoviedb.org/reference/trending-all)。
- Rate limit：約每秒 40 requests（大約值，可能變動），必須處理 429。來源：[rate-limiting](https://developer.themoviedb.org/docs/rate-limiting)。
- Collections（電影系列）：`GET /3/collection/{collection_id}`，回應含 `parts` 陣列，每項是一部電影（含 `release_date`、`id`、`name`）。來源：[collection-details](https://developer.themoviedb.org/reference/collection-details)。電影詳情裡的 `belongs_to_collection` 欄位指到 collection id：該欄位的存在**依我對 TMDB 的了解**，未在本次讀的頁面核對。
- 季與集：`GET /3/tv/{series_id}/season/{season_number}`（[tv-season-details](https://developer.themoviedb.org/reference/tv-season-details)）、單集（[tv-episode-details](https://developer.themoviedb.org/reference/tv-episode-details)）；皆支援 `append_to_response`。另有 **Episode Groups**（`type` 1 原播出日、2 Absolute、3 DVD、4 Digital、5 Story arc、6 Production、7 TV；[tv-episode-group-details](https://developer.themoviedb.org/reference/tv-episode-group-details)）：這對動漫「絕對集數對應季集」特別有用，Absolute 組可把 S2E01 對到第 26 集。
- Recommendations：`tv-series-recommendations` 頁存在（[連結](https://developer.themoviedb.org/reference/tv-series-recommendations)）；電影版 recommendations 與 `discover/movie`、`discover/tv` 的頁面本次未逐頁開，路徑依 TMDB 命名慣例但**未驗證**。
- 授權／署名：串流資訊（watch providers）資料來自 JustWatch，使用時必須署名，否則會被撤銷存取（[tv-season-watch-providers](https://developer.themoviedb.org/reference/tv-season-watch-providers)）。
- 認證：文件頁範例使用 `Authorization: Bearer`。實際打 API 需要 key，我這次沒有 key，TMDB 端點行為未實打。

### 4.2 動漫資料源與「Re:Zero 全系列」實測

我實際對 Re:Zero（AniList id 21355、Bangumi subject 140001）打了 API（2026-10-26）。

| 來源 | 認證 | 速率 | 關聯作品（relations） | 本次實測 |
|---|---|---|---|---|
| AniList GraphQL `https://graphql.anilist.co` | 公開查詢免 key | 文件寫 90 req/min，**目前降級為 30 req/min**；回應 header `X-RateLimit-Limit: 30` 實測符合；超限 1 分鐘 timeout（[rate limiting](https://docs.anilist.co/guide/rate-limiting)；該頁我的 WebFetch 回 403，內容取自搜尋摘要） | `Media.relations.edges{ relationType node{...} }`，`relationType` 含 PREQUEL / SEQUEL / SIDE_STORY / SPIN_OFF / ADAPTATION / CHARACTER / ALTERNATIVE 等 | 有效 |
| Bangumi `https://api.bgm.tv` | 公開讀取免 key，需帶識別 User-Agent | 文件未查 | `GET /v0/subjects/{id}/subjects` 回關聯條目，含 `relation` 字串與 `type`（2 = 動畫） | 有效，但雜訊多 |
| MyAnimeList 官方 API v2 | 需 client id | 未查 | 依我所知有 `related_anime`，**未驗證**（官方文件網址 404，未找到可讀的一手頁） | 未驗證 |
| Jikan（MAL 非官方 REST） | 免 key | 二手：約 3 req/s、60 req/min，快取 24 小時 | 依其文件有 `/anime/{id}/relations`（未驗證） | 我的環境連線失敗（curl exit 35），未驗證；Jikan 靠爬取 MAL，官方站未列版本與限額（頁面內容抓不到） |

**AniList 實測結果**（Re:Zero S1，過濾 `type=ANIME` 後）：

```
SPIN_OFF   21780  TV_SHORT  Re:Zero Break Time (2016)
SPIN_OFF   21891  TV_SHORT  Re:Petit (2016)
SIDE_STORY 100049 OVA       Re:Zero OVAs (2018)
SEQUEL     108632 TV        Re:Zero 2nd Season (2020)
CHARACTER  104454 / 110178 / 117074(MOVIE) / 166093 / 194447  Isekai Quartet 等客串作品
```

- 一次查詢只給「直接鄰居」。要得到全系列，必須沿 SEQUEL 鏈走圖：2nd Season（108632）的 relations 又給出 PREQUEL（S1）、SEQUEL（`119661`，2nd Season Part 2）、SPIN_OFF（`120700`，Break Time 2nd Season）。走完整條鏈約 N 個節點 = N 次請求；在目前 30 req/min 下仍可負擔，但要加快取與去重。
- 另外，MAL 站首頁顯示 `Re:Zero ... 4th Season` 已存在（2026-10-26 抓到的 MAL 首頁排行榜），表示系列仍在延伸，資料需定期刷新而不是一次建好。
- 劇場版與 OVA 在 AniList 以 `format`（`MOVIE`、`OVA`、`ONA`、`TV_SHORT`）區分，可直接用 `format` 分類。上面 Re:Zero 的 OVA 以 `OVA` 格式出現，我沒有在這次的結果中看到另外標成 `MOVIE` 的 Re:Zero 專屬劇場版（`117074` 的 MOVIE 是 Isekai Quartet 客串電影）；是否仍有遺漏，需對照其他來源。

**Bangumi 實測結果**：`/v0/subjects/140001/subjects` 回 20 筆左右，包含廣播 CD、遊戲、角色歌、聯動（例：`僕の心のヤバイやつ 第2期`）。要過濾 `type == 2`（動畫）才有用，且該端點的關聯詞是中文（"游戏"、"其他"、"联动"…），結構化程度低於 AniList 的 enum。其優勢是繁/簡中文名（`name_cn`：`Re：从零开始的异世界生活`）與集數（`eps: 25`）、對華語使用者的別名匹配比 AniList 好。

**對映問題**：TMDB 的「Re:Zero」是一個 TV series（季 = TMDB season），AniList / Bangumi 是「一季一個條目」。兩邊需要映射表（AniList / Bangumi id ↔ TMDB id + season）。Berth 現有的 `docs/research/anime-episode-source.md` 可能已有相關結論，本次未讀。

### 4.3 建議

- 「系列全貌」用 **AniList 做關聯圖遍歷**（免 key、有結構化 `relationType` 與 `format`），沿 `PREQUEL` / `SEQUEL` / `SIDE_STORY` / `SPIN_OFF` / `ALTERNATIVE` 走，`CHARACTER`（客串）預設不納入；作為 agent 的工具 `get_franchise(anilist_id)`，結果快取到本地（TTL 數天），並用單一 token bucket 把請求控制在 ≤30/min。
- Bangumi 作為中文標題與別名的補充來源（`name_cn`），不當關聯主源（雜訊高、關聯詞是中文字串）。
- 電影系列用 TMDB `collection`；季集結構與絕對集數用 TMDB `season` + `episode_groups`；趨勢與「類似作品」用 TMDB `trending` / `recommendations`（`discover` 的細節先用最小測試驗證）。
- MAL / Jikan 先不納入：官方 API 要 client id 且我找不到可讀的一手文件，Jikan 是靠爬取的非官方服務且我這邊連不上；AniList + Bangumi 已能回答需求。
- 對映 AniList ↔ TMDB 沒有現成權威來源：由 agent 做「候選比對 + 使用者確認卡」，與背景「綁定作品」任務共用同一個流程。

---

## 5. MCP 客戶端

### 5.1 現況（查證 2026-10-26）

- 套件 `mcp` **2.3.0**（2026-10-02，MIT，Python >=3.10）；v1 系列仍並行發佈（context7 列出 v1.12.4、v1.26.0、v1.28.0、v1.30.0 與 v2.0.0、v2.3.0）。`claude-agent-sdk` 依賴 `mcp<3.0.0,>=1.23.0`，兩者可共存。
- v2 把客戶端整合成一個 `Client` 物件：傳入 URL（Streamable HTTP）、`StdioServerParameters`（stdio 子行程）、其他 transport（如 `sse_client`），或測試用的 server 物件（in-memory）；`async with` 進入時完成連線與協定版本協商，之後可讀 `client.server_capabilities`。`ClientSession` 仍在底層（`client.session`）。來源：[v2 what's new](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/whats-new.md)。
- Streamable HTTP：`streamablehttp_client` 已移除，改為 `streamable_http_client(url, *, http_client=None, ...)`，回傳 2-tuple `(read_stream, write_stream)`；headers / auth / timeout 全部設在你傳入的 **`httpx2.AsyncClient`** 上；`httpx2.AsyncClient()` 預設 timeout 僅 5 秒，對長連線 GET stream 太短，需自設如 `httpx2.Timeout(30, read=300)`。來源：[migration.md](https://github.com/modelcontextprotocol/python-sdk/blob/v2.3.0/docs/migration.md)。
- 列表分頁：`session.list_tools(params=PaginatedRequestParams(cursor=...))`。
- 另一條路：Anthropic API 的 **MCP connector**（`mcp_servers` + `mcp_toolset`，beta `mcp-client-2025-11-20`）由 Anthropic 伺服器代為連 MCP server；那台 server 必須是雲端可達的公開 URL，內網 NAS 的服務打不到，且只對 Claude 有效（Claude API skill）。

### 5.2 在單一程序掛使用者自訂 MCP server 的風險（部分為推論）

- **任意程式執行**：stdio transport 等於讓使用者設定「要在 Berth 容器內執行的命令」。這跟 Berth 的權限（掛載了媒體庫與硬鏈接目標、qBittorrent 憑證、API key）同級。容器內也可能沒有 `npx` / `uvx`（映像要自備）。
- **供應鏈與工具投毒**：第三方 server 的 tool description 與回傳內容會進入模型上下文，可含 prompt injection；一旦與 Berth 的「改狀態」命令同在一個 agent 的工具表，注入可能誘導呼叫它們。
- **憑證外洩面**：子行程會繼承環境變數（含 `ANTHROPIC_API_KEY`、TMDB key），需明確傳最小 `env`。
- **穩定性**：stdio 子行程崩潰、卡死、輸出洪水；Streamable HTTP 長連線、重連（SDK 會用 `Last-Event-ID` 自動重連）；需要逾時、並行上限、輸出大小上限。單一程序內，一個壞的 MCP server 若阻塞事件迴圈（同步程式碼）會拖垮 FastAPI。
- **SSRF**：使用者填的 URL 若指到內網位址，Berth 會替他發請求。
- **版本**：`mcp` v1 → v2 有 breaking changes（上面 transport 與 `httpx2`），自訂 MCP server 生態多半還在 v1 協定，相容性未驗證。
- **Prompt cache**：MCP 工具清單若動態變動，會使 `tools` 前綴改變而破壞快取，也違反 thinking 的 append-only 約束。工具清單應在對話開始時固定。

### 5.3 建議

- **M-AI 第一版不做 MCP 客戶端。** 內建工具先用領域命令；等「命令登錄表」（專案指令檔提到的 M5 設計）穩定，再把它同時暴露給 agent 與（日後）MCP。
- 若之後要做：只支援 Streamable HTTP（遠端 server），**預設關閉**，需管理員在設定中明確新增；不開放 stdio；所有 MCP 工具預設標為「需確認」，永不與寫入類命令共享自動核准；有逾時、輸出大小上限、工具清單於對話內固定；URL 做 SSRF 檢查。
- 要把 Berth 自己變成 MCP server（給 Claude Desktop 等用）是另一個題目，本次未研究。

---

## 6. Discord 互動

通道選擇（webhook / bot DM / gateway / Interactions Endpoint）已在 [discord-notifications.md](./discord-notifications.md) 查過：結論是收私訊與按鈕在沒有公開網址時只能走 gateway，`INTERACTION_CREATE` 不需 privileged intent，收 DM 需非 privileged 的 `DIRECT_MESSAGES` intent。本節補充新查到的部分。

### 6.1 新增事實

- Privileged intents 只有 `GUILD_PRESENCES`、`GUILD_MEMBERS`、`MESSAGE_CONTENT`。**沒有 `MESSAGE_CONTENT` 時，下列內容仍可取得**：app 自己送的訊息、**與 app 的 DM 內容**、提到（@mention）app 的訊息、對其使用 message context menu 的訊息。所以「收私訊給 AI 對話」**不需要**開 `MESSAGE_CONTENT`；在伺服器頻道裡用 @bot 也不需要。100 個以上 guild 的 app 必須驗證，privileged intents 需審核；使用者超過 10,000 要做 privileged intent access review。來源：[Gateway](https://docs.discord.com/developers/events/gateway)（舊網址 `discord.com/developers/docs/...` 301 轉至此）。
- 長度：訊息 `content` 上限 **2,000** 字元；每則訊息最多 10 個 embed；embed 的 title 256、description 4,096、fields 最多 25 個、field name 256、field value 1,024、footer text 2,048、author name 256；**所有 embed 的上述文字合計上限 6,000 字元**，超過回 400。來源：[Message Resource](https://docs.discord.com/developers/resources/message)。
- Components V2（`IS_COMPONENTS_V2`，`1 << 15`）：一旦設定無法移除；訊息只能有 `components`，送 `content`、`embeds`、`sticker_ids`、`poll` 會 400。V2 的 component 數量與字元上限：該頁沒寫（"40 components / 4000 chars" 這類數字我沒在來源看到，不採用），要看 Components Reference。
- 按鈕：一個 Action Row 最多 5 個按鈕，`label` 80 字元、`custom_id` 1-100 字元（取自 discord-notifications.md 第 6 節，引自 Components Reference）。
- `discord.py` 2.7.1（2026-03-03，MIT，Python >=3.8）：依賴 `aiohttp<4,>=3.7.4`，Python 3.13 另加 `audioop-lts`。支援 View / Button（含 persistent view、`on_timeout` 停用按鈕）以及 Components V2 的 `LayoutView` / `Container` / `Section` / `TextDisplay`（context7 取得的官方 repo 範例）。`discord.Intents.default()` 不含 message_content，需自行 `intents.message_content = True`，DM 場景用不到。
- 串流回覆：頻道訊息編輯的速率限制與對 LLM 串流的適配（編輯頻率）：**本次未查**；較保守的做法是等回答完整後一次送出，長回答切成多則 ≤2,000 字元。

### 6.2 建議

- 對話型 Discord 頻道用 **`discord.py`**（gateway client 跑在 Berth 同一個 asyncio loop 的背景 task；新增 `aiohttp` 依賴），不自己手刻 gateway（heartbeat / resume / 重連 / rate limit 都已被實作）。純通知保持 REST，兩者互不依賴。
- Intents：`default()` 之外開 `dm_messages`（含在 default 內，需確認）；**不要申請 `MESSAGE_CONTENT`**，限定私訊與 @mention，避免日後審核麻煩。
- 確認卡：用 Button（`custom_id` 帶一個 server 端產生的一次性 token，不放資料），按下後在 server 驗證「按的人是否為綁定的 Discord 使用者」與「token 是否過期/已用」再執行命令，並編輯原訊息停用按鈕。預設不用 Components V2（保留 `content` + `embeds` 較簡單，且訊息可混用文字）；之後需要版面時再評估。
- 輸出切分：每則 `content` ≤2,000 字元（留邊界，例如 1,900），確認卡的摘要放 embed description（≤4,096），並確保所有 embed 文字合計 <6,000。
- 帳號綁定：沿用 discord-notifications.md 的作法（使用者先私訊 bot，以 `author.id` 綁定），AI 對話與通知共用同一個綁定。

---

## 總結：待驗證清單（動工前做最小測試）

1. `respx` 能否 mock `httpx2`（決定 `anthropic` 與 `mcp` 的測試方式）。
2. 在 manual tool loop 下，頂層 `cache_control` 的 `cache_read_input_tokens` 是否如預期 >0，並驗證 append-only 對話在 Sonnet 5.5 / Haiku 5.5 不觸發 thinking 400。
3. Haiku 5.5 在「猜集數 / 綁定作品」的 structured output 準確率與 `effort` 取捨（以 `berth bench` 的 fixture 當評測集）。
4. TMDB `discover` / 電影 `recommendations` / `belongs_to_collection` 實打確認（需要 key）。
5. AniList 沿 SEQUEL 鏈遍歷全系列的請求數，以及劇場版是否完整出現。
6. Jikan、MAL 官方 API：本次未驗證，若日後需要要重查。
7. 非 Claude 供應商（OpenAI、Gemini、OpenRouter、Ollama）的 cache 命中欄位映射：本次只查到 LiteLLM / OpenAI 的轉述，未逐家查一手文件。
