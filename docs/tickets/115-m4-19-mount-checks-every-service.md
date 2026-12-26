---
status: done
phase: 6
feature: 安裝精靈
---
# 掛載檢查涵蓋每一台：qBittorrent 看不看得到、補法指對容器、404 說出原因

- **既有 qBittorrent 沒掛 `/data` 看不出來。** `bad-qbittorrent`（只掛 `/downloads`）接上後，頁 3 選 Movies 時
  `download_path`「qBittorrent 的路徑 Berth 看得到 `/data/torrent/complete/movies`」綠燈——那個目錄是 category
  那一步 Berth 自己先 `mkdir` 的（`berth/services/routes.py:885`），檢查只在 Berth 容器裡 `stat`（`:910-913`），
  既有那一台必過，正是同一段註解（`:869-871`）警告的「什麼都沒驗到」。硬鏈接測試也只在 Berth 裡做。實際下載會寫進
  qBittorrent 容器自己的檔案層，要到入庫才出事。
- **補法指錯容器。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼（2026-09-30 精靈審查，接 `berth-existing/broken` 實測）

- **既有 qBittorrent 沒掛 `/data` 看不出來。** `bad-qbittorrent`（只掛 `/downloads`）接上後，頁 3 選 Movies 時
  `download_path`「qBittorrent 的路徑 Berth 看得到 `/data/torrent/complete/movies`」綠燈——那個目錄是 category
  那一步 Berth 自己先 `mkdir` 的（`berth/services/routes.py:885`），檢查只在 Berth 容器裡 `stat`（`:910-913`），
  既有那一台必過，正是同一段註解（`:869-871`）警告的「什麼都沒驗到」。硬鏈接測試也只在 Berth 裡做。實際下載會寫進
  qBittorrent 容器自己的檔案層，要到入庫才出事。
- **補法指錯容器。** 既有 Jellyfin 的媒體庫在 `/movies`（`bad-jellyfin-elsewhere`）：`library_path` 紅，原文
  `/movies is not visible from the Berth container ([Errno 2] …)`，手動步驟開頭「berth 容器少了這條路徑的掛載」並附
  `berth: volumes: - ${DATA_ROOT}:/data`（`web/src/components/routeChecks.ts:62-63` 對兩條檢查固定給 berth）。Berth 早就有
  `/data`，照做沒用；該改的是 Jellyfin。
- **「新的 Berth 路徑」失敗時說不出原因。** Berth 先在自己容器 `mkdir /data/library/movies`，再請 Jellyfin
  `POST /Library/VirtualFolders/Paths`；Jellyfin 沒掛 `/data` → 404，Jellyfin log 寫 `The path does not exist`，Berth 只留
  `POST /Library/VirtualFolders/Paths: 404`（`berth/adapters/http.py:149-150`）。補法還建議「在 Jellyfin 自己的媒體庫設定裡
  手動加這一條」（同樣會失敗），連結用的是 `http://host.docker.internal:58097/...`，瀏覽器開不了。只試了 Movies 就停，沒說
  TV Shows 沒做；失敗後留下空目錄。
- **頁 3 的媒體庫清單是頁 1 的快照**（`routes.py:179-204` 不現查，只有加 Berth 路徑會刷新 `jellyfin.py:428`）：使用者在
  Jellyfin 改了掛載或路徑，精靈裡看不到。
- **既有模式的寫入目標預設選「你既有的資料夾」**，與旁邊「不想讓它寫進你既有的資料夾…」的說明方向相反。
- **`library_path` 要求媒體庫的每一條路徑 Berth 都看得到**（`routes.py:922-938`）：brief §16.4 的做法是舊路徑不動、
  加一條 Berth 路徑，但寫入目標選了新的 Berth 路徑時，舊的 `/movies` 仍讓這一項紅。要定：只驗寫入目標，還是全部都驗
  （Berth 讀 Inventory 需不需要看得到舊路徑——查 `services/inventory.py` 的用法再定）。

## Approach

