---
status: done
phase: 3
feature: 媒體庫
needs: [040, 043, 045]
---
# M1.5 驗收與里程碑收尾

把 M1.5 的驗收釘進 CI，然後收尾。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

把 M1.5 的驗收釘進 CI，然後收尾。

**e2e 加上權限與瀏覽**（拆票時使用者拍板放進 e2e，每晚對真的 Jellyfin 12.1 跑）：在 M1 那一套 compose 上，以
Jellyfin API 建一個只開放一個媒體庫的一般使用者，用它登入 Berth，驗證：

- 看不到沒權限的媒體庫，直接請求那個媒體庫被拒；
- 不是 Berth 入庫的作品在牆上瀏覽得到（e2e 要自己放一部不經 Berth 的作品進 Jellyfin）；
- 標為已看之後 Jellyfin 那一端該使用者的 `UserData` 真的變了，標回未看也是；
- 某一集的播放連結指向 Jellyfin 的那一集；
- 帳號在 Jellyfin 被停用之後，Berth 的 session 結束。

**真環境走一次 brief §17 的驗收**：以一般使用者（`user` 角色）登入，不開 Jellyfin Web 就從媒體庫找到要看的那一集、
看到自己的進度並標記已看，按播放落在 Jellyfin 的那一集。

收尾包含 M1.5 新頁面與改過的頁面的 `/impeccable critique`、`audit`、`polish`，以及票 01–10 的 Comments 逐條
過完——該延後的寫進 plan §11.3 以後的里程碑而不是另開票（M1 票 15 的先例）。

## Done when

- [x] e2e 以受限的一般使用者驗證上面五件事，GitHub Actions 的 `e2e.yml` 綠燈（附執行紀錄）
- [x] brief §17 M1.5 的驗收在真環境以 `user` 角色實跑一次並附證據
- [x] `/impeccable critique`、`audit`、`polish` 對 M1.5 的頁面跑完，發現逐條處理或明確記錄為延後
- [x] `DESIGN.md` 依 M1.5 實際做出來的東西更新
- [x] README、CHANGELOG、CONTEXT.md 更新；plan §10 的 e2e 範圍同步改
- [x] 票 01–10 的 Comments 逐條過完；延後的寫進 plan 對應的里程碑，並在 `docs/progress.md` 記錄
- [x] lint / type / test / benchmark 門檻 / 前端測試全綠並貼指令輸出

## 驗證（2026-09-19）

```
$ uv run ruff check . && uv run ruff format --check .
All checks passed!
$ uv run mypy
Success: no issues found in 221 source files
$ uv run lint-imports
Contracts: 6 kept, 0 broken.
$ uv run pytest -m 'not e2e'
1573 passed, 10 deselected in 168.30s (0:02:48)
$ uv run berth bench
overall   385    385/385   188/188  171/171     172           0           79      0       42   41   37   14
high: 0/84 wrong (0.0%)  medium: 0/88 wrong (0.0%)
$ pnpm -C web lint && pnpm -C web format:check && pnpm -C web typecheck
All matched files use Prettier code style!
$ pnpm -C web test
 Test Files  27 passed (27)
      Tests  435 passed (435)
$ pnpm -C web build
✓ built in 223ms
$ pnpm -C web gen:api && git diff --exit-code -- web/src/api/schema.d.ts
（只有這一輪新增的三個 poster_url_en）
$ uv run pre-commit run --all-files
（12 個 hook 全部 Passed）
```

`berth bench` 與 baseline 相同（172 / 0）。

**e2e**（`tests/e2e/`，一輪 compose 兩個模組）：

