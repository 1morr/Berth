# 進度

工作單位是票（`.scratch/<里程碑>/issues/NN-slug.md`），狀態在票的 `Status:` 行。這裡只記進行中里程碑裡不是做票的 session（訪談、規劃、開工、流程、驗收）；做票的紀錄留在票上，`python3 scripts/ticket_notes.py <里程碑的目錄名>` 印出來。里程碑的順序、狀態與閱讀指引在 `docs/roadmap.md`，決定在 `docs/decisions.md`。

已驗收的里程碑，session 紀錄與當時的偏差在 `docs/archive/<里程碑>.md`；舊文件與舊票指到「progress.md 的偏差與決定」的，到那裡找。

## 寫法與封存

- 做票的 session 不加列：紀錄留在票的 Comments（`AGENTS.md`〈每個 session 的流程〉第 5 步），沒有人抄進本檔；驗收票例外。
- 一列 ≤ 200 字（整行的字元數，Python `len`）。細節放票的 `## Comments` 或 `docs/research/`，這裡只寫結論與連結。
- 票欄標里程碑：`<里程碑> <票號> <短標題>`（沒有票的工作省略票號）。
- 大小：整檔 ≤ 20,000 字（`AGENTS.md` ≤ 8,000 字），由 `tests/unit/test_reading_budget.py` 守。超過時，把進行中里程碑較舊的列也封存到 `docs/archive/<里程碑>.md`（同下面的做法），不要縮短措辭湊數。
- 只留進行中的里程碑：驗收票收尾時照 `docs/agents/milestone.md`〈驗收票〉封存——那個里程碑的列和 `ticket_notes.py --archive` 印的票上紀錄進 `docs/archive/<里程碑>.md` 的 `## Session 紀錄`，`docs/decisions.md` 裡它的決定和票上的決定進同一個檔的 `## 決定`，用 `scripts/docs_moved_lines.py` 證明沒丟（遺失 0），`docs/roadmap.md` 里程碑表那一列的狀態改成「已驗收（日期），封存於 `docs/archive/<里程碑>.md`」。封存後 session 紀錄加一列，票欄標下一個里程碑（`<里程碑> 準備`），「下一步」寫 `/to-tickets docs/roadmap.md 拆 <下一個里程碑> 的票`（或排在後面的佇列指令），否則封存會把下一步一起搬走；沒有下一個里程碑時，紀錄留空，只在對話告訴使用者。
- 「下一步」寫新 session 要下的完整指令（反引號包住、`/` 開頭），或以 `等使用者：` 開頭；`tests/unit/test_progress_rules.py` 查最後一列。

## Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-31 | M6 流程 | 里程碑開工改成一個指令，所有 session 結尾給下一步指令；閘門 `test_scratch_specs.py`、`test_progress_rules.py` | 新 session 下 `/to-tickets docs/plan.md 拆 M6 的票` |
| 2026-11-04 | M6 準備 | M5.5 驗收完、封存於 `docs/archive/m5.5.md`；CHANGELOG 定為 0.5.0，tag 與 push 由協調者做。M6 照 plan §11.7 開工 | 新 session 下 `/to-tickets docs/plan.md 拆 M6 的票` |
| 2026-11-08 | M6 準備 | M5.6 驗收完、封存於 `docs/archive/m5.6.md`：11b 修好「可以看了」的比對後，真服務 e2e 28 綠；M6 照 plan §11.7 開工 | 新 session 下 `/to-tickets docs/plan.md 拆 M6 的票` |
| 2026-11-08 | M6 準備 | 發 0.5.1：CHANGELOG 收成 0.5.1、pyproject 與 uv.lock 同步；沒有 migration 與部署檔變動；全部檢查、pytest 5814、vitest 2460 綠；tag 與 push 已推上 origin | 新 session 下 `/to-tickets docs/plan.md 拆 M6 的票` |
| 2026-11-10 | M6 準備 | 盤點 M5 系列：全部檢查、pytest 5814、vitest 2460、bench 綠；M6 拆出 M6.5，一致率門檻 ≥ 90% 且至少 20 件，訂閱挑季修完先發 0.5.2（plan §11.7、§11.7b） | 新 session 下 `/to-tickets docs/plan.md 拆 M6 的票` |
| 2026-11-10 | M6 準備 | 使用者不逐件處理：拿掉影子模式，改對凍在 repo 的案例做 AI 評估（套用錯 0 件）；背景任務資料不夠時第二段唯讀網搜（plan §11.7、brief §14） | 新 session 下 `/to-tickets docs/plan.md 拆 M6 的票` |
| 2026-11-11 | M6 開工 | plan §11.7 細化成 `.scratch/m6/spec.md`、§11.7 縮成連結；拆 12 張票（第一批五種併成四型、評估與網搜同一張），票序在 spec | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-12 | M6 回顧 M5.6 | 回顧 M5.6，確認的 8 項寫回 spec 與票 01–03、05、06、08、11（見偏差）；補記兩條 M5.6 偏差、plan §11.9 加兩項 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-12 | M6 流程 | 拿掉 `docs/overview/`，改按需出臨時解說頁；brief、plan、ADR 0011、CONTEXT、程式註解對齊程式碼 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-13 | M6 流程 | 對齊 project-init：票留 Session 紀錄由合併的人寫本檔、驗收票加使用者試、提問寫法；章節號引用與票號只減不增；路線圖與瘦身排在 M6 之後（plan §11.9） | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-13 | M6 流程 | 路線圖、決定、brief §20 的事實搬出 plan、progress、brief（見 `AGENTS.md`〈文件〉）；瘦身的票在 `.scratch/docs-diet-2/` | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-13 | M6 流程 | 決定改成跟著里程碑封存，`docs/decisions.md` 只留進行中的（改該檔〈寫法〉、本檔〈寫法與封存〉、票 12） | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-14 | M6 流程 | 對齊新版 project-init：票上紀錄不再抄進本檔、加 `變更：` 與 `ticket_notes.py`；AGENTS.md 補目錄、公開 repo、決定者；補八條文件檢查的測試 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-15 | M6 流程 | 對齊 project-init：加 `next_step.py` 與 `等使用者：`、〈閘門〉表、roadmap 先後（docs-diet-2、gates 排在 M6 之後）、commit 標題句號 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-15 | M6 計劃審查 | 拿 12 張票對現在的程式碼，使用者同意的五處修正寫進票 04、05、07、08、09 與 spec（決定在 `docs/decisions.md`） | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-15 | M6 計劃審查 | 再寫進三處：票 05 的驗證入口、票 06 的案例集來源、票 12 與 spec 的驗收量法；其餘小的發現沒處理 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-15 | M6 計劃審查 | 補查已接受的修正會不會改到寫定的文件：票 05（背景 AI 的身分，使用者再確認）、票 08、票 09 各註明要改哪幾處、開工先給草稿 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-15 | M6 計劃審查 | 八項修正逐一對過 brief、plan、ADR、名詞表：票 12 的量法和 brief §17 衝突（等使用者確認）；票 04、07、08、09 補註明會碰到哪幾處 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-15 | M6 計劃審查 | 使用者看過草稿：brief §17 的 M6 驗收欄改成看 AI 評估數字與試用機的件數，spec 與票 12 拿掉「等確認」的註記 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-15 | M6 計劃審查 | plan §3.1 的狀態表與「一輪可以走好幾步」照程式實際的路徑改（用 `downloads._step` 重現過），票 04 註明 `stalled` 會直接到 `completed` | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-17 | M6 流程 | 對齊 project-init：腳本認清單式紀錄、commit-msg 合併放行；收緊 ratchet 與決定者；UI 規則搬檔、加〈視覺化〉、開工對程式碼；docs-diet-2 加票 10 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-11-22 | M6 流程 | 對齊 skills：移除舊 checkpoint/explain/dashboard；驗收票併入 `--first-parent` 對帳與決策追認；總覽頁走 `1morr-skel` | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
| 2026-12-25 | M6 規劃 | 查出 nightly e2e 紅的原因，開票 00 排在票 01 之前；0.5.2 發完再談換文件格式 | 新 session 下 `/implement .scratch/m6/issues/00-e2e-cold-start-gate.md` |
| 2026-12-26 | M6 規劃 | 發 0.5.2（票 01 止血版，四輪審查後核准）：CI 與真服務 e2e 綠、image 與附件都確認過；完整修法還沒做，票 01 留著 | 新 session 下 `/implement .scratch/m6/issues/01-subscribe-picks-season.md` |
