---
status: done
phase: 9
feature: 審核
---
# 升級後自動重算

04、05 改了規則，但已經在審核佇列的 Job 要人手動「重新規劃」才會用新規則。升級後應該自動重算，但不能每次啟動全部重算：會蓋掉人改的列、重設等候時間，同版本的結果也一樣。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

04、05 改了規則，但已經在審核佇列的 Job 要人手動「重新規劃」才會用新規則。升級後應該自動重算，但不能每次啟動全部重算：會蓋掉人改的列、重設等候時間，同版本的結果也一樣。

## Approach

1. 啟動時只挑 `state = review`、`plans.engine != user`、`plans.engine_version != VERSION` 的 Job；排除 `review_reason = audit_undone`（人已經說過那一列不對）。
2. 新命令標 `Flag.INTERNAL`，走 `REVIEW → COMPLETED`（同 `replan_job`），交給 `PlannerRunner` 在背景算，不拖慢啟動；TMDB 連不上時照它現有的方式下一輪再算。
3. 算完的計劃蓋上新版本，所以同版本重啟不再重算。已入庫的不動。
4. 文件：plan §3.1 的 `review → completed` 多一個系統觸發。

## Done when

- [x] 整合測試：舊版本的 `review` 重算成新版本；`engine = user` 與 `audit_undone` 不動
- [x] 同版本重啟不重算，`tmdb` 請求數為 0（fake client 計數）
- [x] 啟動不等重算做完（測試）
- [x] 全部檢查、pytest 綠；progress.md 已更新

## References

- spec〈範圍〉「升級後自動重算」；plan §3.1（狀態機）、§4.4；`docs/research/review-queue-2026-11-01.md`

## Evidence

舊流程在 `16011860`（2026-11-04）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- **做法**：`plan.replan_outdated` 只把挑到的列 CAS 退回 `completed`、寫 `retried(state=completed, engine_version=舊版本)`（actor `system`，時間線照「重新規劃」那一句顯示），lifespan 在迴圈起來前呼叫、有挑到才 `nudge` 規劃器。算在 `planner_runner` 那一輪，啟動不碰 TMDB。
- **測試**：`tests/integration/test_replan_outdated.py`。啟動那一條用讀詳情時停住的 TMDB 替身：lifespan 五秒內起來、Job 停在 `planning`，放行後落回 `review` 且蓋上新版本；連跑 20 次綠。變異：拿掉 `engine` / `audit_undone` / 版本條件、啟動同步算一輪，各自有測試變紅；`requests == []` 單獨也抓得到。
- **TMDB 連不上**：沿用 `snapshot_for_planning` 的「失敗不擋」，用存著的快照照算、照樣蓋上新版本，不是字面上的「下一輪再算」；規劃本身爆掉才由 `guarded` 下一輪再算。
- **code-review 未處理的發現**：importer 擋下的 `target_exists` 也會被挑中，重算後多半入庫時又撞回 `review`（時間線多三筆）；spec 只排除 `audit_undone`，照 spec 沒排除。`engine_version` 是空字串的舊列也算舊版本。`PlanEngine.AI` 現在沒人寫，將來有 AI 計劃時這裡要重想（目前條件是 `!= user`，會被規則蓋掉）。`PlanSummary.model_validate(plan.summary_json or {})` 在 services 裡第七次出現，沒收成 helper。
- **驗證**：`uv run pre-commit run --all-files` 全過；`uv run pytest -q -n auto` 5467 passed, 1 skipped。
- **合併後 CI 偶發紅（run 41715817195 attempt 1，attempt 2 同 commit 綠）**：12 條 RSS 測試少送集數，全在 gw3。根因不是本票，是送單門檻量跑測試那台機器的真實磁碟：CI log 每一筆沒送的都是 `rss item not sent … reason: low_disk_space`；那台機器剩十幾 GiB，扣在途幾集（每集約 530 MB）就低於預設 10 GiB，整輪停下。repro：`shutil.disk_usage` 報 12 GiB 時那 12 條（加回歸測試共 13 條）必紅。排除：lifespan 背景重算（失敗的多半不經 lifespan，與本票測試串跑綠）、時間窗（固定 `NOW`、快照用真時鐘）、程序內狀態（`rss._rounds`、各 `lru_cache`）。修：`tests/integration/conftest.ample_disk` 預設 1 TiB 可用、要測門檻的自己覆寫；`test_host_disk.py` 守。全套在 12 GiB 下也綠。

## 舊流程的資料

- 舊編號：M5.5 票 06（`.scratch/m5.5/issues/06-replan-after-upgrade.md`）
- 舊票的 Blocked by：None (can start immediately；排在 04、05 之後做，升級時才會用新規則重算被誤擋的列)

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-11-04 | M5.5 06 升級後自動重算 | 啟動時舊版本的 review（排除 user、audit_undone）退回 completed，規劃器在背景重算並蓋新版本；同版本重啟 TMDB 0 次 | 新 session 下 `/implement docs/tickets/295-m5-5-08-schedule-sources-experiment.md` |
| 2026-11-04 | M5.5 06 CI 偶發紅 | RSS 少送因送單門檻量到 CI 機器真實磁碟（`low_disk_space`），非本票；測試預設 1 TiB（`test_host_disk.py`） | 新 session 下 `/implement docs/tickets/297-m5-5-10-overdue-issue.md` |
