---
status: done
phase: 2
feature: 下載與入庫
needs: [020, 023]
---
# planner_runner：完成 → Import Plan

torrent 完成之後自動讀 mediainfo、跑解析、產生 Import Plan 並持久化，Job 依信心走向 `importing`或停在 `review`；Job 詳情頁看得到逐檔的決定、信心與理由。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

torrent 完成之後自動讀 mediainfo、跑解析、產生 Import Plan 並持久化，Job 依信心走向 `importing`
或停在 `review`；Job 詳情頁看得到逐檔的決定、信心與理由。

`metadata_ready` 時就先跑一次 pre-plan（`plans.status = preplan`），所以下載中就看得到預估。

M1 沒有審核 UI（Review Queue 是 M2），停在 `review` 的 Job 就是停在那裡並把原因說清楚。

## Done when

- [x] `plans` 與 `plan_items` 表與 migration，欄位依 plan §2.3
- [x] `planner_runner` 事件驅動（queue）+ 每 60s 掃 `completed`；例外不讓迴圈死掉
- [x] mediainfo adapter：`probe()` 回 duration / 寬高 / codec / bit depth / 音軌語言 / 字幕軌；
      失敗不阻擋，Plan 只少一個訊號（有測試）
- [x] 時長 < 5 分鐘的「正片」被 mediainfo 降為 `extra`（plan §4.1）
- [x] `metadata_ready` 時跑 pre-plan 並寫 `plans.status = preplan`
- [x] `completed` → `planning`：全 high / medium 且 Route 允許 → `importing`（`auto`）；
      否則 → `review`（`pending_review`），兩條路徑各寫對應的 event
- [x] Route 的 `medium_auto_import = false` 時 medium 進 review
- [x] planning 前若 TMDB 快照超過 6 小時則刷新
- [x] `GET /api/plans/{id}`；Job 詳情頁顯示逐檔決定、信心與理由（M1 唯讀，逐列編輯是 M2）
- [x] 同一個 job 重跑 planning 不產生重複的 plan item（重入測試）
- [x] `POST /jobs/{hash}/replan` 可手動重跑
- [x] 對比 ≥ 4.5:1；zh-Hant 與 en 並列
- [x] lint / type / test 全綠並貼指令輸出

## 驗證

```
$ uv run ruff check . && uv run ruff format --check .
All checks passed!
237 files already formatted

$ uv run mypy
Success: no issues found in 179 source files

$ uv run lint-imports
Contracts: 6 kept, 0 broken.

$ uv run pytest -q
1145 passed in 209.31s (0:03:29)

$ uv run berth bench
23 fixtures, 333 files
category  files  classify  tags     confidence  auto_correct  auto_wrong  review  missed  unmatched_correct  extra_correct  subtitle_correct  skipped
anime     175    175/175   82/82    82/82       82            0           0       0       42                 24             26                1
tv        75     75/75     55/55    55/55       55            0           0       0       0                  0              11                9
movie     83     83/83     3/3      3/3         3             0           61      0       0                  17             0                 2
overall   333    333/333   140/140  140/140     140           0           61      0       42                 41             37                12
high: 0/83 wrong (0.0%)  medium: 0/57 wrong (0.0%)

$ pnpm -C web lint && pnpm -C web typecheck && pnpm -C web test
Test Files  16 passed (16)
     Tests  213 passed (213)
```

**實跑**（`--scenario plan`，2026-09-11）：qBittorrent 是替身，其餘全是真的——真的 TMDB 快照
（SPY×FAMILY 兩季、集名 `OPERATION STRIX` 進了目標檔名）、真的 poller、真的 planner、真的
mediainfo。送兩包進去：三集的批次走到 `importing`（`auto`、5 個檔案要入庫、high 5），
OST 那一包走到 `review`（`pending_review`、`low_confidence`）。按下「重新規劃」之後 plan id
不變、item 數不變、`created_at` 換成重算的時間（重入）。

無障礙實測（playwright，1280px 與 390px × 深淺兩主題共四輪）：147 個文字節點**最差 5.71:1**、
低於 4.5 的 0 個；390px 無頁面層級橫向捲動。英文版整塊讀得完，畫面上沒有任何一條 i18n key。

