---
status: done
phase: 2
feature: 解析與命名
needs: [018]
---
# 解析器：季集對應與信心

把 ReleaseInfo 對應到 Media 的季與集，並給出三級信心。這是 M1 最難的一段，也是 benchmark 數字第一次真的動起來的地方。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

把 ReleaseInfo 對應到 Media 的季與集，並給出三級信心。這是 M1 最難的一段，也是 benchmark 數字
第一次真的動起來的地方。

含資料夾結構提示、brief §6.4 的比對順序、三種絕對編號換算（episode group absolute、累計集數、
air_date 虛擬季 offset）各自產一個 Candidate 並附理由，以及 brief §6.5 的信心定義與批次一致性檢查。

票 01 已定案**維持 TMDB**，`ParseContext` / `MediaSnapshot` 不變。但票 01 量到的兩件事要做進來，
它們才是失敗率的主要槓桿（`docs/research/anime-episode-source.md` §7、plan §4.4）：

- **篇章名 → 季號**：九成的換算失敗是檔名只有「柱訓練篇」「最終季」「死滅迴游」這種篇章名而
  沒有季號。用 `MediaSnapshot` 的各季 `name`（TMDB 的 `season.name`）與 alternative titles 比對，
  命中就等同季號提示，另產一個 `strategy = arc_name` 的 Candidate，confidence 至多 medium。
- **「最終季 / Final Season」對到最後一季。**
- **`第二部分` / `Part.2` 當成 cour 偏移**：唯一「檔名有季號卻還是三家一起錯」的一類
  （`[星空字幕组][进击的巨人 第三季 第二部分 / Season 3 Part.2][01-10]`，正確答案是 S3E13–22）。
  看到這個標記就把同一季前面幾個 cour 的長度加上去。

plan §4.4 的虛擬季門檻維持 **180 天**（已被量測支持，調成 60 天會變差），不要順手改小。

做完這三條之後，順手看一下 benchmark 的季集失敗還剩什麼形狀：brief §10 的「什麼情況該回頭重看」
第 2 條就是拿這個當觸發條件（現在 provider 結構差異只佔 1%，主因是上面這些解析器缺口）。

## Done when

- [x] `structure_hints` 認得 `Season 2` / `S2` / `第二季` / `2nd Season` / `Part 2` / `Specials` /
      `SPs`，以及 `Subs/` `字幕/` 與其下的語言子資料夾
- [x] `map_episode` 依 brief §6.4 的順序產 `Candidate`，三種絕對編號換算各自產一個並附 `strategy` 與理由
      （**三種不在同一個分支**，見 Comments 第 1 條）
- [x] offset 偵測（季內 `air_date` 間隔 > 180 天切虛擬季）有測試；該策略的信心至多 medium
- [x] 上下文缺 Media 時做標題比對（正規化後比 `name` / `original_name` / alternative titles /
      translations，年份加權）
- [x] 多集檔、合集、多季（brief §6.6）在語料裡各有涵蓋並解對
- [x] `score` 實作 brief §6.5 的三級定義；批次一致性檢查（同模式、連續集號、數量吻合）有測試
- [x] `berth bench`：`auto_wrong = 0`，`auto_correct` 高於票 05 的 baseline（0 → 140）
- [x] baseline 更新，改善的數字寫在 commit message 的 body
- [x] anime 與 tv / movie 的數字分開報告
- [x] lint / type / test 全綠並貼指令輸出

## References

- plan §4.1（structure_hints / map_episode / score）、§4.3、§4.4；brief §6.4、§6.5、§6.6

## Evidence

舊流程在 `d8622110`（2026-09-10）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**做完的樣子**：`berth bench` 23 筆語料 333 個檔案，`auto_correct` 0 → **140**（語料寫下的
128 個 import 全對，加上票 06 新增的 12 個），`auto_wrong` **0**，`missed` **0**，
`unmatched_correct` 14。剩下的 126 個 review 是字幕（37）、特典的字幕（28）與整張 BD 原盤
（61），三者都要等票 07。

