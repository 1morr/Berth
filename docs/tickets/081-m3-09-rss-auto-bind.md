---
status: done
phase: 5
feature: RSS 訂閱
needs: [080]
---
# RSS Series 自動綁定

使用者 2026-09-24 拍板：有把握就自動綁定，沒把握的進待綁定清單。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

使用者 2026-09-24 拍板：有把握就自動綁定，沒把握的進待綁定清單。

**候選從哪來**：第一次見到的 RSS Series，用 Mikan 番組頁的中文標題、開播日期、bgm.tv 連結，加上 Feed Item 標題解析出的標題骨幹，去 TMDB 搜。這正是 plan §4.3 說的 `candidates`，目前一直沒有呼叫端去搜（2026-09-24 審查點出的落差）。

**什麼叫有把握**：規則要寫成封閉集合的理由碼，形狀照解析器的 `reasons`。起點是 brief §6.5「標題 + 年份精確命中」：中文或原文標題正規化後相等，**而且**開播日期落在 TMDB 那一季的首播附近。只命中一個候選才算；兩個以上或沒有就留在待綁定，畫面列出候選讓人一鍵選。規則門檻先寫、再用票 07 的 fixture 與 `MyBangumi` 裡的真實作品量一次。

**自動綁定走票 08 的同一個綁定命令**，actor 是 `system`（`bound_by = system`），所以之後改綁、解除綁定都是同一條路。

Route 怎麼選：TMDB 類型推得出電影或劇集，同類型只有一條啟用的 Route 時才自動選；否則留在待綁定並預填作品。

## Done when

- [x] 用 fixture 裡的作品：命中唯一候選的自動綁定並送單，`bound_by = system`，時間線說得出依據（整合測試）
- [x] 同名不同年、兩個候選、沒有候選，三種情況都留在待綁定，理由碼不同（單元測試）
- [x] 待綁定清單列出候選，一鍵選定就走綁定命令（前端測試 + playwright 實跑）
- [x] 同類型有兩條 Route 時不自動綁定
- [x] 規則門檻的量測結果記在 `docs/research/rss-sources.md` 或本票 Comments（自動綁了幾部、錯了幾部）
- [x] lint、type、test 綠燈

## References

- plan §4.3（`candidates`）、§8.3、§11.4；brief §6.4 第 2 點（標題比對）、§6.5、§15（「綁定」）；`docs/research/rss-sources.md`（Mikan 番組頁的欄位）

## Evidence

舊流程在 `0a7eec30`（2026-09-25）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**2026-09-25 實作**（`/implement`）。

- 驗收對照：
  - 第 1 條：`tests/integration/test_rss_auto_bind.py::TestConfident`。Mikan 聚合 feed → 番組頁 4009 → 替身 TMDB → `bound_by = system` → 兩集送單 → 入庫；`created` 事件的 `grounds` 是 `title_equal`、`premiere_near`、`only_route`，而且帶參數。
  - 第 2 條：`tests/unit/test_rss_binding.py`。三種情況的理由碼是 `premiere_far`、`several_candidates`、`no_candidate`，另有一條斷言三者互不相同。
  - 第 3 條：前端 `RssPage.test.tsx`（候選一鍵選定 → Route → 確認 → `PUT binding`）；playwright `web/e2e/rss.spec.ts` 1280 / 390 兩條都綠，390 寬沒有橫向捲動。
  - 第 4 條：`TestPending::test_two_routes_of_that_kind_keep_it_pending_with_the_work_prefilled`，停用的 Route 不算。
  - 第 5 條：`docs/research/rss-sources.md` §2.8。
- **量測**（`scripts/experiments/rss_auto_bind.py`，真的 Mikan 與 TMDB）：`MyBangumi` 的 11 個 RSS Series 裡，**規則有把握的 10 部，錯 0 部**。開播日期差 0–1 天。留在待綁定的 1 部是 Re:Zero 第四季（番組名帶季數，`no_candidate`），應該留。
- **Route 那一步在真實環境一部都綁不上**：試跑環境是 Anime、Movies、TV 三條，Anime 與 TV 都收劇集。照這張票的規則，上面 10 部全部會留在待綁定（`route_ambiguous`），作品已經預填、一鍵選定。這是照票面做的，要不要改規則（例如「作品上次送單用的 Route」或「同一個 Mikan 番組已綁的 Route」）**等使用者拍板**。
- **「一鍵選定」之後仍要按一次確認**：資料夾名在綁定那一刻定死（brief §4.5、shape §3），確認區塊要重述它。
- 規則門檻 14 天是起點，實測差 0–1 天。留寬是為了對岸平台晚開播、Mikan 寫它的日期的那種情況；同名重拍差的是年。