1. **qBittorrent 那一側的探針**（先 `mattpocock-skills:prototype`，腳本留 `scripts/experiments/`，結論寫 brief §20.2）：
   候選是 Berth 在分類的 save path 寫一個小檔、做成 .torrent、以 `skip_checking=false`＋該 save path 加進 qBittorrent，
   看它校驗後的進度是不是 100%，再連同 torrent 移除（不刪檔以外的東西）；不可行再退到「全域 `save_path` 與分類路徑在
   不在 qBittorrent 回報的同一棵 `/data` 底下」的推斷。選定後加成 Route 檢查的一項（或併進 `download_path`），既有與
   套件內都跑。
2. **補法依失敗的那一台給**：`library_path`、`probe_visible` 失敗 → Jellyfin 的 volumes 片段；qBittorrent 探針失敗 →
   qBittorrent 的；`hardlink` 的 `EXDEV` 才是 berth 自己。套件內與既有分開寫（既有的片段是「你的那份 compose」）。
   說法沿用 TRaSH：單一 `/data` 掛載，別分開掛 `/downloads`、`/movies`。
3. **加 Berth 路徑失敗**：轉述 Jellyfin 回的原因（`The path does not exist` → 「Jellyfin 看不到 `<路徑>`：它沒掛 `/data`」）；
   拿掉「手動加」建議；連結改用瀏覽器開得了的位址（既有 Jellyfin 的 `base_url` 裡的 `host.docker.internal` 換成頁面自己的
   hostname，或不給連結）；多個媒體庫逐個試、逐個回報；失敗時把剛建的空目錄刪掉。
4. **頁 3 進頁時重讀 Jellyfin 媒體庫**（或加一顆重新讀取），不再只靠頁 1 的快照。
5. **既有模式的寫入目標預設「新的 Berth 路徑」**；使用者要寫進既有資料夾要自己選。
6. **定 `library_path` 的範圍**（上面最後一條），把決定寫進 plan §9.5；若改成只驗寫入目標，同一 commit 改 brief。

## Done when

- [x] 探針的 prototype 腳本在 `scripts/experiments/`，結論（含 qBittorrent 4.4.5 與 5.2.3 各自的行為）寫進 brief §20.2
- [x] 整合測試：qBittorrent 看不到分類路徑時 Route 紅、理由指名 qBittorrent；看得到時綠（雙向）
- [x] 前端測試：`library_path` 紅而 Jellyfin 是既有 → 片段是 Jellyfin 的；探針紅 → qBittorrent 的；`EXDEV` → berth 的
- [x] 整合測試：加 Berth 路徑 404 時錯誤帶 Jellyfin 的原因、剛建的目錄被刪；兩個媒體庫都回報
- [x] playwright 對 `berth-existing` 實跑：`bad-qbittorrent`（`:58081`）接上後頁 3 紅在 qBittorrent 那一項、說出它少了
      `/data`；`bad-jellyfin-elsewhere`（`:58097`）的補法指名 Jellyfin；`good/` 一路綠。附截圖或文字結果
- [x] 全部檢查（`pre-commit run --all-files`）、test、前端 e2e 綠燈

## References

- `docs/research/wizard-review-2026-09-30.md`；brief §16.4（同主機、同容器路徑、不做 remote path mapping）、

## Evidence

舊流程在 `eeff2248`（2026-09-30）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**2026-09-30 實作（session 紀錄在 progress.md）**

- 探針：`scripts/experiments/qbittorrent_visibility_probe.py` 對 4.4.5 與 5.2.3 各跑一輪，結論在 brief §20.2
  （停住加入不會自己校驗；看得到 100%、看不到 0%、權限不足 `error`；temp path 不影響；兩版都會觸發「完成時執行
  外部程式」）。做成 `RouteCheck.download_visible`，排在 `download_path` 之後。
- 票面第 3 條「轉述 Jellyfin 回的原因」做不到原樣：12.1 對加不上的路徑只回 404 `Error processing request.`，
  媒體庫不存在也是同一句（brief §20.7 再測）。改成送之前先寫探測檔、`ValidatePath` 問它，看不到就是
  `jellyfin_cannot_see`，畫面說「Jellyfin 看不到 <路徑>：它沒掛 /data」。
- 第 6 條定案：`library_path` 只驗寫入目標（plan §9.5、brief §16.4 已改）。

**playwright 實跑（受測 Berth 在容器裡：`berth:t19-wip` 從工作樹 build，`DATA_ROOT` 指 `berth-trial/data`，
容器 `berth-t19`、port 28383、子網 172.24.0.0/16；三輪各用全新的 `/config`；跑完 down 掉、刪目錄與 image，
berth-existing 還原到實測前的快照）**

