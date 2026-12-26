---
status: todo
phase: 11
feature: 背景 AI
needs: [327]
---
# AI 任務地基：先只接審核中的 Plan

現在：規則沒把握的入庫計劃全部停在審核頁等你。做完：背景 AI 能接手其中一種，通過程式檢查才套用，不通過就連同理由交給你；這張先不開放，設定頁看不到。後面每一種 AI 任務都建在它上面。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

tracer bullet：一種任務型別從頭到尾跑通（規則層停在審核 → 開任務 → 模型決定 → 程式驗證 → 執行器套用或交給人），後面每一種型別只是換資料包、schema 與套用的命令。

## Approach

1. **設計先行**（`codebase-design`）：`ai_tasks` 的欄位（型別、對象、狀態、結論、理由、快取鍵、嘗試次數）、`ai_worker` 與任務型別的介面（組資料包、schema、驗證、套用各是哪一層）、決定點開關存在哪（`SettingsGroup`）、AI 的 `actor`。背景 AI 沒有「替誰跑」的那個人（2026-11-15 計劃審查，使用者同意）：`ai_runs` 的 `conversation_id`、`user_id` 與 `proposals.user_id` 改成可以是空的（migration），背景任務提出的 Proposal 任何管理員都能確認；`Actor.ai` 現在一定要帶人、`services/proposals.py` 會拒絕沒有使用者的 actor，兩處跟著改；`AiRunKind` 加一種，用量頁認得它。背景 AI 算系統層（2026-11-15，使用者同意）：能做什麼由 `needs_person`（不可逆的一律要人確認）和各決定點的開關限制，不照任何人的角色。這會改掉 `GLOSSARY.md`〈Actor〉與 plan §2 的 `events.actor`、§6〈命令執行器〉現在寫的「`ai:<user id>`：AI 替那個人做，角色與碰得到的範圍照那個人」；開工時先把這幾處的草稿給使用者看，確認後同一 commit 改（`AGENTS.md`〈使用者確認〉）。這個介面要讓第 06 張的第二段網搜與第 08–10 張的新型別不必改地基。結論寫進這張票的〈Evidence〉 與模組 docstring。
2. **任務型別「審核中的 Plan」**：規則層停在 review 的 Plan，理由為 `low_confidence`、`medium_not_allowed`、`air_date_conflict`、`runtime_conflict`（程式檢查擋下的兩種，spec 合併進這一型；`target_exists` 要取代既有檔時照 C1 表留給人）。其餘理由要不要接，查定後寫進這張票的〈Notes〉。spec〈第一批任務型別〉只列 low 加兩種程式檢查，沒提 `medium_not_allowed`；這張定案後同一 commit 寫回 spec（2026-11-12 M5.6 回顧）。模型改寫 Plan 的季集與分類後核准，或交給人。
3. **資料包**：plan §4.5 的內容，包括片長（`FileEntry.duration_s`、大小、TMDB `runtime`；片長偏離同組的不壓進樣本）。快取鍵 `torrent hash + 解析器版本 + prompt 版本`。
4. **只做第一段**（不給工具）：固定 schema 的輸出，理由為 `ReasonCode` 加一欄自由文字；schema 留一種「資料不夠」的結論，這張先當成交給人。
5. **驗證**：集在 TMDB 存在、不撞目標路徑、季集範圍、副檔名與分類一致、播出日、片長；不通過的不套用、交給人並附理由。播出日與片長現在只在規劃時跑（`services/plan.py` 的 `_program_checks`），改寫（`edit_items`）與核准（`approve_plan`）都不重跑：驗證在套用前自己呼叫 `parser.airing.check_airing` 與 `parser.runtime.check_runtime`（2026-11-15 計劃審查，使用者同意）。
6. **防護**：每次呼叫 2048 output、每輪 4 次模型呼叫、100K / 8K token、並發 2、同一對象 24 小時最多 2 次、「交給人」的結論也快取、沿用 M5 的 provider 斷路器。用量記進 `ai_runs` / `ai_calls`。
7. **開關**：決定點開關預設「人」；這張**不放上設定頁**（第 06 張評估達標後才放）。AI 關著或開關在人時行為與現在一致。
8. 交給人的照舊進審核頁與「等你處理」。
9. 文件：plan §2（新表、`events.actor`）、§3.2（新迴圈）、§4.5、§6〈命令執行器〉；`GLOSSARY.md`（新名詞、〈Actor〉）。

## Done when

- [ ] 假模型下：一份 low 的 Plan 開任務、模型給出改寫、驗證通過、經執行器核准入庫，事件的 actor 認得出是 AI（整合測試）
- [ ] 模型的改寫沒通過驗證時不套用，Plan 留在審核並附理由（整合測試）
- [ ] 防護各有一條測試：超過上限停下並交給人、24 小時第三次不開、「交給人」的結論不重複付費
- [ ] AI 關著、或開關在人時，審核的行為與改動前一致（整合測試）
- [ ] 全部檢查、pytest 綠；`berth bench` 數字不變（沒動 `parser/` 也貼一次）

## References

- spec〈範圍〉〈決定點的開關〉〈AI 任務與 `ai_worker`〉〈驗證〉、〈共同規則〉；plan §4.5、§2.6、§3.2〈所有迴圈〉、§6〈命令執行器〉；brief §6.10、§14；ADR 0008、ADR 0016；`docs/research/m5-ai-direction-2026-10-27.md` C1、C3；`services/commands.py`、`services/executor.py` 的模組 docstring

## Notes

- 舊編號：M6 票 05（`.scratch/m6/issues/05-ai-task-foundation.md`）
- 舊票的 Blocked by：04

## Evidence
