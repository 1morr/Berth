---
status: done
phase: 6
feature: 搜尋與送單
---
# 作品頁搜尋結果用年份與類型篩

- 搜《活死人之夜》（1968，電影）時，結果混進 1990、2006 的重拍版，以及《Below Deck Down Under S04E02 Night of the Living Dead》。年份與「這是電影」都沒用來篩。截圖 s6-02。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼（2026-10-06 審計，實測）

- 搜《活死人之夜》（1968，電影）時，結果混進 1990、2006 的重拍版，以及《Below Deck Down Under S04E02 Night of the Living Dead》。年份與「這是電影」都沒用來篩。截圖 s6-02。

## Approach

1. 作品是電影時，發佈名讀得出季集的結果篩掉或排到最後；作品是劇集時同理反過來。
2. 發佈名讀得出年份、而且與作品年份差超過容許範圍的，篩掉或排後。容許範圍參考 Radarr 的做法，查證後寫進 brief §20（附來源）。
3. 被篩掉的數量照現在「名字對不上已略過」的方式說出來，使用者可以展開。

## Done when

- [x] 整合測試（雙向）：電影搜尋不列出讀得出季集的結果、劇集搜尋照常；年份差太多的被篩，同年與沒寫年份的保留
- [x] 用《活死人之夜》1968 的 fixture：1990 版與劇集不在主清單
- [x] vitest：略過數量與展開
- [x] 全部檢查（`pre-commit run --all-files`）、test、前端 e2e 綠燈

## References

- `docs/research/wizard-audit-2026-10-06.md`（S6 作品頁搜尋那列、§3.2 搜尋那列、改進清單 P2-7）；brief §6.3、§6.4、§20.10；plan §8.4

## Evidence

舊流程在 `83a9e4c4`（2026-10-07）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-07 code-review（兩軸 opus）處理掉的：篩選推導式重複、季集記號改用 `seasons` 的寫法（補 `2nd Season`、`S01E01E02`、`S01E05v2`、`1x05`、`EP05`）、主清單為 0 時略過筆數被吞、「差一年以上」措辭、`_aired` / `named` 改名、CONTEXT.md 補 **Set Aside**。
- 未處理（判斷題，留著）：
  - `[S1] Movie 2019`、`Movie 2019 S1 Remux` 這種把 `S1` 當片源記號的會被收起來；沒有實例，展開救得回來。
  - 只寫修復年份、不寫原始年份的發佈（`Movie.2018.4K.Restoration`）會被收起來；同上。
  - 收起來的那一份也跑 `parse_release`（至多再一百筆，約 1.4 秒）；實測的審計那一次只有十幾筆，plan §8.4 已寫明。
  - `set_aside` / `set_aside_total` 與 `rows` / `total` 是同一種「前 N 筆加總數」；只有兩組，不收成型別。
  - 展開後照樣能送單（票面只說可展開）：判斷只看發佈名，可能看錯，展開了卻送不出等於還是丟了。
  - `schema.d.ts` 重新產生時帶進票 47 的端點說明漂移，拆成前一個 commit。
- 全套 pytest 時 `test_rss.py::TestTwoRoundsAtOnce::test_only_one_round_runs_and_neither_fails` 失敗一次（`(12, 0) != (12, 1)`：背景那一輪晚到，Feed 已輪過），單獨跑 3/3 綠。與本票無關，沒有 repro 不修。

## 舊流程的資料

- 舊編號：M4 票 49（`.scratch/m4/issues/49-search-year-and-type.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-07 | M4 49 作品頁搜尋用年份與類型篩 | **新的純字串粗篩 `parser.fits`**（`mentions` 之後的第二道，不跑 guessit）：電影擋讀得出季集的發佈（季名與 `seasons` 共用寫法，加 `S04E02`、`S01E01E02`、`1x05`、`EP05`、`第05話`）；年份照 Radarr（brief §20.16 新增，develop 原始碼）：發佈名寫的年份要對上、沒寫照收，容許差一年代替快照沒有的「第二年份」；劇集看首播到最後一季首播（各放寬一年），Sonarr 不以年份拒絕所以只擋播出期間之外的；片名自帶的數字（`Blade Runner 2049`）不算年份。**對不上的收起來不丟**：`SearchView.set_aside`（逐站取一百筆）與 `set_aside_total`，API 同名兩格（CHANGELOG），前端主表之後一個原生 `<details>`，展開是同一張結果表、照樣能送單；主清單是空的時說「全被收起來」，名字對不上的筆數照舊說。自己打關鍵字兩道都不篩。fixture `tests/fixtures/search/night-of-the-living-dead-1968.json` 從審計截圖 s6-02 抄 20 筆：主清單 8 筆都是 1968，1990 / 2006 / 2022 與兩集《Below Deck》收起來。playwright 對 `import` 情境（攔截搜尋回應塞一筆）實跑 1280 / 390：收著只一行、展開可送單、無橫向捲動。code-review 兩軸 opus，修掉記號漏網、略過筆數被吞、重複推導式、措辭與命名，CONTEXT.md 補 **Set Aside**；未處理的記在票。plan §8.4 同步。全部檢查綠；bench auto_wrong 0；pytest 3597 過、1 失敗（`test_rss.py::TestTwoRoundsAtOnce::test_only_one_round_runs_and_neither_fails` 全套負載下兩個 coroutine 的先後反了，單獨跑 3/3 綠，與本票無關、未動）；vitest 1356；前端 e2e 35 | 下一張 M4 票 |

### 這張票的決定與偏差

- 2026-10-07 M4 票 49：**劇集不篩「讀起來像電影」的**（推翻票面第 1 條的後半）：沒有季集記號的劇集發佈是常態（`Title - 05`、`[01-12]`），`Movie` 又可能是 S00（brief §6.3 的 `special_kind`）；Sonarr 也沒有這一道（brief §20.16）。驗收只要求「劇集搜尋照常」。
- 2026-10-07 M4 票 49：**年份容許差一年，不是 Radarr 的完全相同**：Radarr 另認一個「第二年份」，Berth 的快照沒有；劇集用播出期間而不是首播年（票面沒分類型）。
- 2026-10-07 M4 票 49：**篩掉的是「收起來」，不是「略過」**：判斷只看發佈名、可能看錯，所以回整列（`set_aside`）讓人展開、照樣能送單；名字對不上的仍只報筆數。
