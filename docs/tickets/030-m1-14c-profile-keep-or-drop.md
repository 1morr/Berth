---
status: done
phase: 2
feature: 解析與命名
---
# Profile 去留：補踩得到絕對編號分支的語料，量過再決定

Route 的 profile（`standard` / `anime`）在介面上叫「命名 profile」。2026-09-15 查證（票 14a 之後的對話）發現：

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

Route 的 profile（`standard` / `anime`）在介面上叫「命名 profile」。2026-09-15 查證（票 14a 之後的對話）發現：

- **它不影響命名。** brief §7.1 的劇集與動漫是同一套模板，`berth/naming/` 沒有任何一處讀它。
- 真正讀它的只有三處：
  1. `berth/parser/mapping.py` 的 `_from_number`：發佈只有集號、TMDB 上又不只一季時，把集號當絕對編號換算
     （`absolute_group`、`absolute_cumulative`）。`anime` 給 medium；Route 預設 `medium_auto_import`，所以會自動入庫。
     `standard` 給 low 並附理由 `absolute numbering is an anime convention; this route is not anime`，也就是送審核。
  2. `berth/services/search.py` 的 `search_titles`：`anime` 多問最新一季的 `<英文標題> Season N` / `<標題> 第N季`，
     佔掉排最後的別名。
  3. `berth/services/routes.py` 的 `_check_profile`：電影媒體庫的 Route 不收 `anime`（`profile_unsupported`）。

**用現有語料量過，profile 對解析結果零影響。** 語料 23 筆、333 個檔案，其中 13 筆是 `anime`。以四種組合重算：原樣、
每筆翻轉、全部 `standard`、全部 `anime`。逐檔的桶完全相同：

| auto_correct | auto_wrong | review | missed | unmatched_correct | extra_correct | subtitle_correct | skipped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 140 | 0 | 61 | 0 | 42 | 41 | 37 | 12 |

原因是第 1 點那一段在語料上**一次都沒走到**。以 monkeypatch 側錄，`_from_number` 被呼叫 34 次，每一次都在前面
「TMDB 只有一季」（`single_season`）的分支就回傳了。這與 brief §20.3 對得上：

- TMDB 近年連獨立的連續季也在併，例如咒術迴戰 3 季併成 1 季 59 集。
- 票 06 的篇章名、cour 偏移、虛擬季已經接住多數沒有季號的動漫發佈，那幾條都不看 profile。

所以 profile 現在是一個「使用者每建一條 Route 都要回答、卻量不出作用」的設定。這張票補上踩得到那一段的語料再量一次，
讓去留有證據。

## 怎麼做

1. **補語料。** 照 plan §4.6 的規矩：
   - 真實 torrent 的檔案清單、逐筆 `source_url`、`expected` 逐檔寫。
   - TMDB 快照用 `scripts/record_tmdb_snapshots.py` 錄一次凍結。
   - 出處與涵蓋範圍記進 `tests/fixtures/parser/README.md`。

   至少要有兩類：
   - **動漫、只有集號、TMDB 上多季。** 檔名沒有季號也沒有篇章名、集號超過第一季集數的真實發佈，長壽作品的絕對編號最典型。
     TMDB 合併季很激進，**候選作品先查快照，確認真的有 ≥ 2 個正規季**，不要憑印象挑。
   - **非動漫、只有集號、TMDB 上多季。** 這是反例，驗證 `standard` 擋的東西是不是真的會錯。先看韓劇
     `Show.E15.YYMMDD…-NEXT` 這種無季寫法：brief §6.4 規定它視為 Season 1，所以要找「其實是第二季以後」的那種。
     找不到就記下找過哪些。

   每一筆都要**證明真的走到絕對編號分支**：沿用下面實驗的側錄法，把命中的策略寫進研究文件。沒走到的那筆不算數，換一筆。
2. **把實驗做成可重跑的腳本** `scripts/experiments/profile_effect.py`，位置與慣例同 `anime_episode_source.py`：
   - 讀 `bench.load_corpus`，以 `dataclasses.replace(fixture, profile=…)` 產出四種組合（原樣 / 翻轉 / 全 `standard` / 全 `anime`）。
   - 用 `bench.score`、`bench._add`、`bench.render` 算報表，逐檔比對 `bench.bucket` 的差異。
   - 另外側錄 `mapping._from_number` 走到哪一個分支。
   - 不改 repo 裡的任何語料或程式碼。
