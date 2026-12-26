---
status: done
phase: 6
feature: 審核
needs: [096]
---
# 第一批審核：證據夠強時跳過；要看的整組說一句話

自動綁定的 RSS Series 在 `confirmed = false` 期間入庫的每一集都掛 audit（`AuditReason.FIRST_BATCH`，高信心也是），為的是抓規則層看不出的季號與 offset 錯（split-cour、字幕組每輪重數）——Jellyfin 回驗抓不到，它認集數靠 Berth 的檔名。2026-09-26 試跑：BLACK TORCH 四集全部「只有集號、發佈標題與作品完全相同、播出日對得上」，使用者逐一展開、看不出有什麼需要在意，收起時只看得到「S01E03」。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

自動綁定的 RSS Series 在 `confirmed = false` 期間入庫的每一集都掛 audit（`AuditReason.FIRST_BATCH`，高信心也是），
為的是抓規則層看不出的季號與 offset 錯（split-cour、字幕組每輪重數）——Jellyfin 回驗抓不到，它認集數靠 Berth 的檔名。
2026-09-26 試跑：BLACK TORCH 四集全部「只有集號、發佈標題與作品完全相同、播出日對得上」，使用者逐一展開、
看不出有什麼需要在意，收起時只看得到「S01E03」。

使用者拍板：**證據夠強時跳過第一批**。

## Approach

1. 定「證據夠強」並寫進 plan §11.4 / brief §15（下面是起點，用 benchmark 語料與 M3 e2e 的 split-cour 案例驗證後再定）：
   該列規則層信心 high；季集照字面對應（沒有 offset、沒有絕對集數換算、沒有以發佈時間推測的重數、Series 沒有設季號與 offset）；
   播出日比對拿得到那一集的播出日而且通過；片長驗證通過或量不出。
2. 第一批裡每一列都符合時：不掛 audit，系統把 Series 標成已確認（`bound_by` 之外記一筆事件，說出依據）；有一列不符合就照舊整批待確認。
3. 仍需要看的那一批，審核頁整組一句話說出在問什麼（「確認 BLACK TORCH × ANi 的季集對應：E01–E04 由集號直接對應」），
   配「確認整個 Series」；逐列展開留著。作品頁 RSS 訂閱那一段的「第一批待確認」標籤帶同一句說明。
4. M3 e2e 的 `test_one_correction_carries_the_rest_of_the_series`（split-cour 要停在審核）必須照樣停住——那就是這條規則不能放過的樣子。

## Done when

- [x] 規則寫成純函式，逐條件雙向測試（每拿掉一個條件，本來跳過的那一批就會掛 audit）
- [x] split-cour 與虛擬季的案例仍停在審核（整合測試 + 真服務 e2e 綠燈）
- [x] 跳過時 Series 自動確認、時間線有依據；不跳過時審核頁整組一句話（vitest + playwright 文字結果）
- [x] brief §15、plan §11.4 同步；`berth bench` 的 `auto_wrong` 不升
- [x] lint、type、test 綠燈

## References

- brief §15、§19 2026-09-26「第一批審核證據夠強時跳過」那一列；plan §4.4（播出日比對、以發佈時間推測虛擬季）、§11.4；`docs/tickets/085-m3-13-series-season-offset.md`、`14-air-date-check.md`、`15-runtime-check.md`；`berth/services/review.py:~126, ~548`、`berth/services/plan.py:~922`

## Evidence

舊流程在 `35220461`（2026-09-27）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

真服務 e2e：https://github.com/1morr/Berth/actions/runs/36264540080（`1513db5`，22 passed，18 分 02 秒）。前一次 run 36263268749（`343c51a`）在 M3 模組第一步撞 `rss_series.key` 的 unique：「立即輪詢」與背景 poller 同時輪剛加的 Feed，不是本票的規則；`1513db5` 讓同一個 Feed 一次只輪一輪（progress.md 偏差同日）。前端 e2e 31 條中 `rss-subscribe` 一份紅（本票之前就是，見下）；vitest 935、pytest 3130。

**量測**（`scripts/experiments/first_batch_rule.py`，2026-09-27）：語料 34 份擔保 10 份、擔保錯 0；對抗的一輪（發佈時間改成 Berth 讀成的那一集播出後一天）26 份擔保 9 份、擔保錯 0；芙莉蓮、藥師少女的 split-cour 第二輪從 01 重數 0 份被擔保、第一輪剛播的 2 份都擔保；真的 RSS fixture 150 筆擔保 135 筆，沒擔保的 15 筆是 Re:Zero 第四季的虛擬季換算、慢發六週以上的補檔與 Doomdos 一次補齊的 12 集。`berth bench`：auto_wrong 0（high 0/84、medium 0/93）。

