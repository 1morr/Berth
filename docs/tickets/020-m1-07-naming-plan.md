---
status: done
phase: 2
feature: 解析與命名
needs: [019]
---
# 命名引擎、字幕比對與 Plan 產生

解析器的最後一段：外掛字幕附掛到影片、命名模板產出目標路徑、`plan()` 組出完整的 Import Plan。做完之後 benchmark 就是拿目標路徑在比對，M1 的入庫票才有東西可以套用。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

解析器的最後一段：外掛字幕附掛到影片、命名模板產出目標路徑、`plan()` 組出完整的 Import Plan。
做完之後 benchmark 就是拿目標路徑在比對，M1 的入庫票才有東西可以套用。

命名模板已在 M0 票 04 的實驗後**凍結**（plan §5、brief §20.6 / §20.7），本票照著實作，不重新設計。
`AiPlanner` 的介面在這一票定好（plan §4.5），M1 的實作是 `NullAiPlanner`。

## Done when

- [x] `naming/` 依 plan §5 的凍結模板產出相對於 Route 目標的路徑；作品資料夾、季資料夾、劇集檔、
      電影檔、外掛字幕、extras 六種各有測試
- [x] `sanitize` 移除 `/ \ : * ? " < > |` 與控制字元、連續空白合一、去尾端 `.` 與空白、
      整體 ≤ 200 bytes（UTF-8），有邊界測試
- [x] `episode_title` 缺 / 空 / 符合 `^Episode \d+$` 時省略，長度上限 80 字元
- [x] 電影檔名在 ` - ` 之前與資料夾名一字不差（**含 `[tmdbid-{id}]`**），有測試釘住這條實測結論
- [x] `match_subtitle` 依 brief §6.7 的順序附掛；語言由後綴或資料夾決定，都缺時看 `CjkHints`；
      字幕檔名用 `{影片主幹}.{SUBTOKEN}.{lang}` 且不用 `zh-Hant`（10.10 不認得）
- [x] `plan()` 為每個影片選最佳 Candidate、產出目標路徑、處置 extras 與 unmatched
- [x] 衝突偵測（brief §6.4 第 5 點）有測試。**§7.8 的「與帳本既有版本重複」不在這一票**：
      帳本要到票 12 才存在，而解析器沒有 IO——理由寫進 plan §4.1，追蹤在下面的 Comments
- [x] `berth bench` 連目標路徑一起比對；`auto_wrong = 0`，baseline 更新
- [x] `AiPlanner.propose(context, files, rules_plan) -> Plan | None` 介面定義完成，M1 是 `NullAiPlanner`
- [x] lint / type / test 全綠並貼指令輸出

## References

- plan §4.1（match_subtitle / plan）、§4.5、§5；brief §6.7、§7.1–§7.8

## Evidence

舊流程在 `ebaabc7a`（2026-09-10）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**做完的樣子**：`berth bench` 連目標路徑一起比對，`auto_wrong` **0**、`auto_correct` **140**
（與票 06 相同，加上路徑之後一筆都沒掉）、`subtitle_correct` **37**（語料寫下的外掛字幕全部
掛對）、`extra_correct` **41**；review 從 98 掉到 61，剩下的 61 個全是 `movie/your-name-bdmv`
的光碟檔。878 個後端測試綠燈。

**這一票決定的四件事**（理由都在 `docs/progress.md` 的「偏差與決定」）：

1. **`naming` 移到 `parser` 之下**：`plan` 階段要產出目標路徑，而衝突偵測比的就是那條路徑。
2. **衝突改比目標路徑**，不再比（季, 集）：同一集不同 tags 的檔案本來就該並存（brief §7.7），
   简繁分軌與 1080p / 720p 同包都是常態。票 06 的 `score._duplicated` 因此刪掉。
3. **字幕的語言由字幕自己決定**，不看 torrent 名；配對的第二條規則接受語言資料夾。
4. **benchmark 多一個 `subtitle_correct` 桶**，baseline 多守 `extra_correct` 與 `subtitle_correct`
   ——字幕或 extras 整批掉出來時 `auto_wrong` 一格都不會動。

