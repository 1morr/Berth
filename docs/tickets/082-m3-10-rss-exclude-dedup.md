---
status: done
phase: 5
feature: RSS 訂閱
needs: [080]
---
# 排除條件三層 + 去重

**全部接受，只排除**（brief §15）：Feed 裡的項目預設全部下載。排除條件是關鍵字或正則，比對整個標題，分全域（`settings.rss`）、Feed、RSS Series 三層，三層取聯集。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

**全部接受，只排除**（brief §15）：Feed 裡的項目預設全部下載。排除條件是關鍵字或正則，比對整個標題，分全域（`settings.rss`）、Feed、RSS Series 三層，三層取聯集。

- **預設只排合集**（`release_kind != single`）：搜尋 feed 常夾著「01-13 合集」。合集不是不能解析，只是不自動下載，一次性連結與搜尋仍可手動送。
- **建議項**：720p、简体這類做成一鍵加入，不預設勾。
- 被排除的 item 狀態是 `excluded`，並記下是哪一層的哪一條擋的。

**去重**依序：同 Feed 的 GUID（票 08 已有）→ 跨 Feed 的 info hash（票 07 決定怎麼取得）→ 帳本已有同 Media / 季 / 集 / Tags。**`version` 算在 Tags 裡**：同組同集的 v2 不是重複，兩份都入庫並存，由使用者在 Jellyfin 選版本（brief §7.7、§19，使用者 2026-09-24 拍板）。

排除與去重擋下的都不是錯誤，`/rss` 的 Feed Item 清單要說得出每一筆為什麼沒下載。

## Done when

- [x] 三層各一條測試；同一條件放在不同層都生效；關掉合集預設之後合集照常送（整合測試）
- [x] 正則寫壞時拒絕儲存並說出原因，不在輪詢時才炸
- [x] 兩個 feed 帶同一個 info hash → 只有一筆 Job
- [x] 同一集兩個字幕組、同組 v1 與 v2：四份都入庫並存（整合測試，對應 M3 驗收第三條）
- [x] 帳本已有同 Media / 季 / 集 / Tags 的不再送
- [x] `/rss` 上每一筆 excluded / 重複的都說得出原因；建議項一鍵加入；playwright 實跑，附結果
- [x] lint、type、test 綠燈

## References

- plan §2.4（`exclude_json`、`rss_items.status`）、§8.5（去重鍵）、§11.4（v2 並存）；brief §7.7、§15（「全部接受，只排除」「處理」）、§18

## Evidence

舊流程在 `773636c6`（2026-09-25）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**2026-09-25 實作**（`/implement`）。

