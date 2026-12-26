---
status: done
phase: 6
feature: RSS 訂閱
---
# 完結之後再補最後一次漏

票 108 讓完結的 RSS Series 停止每日補漏。協調者審查（2026-10-20）找到一條無聲漏集的路：

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

票 108 讓完結的 RSS Series 停止每日補漏。協調者審查（2026-10-20）找到一條無聲漏集的路：

- 聚合 feed 只有約 12 筆、6.6 天（brief 實測）。Berth 停機約 4–5 週，期間剛好播完最後幾集；重啟時最近一筆已超過 `QUIET_AFTER`（30 天，從**最近一筆的發佈時間**算）。
- 聚合 feed 裡已沒有這部的新一筆 → 判為完結 → `_backfill_due` 跳過 → 最後幾集永遠補不回來，畫面只說「已完結，不再補漏」。
- 這正是每日補漏存在的理由。票 108 之前這個情況補得回來。字幕組晚發（實測最長隔 22 天）時，需要的停機更短。

另外 plan :218「停機少於 `QUIET_AFTER`（30 天）時，重啟之後還沒完結」不準：30 天是從最近一筆算，不是從停機算。

## Approach

1. `_backfill_due`：只有「現在已完結」**而且**「上次補漏那一刻也已完結」才跳過（`backfilled_at` 為 None 時照讀）。兩個判斷都用同一支 `_finished_now`，不另寫規則。代價是每部作品完結後多讀一次單一 feed。
2. 文件：plan §3.2 改成「完結後再補最後一次就停；停機跨過 `QUIET_AFTER` 時被捲掉的最後幾集靠這一次接住」，拿掉「停機少於 30 天」那句；brief §15、CONTEXT.md〈補舊集〉同步；progress「偏差與決定」記一行。畫面文案「已完結，不再補漏」不改。

## Done when

- [x] 上次補漏時還沒完結、現在已完結的 Series：這一輪讀一次單一 feed，`backfilled_at` 更新；下一輪起不再讀（pytest，改 `test_a_finished_series_is_not_read_until_a_new_release_appears`）
- [x] 兩個時間點都已完結的不讀（pytest，做變異驗證：拿掉第二個條件會紅）
- [x] 全部檢查、pytest、vitest 綠；plan、brief、CONTEXT.md、CHANGELOG、progress.md 已更新

## References

- 票 108；`berth/services/rss.py` 的 `_backfill_due`（約 :1190-1200）、`_finished`、`_finished_now`；`berth/parser/finished.py`；`tests/integration/test_rss_backfill.py::TestFinishedStopsBackfill`；plan §3.2（約 :211、:218）；brief §15（約 :574）、§20 聚合 feed 的實測（約 :1541）；CONTEXT.md〈補舊集〉

## Evidence

舊流程在 `d26440d6`（2026-10-21）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-20 實作：跳過條件是 `rss._backfill_settled`（code-review 建議從 `_finished_both` 改名：它答的是「補漏可以停了沒」）。
- 驗收第 2 條的變異：「拿掉第二個條件（上次那一刻）」紅的是第一條測試（最後一次補漏不讀）；第二條測試守的是「整個不跳過」。拿掉「現在已完結」測不紅：同一份現況下完結對時間單調，上次那一刻已完結就蘊含現在已完結。照票保留，代價是多一次查詢、沒有閘門。
- code-review 未處理：(1) 上次那一刻用現況回推，TMDB 完結那條路可能把當時沒入庫完的判成已完結——那時每一集都已在庫，不漏，只補了 docstring；(2) 判為完結到最後一次補漏之間，畫面已說「已完結，不再補漏」而還會再讀一次，票明訂文案不改；(3) 同一條規則在 docstring 與文件重複出現，維持（各處讀者不同）。

## 舊流程的資料

- 舊編號：M4 票 116（`.scratch/m4/issues/116-final-backfill-after-finished.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-20 | M4 116 完結之後再補最後一次漏 | **後端**：`_backfill_due` 改看 `_backfill_settled`：`backfilled_at` 為 `None` 照讀，否則現在與上次補漏那一刻都 `_finished_now` 才跳過。**測試**：`TestFinishedStopsBackfill` 第一條改成完結後讀一次、下一輪不讀、新的一筆恢復，新加兩個時間點都完結不讀；變異三向手跑過（拿掉「上次那一刻」、整個不跳過各紅一條；拿掉「現在」不紅，理由寫在測試 docstring）。**文件**：plan §3.2 拿掉「停機少於 30 天」、brief §15、CONTEXT〈補舊集〉、CHANGELOG（票 108 那一條）。code-review 兩軸無阻擋項，改名與回推說明已採納、其餘記在票的 Comments。|

### 這張票的決定與偏差

- 2026-10-20 M4 票 116：**每日補漏完結之後再補最後一次才停**，推翻票 108 的「完結就停」與 plan §3.2「停機少於 `QUIET_AFTER` 時重啟之後還沒完結」（30 天從最近一筆算、不是從停機算）：停機跨過它時最後幾集原本永遠補不回來。「現在已完結」照票保留，但它被「上次那一刻已完結」蘊含（完結對時間單調），沒有測試守得住它。