**code-review（Standards / Spec 兩軸）**，已處理：
- 實驗腳本的環境變數改用 `.env.example` 的 `TMDB_API_KEY`（原本多了一個 `BERTH_TMDB_KEY`，09-09 已經合併過一次）。
- 測試裡沒有寫原因的 `# type: ignore` 拿掉。
- 年份預篩搬進 `parser.binding.could_be`，補了電影與跨年的單元測試（先紅再綠）。
- `bind_series` 被拒時收回 `only_route` 那一句，不再把綁上用的依據當成沒綁的理由。
- `PREMIERE_WINDOW` 的註解改指研究檔。
- plan §4.3 寫明 RSS 沒走 `ParseContext.candidates`；brief §15 補上「只在長出來的那一輪認」與「選定後仍要確認」。

未處理（刻意不做或留給後面的票）：
- 名字：後端叫 reasons（`BindReason`、`reasons_json`），時間線與 i18n 叫 grounds（`rss.grounds.*`、`created.grounds`）。兩者不全等：時間線只帶綁上時的依據，所以沒統一。元件檔 `GroundsList.tsx` 匯出 `Grounds`：Windows 上 `grounds.ts` 與 `Grounds.tsx` 會被當成同一個檔。
- 實驗腳本 import `services.rss` 的私有 `_clues`、`_candidates`：量的就是那一條路。公開它們就要在 service 模組加 `@command` 標記，而它們不是命令。
- `SYSTEM = actor_of(None)` 是 services 裡第四份 `system`，既有慣例。
- `_auto_bind` 回 `int | None`（送出幾筆 / 沒綁）。
- 對到第 2 季以後時沒有把季號寫回 `RssSeries.season`：票 13 的範圍（季號與 offset 的改正）。解析器照樣看發佈名。
- 查不到（`lookup_failed`）不重試：理由寫在 brief §15。一個壞掉的番組頁不該每 15 分鐘打一次。
- bgm.tv 連結沒用上：TMDB 不收 bgm 的 id。

## 舊流程的資料

- 舊編號：M3 票 09（`.scratch/m3/issues/09-rss-auto-bind.md`）
- 舊票的 Blocked by：08

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-25 | M3 09 RSS Series 自動綁定 | **新長出的 RSS Series 在那一輪就去認作品**：Mikan 番組頁（`mikan.bangumi_page`：中文名、「放送开始」M/D/YYYY）+ 發佈名標題骨幹搜 TMDB（每詞前 3 筆、年份預篩 `could_be`），讀回快照交給純函式 `parser.binding.judge`——名字正規化後**相等**、開播落在某一季首播 ±14 天、只有一部才有把握；同類型只有一條啟用中 Route 時以 `system` 走同一支 `bind_series`。理由是封閉集合 `domain.BindReasonCode`（11 種，形狀照 `ReasonCode`，`because()` 核對參數、`test_bind_reasons.py` 對兩份語言逐句比對），存在 `rss_series.reasons_json` / `candidates_json`（migration `a9c4e2f7b315`）；自動綁定送出的 Job 的 `created` 事件帶 `grounds`，時間線、`/rss` 綁好的那一列說出依據，待綁定那一列說出為什麼、候選一鍵選定。查不到不重試（brief §15）。**量測**（`scripts/experiments/rss_auto_bind.py`，真 Mikan + TMDB）：MyBangumi 11 個 Series 有把握 10、錯 0，開播差 0–1 天；但試跑環境 Anime 與 TV 兩條都收劇集，**照票面的 Route 規則一部都不會自動綁上**（等使用者拍板）。ruff / format / mypy（304 files）/ lint-imports（6 kept）綠，`pytest` **2584 passed**、`berth bench` 172 / 0；tsc / eslint / prettier 綠、vitest **849 passed**、`pnpm -C web e2e --project rss --project rss-390` 2 passed。code-review 兩軸修了 6 條、7 條記在票的 Comments | 使用者決定 Route 規則要不要放寬（票的 Comments）；開新 session：`/implement docs/tickets/082-m3-10-rss-exclude-dedup.md` |

### 這張票的決定與偏差

- 2026-09-25 M3 票 09：**RSS 的作品不走 `ParseContext.candidates`**（票面說「這正是 plan §4.3 的 `candidates`」）：綁定那一刻就決定作品（`parser.binding.judge`），線索多了番組頁的名字與開播日期，要的是「相等 + 開播日期」而不是解析器的分數；綁好之後規劃拿到的是 `media`。plan §4.3 已註明。
- 2026-09-25 M3 票 09：**查不到（Mikan 番組頁或 TMDB）不在之後每一輪重試**（票面沒寫）：壞掉的番組頁會每 15 分鐘打一次，人拆掉的自動綁定也會被綁回去；留在待綁定、理由 `lookup_failed`。brief §15 已補。
- 2026-09-25 M3 票 09：**bgm.tv 連結沒用上**（票面列為線索）：TMDB 不收它的 id。**電影另一個理由碼 `release_near`**：「第 0 季首播」的句子不通。**「一鍵選定」之後照樣要按確認**：資料夾名在那一刻定死（brief §4.5）。