**這一票的決定**（每一條都寫進了 plan / brief / 語料 README）：

1. **絕對編號的三種換算不在同一個分支**（plan §4.4 已補）。`absolute_group` 與
   `absolute_cumulative` 是「只有集號」時的兩條路；虛擬季換算要有一個季號才索引得到那一輪
   播出，所以它掛在「檔名有季號但 TMDB 沒有這一季」那條路上。brief §6.4 另外提的
   「以**發佈時間**推測」需要索引站給的發佈時間，M1 的解析器拿不到（票 08 起才有），
   沒有它就只是換一種猜法——**刻意沒做**，票 08 接上 `published_at` 之後可以回頭補。
2. **季名要三輪語言**（`en-US` / `zh-TW` / `zh-CN`）。真實發佈寫的是「柱训练篇」，而 TMDB
   的英文季名是 `Hashira Training Arc`——只留一套字的話，plan §4.4 那條「九成失敗」的規則
   對它一個都不會命中。代價是 `tv/{id}` 多打一輪（只取季名，電影不打），`SeasonSnapshot`
   多一個 `names`，18 份快照重錄。實測見 brief §20.3。
3. **特典不靠集名或片長比對**（票 05 留下的問題）。檔名裡沒有集名，片長要 mediainfo。規則
   維持兩條：明說 `S00Exx` 就照它走但信心至多 medium，只寫 `[SP][01]` 這種自己的序號則是
   `unmatched`。理由寫在 `tests/fixtures/parser/README.md`。
4. **語料補三筆**：篇章名（鬼滅之刃 柱訓練篇）、cour 偏移（進擊的巨人 Season 3 Part 2）與
   單檔多集（`- 01-02` 的 `.ts`）。三筆都是先抓 `.torrent` metadata 解出檔案清單，
   `source_url` 逐筆可查。

**票 05 留下、這一票收掉的兩件事**：`min_confidence` 與 `context.profile` 現在都有人讀了
（前者是報表的第四欄，後者決定絕對編號換算的信心上限）。語料缺的 `sample` 仍然只有單元測試。

**code-review（Standards / Spec 兩軸）之後改的**：信心的順序與封頂收進 `domain`
（原本散在四個模組，其中一份順序還是反的）、特典自編號的判斷只留一份、季號的中文寫法在
`cjk` 與 `structure` 共用同一個 pattern、`match_media` 從「只有測試在用」接上生產路徑、
brief §6.5 的「數量明顯不符 → low」補上、區間的尾巴算不出來時降到 low（原本會靜默把多集檔
變成單集檔）、`_generic` 原本認不出 `第1季`。

**留給後面的票**：`match_subtitle` 與目標路徑（票 07）；`published_at` 到位後的虛擬季換算
（票 08 之後）；`title.match_media` 的候選池目前只有 `ParseContext.candidates` 這個入口，
真正把 TMDB 搜尋結果餵進去的是 M3 的 RSS。

## 舊流程的資料

- 舊編號：M1 票 06（`.scratch/m1/issues/06-parser-mapping.md`）
- 舊票的 Blocked by：05

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-10 | 06 季集對應 | `map_episode` / `structure_hints` / `match_media` / `score` 完成：**benchmark 的季集第一次真的動起來**——`auto_correct` 0 → **140**（語料寫下的 128 個 import 全對），`auto_wrong` **0**、`missed` **0**、信心達標 140/140。票 01 量到的三條槓桿都做進去了：**篇章名 → 季號**（佔失敗九成；為此 `SeasonSnapshot` 多一個 `names`，季名改取 `en-US` / `zh-TW` / `zh-CN` 三輪——真實發佈寫的是「柱训练篇」而英文季名是 `Hashira Training Arc`，只留一套字這條規則一次都不會命中）、**`第二部分` / `Part.2` 的 cour 偏移**（與虛擬季同一條 180 天規則；加上偏移超出該季就回頭照字面讀，於是「季內連號」與「每 cour 重數」兩種寫法用同一條規則都對）、**180 天虛擬季**。語料補三筆真實發佈（鬼滅柱訓練篇、進擊的巨人 S3 Part 2、單檔多集的 `Mizuiro Jidai - 01-02`），共 23 筆 333 個檔案。過程中抓到兩個票 05 的解析器缺口：`[01-13TV全集+SP]` 讓整包 13 集正片被當成特典（`merge_release` 不再補 `special_kind`）、`The_Final_Season[28]` 的 28 被 guessit 讀成季號。812 個後端測試綠燈 | `/implement docs/tickets/020-m1-07-naming-plan.md` |