3. **寫 `docs/research/profile-effect.md`。** 內容是四種組合的桶、逐檔差異、每筆新語料命中的分支。結論摘進 brief §6.4 或
   §20.4 並附連結。
4. **帶著數字請使用者拍板**：用 AskUserQuestion，推薦項放第一個，判準寫在問題裡。
   - **保留**：新語料上 `standard` 與 `anime` 在 `auto_wrong` 或 `auto_correct` 真的有差。例如非動漫反例在 `anime` 下自動入庫錯了、
     在 `standard` 下送審核。保留的話：
     - 介面上的「命名 profile」改成說得出實際作用的名字，zh-Hant / en 並列。
     - CONTEXT.md 的定義從「命名與解析偏好」改成實話。
     - brief、plan 同步。
   - **移除**：兩種 profile 在新語料上也沒有差。這張票**不做移除**，只開出後續票並列檔案清單，至少包含：
     - `routes.profile` 欄位與 migration。
     - API 形狀裡的欄位：`RouteIn`、`RouteEditIn`、`RouteSelectionIn`、`RouteOut`、`LibraryChoiceOut`。
     - 精靈與設定頁的 `ProfilePicker`。
     - `_check_profile` 與 `profile_unsupported`。
     - `ParseContext.profile` 與語料裡的 `context.profile`。
     - 搜尋的季號變體：改成對所有劇集都做，還是拿掉。
     - CONTEXT.md、brief、plan、PRODUCT.md。
   - **改成作品層級**：數字顯示有用，但「一條 Route 一個設定」的粒度不對，例如同一個媒體庫混著動漫與非動漫。這要另一輪查證
     （怎麼從作品本身判斷），同樣只開後續票，不在這張票做。
5. **更新 baseline。** 語料變了，`tests/fixtures/parser/baseline.json` 照 plan §4.6 更新，並在 commit 說明。`auto_wrong`
   不得上升；上升代表找到了解析器缺陷，另開票，不在這裡改解析器。

## Done when

- [x] 至少兩筆新語料：動漫絕對編號 ≥ 1、非動漫只有集號 ≥ 1（後者找不到時記下找過的作品與理由）。逐筆 `source_url`、
      TMDB 快照已錄、README 已記。
- [x] 每筆新語料走到 `_from_number` 絕對編號分支的側錄證據寫在研究文件。
- [x] `uv run python scripts/experiments/profile_effect.py` 可重跑，四種組合的報表與逐檔差異寫進
      `docs/research/profile-effect.md`，結論摘進 brief。
- [x] `uv run berth bench` 輸出已貼上；baseline 已更新；`auto_wrong` 沒有上升。
- [x] 使用者已拍板（保留 / 移除 / 改成作品層級），決定記進 `docs/progress.md`「偏差與決定」。
- [x] 保留：介面文案、CONTEXT.md、brief、plan 已改，前端測試綠。移除或改粒度：後續票已開、檔案清單已列、
      `docs/progress.md` 里程碑列的票數已更新。
- [x] `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run lint-imports && uv run pytest` 全綠，
      貼指令輸出。動到前端時再加 `pnpm -C web format:check && pnpm -C web typecheck && pnpm -C web lint && pnpm -C web test`。

**不做：**

- 移除 profile 或改成作品層級的實作：拍板之後另開票。
- 量搜尋季號變體的效果：要打真的索引站，替身量不出來；移除時怎麼處理由後續票決定。
- TVDB / anime-lists 當季集來源：brief §10 已結案。
- 為了讓 profile 有作用而改解析器規則。

## References

- plan §4.4（「絕對編號換算」那一條）、§4.6、§8.4（動漫 profile 的季號變體）；brief §6.4、§6.5、§20.3（TMDB 合併季、

## Evidence

舊流程在 `ebfdcc27`（2026-09-16）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**拍板（2026-09-16）**：第一輪「保留並改名 / 改成作品層級 / 移除」三選一，使用者的回答是「我會想盡可能簡單，可以移除他的同時
讓他能夠自動使用正確的方法嗎」——票面三個選項都沒有這一條。帶著 scratchpad 原型的數字問第二輪，定案：移除 profile，
絕對編號換算改由兩條證據決定信心；季號搜尋變體對所有劇集。《死神》缺陷票排在 15 之前。實作拆成 14d、14e（研究 §6）。