**code-review 沒處理的**（兩軸，起點 `ef805ea`）：
- 季集範圍有三種寫法（parser 的 `tuple[int, int, int]`、`first_batch.Span`、API 的 `FirstBatchSpanOut`）；`_store` / `_audit` 多一個布林 `vouched`。判斷題，沒改。
- `parse_release(series.title_raw).group` 在 `review._audit_row` 與 `rss._series_view` 各寫一次。
- `IMPORTING` 算已落地：它之後若轉成 `import_failed`，Series 已經確認了。另一個窗口：兄弟 Job 的 importer 已經讀到 `audit = true`、`confirm_by_batch` 才清旗標，帳本那一列會留一個 audit（確認過的 Series 下它說成 medium 那一種，人按一次確認）。兩者都沒有 repro，沒修。
- 最後一筆停在審核、之後由人核准才落地時不再整批評估：那一批有一列不符合，照設計由人按「確認整個 Series」。同一個 Series 有 Job 卡在 `submit_failed` / `client_error` 時整批一直等人。
- 整合層只接了幾條條件（沒有播出日、季號、只有 offset、不是剛播、split-cour、另一集還在下載）；每一條條件的雙向在單元測試。
- 前端 e2e 的 `rss-subscribe`（1280 或 390 其中一份）建完 acg.rip 搜尋 feed 之後 5 秒內等不到第一輪預覽：`ef805ea`（本票之前）在暫時的 worktree 上跑兩次也是同樣一紅一綠，不是本票造成的，沒修。

## 舊流程的資料

- 舊編號：M4 票 11（`.scratch/m4/issues/11-first-batch-skip-when-sure.md`）
- 舊票的 Blocked by：02（Jellyfin 回驗誤報修掉之前，審核頁的量不準）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-27 | M4 11 第一批審核：證據夠強時跳過；要看的整組說一句話 | **證據夠強的第一批不掛 audit、系統確認 RSS Series**：純函式 `parser.vouch_first_batch`（Series 沒設季號與 offset；只有正片與跟著它的字幕；季集照字面——對到的集號是檔名寫的、季號寫明或對到第一季；理由白名單；播出日拿得到而且通過；那一集剛播，`publishing.just_aired` 與推測虛擬季共用），`services/first_batch.vouch` 看整批（同 Series 的其他 Job 都自動落地、還掛 audit 的每一份也擔保得了），`confirm_by_batch` 清旗標並在每一筆記 `series_confirmed`。**在問什麼**：`first_batch.asks`（掛 audit 的正片加停在審核的計劃，`FirstBatchBasis`），`/review` 的 `series.ask` / `group`、`/rss/series` 的 `ask`；前端 `rss/firstBatchAsk.ts`，審核頁那一組一句話與「確認整個 Series」，作品頁「第一批待確認」下面同一句，時間線畫 `series_confirmed`。量測 `scripts/experiments/first_batch_rule.py`：語料與對抗的一輪擔保錯都是 0、split-cour 重數 0 份被擔保、真 RSS 150 筆擔保 135。`berth bench` auto_wrong 0。收尾時修了 Feed 並行輪詢撞 unique（`1513db5`）。驗證：ruff、mypy、import-linter 綠；pytest 3130；vitest 935；前端 e2e 31 條中 30 綠（`rss-subscribe` 在 `ef805ea` 就一紅一綠，記在票的 Comments）；真服務 e2e run 36264540080 22 passed |

### 這張票的決定與偏差

- 2026-09-27 M4 票 11：**「證據夠強」的條件把「信心 high」換成理由白名單加「那一集剛播」**（brief §15）：試跑的 BLACK TORCH 只寫集號、單季，解析器給的是 medium（`published_in_run` / `single_season` 的上限），照票面的 high 它永遠不會被跳過。medium 防的是「TMDB 還沒建新的一季、照字面讀成第一季」，而新一季的第 N 集發佈時舊的第 N 集早就不是剛播（窗口與推測虛擬季同一個，`publishing.just_aired`）。量測見 `scripts/experiments/first_batch_rule.py`：語料擔保錯 0、對抗的一輪也 0，split-cour 重數 0 份被擔保。
- 2026-09-27 M4 票 11：**第一批是整個 Series 到確認為止送來的每一筆**，不是一份計劃：同一個 Series 的其他 Job 都自動落地（入庫中或已入庫）、還掛著 audit 的每一份也擔保得了，才整批確認並清掉它們的旗標。照票面只看這一份的話，補舊集裡先落地的那一集就會確認 Series，之後讀成重數的那幾集以確認過的身分 medium 入庫、不再給人看——「有一列不符合就整批待確認」會依規劃順序而定。代價是補舊集的前幾筆先掛著 audit，最後一筆落地時才一起清。
- 2026-09-27 M4 票 11：**「在問什麼」也算停在審核的計劃**：連載中的 split-cour 整批被播出日比對擋在審核、一集都沒入庫，只看已入庫的 audit 的話作品頁的「第一批待確認」說不出在問什麼。審核頁那一組的集數範圍因此會包含同一個 Series 停在審核的那幾份（M3 的 `series-offset-held` 是 S01 E13–E24，其中 E13 是等人核准的那一份）。
- 2026-09-27 M4 票 11 收尾時修的（不在票面）：**同一個 Feed 一次只輪一輪**（`rss.poll_feed` 拿 `_feed_locks`，與 Job 鎖同一個 `jobs.KeyedLocks`；M4 票 13c 改成後到的拿正在跑的那一輪的結果，`_rounds`）。真服務 e2e（run 36263268749）在 M3 模組第一步紅：剛加的 Feed 從沒輪過，「立即輪詢」與背景 poller 同時輪它，各長一次同一個 RSS Series 撞 `rss_series.key` 的 unique，`poll_due` 把例外寫進 Feed 的 `last_error`。M3 收尾延後清單裡的 `prime_feed` 與背景 poller 那個窗口是同一型，沒有一起修（那一條要另外的重現）。重現與閘門：`tests/integration/test_rss.py::TestTwoRoundsAtOnce`。