**code-review（Standards / Spec 兩軸）之後改的**：長集名會把 tags 從尾巴截掉（同一集的兩個版本
被截成同一個檔名，於是彼此衝突、一個都進不去）、長標題的電影檔名不再以資料夾名開頭（Jellyfin
會當成兩部片）、`sanitize` 的「去尾端 `.`」誤傷了 `It Didn't Have to Be Magic...` 這種集名、
`stem` 與 basename 各寫兩份、`_attach` 的死分支、`GUARDED` 的欄位名沒有測試守著、
80 字元集名上限沒有測試、`ruff format` 兩個檔案沒過。

**留給後面的票**：

- **brief §7.8 的「與帳本既有版本重複 → `duplicate`」**：帳本要到票 12 才存在，而解析器沒有 IO，
  看不到既有 Entry。這一票做完的是同一包裡的衝突（brief §6.4 第 5 點）。plan §4.1 已寫明。
- **凍結的 `folder_name` 與快照的分歧**：`naming` 現在一律從 `MediaSnapshot` 算資料夾名，
  而票 09 之後 `media.folder_name` 會是凍結的那一個字串。兩者一旦分歧，電影的多版本判定就會斷
  （檔名前綴要與資料夾名一字不差）。票 11 / 12 接上 Plan 與 importer 時要決定由哪一邊供應
  ——六種模板全部經過 `folder_name()` 與 `_series_prefix()` 兩支，換來源只動這兩支。
- **`.default` 字幕旗標**：位置已經確定（`{SUBTOKEN}.default.{lang}`），但 M1 沒有東西決定得了
  哪一軌是預設。等有字幕語言偏好設定的那一票再產生它。
- **`AiPlanner` 的實作**：M4（plan §4.5）。`services/plan.py` 的輸入壓縮、schema 驗證、快取鍵、
  預算檢查也在那時候。

## 舊流程的資料

- 舊編號：M1 票 07（`.scratch/m1/issues/07-naming-plan.md`）
- 舊票的 Blocked by：06

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-10 | 07 命名與 Plan | `naming/` 的六種凍結模板、`match_subtitle`、目標路徑與衝突偵測完成：**Plan 第一次說得出「這個檔案會被寫到哪裡」**。benchmark 連目標路徑一起比對，`auto_wrong` 仍是 **0**、`auto_correct` **140** 不變，外掛字幕 37 筆全部掛對（新的 `subtitle_correct` 桶），review 從 98 掉到 61（剩下的全是 `your-name-bdmv` 的 61 個光碟檔）。`naming` 移到 `parser` 之下（衝突偵測比的就是目標路徑）；「兩個檔案同一集」不再一律進 review，改比檔名——简繁分軌與 1080p / 720p 同包本來就該並存（brief §7.7）。`AiPlanner` 介面與 `NullAiPlanner` 一併定好（plan §4.5）。869 個後端測試綠燈 | `/implement docs/tickets/021-m1-08-indexer-search.md` |

### 這張票的決定與偏差

- 2026-09-10 票 07：**`naming` 移到 `parser` 之下**（plan §1.3 原本把兩者並排，import-linter 因此
  禁止 `parser -> naming`）。理由是 plan §4.1 的 `plan` 階段本來就要產出目標路徑，而**衝突偵測比的
  就是那條路徑**——那個判斷跑在 `score` 之後、離不開命名。反向不成立，另加一條契約守著。
- 2026-09-10 票 07：**「兩個檔案對應到同一集」不再一律進 review**（票 06 的 `score._duplicated` 刪掉）。
  brief §6.4 第 5 點說的是同一（季, 集, **tags**），而 §7.7 說同一集不同 tags 本來就該並存——简繁分軌
  與 1080p / 720p 同包都是常態。改比**目標路徑**：那正是「會不會蓋掉對方」的定義，而 tags 已經在檔名裡。
  brief §6.4 第 5 點已同步。
- 2026-09-10 票 07：**字幕的第二條規則接受語言資料夾**（`繁體/`），不只 brief §6.7 寫的 `Subs/` `字幕/`；
  語言後綴另外收 ISO 639-2 式的 `.Cht` `.Chs` `.Jpn` `.Eng`（真實語料 `tv/gto-2026-magicstar` 寫的就是
  這一種）。同一集對到兩個以上的影片時**不選**——多版本並存時這一份字幕是誰旁邊的那一個，路徑沒有說。
  brief §6.7 已同步。
