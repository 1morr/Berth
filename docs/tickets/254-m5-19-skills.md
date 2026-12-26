---
status: done
phase: 7
feature: AI 助理
needs: [246]
---
# skills

情境的工作流程（系列整理、新番推薦、為什麼沒入庫、補缺集）寫在 system prompt 裡太長，而且每一輪都要付費。漸進揭露的做法是：system prompt 只放名稱與一句描述，需要時用唯讀工具載入全文。實測裡兩種接口都會主動載入。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

情境的工作流程（系列整理、新番推薦、為什麼沒入庫、補缺集）寫在 system prompt 裡太長，而且每一輪都要付費。漸進揭露的做法是：system prompt 只放名稱與一句描述，需要時用唯讀工具載入全文。實測裡兩種接口都會主動載入。

## Approach

1. skills 是 repo 裡的 markdown 檔：開頭寫名稱與描述，內文是流程。只能是指令，不能變成執行入口。
2. 唯讀工具 `load_skill(name)`；instructions 列出名稱與描述。
3. 第一批：
   - `series-mapping`：含 Fribb offset 重疊的處理，見票 16 第 4 點。
   - `new-season-picks`：評分附人數，樣本少的要標。
   - `why-not-imported`：用票 10 的命令。
   - `missing-episodes`：情境 4。
4. 格式檢查：名稱唯一、描述不空，用測試守。

## Done when

- [x] skill 檔的格式有閘門（雙向變異驗證）
- [x] `/skills` 列得出來；`load_skill` 回全文（測試）
- [x] 全部檢查與 pytest 綠；progress.md 已更新

## References

- plan §11.6〈分段〉第 7 段；`docs/research/m5-ai-direction-2026-10-27.md` C2〈claw 類專案能抄的〉的 skills 那一條；`scripts/experiments/m5_agent_chat.py` 的 `SKILLS` 與 `load_skill`；`docs/research/m5-prototype-2026-10-27.md` 的 S1 / S2 / S4 逐字稿（模型怎麼用 skill）

## Evidence

舊流程在 `356f6668`（2026-10-27）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-27 實作：`/skills` 那一半只做到 `skills.list_skills` 命令與測試，斜線指令本身在票 18（交接在那張的 Comments）。
- 2026-10-27 code-review 未處理：Spec 軸指出 all-or-nothing 的過濾讓一般使用者在 `media.read_media` 開放之前拿不到 `missing-episodes`（他能送單）；`PENDING` 守不到「該給一般使用者的有沒有給到」，等票 14 決定 `media.read_media` 的 `audience`（記在票 14）。

## 舊流程的資料

- 舊編號：M5 票 19（`.scratch/m5/issues/19-skills.md`）
- 舊票的 Blocked by：11

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-27 | M5 19 skills | `berth/skills/<name>/SKILL.md` 四份（`why-not-imported`、`missing-episodes`、`series-mapping`、`new-season-picks`，英文、寫給模型），格式照 Agent Skills 規格的 `name` / `description`，Berth 多一格 `tools`；`services/skills.py`：解析與格式閘門（其他鍵、附檔、名字不等於資料夾、描述空或超過 1024、內文沒叫到宣告的工具都拒絕；點開頭的檔案不看）、`catalog`、`skills_for(role)`，命令 `skills.list_skills`（給票 18 的 `/skills`）與 `skills.load_skill`（側面板工具，拒絕 `skill_missing`），都是讀取、`audience=user`。instructions 只列這個人用得上的名稱與描述。工具清單從 `services/agent.py` 拆到 `services/agent_tools.py`（skills 也要讀，放 agent 會互相 import），`skills.load_skill` 進 `TOOLS`。pyyaml 從 dev 改成直接的執行期依賴（本來就經 `uvicorn[standard]` 裝著）。測試：`test_skills.py` 38 條（壞格式 15 種各紅、無關格式 5 種不紅、資料夾、repo 的四份、`PENDING` ratchet 與模組名防呆、角色與載入），`test_agent_skills.py` 4 條（instructions 只有清單、載入回全文並記帳、不給的被拒、一般使用者）；對真檔手動變異過一次（清空描述紅、改排版綠）。code-review 兩軸：拿掉沒人用的參數與跑不到的重名檢查、忽略 `.DS_Store`、BOM 與結尾空白；Route 改從 `media.read_media` 拿（`routes.list_routes` 只給管理員，一般使用者永遠拿不到補缺集）、送單的 `source` 不寫死形狀（票 13 決定）、why-not-imported 補上一般使用者看不到 Issue 與 RSS。CONTEXT（Skill）、plan §6、CHANGELOG 同步；票 13、14、16、18 的 Comments 記了交接。驗證：pre-commit 全過、`pytest -m "not e2e"` 4792 passed / 1 skipped / 1 xfailed | 12、13、14、16、18、20 任一張（新 session） |

### 這張票的決定與偏差

- 2026-10-27 M5 19：**skill 檔照 Agent Skills 規格**（agentskills.io/specification：一份一個資料夾、`SKILL.md`、`name` 等於資料夾名、`description` ≤ 1024），而不是 prototype 的 Python dict；規格允許的 `allowed-tools`、`scripts/` 與附檔都拒絕（只能是指令）。Berth 多一格 `tools`。
- 2026-10-27 M5 19：**`tools` 全在這個人的側面板工具裡，skill 才列、才給載**（票面沒寫）：第一批只有 `why-not-imported` 現在用得上，另外三份等票 13 / 14 / 16 的工具，上線那天自己出現；還在等的釘在 `tests/unit/test_skills.py` 的 `PENDING`。票 16 的命令名先用 `anilist.*`、`fribb.*`、`bgm.*`（`bangumi` 已經是 Mikan 的模組）。
- 2026-10-27 M5 19：**`/skills` 只做到命令 `skills.list_skills`**（驗收第 2 條）：斜線指令登錄表在票 18（被 12 擋），交接記在那張的 Comments。
- 2026-10-27 M5 19：**Fribb offset 重疊寫進 `series-mapping`**（票 16 第 4 點的「skill 或程式檢查二選一」這張先做 skill 那一邊：offset + 1 是第一集、範圍首尾相接、重疊或有縫時用集數串起並對 TMDB 的總集數）；程式檢查要不要做仍由票 16 決定。
- 2026-10-27 M5 19：**why-not-imported 不要 `jobs.*`**：`why_not.explain` 已經帶著蓋到那幾集的 Job 與最後幾筆事件，而 `jobs.*` 只給管理員，要了它們一般使用者就拿不到這份最主要的流程。