## References

- plan §3.1（planning 段）、§3.2（planner_runner）、§4.3、§4.5、§8.7、§11.2（T1.6 前半）；

## Evidence

舊流程在 `f50fad28`（2026-09-11）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

這一票**沒有做**、或做法與票上字面不同的地方（每一條都記在 `docs/progress.md` 的「偏差與決定」）：

- **`unmatched` 不擋自動入庫**（plan §3.1 已回寫）。照「全 high/medium」的字面它會擋——但那不是
  低信心，是一個已經做完的決定（brief §7.6），而動漫批次幾乎每包都夾著一兩個發佈方自己編號的 SP。
- **Plan 畫在 `/jobs` 的就地展開區**，不是 `/jobs/:hash`（票 09 拍板不另建那一頁）。plan §7 的
  `/jobs/:hash` 仍然留給 T1.7 的完整 Job 詳情。
- **Plan item 的理由不走 i18n**：它們是解析器產生的英文句子（帶著檔名片段與數字），畫面原樣顯示
  並標 `lang="en"`。要翻譯得先把理由變成封閉集合的 code + 參數——那是 M2 Review Queue 的形狀。
- **`job_files.release_info_json` 這一票不填**（plan §3.1 說 planning「更新 `job_files`」）：只填
  `kind` 與 `mediainfo_json`。逐檔的 `ReleaseInfo` 是 `planner._decide` 的中間值，服務層自己再算
  一次會與解析器分岔，而 M1 沒有東西讀它。
- **brief §6.8 的「resolution 以 mediainfo 為優先」還沒接上**：`MediaInfoSummary` 已經存了寬高，
  但 Tags 的 `resolution` 仍然只從發佈名讀。接上要一張「高度 → token」的門檻表，而猜錯的代價是
  磁碟上的檔名。等有真實案例（實測到發佈名說謊）再做。
- **`list_jobs` 的 N+1 多了一支**：`_view` 現在每列多一次 `SELECT plans.id`（原本就有 route /
  media / user 三次）。一頁四十列在 SQLite 上仍然是微秒級，但整支 `_view` 值得在 M2 的 Review
  Queue（同一份清單要帶更多東西）一起改成批次查詢。
- **`.impeccable/design.json` 比 `DESIGN.md` 舊**（hook 提醒）：那是票 10 留下的，`/impeccable
  document` 要在設計系統定稿時跑，留給票 15 的里程碑收尾。

## 舊流程的資料

- 舊編號：M1 票 11（`.scratch/m1/issues/11-planner-runner.md`）
- 舊票的 Blocked by：07（解析器要能產出完整 Plan）、10（Job 要走得到 `completed`）
brief §6.5

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-11 | 11 planner_runner | `plans` / `plan_items` 兩張表、`planner_runner`（事件驅動 + 每 60s 掃 `completed` **與 `planning`**）、mediainfo adapter、pre-plan、`GET /api/plans/{id}`、`POST /jobs/{hash}/replan`，以及下載列表展開區裡的「匯入計劃」——**Plan 第一次真的落地**：逐檔的處置、信心、季集、目標路徑與理由都存得下來也看得見。**沒有人在場的那一段接上了**：下載完成 → 讀 mediainfo → 解析 → 建 Plan → 全 high/medium 就自己走向 `importing`，否則停在 `review` 並說得出三種理由中的哪一種。mediainfo 對**真的檔案**驗（`tests/fixtures/mediainfo/two-second-episode.mkv`，ffmpeg 造的 17 KB Matroska），並當場記下 libmediainfo 的兩個坑：`duration` 在 General 上是 int、在 Video 上是 str，而讀得完但沒有影像軌的檔案不丟例外——所以「有沒有影像軌」才是「這是不是影片」的判準（brief §20.4）。`--scenario plan` 讓這一整段實跑得起來（qBittorrent 是替身但**真的把檔案寫進 save path** 並報成 100%）：三集的批次自動入庫、OST 那一包停在待審核、按「重新規劃」後 plan id 與 item 數都不變。1145 個後端測試 + 213 個前端測試綠燈，`berth bench` 的 `auto_wrong` 仍是 0 / `auto_correct` 140；四輪無障礙實測（1280px 與 390px × 深淺）最差 5.71:1、390px 無橫向捲動。順帶把 plan T1.9 的四條技術債逐條過完：三條已完成，剩下的「一個媒體庫多條 Route」留在票 14 | `/implement docs/tickets/025-m1-12-importer-ledger.md` |