- 2026-09-10 票 07：**字幕的語言不看 torrent 名**。`附官方日英简繁中字幕` 說的是這一包有四種字幕，
  不是這一個檔案有四種——照 `merge_release` 的結果命名的話，四個 `.srt` 會全部變成 `.CHS+CHT+JP+EN.zh`。
  影片的 tags 仍然照舊用 torrent 名補（那一欄問的正是「這個發佈帶了哪幾種字幕」）。
- 2026-09-10 票 07：**`.default` 旗標在語言碼之前，而且 M1 不產生它**。plan §5 原本寫
  `{SUBTOKEN}.{lang}[.default]`，但 M0 票 04 實測的是 `.CHT.default.zh.ass`，brief §20.1 抄的官方格式
  也是 `<flags>.<language>`——原文的順序是抄錯的。至於產不產生：M1 沒有任何東西決定得了哪一軌是預設
  （沒有字幕語言偏好設定），寫死一個只是猜。plan §5 已同步。
- 2026-09-10 票 07：**標題自己帶著同一個年份時不再接一次**。TMDB 上真的有 `GTO (2026)` 這種標題
  （語料 `tv/gto-2026-magicstar`），照字面套模板會產出 `GTO (2026) (2026) [tmdbid-325022]`。只有**同一個**
  年份才算重複——`Show (1999)` 的 2020 重製版那兩個數字說的是兩件事。plan §5 已同步。
- 2026-09-10 票 07：benchmark 多一個 **`subtitle_correct`** 桶（七格 → 八格），baseline 多守
  `extra_correct` 與 `subtitle_correct` 兩格。理由是**字幕或 extras 整批掉出來時 `auto_wrong` 一格都
  不會動**，只守兩個數字的話那種退步在 CI 上看不見。plan §4.6 已同步。
- 2026-09-10 票 07：語料的 `expected` 多一個 **`target`** 欄位，`import` / `extra` / `subtitle` 必填、
  其餘必空，兩種都比。它是拿語料**自己寫的期望**（action / 季集 / tags）套凍結模板算出來的，
  不是抄解析器的輸出——抄輸出的話語料只會證明解析器與自己一致。plan §4.6 與語料 README 已同步。
- 2026-09-10 票 07：brief §7.8 的「與帳本既有版本同 tags → `duplicate`」**沒有做**，也做不了：帳本
  在票 12 才存在，而解析器沒有 IO。這一票做完的是同一包裡的衝突（brief §6.4 第 5 點）。記在票的 Comments。
- 2026-09-10 票 07 code-review：**長集名會把 tags 從尾巴截掉**。200 位元組上限原本只保護副檔名，
  於是同一集的兩個版本（只差 group）被截成**同一個檔名**——而 tags 正是它們唯一的差別（brief §7.7），
  結果兩個都被判衝突、一個都進不去。改成三段式：`SxxExx` 與 tags 一個字都不能少，可以捨的只有集名。
- 2026-09-10 票 07 code-review：**長標題的電影檔名不再以資料夾名開頭**。`folder_name` 與檔名各自
  截在不同的位置（一個扣副檔名一個不扣），於是 ` - ` 之前差了幾個字——那正是 Jellyfin 判「同一部片
  的多版本」的依據（brief §7.2）。電影檔名改成**不截**：前綴少一個字就不是同一部片，寧可超出上限
  （與側掛字幕同一個例外，兩者都仍低於 ext4 的 255）。
- 2026-09-10 票 07 code-review：**`sanitize` 的「去尾端 `.`」不該套在後面還要接東西的片段上**。
  `It Didn't Have to Be Magic...` 是 TMDB 的集名原文（語料 `anime/frieren-7acg-bd-batch`），
  而 `Foo..mkv` 的結尾是 `v`——Windows 擋的是**檔名**以 `.` 結尾，不是名字中間有點。
  清理與去尾端因此拆成兩支，資料夾名走去尾端那一支。
- 2026-09-10 票 07 code-review：側掛字幕**刻意超出 200 位元組**的例外寫進 plan §5；
  brief §6.7 補上 `.default` 的位置與「M1 先不產生」；plan §4.1 補上「brief §7.8 的帳本重複不在
  解析器」的理由——原本只是把「重複」兩個字刪掉，那是把決定藏起來。
