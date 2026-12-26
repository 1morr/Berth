---
status: done
phase: 2
feature: 解析與命名
needs: [012]
---
# 解析器骨架：benchmark、檔案分類與發佈名解析

`berth bench` 跑得起來並輸出報表；20 筆真實 torrent 語料與凍結的 TMDB 快照就位；檔案分類、CJK 正規化、發佈名解析與 Tags 渲染實作到位。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

`berth bench` 跑得起來並輸出報表；20 筆真實 torrent 語料與凍結的 TMDB 快照就位；檔案分類、
CJK 正規化、發佈名解析與 Tags 渲染實作到位。

順序照 `docs/progress.md` 的 M1 閱讀指引：**先寫 fixture 與 harness 再逐階段實作**。
benchmark fixture 就是 TDD 的紅燈（`mattpocock-skills:tdd`）。

票 01 量到一個 `normalize_cjk` 必須處理的寫法：**季號的全形羅馬數字**（`无职转生Ⅱ`、`Ⅲ`，
U+2160 起）與**不以空白收邊的半形羅馬數字**（`Mushoku Tensei II]`）。漏掉這兩種會讓整輪播出
被錯置成第一季（plan §4.1、`docs/research/anime-episode-source.md` §6.1）。

語料來源見 brief §20.4 的樣本清單：動漫 8、美劇 / 韓劇 8、電影 4。這一票只要求分類與 ReleaseInfo
正確，季集對應是票 06、目標路徑是票 07，所以此時 benchmark 大量落在 review / unmatched 是預期的。

## Done when

- [x] `tests/fixtures/parser/` 有 20 筆語料（動漫 8、美劇 / 韓劇 8、電影 4），格式同 plan §4.6，
      每筆附 `source_url`
- [x] `tests/fixtures/tmdb/` 有對應快照，錄一次即凍結（不在測試裡打外部）
- [x] `berth bench` 輸出整體與分類別（anime / tv / movie）的 `auto_correct`、`auto_wrong`、`review`、
      `unmatched_correct`、`extra_correct`，high 與 medium 的錯誤率分列
- [x] `tests/fixtures/parser/baseline.json` 建立；CI 有門檻檢查（`auto_wrong` 不得高於 baseline、
      `auto_correct` 不得低於 baseline 減 1 筆）
- [x] `classify` 對 20 筆語料的 kind 全對，含 `sample`（檔名含 sample 且 < 同目錄最大影片 10%）、
      `extra`（brief §6.2 的關鍵字與資料夾）、`disc` 的判定
- [x] `normalize_cjk` 抽出 `CjkHints` 的每個欄位，brief §6.2 列的每一種前綴與標記各有單元測試
- [x] `parse_release` 產出 `ReleaseInfo`；動漫六種集號模式（`- 01`、`[01]`、`01v2`、`E01` 無季、
      `01-12` 區間、`第01話`）各有測試
- [x] `Tags.render()` 依 brief §6.8 的順序與 token，`subs` 依 `CHS < CHT < JP < EN` 排序後以 `+` 連接
- [x] `parser/` 與 `naming/` 沒有任何 IO，import-linter 契約涵蓋
- [x] `berth bench` 寫進 README 的指令段
- [x] lint / type / test 全綠並貼指令輸出

## References

- plan §4.1（classify / normalize_cjk / parse_release / structure_hints）、§4.2、§4.6、§10；

## Evidence

舊流程在 `d88774e6`（2026-09-10）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

code-review（Standards / Spec 兩軸）留下的、**這一票沒有做**的事：

- **特典對不對得上 TMDB 的 season 0，目前只靠編號。** `frieren-7acg-bd-batch` 的 11 個特典
  在發佈裡是 `S00E01`–`S00E11`，TMDB 的 S0 卻把同一串「○○の魔法」排在 1,2,3,4,6,7,8,9,10,11,13
  （#5 與 #12 是別的特典）。brief §6.4 的規則是「顯式 `SxxEyy` → 直接採用並驗證該集存在」，
  照它走就是這個結果，檔名裡也沒有別的東西可以用。語料因此把這 11 筆記為 `medium` 而不是
  `high`，理由寫在 `tests/fixtures/parser/README.md`。**票 06 / 07 決定**要不要加一條靠集名或
  片長比對特典的規則；不加也要是個明說的決定。
- **語料缺兩種形狀**：`sample` 檔（掃過的 20 個真實 torrent 一個都沒有，現在的發佈幾乎不附）
  與多集檔（`S01E01E02`）。兩者的規則都有單元測試，但沒有語料。票 06 的驗收本來就要求
  「多集檔、合集、多季在語料裡各有涵蓋」，補在那裡。
- **`profile` 與 `min_confidence` 語料寫了但還沒有人讀**（`services/bench.py` 的 `Expected`
  刻意沒收它們）。票 06 的季集對應會用到 profile，信心下限也是那時候才有東西可比。

## 舊流程的資料