### 這張票的決定與偏差

- 2026-09-10 票 06：**`SeasonSnapshot` 多一個 `names`（各季在 `en-US` / `zh-TW` / `zh-CN` 三輪的名字）**，
  `services/media.py` 對劇集多打一輪 `zh-CN` 詳情（只取季名，電影不打）。plan §4.3 / §4.4 / §8.3 已補，
  實測記在 brief §20.3。理由：plan §4.4 的「篇章名 → 季號」是 M1 票 01 量到的最大槓桿（佔失敗九成），
  而真實發佈寫的是簡體篇章名（`鬼灭之刃 柱训练篇`），TMDB 的英文季名是 `Hashira Training Arc`——
  只留英文的話那條規則對它一個都不會命中。18 份凍結快照因此重錄。
- 2026-09-10 票 06：**絕對編號的三種換算不在同一個分支**，推翻 plan §4.1「三法各產一個 Candidate」
  的字面讀法（plan §4.4 已補）。`absolute_group` 與 `absolute_cumulative` 是「只有集號」時的兩條路；
  虛擬季換算要有一個季號才索引得到那一輪播出。brief §6.4 另外提的「以**發佈時間**推測」需要索引站給的
  發佈時間，M1 的解析器拿不到（票 08 起才有 `published_at`），沒有它就只是換一種猜法，**刻意沒做**。
- 2026-09-10 票 06：**特典不靠集名或片長比對**（票 05 留下的決定）。檔名裡沒有集名、片長要 mediainfo，
  加了只是換一種猜法。規則維持：明說 `S00Exx` 照它走但信心至多 medium（字幕組的特典編號與 TMDB 的
  S0 編號不保證一致），只寫 `[SP][01]` 這種自己的序號則是 `unmatched`。寫進 `tests/fixtures/parser/README.md`。
- 2026-09-10 票 06：`ParseContext` 多一個 `candidates`（`media` 缺席時可以比對的作品）。plan §4.3 已補。
  理由是票的驗收要求「上下文缺 Media 時做標題比對」，而解析器沒有 IO——候選只能由呼叫端遞進來。
  M1 沒有人填它（Job 一律帶 Media），真正的使用者是 M3 的 RSS。
- 2026-09-10 票 06：`merge_release` **不再從 torrent 名補 `special_kind`**。`[01-13TV全集+SP]` 說的是
  「這一包裡有特典」而不是「這個檔案是特典」，原本會讓整包 13 集正片被判成 unmatched（語料實測）。
- 2026-09-10 票 06 code-review：信心的順序與封頂散在四個模組（`mapping` / `score` / `planner` /
  `bench`），其中 `bench` 那一份的順序還是反的。收進 `domain`（`CONFIDENCE_ORDER`、`AUTO_APPLIED`、
  `at_most`、`at_least`），四處各一份的狀況結束。
- 2026-09-10 票 06 code-review：**區間的尾巴算不出來時降到 low**。原本 cour / 虛擬季 / 絕對編號三條路
  在「檔名說 01-02 但換算後的 02 落在別季」時會靜默把多集檔變成單集檔——少入一集與入錯一集一樣看不見。
- 2026-09-10 票 06 code-review：補上 brief §6.5 的「影片數量與 TMDB 集數明顯不符 → low」。一季十二集卻
  對出二十個檔案時，是哪一個檔案讀錯了看不出來，所以整季一起進 review。