### 這張票的決定與偏差

- 2026-09-11 票 11：**一個 Job 只有一列 `plans`**（`job_hash` 上是 unique index），plan §2.3 的欄位表沒說。重跑 planning 把它整份改寫而不是再長一列：不然 `GET /api/plans/{id}` 要先回答「哪一個 id 才是現在那一份」，而 `plan_items` 會在每次重跑之後多一份重複的決定（票上的重入驗收）。上一份留在時間線；`created_at` 因此是**算出這一份的時間**。已回寫 plan §2.3。
- 2026-09-11 票 11：**`unmatched` 不擋自動入庫**。plan §3.1 寫的是「全 high/medium 才 `importing`」，而 unmatched 一律是 low——但那不是低信心，是一個**已經做完的決定**（brief §7.6：這是一個節目，但它不是 TMDB 上的任何一集，檔案留在 complete 原位）。動漫批次幾乎每一包都夾著一兩個發佈方自己編號的 SP，擋下去等於 §11.2 T1.6 的「三種類型各一部不經人工入庫」永遠達不到。它仍然數進 `summary.low`，畫面上看得見。已回寫 plan §3.1，並有一條釘住的測試。
- 2026-09-11 票 11：**pre-plan 不在 poller 那一輪做**，由 `planner_runner` 下一輪補（plan §3.1 把它寫成 `metadata_ready` 的副作用）。理由是那一輪的失敗理由不該綁在一起：poller 一輪要為幾十筆 job 做事，而 pre-plan 要讀快照、跑解析器；poller 的一輪失敗會退避到 5 分鐘，而那與「這一包對不對」無關。已回寫 plan §3.1。
- 2026-09-11 票 11：**掃描包含 `planning`，不只 `completed`**（plan §3.2）。Berth 在算到一半時被關掉的話那一列會停在 `planning`，只掃 `completed` 就再也沒有人會碰它。同理 `POST /replan` 收 `completed` / `planning` / `review` 三種，**`importing` 不收**——那一份計劃已經被採信，而 importer 正照著它動檔案（票 12）。
- 2026-09-11 票 11：**迴圈之間的提示是一個沒有內容的喚醒訊號**（`services/hints.py`），不是 plan §3.2 寫的 `asyncio.Queue`。同一段的下半句是「DB 狀態才是真相；程序重啟後由定時掃描補上」——而掃描本來就找得到同一批 job，佇列裡那個 hash 因此不帶任何資訊，只留下三個要回答的問題（重複的 hash 去不去重、滿了丟哪一筆、重啟之後裡面那幾筆誰來補）。已回寫 plan §3.2。
- 2026-09-11 票 11：**一筆 Job 算計劃時爆掉不拖累同一輪的其他人**（code-review 前自己抓到）。迴圈那一層本來就接了例外，但那個接法會讓這一輪剩下的 job 全部跳過——而掃描照 `added_at` 排，所以一筆解析不了的 torrent 會停在 `planning` 並在每一輪都排最前面，後面那幾筆永遠等不到自己的計劃。
- 2026-09-11 票 11：**mediainfo 是模組層函式（形狀同 `adapters/fs.py`），不是 `ServiceClientFactory` 的一員**。它沒有位址、沒有憑證、沒有連線可以握——它讀的是這台機器上的一個檔案。`probe()` 同步，由 `services/plan.py` 以 `asyncio.to_thread` 呼叫（libmediainfo 是 C 函式庫，呼叫的那一刻整條執行緒都在等，而同一個迴圈也是 SSE 的來源）。
- 2026-09-11 票 11：`FileEntry` 多一欄 **`duration_s`**（plan §4.2 的欄位表沒有），**`None` 是「還沒量」不是 0**：pre-plan 那一輪檔案還在下載，而分類器拿它把短的正片降為 extra——分不開的話下載中的每一個檔案都會在預估裡變成 extra。解析器仍然沒有 IO。已回寫 plan §4.2。
- 2026-09-11 票 11：**`PlanSummary` 住在 `domain/`** 而不是 `models/`（plan §2 說 `*_json` 的 model 集中在 `models/`）。理由與 `MediaSnapshot` 完全一樣：`api` 依契約不 import `models`（§1.3），而這一格 API 直接送出去。import-linter 當場抓到。已回寫 plan §4.2。
- 2026-09-11 票 11：**被 Route 政策擋下的 medium 保留 `target_path`**，推翻 plan §4.2 的「review 沒有目標路徑」。那一格回答的是「它會去哪裡」，而這條政策說的是「先問一句」不是「不知道」——季集是算得出來的，只差一次點頭。
- 2026-09-11 票 11：**`review` 那一條轉換不另外寫 `plan_generated`**（plan §3.1 的表把它放在 auto 那一條）。一個轉換一筆事件；`review_required` 自己帶同樣的計數加一個說得出下一步的理由。
- 2026-09-11 票 11：**`job_files.release_info_json` 這一票不填**（plan §3.1 說 planning「更新 `job_files`」），只填 `kind` 與 `mediainfo_json`。逐檔的 `ReleaseInfo` 是 `planner._decide` 的中間值，服務層自己再算一次會與解析器分岔，而 M1 沒有東西讀它。記在票的 Comments。
- 2026-09-11 票 11：**Plan 畫在 `/jobs` 的就地展開區**，不是 `/jobs/:hash`（`jobs-shape.md` §4 把 Plan 列在「不做」，因為票 09 拍板不另建那一頁）。M1 沒有第二個地方放它，而 plan §7 的 `/jobs/:hash` 仍然留給 T1.7 的完整 Job 詳情。已回寫 plan §7。
- 2026-09-11 票 11：**Plan item 的理由不走 i18n**，原樣顯示英文並標 `lang="en"`。它們是解析器產生的句子，帶著檔名片段與數字（`the release name says season 1`）；要翻譯得先把理由變成封閉集合的 code + 參數，而那是 M2 Review Queue 的形狀。推翻 CLAUDE.md「UI 文案一律走 i18n key」的字面，與「服務回的原文不翻譯」同一個道理。
- 2026-09-11 票 11：**這一塊 UI 不用信號色**（DESIGN.md 的 The One Meaning Rule）。處置與信心是分類不是狀態（The Role Is Not A State Rule），而那一列的狀態格已經塗過一次漆了；要人看的那幾列改用**線變重**（`rule-strong`），與失敗那一列同一種語彙。
- 2026-09-11 票 11：`JobOut` 多兩格 **`plan_id`** 與 **`replannable`**。前者讓畫面決定要不要去要那一份逐檔的決定（不必先打一次 404），後者與 `retryable` 同一個規矩——「這一筆現在按得了什麼」在後端算，前端不重算一份。
- 2026-09-11 票 11：**`JobHints` 在 lifespan 裡建，不是 `create_app`**（實測抓到）。它裡面是一個 `asyncio.Event`，而 Event 認第一次 await 它的那個事件迴圈——同一個 app 起兩次（`test_app.py` 就是這樣跑的）會拿到「bound to a different event loop」。迴圈與它同生同滅，所以它本來就屬於那一段。
- 2026-09-11 票 11 code-review：**`Contents` 型別**（檔案清單 + 內容根那一層）。原本三個呼叫端各算一次 prefix，而其中兩個是從整包算、一個是從「要下載的那些」算——使用者在 qBittorrent 上取消勾選了根目錄外的檔案時兩者會不一樣，後果是靜靜地查不到那一列 `job_files`（mediainfo 跳過、`job_file_id` 變 `None`）。
- 2026-09-11 票 11 code-review：時間線那三筆事件與展開區的計劃**共用同一組 i18n 鍵**（原本兩份字面相同的翻譯）；下載列表的「重試」與「重新規劃」收成同一個 `Action` 元件；三把沒有人用的 key 刪掉。