- `good/`（ok-jellyfin + ok-qbittorrent）：Movies 預選 `/data/library/movies`，「建立並檢查」之後 6 / 6 通過
  （分類已經是這樣、`/data/torrent/complete/movies` Berth 看得到、qBittorrent 讀得到探測檔、寫入目標看得到、
  Jellyfin 看得到探測檔、硬鏈接 dev=69 同一個 inode）。
- `bad-qbittorrent`（`:58081`，只掛 `/downloads`）：紅在第 3 條「qBittorrent 讀得到 Berth 寫的檔案」：
  `qBittorrent cannot see /data/torrent/complete/movies: … found none of it (0% after a recheck)`，補法「你的
  qBittorrent 看不到這個分類路徑：它多半沒掛 /data（例如只掛了 /downloads）…」，片段是 `qbittorrent:`；後面三條未執行。
- `bad-jellyfin-elsewhere`（`:58097`）：新的 Berth 路徑加不上——「「Movies」沒加上 Berth 路徑」、「Jellyfin 看不到
  /data/library/movies：它沒掛 /data。…」、片段 `jellyfin:`，沒有「手動加」、沒有 Jellyfin 的位址。改選它自己的
  `/movies`：紅在 `library_path`（`/movies is not visible from the Berth container`），補法「你的 Jellyfin 把這個媒體庫
  放在它自己的容器路徑…」、片段 `jellyfin:`，沒有 `berth:`。
- 實跑抓到一個 bug（已修、`tests/unit/test_qbittorrent_probe.py` 守著）：5.2.3 的 `torrents/add` 回來時探針還不在
  `torrents/info` 裡，第一版當場說「不見了」；而且那之前送的 recheck 會被靜默吃掉。現在先等它列出來再 recheck。

**code-review 沒有處理的發現**

- `library_path` 的兩種失敗共用一個補法：「寫入目標已經不在 Jellyfin 的路徑清單裡」（使用者在 Jellyfin 拿掉它）
  也給 Jellyfin 的 volumes 片段，那不是掛載的事。原文說得清楚；票 21 統一錯誤呈現時一起分。
- `probe_sight` 的 `finally` 刪探針失敗時，例外會蓋掉已經得到的答案，而那個探針會留在使用者的 qBittorrent 裡
  （停住、不掛分類、名字 `.berth-probe-*`）。沒有 repro，不改。
- `UNSETTLED`（20 秒內 qBittorrent 都在校驗別的）讓 Route 紅。健康迴圈已不跑探針，只剩手動檢查會撞上，理由說得出。
- 加完路徑之後那一次 `client.libraries()` 失敗時，快照是加之前的樣子；頁 3 進頁會重讀，下一次就對了。
- 判斷題的重複與中間人：`rstrip("/") or "/"` 現在三份（`routes._normalise_path`、qBittorrent adapter、
  `services/qbittorrent`）；兩個前端測試檔各有一份 `writes()`；`_remember` 只剩轉呼叫；`BerthPathResult` 的失敗
  建構寫了三次。都沒動。
- `POST /api/setup/jellyfin/libraries/paths` 的 body 從 `{library}` 改成 `{libraries: [...]}`：只有 Berth 自己的前端
  用它（同一個 image），CHANGELOG 已記。

## 舊流程的資料