**指令輸出**（2026-09-16）：

```
$ uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run lint-imports && uv run pytest
All checks passed!
268 files already formatted
Success: no issues found in 200 source files
Contracts: 6 kept, 0 broken.
1320 passed in 217.65s (0:03:37)

$ uv run berth bench
28 fixtures, 368 files

category  files  classify  tags     confidence  auto_correct  auto_wrong  review  missed  unmatched_correct  extra_correct  subtitle_correct  skipped
anime     206    206/206   111/111  111/111     111           0           2       0       42                 24             26                1
tv        79     79/79     57/57    55/55       55            0           2       0       0                  0              11                11
movie     83     83/83     3/3      3/3         3             0           61      0       0                  17             0                 2
overall   368    368/368   171/171  169/169     169           0           65      0       42                 41             37                14

high: 0/83 wrong (0.0%)  medium: 0/86 wrong (0.0%)
```

baseline：`auto_correct` 140 → 169（新語料的 29 個動漫檔），`auto_wrong` 0 不變。前端沒動，沒跑 pnpm。
`profile_effect.py` 的完整輸出貼在研究文件附錄 A。

**測試抓到的**：`tests/unit/test_bench.py` 的 `CORPUS_SHAPE` 釘著語料組成（動漫 11 / 劇集 8 / 電影 4），補語料之後紅了。
改成 14 / 10 / 4。

**語料外沒收的**：Erai-raws《死神》相剋譚 01–14（研究 §4）。以動漫 Route 收錄會讓 `auto_wrong` 0 → 14，票面規定另開票，
檔案清單與正解抄進 14d 當紅燈。

## code-review（兩軸）

**Standards 軸**——修掉的：

- CHANGELOG 沒記新指令、語料與 baseline（全域 CLAUDE.md、plan §0）：`### Added` 補兩條。
- `profile_effect.py` 的 `measure` 沒呼叫 `bench._check_pairing`，語料指錯快照不會炸：補上。
- `Call.branch` 用裸字串：改 `Literal["single_season", "absolute"]`。區間摘要的變數 `first` 與 `Call.first` 同名異義：改名 `converted`。
- `scripts/experiments/README.md` 開頭兩句沒提 14c 與 brief §19 / §20.4：改掉。
- brief §20.4 的 `guessit` `date_year_first` 只寫實測、沒有來源：context7 查到官方 CLI 說明並附連結；最小測試由 14d 的驗收要求。

**Standards 軸**——留著的：`measure` 自己組 `Report`、逐檔再跑一次 `plan`（解析器跑兩遍）。票面指定用 `bench.score` 算計數，
而 `score` 不回逐檔結果；腳本在 14e 會刪，不為它改 `bench`。

**Spec 軸**——修掉的：

- 研究文件只有摘要數字，缺八個桶的完整報表與逐檔差異（票面「內容是四種組合的桶、逐檔差異」）：加附錄 A，直接取腳本輸出。
- 14e 的檔案清單漏了 brief §10 的措辭、`adapters/indexer/__init__.py` 的 docstring、CHANGELOG：補上。
- 14d 寫《死神》的快照「已錄」，但 `tv-30984` 不在 repo，檔案清單也不在：改成「還沒錄」，14 個檔案的路徑與位元組數抄進票裡；
  研究 §4 與 §6.1 註明那兩張表從 repo 重跑不出來、由 14d 重量。

## 舊流程的資料

- 舊編號：M1 票 14c（`.scratch/m1/issues/14c-profile-keep-or-drop.md`）
- 舊票的 Blocked by：無硬相依（2026-09-15 插入，排在 14b 之後、15 之前：結論若是移除或改名，精靈與 Route 設定頁的 UI 會變，
票 15 的 UI 收尾要審的是定案之後的樣子）