- 驗收對照：
  - 第 1 條：`tests/integration/test_rss_screen.py::TestThreeLayers`（同一條 `Baha` 放在全域、Feed、RSS Series 三層各擋一次，理由說出是哪一層）、`tests/unit/test_rss_exclusion.py::TestScreening`（三層參數化）；`TestNotSingle::test_with_the_default_off_a_collection_is_sent` 是關掉合集預設之後合集照常送的整合測試。
  - 第 2 條：`TestBrokenRules`（服務層三層都擋，什麼都沒存）、`tests/integration/test_rss_api.py::TestExclusions::test_a_broken_regex_is_422_and_says_why`（422 `rule_invalid`，`detail` 是 `/[简繁/: unterminated character set at position 0`）。
  - 第 3 條：`TestSameTorrent`（聚合 feed 與單一 feed 同一個 hash：12 筆 Job、qBittorrent 收 12 次；綁定之前兩份都留著時也只送一次）。
  - 第 4 條：`TestVersionsLiveSideBySide`（兩個字幕組 × v1 / v2，v2 晚一週才出、那時 v1 已在帳本：四份都入庫、同一個資料夾、四個檔名）。
  - 第 5 條：`TestInLibrary`（同一個發佈換 hash 重新上傳、只有 Tags 可比的帳本列都擋；v2 不擋）。
  - 第 6 條：`web/src/pages/RssPage.test.tsx`（排除、兩種重複的句子與 Job 連結、建議項、合集開關、正則寫壞、Feed 與 Series 兩層）；playwright `web/e2e/rss-exclusions.spec.ts` 1280 與 390 實跑通過，截圖在 `web/test-results/rss-exclusions-*/`：`1-broken-regex`（欄位下「存不進去：/[简繁/: unterminated character set at position 0」、打的字留著）、`2-global-rule`（聚合 feed 的 5 筆 ANi 標「已排除」、「全域的排除條件「Baha」擋下」）、`3-duplicates`（單一 feed 的 11、12 標「重複」連到聚合 feed 送出的那兩筆下載，1–10 是「這個 RSS Series 的排除條件……擋下」）。
  - 第 7 條：見 progress.md 同日的 session 紀錄。
- 規則格式照 Sonarr 的 release profile（brief §20.12 附來源）。建議項：720p、简体、简日、繁體、繁日。
- code-review 修掉的（紅 → 綠）：Item 被記成**自己那筆 Job** 的重複（Job commit 之後中斷、綁定與輪詢同時送；`_sent_before`）；送單算出的 hash 沒寫回 `rss_items.info_hash`（plan §8.5）；讀不出字幕組的兩個標題空 Tags 對空 Tags 被當成同一個版本；解除綁定不把 `in_library` 的重複放回待綁定；三支 `set_*exclusions` 原本標 `inverse=` 自己，但收緊時擋下的放不回來，改成沒有單一反向命令。另收了 `_screen` 重複、命名（`_normalized_rules`、`_EPISODE_SIZE`、`decide`）、前端 `RulesProps` 與 `SUGGESTED_RULES` 的位置。
- code-review 未處理：
  - `_rescreen` 先讀再寫：讀出 `unbound` / `matched` 之後、commit 之前輪詢剛好把其中一筆送出去，會被改回 `excluded`（Job 照跑）。失效條件寫得出，但做不出確定性的重現；要修就改成條件式 `UPDATE … WHERE status IN (unbound, matched)`。
  - `_in_library` 與 `services/plan._duplicate_of` 的比對形狀相近（同一個資料夾、起訖集、Tags）。刻意不合併：這一層多比 Job 的發佈名，而且範圍衝突那一種在這裡不擋（交給規劃時送審核）。
  - `RulesToggle` 自己畫展開鍵（`+` / `−`）；DESIGN.md 的 `ExpandHint` 規則針對 `<details>` 的摘要列，這裡不是。規則一格一個 `×` 的樣式 DESIGN.md 還沒記，里程碑收尾跑 impeccable `document` 時補。

## 舊流程的資料

- 舊編號：M3 票 10（`.scratch/m3/issues/10-rss-exclude-dedup.md`）
- 舊票的 Blocked by：08

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-25 | M3 10 RSS 排除條件三層 + 去重 | **全部接受，只排除**：全域（`/rss` 新的「排除條件」段，`settings.rss`）、Feed、RSS Series 三層取聯集，規則格式照 Sonarr 的 release profile（一般字詞不分大小寫、`/…/` 正則、`/…/i`；brief §20.12 附來源），純函式 `parser.exclusion`；合集是全域開關、預設開（看 `release_kind`）；720p、简体、简日、繁體、繁日是一鍵加入的建議項。寫下 Item 時看規則，收緊時還沒送的再看一次，放寬不放回。寫壞的規則 422 `rule_invalid`、說出 Python `re` 的原因。**去重在送單前**（`_held_back`）：同一個 hash 的 Job 在了 / 另一筆送過，帳本已有同 Media / 季 / 集 / Tags（以規劃時同一份 `parse_context` 猜季集，Tags 比帳本那一列與那一列 Job 的發佈名兩處）；同一個 RSS Series 自己送的認回成已送單（`_sent_before`）。新狀態 `excluded` / `duplicate`、理由 `domain.SkipCode` 六種存在 `skip_json`（`test_skip_reasons.py` 逐句比對兩份語言），migration `d5b8e1a3c702`；四支新端點。前端 `RulesEditor` / `RulesToggle`、Item 清單說出為什麼沒下載。e2e 新流程 `rss-exclusions`（1280 / 390，截圖見票）。code-review 修了 5 條真問題（自己的重複、hash 寫回、空 Tags、解綁、可逆標記）與幾條命名 / 重複，3 條記在票的 Comments。ruff / format / mypy（310 files）/ lint-imports（6 kept）綠，`pytest` **2655 passed**、`berth bench` 172 / 0；tsc / eslint / prettier 綠、vitest **854 passed**、`pnpm -C web e2e --project rss --project rss-390 --project rss-exclusions --project rss-exclusions-390` 4 passed | 開新 session：`/implement docs/tickets/083-m3-11-nyaa-acgrip-preview.md`（acg.rip 沒有 hash：票 10 已把送單算出的 hash 寫回 Item，跨 Feed 去重接得上） |

### 這張票的決定與偏差

- 2026-09-25 M3 票 10：**`rss_items.status` 的 `new` 與 `rss_items.release_info_json` 沒有建**（plan §2.4 原本列在票 10）：一筆 Item 寫下的那一刻就認出 RSS Series、看過排除條件，沒有「還沒比對」這一段；排除與帳本那一層要的 `release_kind`、季集、Tags 由標題當場解析（純函式），沒有第二個讀者。多了 `duplicate` 狀態與 `skip_json`（理由）。plan §2.4 已改。
- 2026-09-25 M3 票 10：**排除條件只往前看**（票面沒寫放寬怎麼辦）：收緊時還沒送出去的 Item 照新規則再看一次，放寬不把擋下的放回來——拿掉一條規則不該讓幾個月前被它擋下的一次全部下載。合集預設只在全域那一層（它是看 `release_kind` 的開關，不是規則）。brief §15 已補。
- 2026-09-25 M3 票 10：**帳本那一層的 Tags 比兩處**（票面寫「帳本已有同 Media / 季 / 集 / Tags」）：帳本那一列的 Tags 從檔名讀，字幕組常在檔名寫另一個組名，只比它的話同一個發佈換 hash 重新上傳就認不出來；也比那一列 Job 的發佈名算出的 Tags（讀不出字幕組時不比）。猜不到季集或信心不夠的放行，由規劃時的重複版本判斷接住。plan §8.5、brief §15 已寫。
- 2026-09-25 M3 票 10：**同一個 torrent 已經有 Job 時，RSS 的那一筆記成 `duplicate`，除非是同一個 RSS Series 自己送的**（票 08 起一律認回成 `downloaded`）：另一個 Feed、手動送單或刪掉過的是重複，連到那一筆 Job；`removed` 的不再讓每一輪撞一次 `job_removed`。自己送的（Job commit 之後中斷、刪掉 Feed 再加回來）照舊認回。
- 2026-09-25 M3 票 10：**三支 `set_*exclusions` 標 `reversible` 但沒有單一反向命令**：規則用同一支帶回原值就還原，收緊時擋下的 Item 放不回來（只往前看）；沒有東西被下載或刪掉，擋下的那一集仍可手動送。
