---
status: done
phase: 7
feature: AI 助理
needs: [256]
---
# 費用估算改用 genai-prices（依網址與模型名查價）

使用者 2026-10-27 決定（協調者代問）：價目改用 Pydantic 維護的 `genai-prices`。它已經是 pydantic-ai 的相依（uv.lock 0.1.13），先依 **base URL** 認出服務商、再查模型名，所以「Anthropic 接口 + DeepSeek 端點」會套 DeepSeek 的價，而現在的手寫表只看模型名。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

使用者 2026-10-27 決定（協調者代問）：價目改用 Pydantic 維護的 `genai-prices`。它已經是 pydantic-ai 的相依（uv.lock 0.1.13），先依 **base URL** 認出服務商、再查模型名，所以「Anthropic 接口 + DeepSeek 端點」會套 DeepSeek 的價，而現在的手寫表只看模型名。

協調者在 0.1.13 實測（`calc_price`）：
- `provider_api_url=https://api.deepseek.com/anthropic`、`model_ref=deepseek-flash`、不指定 provider → 認成 `deepseek / deepseek-flash`，100 萬 input + 100 萬 output = $0.75。
- 指定 `provider_id=anthropic` 時同一組查不到（`LookupError`）：**不能把接口種類當 provider_id 傳**，要讓網址決定。
- `anthropic` + `https://api.anthropic.com` + `claude-sonnet-5-5` 查得到。

這推翻 plan §8「不用 `genai_prices` 補位」與 brief §20.24「不認得的模型要有自己的價目表」的寫法：改成 genai-prices 為主、Berth 的表只補它認不得的模型。

## Approach

1. **相依**：`genai-prices` 直接列進 `pyproject.toml`（現在是間接相依），版本與 uv.lock 一致；確認與 pydantic-ai 要求的範圍相容。
2. **查價**：`adapters/ai/prices.py` 改成先問 genai-prices（帶 base URL 與模型名，照 pydantic-ai 的 `iter_provider_references` 由具體到一般），查不到再看 Berth 自己的補位表，再查不到是 `None`（費用 NULL、畫面「未知」，不當 0）。四個價（輸入、輸出、快取讀、快取寫）照 genai-prices 的 `calc_price` 結果算，不自己乘。
3. **不在執行時連網更新價目**：genai-prices 的自動更新（從 GitHub 抓新資料）關掉，價目跟著套件版本走；寫一條測試證明查價不發任何網路請求。
4. **來源標示**：原本的「查證日期」改成「價目來源：genai-prices <版本>」或「Berth 補位表（查證日期）」，用量頁與設定頁照這個顯示（票 21 的頁尾說明一起改）。
5. **既有的 `ai_calls.cost_usd` 不回填**：只影響之後的呼叫；progress.md 記一行。
6. 文件：plan §8、§11.6、brief §20.24 改寫並附來源（genai-prices 的 GitHub 與版本）；progress.md「偏差與決定」記這次推翻；CHANGELOG。

## Done when

- [x] DeepSeek 的 Anthropic 相容端點 + `deepseek-flash` 算得出費用，與 genai-prices 的結果一致（測試，不打網路）
- [x] Anthropic 官方、OpenAI 官方各一個模型算得出費用；genai-prices 與補位表都不認得的模型是 `None`，畫面「未知」（測試）
- [x] 查價過程不發網路請求（測試）
- [x] 用量頁與 AI 設定頁的價目來源說明正確（vitest；playwright 實跑附截圖）
- [x] 全部檢查、pytest、vitest 綠；`pnpm -C web gen:api` 無 diff；plan、brief、CHANGELOG、progress.md 已更新

## References

- plan §8 的 `adapters/ai/prices.py` 那一條、§2 的 `ai_calls` / `ai_runs`、§11.6〈已定〉的價目那一條；brief §6.10、§20.24（`ModelResponse.cost()` 那一條）；`berth/adapters/ai/prices.py`、`berth/services/ai.py` 的 `price_of` 呼叫端；票 09、17、21 的 Comments（價目只看模型名、非官方端點網搜費用）；pydantic-ai 的 `_genai_prices.py`（`iter_provider_references`、`fill_response_cost`）

## Evidence

舊流程在 `fa50cd55`（2026-10-28）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-28 實作（session 紀錄在 progress.md）。使用者選了 `ai_calls` 加 `base_url` 一欄（migration `a9c3e5f1b742`），用量頁依「端點 + 模型」列價。
- code-review 已修：網址認得而那一家沒有這個模型時不退回接口種類（DeepSeek 端點上的 `claude-*` 原本會套 Anthropic 的價）；候選順序只寫一份（`_genai_provider`）；`PriceSource.provider` 改名 `vendor`（`CONTEXT.md` 的 provider 專指 metadata provider）；`provider` 參數拿掉沒人用的 `| None`；用量頁同一組端點與模型的去重改成確定的；不連網測試清掉快取（連第一次載入也算）並涵蓋 `known_models`。
- code-review 未處理（判斷題，留著）：
  - `PriceSource` 不適用的欄位有的是空字串（`version`、`vendor`）、有的是 `None`（`verified`），前端要 `?? ''`。要整齊可以改成依 `table` 分的兩種型別。
  - `ModelPrice` 與 `FallbackPrice` 重複四個價欄位；`(base_url, provider)` 在 `call_row`、`services/ai`、`services/usage` 三處各自先算 `effective_base_url` 再傳。
  - 設定頁從 `web/src/usage/prices.ts` 拿價目來源的說法、用的是 `usage.prices.source.*` 的 i18n key；之後若有第三處用，搬到共用的地方。
  - 票 21b 之前的舊列（`base_url` 是 `NULL`）照接口種類查現在的價，可能與它當時記下的已知費用不一致（progress.md 偏差已記）。

