---
status: done
phase: 2
feature: 解析與命名
---
# 動漫季集來源定案（TVDB 研究）

brief §10 的【研究】「TVDB 作為 anime profile 的季集來源」定案。抽 10 部動漫（要涵蓋 split-cour、連續兩季、長篇累計編號、劇場版接續正篇這幾種形態），量化字幕組實際使用的編號換算到三種來源的失敗率：TMDB 季集、TVDB default(aired) season、TVDB absolute。以數字決定 anime profile 的季集來源要不要換。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

brief §10 的【研究】「TVDB 作為 anime profile 的季集來源」定案。抽 10 部動漫（要涵蓋 split-cour、
連續兩季、長篇累計編號、劇場版接續正篇這幾種形態），量化字幕組實際使用的編號換算到三種來源的
失敗率：TMDB 季集、TVDB default(aired) season、TVDB absolute。以數字決定 anime profile 的季集
來源要不要換。

這張票**沒有產品程式碼**，但它決定 `media` 表的欄位與 `map_episode` 的形態，所以排在所有會碰
`media` 或解析器的票之前。採用 TVDB 的形態已在 brief §10 寫好：Media 主鍵維持 `tv:<tmdb id>`，
`media` 加 `tvdb_id` 與 `episode_source`，只有 `anime` profile 的 Route 用 TVDB 編號並要求該媒體庫
裝 TVDB 插件。

用 `mattpocock-skills:research`，輸出放 `docs/research/`。

## Done when

- [x] 10 部動漫的樣本清單與挑選理由寫在 `docs/research/`，每一部附三種來源的季集對照表
      （`docs/research/anime-episode-source.md` §1、§2；樣本固定在 `scripts/experiments/anime_sample.json`）
- [x] 三種來源各自的換算失敗率有數字（TMDB 8.0% / TVDB aired 7.6% / TVDB absolute 7.6%，
      7,833 筆真實釋出），失敗案例逐條寫出是哪一種形態造成的（§6.1–§6.3）
- [x] 決定寫進 brief §10（【研究】改成【決定】：**維持 TMDB**）並附理由；§20.6 最後一條已劃掉
- [ ] 若採用 TVDB：plan §2.2 補 `media.tvdb_id` / `episode_source`、§4.3 的 `MediaSnapshot` 與 §8 補
      TVDB adapter；票 03、05、06 依此修訂並在票上註明改了什麼
      → **不適用**，量測結果是維持 TMDB
- [x] 若維持 TMDB：brief §10 寫明放棄理由與弱點對策（絕對編號換算 + review），票 03、05、06 不動
      → 放棄理由已寫（0.4 個百分點 vs 三道實作牆）。**弱點對策沒有照票寫的「絕對編號換算 +
      review」留著，而是依實測改寫**：絕對編號換算只影響 16% 的釋出、TMDB 在那一段只錯 4.4%，
      真正的弱點是檔名沒有季號（佔失敗的 91%）。**票 03、05、06 也不是「不動」**——見下一條
- [x] **偏離票的部分（推翻上一條的「票 03、05、06 不動」）**：03 與 05 解除 blocked-by（機械操作）；
      05 補「季號的全形羅馬數字」；06 補「篇章名 → 季號」「最終季 → 最後一季」「第二部分 /
      Part.2 當 cour 偏移」。理由是這三條是量測指出的**主要**槓桿（合計佔失敗的九成），
      不寫進票就會連同這份研究一起被忘掉。已記進 progress.md 的「偏差與決定」
- [x] 資料來源與查詢方式可重跑：`scripts/experiments/anime_episode_source.py`（含 `--self-test`
      與 `--discover`），指令在根 README，方法在研究文件 §3、§4
- [x] `docs/progress.md` 的「偏差與決定」已記一行

## References

- brief §10、§20.3、§20.6（最後一條）；plan §2.2、§4.3、§4.4

## Evidence

舊流程在 `f8eeacaf`（2026-09-09）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- **這張票沒有產品程式碼**，所以沒有跑 `/tdd`；換算器的正確性靠腳本內建的 `--self-test`
  （三個手算過的樣例：TMDB 併季、行銷季號 ≠ 播出輪次、劇場版佔掉一個 absolute）。
- **量測方法比原本設想的重**。票寫的是「量化字幕組實際使用的編號換算到三種來源的失敗率」，
  但「字幕組寫的 12 到底是哪一集」本身就要先解決。中途換過三次錨點（正篇序位 → TVDB
  absolute → 發佈時間校準），前兩次都會把模型自己的偏差算成 provider 的差異。最終方法與
  三道校準閘寫在研究文件 §4.1。
- **未量到的部分**（研究文件 §8）：Mikan 沒有 2013 年以前的番組，所以進擊的巨人 S1、
  航海王與柯南的早期 cour 沒有樣本；nyaa.si 在本機被 DNS 攔截，英語字幕組完全沒納入；
  9,392 集因為校準證據不足（BD 合集、補檔、小組）被捨棄。