- 舊編號：M4 票 19（`.scratch/m4/issues/19-mount-checks-every-service.md`）
- 舊票的 Blocked by：None — can start immediately
§4.4、§20.2；plan §9.5〈媒體庫與路徑〉；票 08 的 `## Comments`

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-30 | M4 19 掛載檢查涵蓋每一台：qBittorrent 看不看得到、補法指對容器、加路徑說出原因 | **qBittorrent 那一側用探針 torrent 問**（`scripts/experiments/qbittorrent_visibility_probe.py` 對 4.4.5 與 5.2.3 實測，brief §20.2）：Berth 在分類路徑寫探測檔、做成 private 單檔 torrent、停住加入（明送 `savepath`、不掛分類不帶 tag）、recheck，100% 才過（`qbittorrent.probe_sight`，新的 `RouteCheck.download_visible`）；健康迴圈不跑它、沿用上一次（校驗到 100% 會觸發使用者的「完成時執行外部程式」，實測兩版都會）。`library_path` 只驗寫入目標。補法依失敗的那一台給（`routeChecks.remedyFor`）：jellyfin／qbittorrent／berth，既有的是「你那一份 compose」、照 TRaSH 單一掛載。加 Berth 路徑一次送全部、逐個回報（`berth_paths`），送前以探測檔 `ValidatePath` 問 Jellyfin（它的 404 說不出原因，brief §20.7），看不到就收回剛建的目錄；拿掉「手動加」與開不了的連結。頁 3 進頁重讀媒體庫（`POST /setup/routes/libraries`），既有模式預設新的 Berth 路徑。實跑（容器裡的 Berth 對 berth-existing，票的 Comments）抓到 5.2.3 的探針剛加入時還沒列出、recheck 被吃掉，已修並加單元測試。code-review：修了相容轉出、探測檔寫不進去被記成 Jellyfin 的錯、沒有共同父目錄時的片段、過時的加路徑失敗、`add_library_path` 404 分支的測試、settle 1.5→3 秒、健康迴圈的探針；`BerthPathRefusal` 改名 `BerthPathFailure`（它是 200 回應裡的逐項結果，照 `SiteFailure`；`Refusal` 結尾的 enum 都要有狀態碼表）；其餘記在票的 Comments。驗證：pre-commit 全過；pytest 3372 passed；vitest 69 檔 1103 個，其中 1 個 `MediaDetailPage` 的語言切換測試在整套負載下紅、單獨跑兩檔 197 passed（與本票無關的時間性抖動）；前端 e2e 33 passed（`wizard` 那一條第一次是 Chromium 180 秒啟動逾時，單獨重跑綠；e2e 發的是 `web/dist`，要先 `pnpm -C web build`） | 開新 session 做 M4 票 20（22 被 19 擋的部分已解） |

### 這張票的決定與偏差

- 2026-09-30 M4 票 19：**加 Berth 路徑的失敗不轉述 Jellyfin 的 404，改成送之前先問**（票面寫「轉述 Jellyfin 回的原因」）：12.1 的 404 body 只有 `Error processing request.`，媒體庫不存在也是同一句（brief §20.7 再測），`The path does not exist` 只在它的 log。Berth 先寫探測檔、`ValidatePath {IsFile: true}`；**不問目錄本身**：linuxserver 的 Jellyfin image 自己有空的 `/data`，沒掛也是 204。
- 2026-09-30 M4 票 19：**qBittorrent 探針不在 5 分鐘的健康迴圈裡跑，沿用上一次的結論**（票面寫「既有與套件內都跑」，沒談頻率）：校驗到 100% 會觸發「torrent 完成時執行外部程式」（4.4.5、5.2.3 實測），每條 Route 每 5 分鐘一次是通知洪水。精靈、新增 Route、「重新檢查」照樣問；「按下之後會」說出會觸發一次。**已確認（2026-10-06）**：畫面改成講真話，見 M4 票 50。
- 2026-09-30 M4 票 19：**`library_path` 只驗寫入目標**（票面第 6 條要定）：Berth 只在寫入目標底下讀寫，`reconcile` 走 Route 的目標、媒體庫的作品經 Jellyfin API 讀；目標仍要是媒體庫現在報的路徑之一。
- 2026-09-30 M4 票 19：**既有模式的寫入目標預設「新的 Berth 路徑」，只有一條既有路徑時也是**（推翻 brief §4.3「只有一個路徑時自動選定」，brief 已改）。
- 2026-09-30 M4 票 19：**頁 3 進頁送一支 `POST /setup/routes/libraries`**：它只讀 Jellyfin、換 Berth 自己的媒體庫快照，不寫任何服務，不算票 08「進頁不送寫入」的例外；前端測試與 `existing.spec` 的寫入清單把它排除。
- 2026-09-30 M4 票 19：**補法範圍比票面多兩件**：不是 `EXDEV` 的硬鏈接失敗不再附片段（改 volumes 修不好）；片段的容器路徑取 Berth 的 `complete_root` 與 `library_root` 的共同父目錄（不寫死 `/data`），兩者沒有共同父目錄時不給片段。