Sonarr 的 Series Type）、§20.4（樣本清單、韓劇 `E01` 無季）；`tests/fixtures/parser/README.md`；
`docs/research/anime-episode-source.md`；CONTEXT.md 的 **Profile** 與 **Library Route**

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-16 | 14c Profile 去留 | **補上走得到絕對編號換算的 5 筆真實語料，profile 的作用第一次量得到**：SPY×FAMILY 26–37、MHA 139、航海王 1089–1104（動漫，`anime` 下 29 檔自動入庫且全對、`standard` 下全送審核），Home and Away 8214（非動漫，累加換成 S37E32，正解 S37E39——`anime` 下會入錯）、超人回來了 E079（非動漫，換算正確，`standard` 卻擋掉）。正解都以 TMDB 快照的播出日與集名對發佈檔名的日期或其他發佈組的標記判定，不是從檔名推的。**TMDB 的航海王第 22 季沿用官方集數當 `episode_number`**，只有 absolute group 換得對。`scripts/experiments/profile_effect.py`（四種組合、逐檔比桶、側錄 `_from_number`）可重跑：原樣 169 / 0、全 standard 140 / 0、全 anime 170 / 1。語料外的 Erai-raws《死神》相剋譚 01–14 在 `anime` 下 14 檔入錯，照票面沒進語料。**使用者拍板移除 profile**，改由兩條證據決定換算信心（集號 ≤ 第一季集數、檔名播出日對不上 → 送審核；scratchpad 原型 170 / 0），季號搜尋變體對所有劇集；插入 14d（解析器，死神當紅燈）、14e（端到端拿掉欄位）。baseline `auto_correct` 140 → 169。code-review 兩軸：補 CHANGELOG、研究文件補完整報表與逐檔差異、14d 抄進死神的檔案清單、14e 清單補三處、腳本補 `_check_pairing`；測試抓到語料組成的斷言沒跟上。1320 個後端測試綠燈 | `/implement docs/tickets/031-m1-14d-absolute-numbering-evidence.md`（新 session），之後 14e、15 |

### 這張票的決定與偏差

- 2026-09-16 票 14c：**使用者拍板移除 Route profile**（brief §19 新列，`docs/research/profile-effect.md` §6）。補了 5 筆走得到絕對編號分支的語料之後，profile 的差別量得到（原樣 169 對 / 0 錯、全 `standard` 140 / 0、全 `anime` 170 / 1），但「是不是動漫」預測不了換算對錯。票面三選一裡沒有「移除但自動用對的方法」，使用者要的是這個：改由兩條證據決定換算信心（集號 ≤ 第一季集數、檔名播出日對不上 → low），原型 170 / 0；季號搜尋變體對所有劇集都做。實作拆成 14d（解析器）與 14e（端到端拿掉欄位），票 15 多兩個相依。
- 2026-09-16 票 14c：語料外的 Erai-raws《死神》相剋譚 01–14 在 `anime` 下 14 檔自動入錯（每 cour 重數 + 羅馬字篇章名對不上 TMDB 季名）。照票面「`auto_wrong` 上升就另開票」**沒有進語料**，資料與正解寫進 14d 當紅燈；使用者選 14d 排在 15 之前。
- 2026-09-16 票 14c 收尾後：使用者要求 14d 動工前先量規則 1（集號 ≤ 第一季集數 → 送審核）的代價——它會把多季作品第一季的無季號發佈也送審核，而那個量沒人量過。14d 新增第 1 步：用票 01 的 7,833 筆以發佈時間判定過正解的發佈，數規則 1 擋下的對與錯，並試「標題有認不出的多餘字」能不能把兩者分開；B（擋下的錯）一筆都不漏才收窄規則 1。brief §19、研究 §6.3 已同步。
- 2026-09-16 票 14c：`profile_effect.py` 與同目錄其他實驗腳本不同，**import `berth`**（它量的就是 Berth 的解析器與語料）。推翻 `scripts/experiments/README.md`「只用標準庫」的慣例，已在那份 README 註明例外；14e 連同腳本一起刪。
- 2026-09-16 票 14c：新語料的兩筆非動漫不寫 `min_confidence`（只有集號該不該自動入庫正是這一票量的問題）；航海王合集裡兩支沒有編號的特別篇寫 `unmatched`（TMDB 是 S00E28 / E29，但只有集名說得出來，同 brief §7.6 的判準）。`tv-2354.json`（Home and Away）一份 1.4 MB，是唯一換算會錯的非動漫反例，所以留著。