## 舊流程的資料

- 舊編號：M5 票 21b（`.scratch/m5/issues/21b-genai-prices.md`）
- 舊票的 Blocked by：21

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-28 | M5 21b 費用估算改用 genai-prices | **相依** `genai-prices>=0.1.13` 直接列進 pyproject（鎖檔仍是 0.1.13，與 pydantic-ai-slim 的要求一致）。**adapter** `adapters/ai/prices.py` 改寫：`_genai_provider` 先用 base URL 認服務商、認不得才用接口種類，網址認得而那一家沒有這個模型就是查不到；查不到看補位表 `FALLBACK`（0.1.13 已認得票 09 表上全部模型，所以是空的）、再查不到 `None`。費用走 genai-prices 的 `calc`、帶回應的時間（DeepSeek 分尖峰離峰）；畫面上的四個價是 calc 對 1,000 token 的結果放大（不碰分級門檻）。用套件內附的資料自建 `DataSnapshot`，不用會被 `UpdatePrices` 換掉的全域 snapshot；測試擋掉 socket 並清掉快取證明不連網、換上一份空的自動更新 snapshot 照樣查得到。`PriceSource`（`table`、`version`、`vendor`、`verified`）。**記帳** `call_row` 改收 `AiEndpoint`；`ai_calls.base_url`（migration `a9c3e5f1b742`，使用者選的）記實際打的端點（`adapters.ai.effective_base_url`）。**service / API** AI 設定每個接口各自的價與 `known_models`；用量頁依「端點 + 模型」列現在的價（`base_url` 是 `NULL` 的舊列照接口種類查）。**web** 兩頁的「查證日期」換成價目來源（`usage/prices.ts`），用量頁多兩行說明查價順序與分時段；改了 base URL 沒存也不猜價。playwright 對 `agent` 情境實跑：AI 設定改成 DeepSeek 的 Anthropic 相容端點 + `deepseek-flash`，價目 $0.15 / $0.6、來源「genai-prices 0.1.13（Deepseek）」；問一次之後用量頁列出 `api.deepseek.com/anthropic · deepseek-flash` 與來源。code-review（Spec / Standards）已修：網址認得時不退回接口種類、候選順序只寫一份、`provider` 欄改名 `vendor`（名詞表）、用量頁去重改成確定的、不連網測試清快取並涵蓋 `known_models`；未修的記在票的 Comments。pytest、vitest、全部檢查綠，`gen:api` 無 diff | 下一張票 |

### 這張票的決定與偏差

- 2026-10-28 M5 21b：**價目改用 genai-prices，依 base URL 與模型名查**（使用者 2026-10-27 決定，推翻票 09 的「不用 `genai_prices` 補位」與票 21 的「價目維持只看模型名」）：Anthropic 接口打 DeepSeek 的相容端點照 DeepSeek 的價；Berth 的補位表只補它認不得的模型（0.1.13 全認得，現在是空的）。不在執行時連網更新，價目跟著套件版本走。plan §8、§11.6、brief §20.24 已改。
- 2026-10-28 M5 21b：**既有的 `ai_calls.cost_usd` 不回填**：只影響之後的呼叫。票 21b 之前的列 `base_url` 是 `NULL`，用量頁照接口種類查它們現在的價，所以舊的 `deepseek-flash`（走 Anthropic 接口）在價目區寫「未知」，而它當時記下的費用是舊表算的已知值。
- 2026-10-28 M5 21b：**`ai_calls` 多一欄 `base_url`**（票面沒說，使用者選）：查價要網址，用量頁才列得出「端點 + 模型」各自的價。
- 2026-10-28 M5 21b：**網址認得而那一家沒有這個模型就是查不到，不退回接口種類**（code-review 提出）：pydantic-ai 遇到 `LookupError` 一律退回，但 DeepSeek 的相容端點也收 `claude-*` 的名字、收的是 DeepSeek 的錢，套 Anthropic 的價比「未知」更糟。網址認不得（自架閘道）時仍照接口種類，所以閘道上與原廠同名的模型照原廠價估（用量頁說明）。
- 2026-10-28 M5 21b：**畫面上的價是現在這個時段的**：genai-prices 的價隨時間變（DeepSeek 尖峰是離峰的兩倍），記帳照回應的時間算，設定頁與用量頁顯示的是現在的價（用量頁說明）。