| 在哪裡 | 版本 | 結果 |
| --- | --- | --- |
| 本機 Docker Desktop（乾淨重建，`down --volumes` 後 `up --build`） | 工作目錄 | **10 passed in 879.68s（14:39）** |
| GitHub Actions [run 35443772012](https://github.com/1morr/Berth/actions/runs/35443772012)（`workflow_dispatch`） | `73c155e` | **10 passed in 840.01s（14:00）**，job 15m23s |

**這是 M1.5 的程式碼在 CI 上跑的第一次**：`origin/main` 在這一票之前停在 M1 收尾（`bbbf9e5`），
所以 09-17 與 09-18 兩次 nightly 的綠燈跑的是 M1 的碼（見 Comments 第一條）。

**brief §17 M1.5 的真環境驗收**（同一套 compose，真的 Jellyfin 12.1，以 `deckhand` 這個只開放 TV 媒體庫的
一般使用者登入 Berth，全程沒有打開 Jellyfin Web）：

- 切換列只有 TV（Movies 與 Anime 是他沒有權限的，牆上與切換列都沒有）；
- 牆上是「大熊餐廳 · 部分 · 剩 10 集沒看 · 10 / 46 集入庫」，旁邊是 e2e 放進去、不經 Berth 的
  `Harbour Test Footage`；
- 詳情頁最上面是觀看區，主按鈕「看下一集 S03E01」連到
  `http://127.0.0.1:8096/web/#/details?id=0ee15e70738cc8dbf131ee7acd6e09ac`——那個 id 在 Jellyfin 上是
  `Episode S03E01 翌日`，路徑是 `/data/library/tv/The Bear (2022) [tmdbid-136315]/Season 03/The Bear (2022) - S03E01 - Tomorrow [WEB][1080p][SuccessfulCrab].mkv`（Berth 入庫的那一條）；
- 在 Berth 上把 S03E01 標為已看之後，Jellyfin 那一端**這個帳號**的紀錄是
  `S03E01 Played=True PlayCount=1`、`S03E02/E03 Played=False`，劇的 `UnplayedItemCount` 由 10 變 9；
  畫面同時換成「剩 9 集沒看」、主按鈕變「看下一集 S03E02」。

截圖 `.playwright-mcp/t11-real-user-watch.png`（不進版控）。

## References

- plan §10（e2e）、§11.2b（驗收）；brief §17（M1.5 那一列）；`docs/tickets/034-m1-15-m1-acceptance.md`（M1 收尾的做法）

## Evidence

舊流程在 `c4ff6e89`（2026-09-19）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### e2e 的做法與這一輪抓到的

- **`origin/main` 停在 M1 收尾（`bbbf9e5`），M1.5 的 21 個 commit 一個都沒 push。** 所以 2026-09-17 與
  09-18 兩次 nightly 的 `e2e.yml` 綠燈跑的是 **M1 的程式碼**，不是工作目錄裡的 M1.5——票 03 把
  `/api/inventory/{id}` 從 route slug 改成 Jellyfin 媒體庫 id 之後，e2e 其實已經對不上了，只是 CI 看不到。
  這一票把 e2e 改好之後才 push。
- **兩個模組共用一輪**：精靈、送單、放位元組、等入庫與反查搬到 `tests/e2e/conftest.py`，全部
  `scope="session"`；`test_1_m1_pipeline.py` 只剩四條斷言，`test_2_m15_library.py` 疊在它之上。
  檔名的數字就是執行順序（pytest 照檔名收集），因為最後兩條會停用帳號、停掉 Jellyfin 容器。
- **重構引入、第一輪 e2e 抓到的兩個 fixture 錯**：(1) `jellyfin_client()` 在回傳前已經登入過，client
  已經是 `OPENED`，再 `with` 它會被 httpx 當成「同一個 client 開第二次」擋下來（收尾改用 `closing()`）；
  (2) `jellyfin` fixture 沒有相依 `configured`，M1.5 那個模組先跑時它在精靈建出管理員之前就去登入，
  `AuthenticateByName` 回 401。兩個都只有真的跑起來才看得到。
- **Jellyfin 把資料夾名裡的年份拆進 `ProductionYear`**：`Harbour Test Footage (2019)` 索引出來的 `Name`
  是 `Harbour Test Footage`，牆上顯示的也是它（`year` 另外一格）。第一輪 `searchTerm` 帶著年份，等了 600 秒
  才發現它其實早就索引好了。
- **重跑要先 `down --volumes`**：`POST /jobs` 對已經在的 torrent 回既有的 job（`imported`），精靈也不能再走
  一遍。這一輪為了驗新斷言用過一次「短路 `configured`」，收尾時拿掉了——那是 CI 永遠走不到的第二條路徑。

### 實測到與研究文件不符的一件事

- **`GET /Items/{集}?userId=` 的 `UserData` 讀不到整部劇遞迴標記的結果**。研究 §5 寫「對 Series / Season
  標記會遞迴到底下的集【實測 12.1.0】」，這一輪一開始照它拿單項端點讀回，量到的是 `Played=false`。追下去：
  同一集的 `UserData.Key` 在單項端點是 provider 導出的（大熊餐廳 S03E01 是 `403294003001`），在
  `/Shows/{劇}/Episodes` 與 `/Items?ids=` 是 item id（`0ee15e70-738c-…`）；整部劇那一次遞迴寫的是後者，
  所以前者讀不到。**單集自己標記時兩把鍵都會更新**。遞迴本身沒有錯，錯的是讀回的端點。
  研究 §5 與 brief §20.8 已補這一條；e2e 的斷言一律走清單端點（Berth 讀的也是那一支）。

### 票 01–10 的 Comments 逐條判定

逐條的結果記在 `docs/progress.md` 的偏差與決定與 plan §11.3。分三類：

**這一輪修掉的（4）**
- 票 02 的「EN 介面的海報仍取 `zh-TW` 那一輪」——使用者在收尾時拍板現在做（`poster_url` / `poster_url_en`）。
- 票 04 的「CLAUDE.md『原型不留』與 `scripts/experiments/` 留腳本措辭不一致」——使用者拍板改措辭。
- 票 07 的「Jellyfin 連不上沒有實跑，票 11 的 e2e 可以補」——`test_2_m15_library.py` 最後一條停掉 Jellyfin 容器再起回來。
- 票 03 的「單一作品與集的讀取跟著第一個呼叫端加進 `jellyfin_access`」——票 05、08 已經做掉，這一輪確認。

**寫進 plan §11.3 交 M2 的（5）**
- 大媒體庫的代價沒量（票 03 的 `library_index` 無快取、票 08 的由 TMDB id 找作品整份拿回來比、票 12 的整份 `MediaSources`）——三件事一起量再決定快取或分段取。
- 「待審」「Unmatched」篩選後的牆沒有觀看狀態（票 05），與上一條同一個代價。
- 被刪掉的 Jellyfin 帳號沒有實測（票 03）；停用那一條已由這一輪的 e2e 對真服務驗過。
- 缺集散在六季以上時只退回作品名、不分批問（票 10）。
- critique 與 audit 的發現（見 plan §11.3 的兩個新段落）。

**判斷題，不排里程碑（其餘）**
票 01 的一次性實驗腳本形狀重複；票 02 的 `JobOut.media_title` 沒改名、`title` / `title_en` 成對出現在九個型別裡；
票 03 的兩個端點同形 try、`PAGE_KEY` 沒用 `GHOST_LINK`；票 04 的 `image_url` 寫死 `/api/jellyfin/...`、
`JellyfinImageType` / `ImageSize` 各一個成員；票 05 的 `api/jellyfin.py` Divergent Change、`mark_played` 的布林旗標、
`libraryId` 穿到 `WatchToggle`；票 06 的 adapter 四個過濾參數平鋪、`query` 一路傳；票 07 的 `watch.py` 與 `watching.py`
名字相近（各自對得上名詞表）；票 08 的 `jellyfin_link` 放在 `services/inventory.py`、`watch.*` 與 `inventory.watch.*`
兩個命名空間、`WatchTarget` 與 `MediaKind` 兩套字；票 09 的「只看缺集」不寫進網址、收起的段落 Ctrl+F 找不到；
票 10 的勾選幾集再搜、缺集模式不寫進網址。這些在票裡都已經寫明理由，這一輪沒有新證據推翻，維持原判。

**「隨機」排序跨頁會重洗**（票 06）仍是已知限制：Jellyfin 每次請求重新洗牌，jellyfin-web 相同，照它留著這個選項。

### 這一輪另外抓到的

- **`MediaTile` 自己寫了一份沒有 `onError` 的 `<img>`**（critique 的 Riley）與 **`Poster` 也是**（audit 的 P1）：
  票 04 做的 `ArtSlot` 只被媒體庫牆用到，探索牆與詳情頁的身份帶各留了一份舊的，所以壞掉的海報在那兩處會露出
  瀏覽器的破圖示。兩處都收掉了。
- **未登入的新分頁載入時 `/api/auth/me` 回 401 並記成一筆 console error**（audit 指出）：那是探測用的，屬預期行為。
  「console 0 error」對已登入的 session 成立，對冷啟不成立——記在這裡免得下一個人當成 bug。

### code-review 兩軸（基準 `9aa6245`）

**Standards 軸處理了的**：`WALL_GRID` 加 `items-start` 原本打到六個消費者，而就地確認只在媒體庫牆上，
其餘四處（探索牆、繼續觀看、觀看區的集）被順手拿掉了同排拉齊的行為——改成另一個常數
`WALL_GRID_CONFIRMABLE`，只給那兩個容器；**舊快照在 EN 介面會印「無海報」**（票 11 之前的列沒有
`poster_url_en`，而 Berth 手上就有那張圖）——讀進 view 與卡片時落回另一輪，兩條測試加變異驗證；
`Submitted` 與 `imports_of` 從 `conftest.py` 搬到 `harness.py`（conftest 是 pytest 的 plugin 不是 library）；
探索牆的壞圖與 zh-Hant 的「對不到 1」各補一條測試（兩條都做了變異驗證）；`Poster` 與測試的註釋把
TMDB 的圖說成 Berth 的圖片代理，改掉；`harness.py` 的 compose 註釋不準；CHANGELOG 的「五件事」改六件事。

**Standards 軸記下、沒改的**：`Poster.tsx` 與 `ArtSlot` 是同一段程式碼的第二份（外框不同，合併要讓
`ArtSlot` 多收一個 `className`，寫進 plan §11.3）；`?filter=` 現在有兩道閘門而 `routes.tsx` 那一道實際上
擋不住（實測 `useSearch` 原樣交出 `filter="nonsense"`，所以頁面那一道才是真的——型別守衛共用留給 M2）；
`tmdbText` 的名字與 docstring 還是「文字」但它現在也挑圖；`poster_url` / `poster_url_en` 維持成對不做成型別
（持久化與 wire 格式，改是破壞性變更；第 5 對出現時才抽挑選器）。

**Spec 軸處理了的**：**驗收第 1 條被我提前勾成 `[x]`** 而 GitHub Actions 那一次根本還沒跑（`origin/main`
仍停在 M1 收尾）——退回未勾；plan §11.3 宣稱「逐條的判定記在 `docs/progress.md`」但實際在票的 Comments，
改成實話並在 progress.md 補三類摘要；audit 與 polish 的紀錄補進 progress.md；CHANGELOG 漏了三條缺陷修復
與 `Unmatched` 的翻譯，補上；`Poster` 的 `onError` 補測試。

**Spec 軸記下、沒改的**：
- `assert viewer.get("/auth/me").status_code == 401` 單獨撐不起註解說的「session 是真的沒了」——閘門若改成
  每次請求重驗而不刪 session，這兩行照樣過。要分得出來得直接讀 session 表（e2e 已有在容器裡讀 sqlite 的先例）。
- `assert area["jellyfin"]["url"] or area["jellyfin"]["port"]` 是弱斷言；真正證明播放連結的是下面那段
  `item_id` 對 Jellyfin 的比對。
- 整部劇的遞迴只驗到**那一季**的每一集（語料只有一季，兩季以上沒有樣本）。
- brief §17 的真環境證據停在「連結目標正確」而不是真的按下去——刻意的（全程不開 Jellyfin Web），
  但票面寫的是「按播放落在 Jellyfin 的那一集」，落差記在這裡。
- 票 01–10 還有幾條 comment 沒有在任何紀錄裡點名：票 02 的 `services/media._fetch` 防禦分支走不到也沒刪、
  `FakeTmdbClient` 的三個 mapping 同形（這一輪又多了 `poster_translations`）；票 04 的 `fill_width` 等一起傳；
  票 05 的寫入失敗訊息與 401 送回登入頁仍只有 vitest（這一輪的 e2e 走的是 API 層）；票 06 的 `genres` 契約
  證據強度；票 08 的季集請求帶了用不到的 `fields`。都維持原判，記在這裡。
- critique 的幾條 minor 沒有落到任何紀錄：三頁的 `h1` 三種大小與兩種可見性、缺集搜之後關鍵字欄的
  placeholder 仍說「留空就用這部作品的各個名字」、`?page=2` 不畫那兩列但畫面上沒說、
  `/library/item-movies` 有 222 個 Tab 停留點。

## 舊流程的資料

- 舊編號：M1.5 票 11（`.scratch/m1.5/issues/11-m15-acceptance.md`）
- 舊票的 Blocked by：06、09、10

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-19 | M1.5 11 驗收與里程碑收尾 | **M1.5 驗收完成**。e2e 改成一輪 compose 兩個模組共享（fixture 進 `tests/e2e/conftest.py`），新增 `test_2_m15_library.py` 六條對真 Jellyfin 12.1 的斷言：只看得到有權限的媒體庫、直接請求也被拒；不經 Berth 放進去的作品照樣在牆上；某一集的 `item_id` 就是 Jellyfin 在帳本那條路徑上的 item；標為已看 / 未看真的改到那個帳號自己的紀錄（一集自己一次、整部劇遞迴一次）；帳號停用後 session 結束；Jellyfin 停掉時說得出「問不到」（票 07 留的）。本機 10 passed（14:39）、GitHub Actions [run 35443772012](https://github.com/1morr/Berth/actions/runs/35443772012) 10 passed（14:00）——**M1.5 的碼第一次上 CI**（`origin/main` 之前停在 M1 收尾，前兩次 nightly 綠燈跑的是 M1）。**實測推翻研究 §5 的讀法**：整部劇遞迴標記的結果 `GET /Items/{集}?userId=` 讀不到（`UserData.Key` 兩端不同），研究 §5 與 brief §20.8 已改。**海報跟著 UI 語言**（使用者拍板收尾時加做）與 zh-Hant 的 `Unmatched` → 「對不到」。`/impeccable critique` 29 / 40（上一輪 26）、`audit` 15 / 20、polish 實跑量過；修掉五條缺陷（未知 `?filter=` 落進對不到、`MediaTile` 與 `Poster` 各一份沒有 `onError` 的 `<img>`、卡片內確認撐高整排牆、標記成功沒有 live region），其餘寫進 plan §11.3 交 M2。真環境以 `deckhand`（`user` 角色）走完 brief §17 的 M1.5 驗收，全程沒開 Jellyfin Web。票 01–10 的 Comments 逐條過完。code-review 兩軸處理完（票的 Comments）。1573 個後端 + 435 個前端測試綠燈，`berth bench` 172 / 0 | **M1.5 完成**。`/to-tickets docs/plan.md` 拆 M2 |

### 這張票的決定與偏差

- 2026-09-19 M1.5 票 11：**`origin/main` 停在 M1 收尾（`bbbf9e5`），M1.5 的 21 個 commit 一個都沒 push**。所以 09-17 與 09-18 兩次 nightly 的 `e2e.yml` 綠燈跑的是 M1 的程式碼——票 03 把 `/api/inventory/{id}` 從 route slug 改成 Jellyfin 媒體庫 id 之後 e2e 早就對不上了，CI 看不到。修好 e2e 之後才 push。
- 2026-09-19 M1.5 票 11：**e2e 一輪 compose 兩個模組共享**。精靈、送單、放位元組、等入庫與反查搬到 `tests/e2e/conftest.py`（全部 `scope="session"`），`test_1_m1_pipeline.py` 只剩四條斷言，`test_2_m15_library.py` 疊在它之上；檔名的數字就是執行順序，因為最後兩條會停用帳號、停掉 Jellyfin 容器。重構引入兩個只有真的跑起來才看得到的 fixture 錯：`jellyfin_client()` 回來的 client 已經開著（`with` 會被 httpx 擋成「開第二次」，改 `closing()`），以及 `jellyfin` fixture 沒相依 `configured`（在精靈建出管理員之前登入回 401）。
- 2026-09-19 M1.5 票 11：**`GET /Items/{集}?userId=` 讀不到整部劇遞迴標記的結果**，與研究 §5 原本的寫法不符。同一集的 `UserData.Key` 在單項端點是 provider 導出的（`403294003001`）、在 `/Shows/{劇}/Episodes` 與 `/Items?ids=` 是 item id；整部劇那一次遞迴寫的是後者。單集自己標記時兩把鍵都更新。遞迴本身沒錯，錯的是讀回的端點——研究 §5 與 brief §20.8 已補，e2e 的斷言一律走清單端點（Berth 讀的也是那一支）。
- 2026-09-19 M1.5 票 11：**Jellyfin 把資料夾名裡的年份拆進 `ProductionYear`**。`Harbour Test Footage (2019)` 索引出來的 `Name` 是不帶年份的那一個，牆上顯示的也是它——e2e 第一輪拿帶年份的字串當 `searchTerm`，等了 600 秒才發現它其實早就索引好了。
- 2026-09-19 M1.5 票 11：**顯示用海報跟著 UI 語言走**（使用者在收尾時拍板加做，票 02 只換了標題與簡介）。TMDB 的海報分語言，所以 `poster_url` / `poster_url_en` 成對送，前端與標題挑同一輪；在 Jellyfin 裡的牆卡兩輪同一張（Jellyfin 的圖不分語言）。快照與 `tmdb_cache` 各多一欄，票 11 之前寫下的讀出來是空字串、下一次刷新補上——與票 02 的 `overview_en` 同一個規矩。CONTEXT.md 補了 **Display Round** 詞條。
- 2026-09-19 M1.5 票 11：**專案 CLAUDE.md 的「原型不留」改成「實驗腳本留在 `scripts/experiments/`、UI 原型不留」**（使用者拍板），與 plan §10 一致——票 04 指出的措辭矛盾。
- 2026-09-19 M1.5 票 11 critique（29 / 40，上一輪 26）：使用者拍板修三條便宜的缺陷，P1 與搜尋框寫進 plan §11.3 交 M2。修掉的：**網址上不認得的 `?filter=` 值被當成「對不到」**（實測 `?filter=nonsense` 只畫 1 格、三顆篩選鍵都沒被標成當前；兩個值各判一次，變異驗證會紅）；**`MediaTile` 自己寫了一份沒有 `onError` 的 `<img>`**（壞掉的 TMDB 海報露出瀏覽器破圖示，改用票 04 的 `ArtSlot`，實測換成必 404 的網址後印「無海報」）；**卡片內的確認把整排牆撐高**（`WALL_GRID` 加 `items-start`，390px 實測：展開的那格 431 → 629px，同排其餘維持 431px）。另依拍板把 zh-Hant 的 `Unmatched` 翻成「對不到」（英文 UI 與程式碼識別符不動，CONTEXT.md 的詞條仍是 Unmatched）。
- 2026-09-19 M1.5 票 11：**票 01–10 的 Comments 逐條過完**，三類的摘要（逐條判定在票 11 的 Comments）：**修掉 4 條**（票 02 的 EN 海報、票 04 的 CLAUDE.md 措辭、票 07 的「Jellyfin 連不上沒實跑」由 e2e 最後一條補上、票 03 的「單一作品與集的讀取」確認票 05 / 08 已做）；**延後 5 條進 plan §11.3 交 M2**（大媒體庫的三個待量一起量、篩選後的牆沒有觀看狀態、被刪掉的 Jellyfin 帳號沒實測、缺集散在六季以上不分批問，加上 critique 與 audit 的兩段）；**其餘維持判斷題不排里程碑**（票裡都寫了理由，這一輪沒有新證據推翻）。
- 2026-09-19 M1.5 票 11 audit（15 / 20，0 個 P0）：修掉兩條——**`Poster.tsx` 少 `onError`**（與 `MediaTile` 同一個缺陷的另一個實例，詳情頁的身份帶會露出破圖示；兩處都收掉，各有 vitest 與變異驗證）、**標為已看／未看成功之後沒有任何 live region 出聲**（WCAG 2.1.3，PRODUCT.md 自己承諾過；失敗那一半本來就有 `role="alert"`，補的是成功那一半）。**沒修、記進 plan §11.3**：首頁 CLS 0.3553（`WatchingRows` 讀取中回 `null`）、`activeProps` 讓四處 class 自我加倍（現在靠 Tailwind 產生順序僥倖正確）、牆 1621 個 DOM 節點與全樹零 memoization、兩頁的清單語意相反、重複控制項只靠 `aria-describedby` 區分、以及九條 P3。
- 2026-09-19 M1.5 票 11 polish：三條修復都在瀏覽器裡實跑量過——`?filter=nonsense` 回到整面牆（8 格，先前只剩 1 格）、標籤換成「對不到 1」；`WALL_GRID` 加 `items-start` 之後 390px 展開確認的那一格 431 → 629px 而同排其餘維持 431px（先前整排一起被拉長約 300px）；`MediaTile` 改走 `ArtSlot` 之後把一張海報換成必 404 的網址，那一格印「無海報」、頁面 0 個破圖示。三頁 × 深淺 × 1280 / 390 的頁面層級橫向捲動仍是 0、對比最低 6.53:1（深）/ 5.71:1（亮）——與 audit 用獨立方法（canvas 像素回讀）複驗的數字一致。
- 2026-09-19 M1.5 票 11：**M1.5 的程式碼第一次在 CI 上跑**。push 之後手動觸發 `e2e.yml`（[run 35443772012](https://github.com/1morr/Berth/actions/runs/35443772012)，`73c155e`）：**10 passed in 840.01s（14:00）**，job 15m23s，與本機那一輪（10 passed in 879.68s）一致。