- 舊編號：M1 票 05（`.scratch/m1/issues/05-parser-skeleton.md`）
- 舊票的 Blocked by：~~01（季集來源決定 fixture 的 `expected` 與快照形狀）~~ 已解除
brief §6.1、§6.2、§6.3、§6.8、§6.9、§20.4

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-10 | 05 解析器骨架 | `berth bench` 跑得起來：**20 筆真實 torrent 的檔案清單**（動漫 8 / 非動漫劇集 8 / 電影 4，共 321 個檔案，逐筆附 `source_url`）與 **18 份凍結的 TMDB 快照**（`scripts/record_tmdb_snapshots.py` 走產品自己的路徑錄）就位；分類、CJK 正規化、發佈名解析與 `Tags.render()` 完成。**分類 321/321、語料寫下的 tag 128/128、`auto_wrong` = 0**，其餘 268 筆落在 review（季集對應是票 06，目標路徑是票 07，這是預期的）。票 01 量到的兩個羅馬數字寫法都有真實語料與單元測試釘住。import-linter 多一條「parser / naming 不得 import 會做 IO 的模組」，並實測拿掉守衛會紅。680 個後端測試綠燈 | `/implement docs/tickets/019-m1-06-parser-mapping.md` |

### 這張票的決定與偏差

- 2026-09-10 票 05：**語料的 `files[].path` 是相對於 torrent 內容根**（不含最外層資料夾），`torrent_name` 則是**索引站上的發佈標題**而不是 torrent 內部的根資料夾名。兩者各知道一半：CJK 的字幕語言與季號幾乎只寫在標題上（`简繁外挂`），集號只寫在檔名上，所以 `parse_release` 兩邊都跑再 `merge_release`。已寫進 plan §4.6。
- 2026-09-10 票 05：語料的 `expected` 多一個 **`kind`** 欄位（plan §4.6 的範例原本只有 action / 季集 / tags）。分類是第一層，錯在這裡後面每一層都白算，而它是這一票唯一量得到的東西。plan §4.6 已同步。
- 2026-09-10 票 05：benchmark 的桶從 plan §4.6 的五個加到**七個**（多 `missed`：該入庫的被丟成 unmatched / skip；`skipped`：雙方都同意可忽略）。理由是五個桶加起來不等於檔案數，那種報表會讓沒被數到的檔案看起來不存在。另加分類正確率與 tag 正確率兩欄——沒有它們，這一票做的三件事在報表上完全不會動。plan §4.6 已同步。
- 2026-09-10 票 05：`min_confidence` **不參與比對**。信心低於期望不是「做錯事」，只是少自動化了一點，那件事由 `review` 與 high / medium 誤判率各自回答；把它算進誤判會讓「保守」與「入錯」混成同一個數字。plan §4.6 已同步。
- 2026-09-10 票 05：`sample` 的大小比較**同目錄沒有別的影片時退回整包最大的那一個**（plan §4.1 原文只寫「同目錄最大影片 10%」）。真實發佈幾乎都把 sample 放在自己的 `Sample/` 資料夾裡，照字面只比同目錄的話這條規則永遠不成立。plan §4.1 已同步。
- 2026-09-10 票 05：**v0 語料裡沒有 sample 檔**——抓的 20 個真實 torrent 一個都沒有，現在的發佈幾乎不再附 sample（apibay 與 dmhy 各掃過數十筆）。規則改由 `tests/unit/test_parser_classify.py` 釘住，並記在 `tests/fixtures/parser/README.md`。多集檔（`S01E01E02`）同理，語料留給票 06 補。
- 2026-09-10 票 05：`extra` 的資料夾清單改為引用 brief §20.1 那一串 **Jellyfin 認得的 extras 資料夾名**（`Featurettes/`、`Behind the Scenes/`…），不只 brief §6.2 原本寫的 `SPs/` `Extras/` `Bonus/`。真實語料（`movie/psycho-featurettes`）的 17 個特典就放在 `Featurettes/`，而其中 5 個的檔名沒有任何關鍵字。brief §6.2 已同步。
- 2026-09-10 票 05：`disc` 是**整包**的判定而不是逐檔——`BDMV/` 與 `CERTIFICATE/` 是同一張碟的兩半，只標其中一半沒有意義。plan §4.1 已同步。
- 2026-09-10 票 05：`CjkHints.special` 用 `SpecialKind` enum 而不是 plan §4.2 原本寫的 `str`（`SP` 可能對得到 TMDB season 0，`NC` 一律進 extras，下一步不同）；`CjkHints` 另加 `matched`（認出來的原文，往上併進 `ReleaseInfo.matched_tokens`）。`ReleaseInfo` 不含 `season_hint_from_folder`——資料夾提示是 `structure_hints` 的輸出（票 06），兩個階段的產物不混進同一個型別。plan §4.2 已同步。
- 2026-09-10 票 05 查證：brief §20.4 標「未證實」的 **VCB-Studio 類 BD 包資料夾名**已用兩份真實 torrent metadata 確認，社群轉述的 `SPs/ CDs/ Scans/ Fonts/ Menu/` 只對了一半：VCB-Studio 有 `SPs/` `CDs/` `Scans/` 但**沒有** `Fonts/` 與 `Menu/`；DBD-Raws 是 `SP/` `PV/` `NCOP&NCED/` `menu/`（小寫）`Fonts/Fonts.zip`。兩份都成了語料。brief §20.4 已同步。