- **順帶推翻 brief §20.3 兩處**：TMDB 的合併政策比原記載激進得多（連獨立的連續季也在併），
  而 TVDB 的 absolute 會把 OVA 與劇場版也編號（所以 absolute ≠ 正篇第幾集）。兩處已改。
- **plan §4.4 的 180 天門檻第一次有數字支持**（180 天 8.0% vs 60 天 9.7%），已寫進 plan。

## 舊流程的資料

- 舊編號：M1 票 01（`.scratch/m1/issues/01-anime-episode-source.md`）
- 舊票的 Blocked by：無 —— 可立即開工

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-09 | 01 動漫季集來源 | brief §10 的 TVDB【研究】結案：**維持 TMDB**。10 部動漫、7,833 筆真實字幕組釋出，TMDB 8.0% / TVDB aired 7.6% / TVDB absolute 7.6% —— 差 0.4 個百分點，而 TVDB 要付授權（ToS 禁止內建 key 轉讓）、Jellyfin 沒有絕對編號概念（要逐劇寫 `DisplayOrder`）、Skyhook 不能寫進產品三個代價。**真正的失敗主因與來源無關**：九成的失敗是檔名只有篇章名沒有季號（柱訓練篇、最終季、死滅迴游），已寫成 plan §4.4 的解析器需求並記進票 06。方法上換過三次錨點才穩：最後用 Mikan 的發佈時間把檔名數字釘到實際播出，再逐（輪次, 字幕組）校準偏移量。腳本 `scripts/experiments/anime_episode_source.py` 可重跑，研究文件 `docs/research/anime-episode-source.md` | `/implement docs/tickets/013-m1-02-openapi-types.md` |

### 這張票的決定與偏差

- 2026-09-09 票 01：brief §10 的【研究】結案為**維持 TMDB**，`media` 不加 `tvdb_id` / `episode_source`，不做 TVDB adapter。這條研究改在 M1 票 01 做，而不是 brief §20.6 原本要求的「M1 拆票前」—— 拆票時就已把它排成 M1 第一張票並讓票 03 / 05 / 06 等它，效果相同而不必在拆票流程外再開一輪。
- 2026-09-09 票 01：brief §10 的弱點對策改寫。原本寫「靠絕對編號換算 + review」，實測顯示絕對編號換算只影響 16% 的釋出、TMDB 在那一段只錯 4.4%；主要弱點是**檔名只有篇章名沒有季號**（佔失敗的九成）。plan §4.1 / §4.4 補上「篇章名 → 季號」與「最終季 → 最後一季」，plan §2.2 / §4.3 的快照補上各季 `name`。
- 2026-09-09 票 01：brief §20.3 兩處更正。（一）TMDB 的合併政策比原記載激進得多 —— 不只 split-cour，**獨立的連續季也在併**（咒術 3 季→1 季 59 集、Re:Zero 4 季→1 季 85 集、芙莉蓮 2 季→1 季 38 集、柯南 34 季→1 季 1213 集）。（二）**TVDB 的 absolute 會把 OVA 與劇場版也編號**（SPY×FAMILY 的劇場版 CODE: White 佔掉 absolute 38），所以 absolute ≠ 正篇第幾集，而字幕組數的是正篇。
- 2026-09-09 票 01：plan §4.4 的 180 天虛擬季門檻從「移植 AutoBangumi 的常數」升級為**有量測支持的決定**（180 天 8.0% vs 60 天 9.7%），並註明不要調小。
- 2026-09-09 票 01：實驗用 Sonarr 的 Skyhook 當 TVDB 資料來源（免 key），並對 thetvdb.com 網頁逐部驗過 10/10 一致。**但它不能寫進產品**（封閉自營、無 SLA、servarr 官方不支援第三方直打），已記在 brief §20.3。
- 2026-09-09 票 01 修正：研究文件 §5 把「TVDB 授權」寫成主要代價是**錯的**，已改。brief §20.3 早在 2026-09-07 就查證過 v4 key 免費自助、不帶 PIN 可讀，ToS 擋的只是「內建一把 key 發給所有使用者」，不擋「使用者自己申請一把填進 Berth」；後者與 TMDB 的做法對稱，在兩個 provider 之間不構成差異。決定不變（撐住它的是 0.4 個百分點、Jellyfin 同源、第二個 provider 的成本），但 §10 的理由與「回頭重看」第 4 條已據此改寫 / 撤銷。
- 2026-09-09 票 01：推翻票 01 自己的驗收條件「若維持 TMDB：票 03、05、06 不動」。實際改了三張票：03 與 05 解除 blocked-by（機械操作）；05 補「季號的全形羅馬數字」；06 補「篇章名 → 季號」「最終季 → 最後一季」「第二部分 / Part.2 當 cour 偏移」。理由是量測指出這三條合計佔失敗的九成，是比換 provider 大得多的槓桿，不寫進票就會連同這份研究一起被忘掉。票上保留原條文並註明偏離。
