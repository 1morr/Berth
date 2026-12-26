---
status: done
phase: 1
feature: 部署與發版
needs: [010]
---
# M0 收尾：雙平台驗收、既有服務組合、README 與 UI 定稿

把 M0 當成一個產品驗收一次：在乾淨環境從 `docker compose up` 走到四項綠燈，全程不開任何外部服務的介面；再走一次 NAS 使用者最常見的「既有 Jellyfin + 套件內 qBittorrent 與 Prowlarr」組合。然後補齊 README，收尾 M0 的 UI，把前面各票留下的 code-review 發現清一遍。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

把 M0 當成一個產品驗收一次：在乾淨環境從 `docker compose up` 走到四項綠燈，全程不開任何外部服務的介面；再走一次 NAS 使用者最常見的「既有 Jellyfin + 套件內 qBittorrent 與 Prowlarr」組合。然後補齊 README，收尾 M0 的 UI，把前面各票留下的 code-review 發現清一遍。

## Done when

- [x] 乾淨 Linux 宿主：`docker compose up` → 只操作 Berth → 四項綠燈，全程沒開過 qBittorrent / Jellyfin / Prowlarr 的介面（**是 Docker Desktop Linux VM 的 ext4，不是實體 Linux 或 NAS**——真 Linux kernel、真 bind mount、真 `link()`，但同一台 Windows 的同一個 Docker 引擎。brief §20.6 的兩條仍未做）
- [x] 乾淨 Windows Docker Desktop（NTFS bind mount）：同上
- [x] 「既有 Jellyfin + 套件內 qBittorrent 與 Prowlarr」的組合走通，既有媒體庫是加路徑而非搬路徑，觀看紀錄未受影響
- [x] README 定稿：硬鏈接前提（單一掛載根、不可 exFAT、不可跨 btrfs 子卷 / ZFS dataset / mergerfs branch）、支援平台、qBittorrent 版本下限與必要設定、Jellyfin 需 MergeVersions（套件模式自動安裝）、TMDB 歸屬聲明與 logo、全部指令
- [x] `/impeccable critique`、`audit`、`polish` 跑過 M0 的所有頁面，發現的問題修掉或記進對應票的 Comments
- [x] CHANGELOG 記下 M0
- [x] 票 01–10 的 Comments 裡未處理的 code-review 發現重新過一遍，該修的修、該延後的**寫進 plan §11.2 T1.9 與 §11.3 而不是另開票**（plan §11 本來就是 `/to-tickets` 的輸入，M1 開頭拆票會拆到；此時另開票會與那一輪的編號打架）
- [x] lint / type / test / 前端 build 全綠，貼出指令輸出

## References

- brief §17（M0 驗收）、§16.1、§16.3；plan §11.1；票 01–10 的 `## Comments`

## Evidence

舊流程在 `543267db`（2026-09-08）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 三輪驗收（2026-09-08）

全部用 `deploy/docker-compose.yml` 與本機 build 的 image，**只操作 `http://localhost:8383`**，
沒有開過 qBittorrent / Jellyfin / Prowlarr 的介面。（排查時用過各服務的 REST API 與
`docker logs`，那是 debug 不是使用者流程。）

| 環境 | 結果 |
| --- | --- |
| 乾淨 Linux 宿主（ext4） | 八步走完、四項綠燈。硬鏈接 `dev=2112 · inode=33555095 · free=1015.4 GB` |
| 乾淨 Windows Docker Desktop（NTFS，9p bind mount） | 同上。三條 Route 的 NTFS inode 各不相同 |
| 既有 Jellyfin + 套件內 qBittorrent 與 Prowlarr | 同上。第 3 步只跑了 `public_info` / `libraries` / `api_key` 三個唯讀步驟 |

「Linux 宿主」是 Docker Desktop Linux VM 上的 ext4 持久磁碟（`/mnt/docker-desktop-disk`），
**不是另一台實體 Linux，也不是 NAS**——與票 04 同一個限制，brief §20.6 的兩條仍然保留。
WSL 的 Ubuntu 沒開 Docker Desktop 整合，開它要動使用者的 Docker Desktop 設定，沒有為此去改。

既有媒體庫「加路徑而非搬路徑」的前後對照：`Films` 的 Locations 由 `['/data/nas-films']` 變成
`['/data/library/films', '/data/nas-films']`；項目 ID `599a049dbd96080eec0c1b968a0d2dbe`、
Path、`Played`、`PlayCount`、`LastPlayedDate` **五項全部未變**。

### 驗收抓到並修掉的三個缺陷

1. **入口腳本從來沒有接手過 `/data`**：`take_ownership berth:berth /data` 展開成
   `chown /data berth:berth berth:berth`，一律失敗。Windows 上看不出來，乾淨的 Linux 宿主上
   Berth 連 `/data/library` 都建不出來。回歸測試 `tests/unit/test_entrypoint.py`。
2. **qBittorrent 5.x 的登入被判成失敗**：成功時 4.4.5 回 `200 Ok.`、5.2.3 回 `204` 空 body。
   原本「不是 `Ok.` 就是失敗」讓**每一套用預設 image 的部署**健康檢查永遠紅著。兩個版本的
   回應都錄成 fixture。
3. **Prowlarr 冷啟動時 `indexer/schema` 超過 5 秒探測逾時**：第一次呼叫要讀 627 份定義組出
   5.6 MB 回應，9p 上實測 9.42 秒（第二次 0.34 秒）。這一支改用自己的逾時。

### `/impeccable critique` / `audit` / `polish`

報告：`.impeccable/critique/2026-09-08-m0-ui.md`。機械檢測器 31 個元件 **0 findings**；
Nielsen 十項 **22/40**。修掉的：泊位板標籤對比 3.56:1 → **9.63:1**、英文把 API 端點大寫掉、
索引站「之後再說」零回饋、`<summary>` 的焦點環、「顯示」按鈕的觸控目標、窄版 carousel → 2×2、
`aria-current`、精靈的出口與 `?berth=N` 深連結。逐條記在 `docs/progress.md`。

### 沒有在 M0 修、已記錄的

- 每一步的左欄剖面與右欄纜繩列是同一份清單（重構範圍大）。
- 一格密碼無二次確認欄、十個索引站預設全勾——**這兩條是產品立場，要使用者決定**，不是我該替他選的。
- 綠色與紅色等重；全綠健康頁約 1000px、同一顆綠章重複 8 次。
- **亮色主題的 surface 文件與程式碼互相矛盾**：文件說「降明度提彩度以達 AA」，程式碼是兩主題
  共用信號色（`index.css` 有寫理由）。兩份留著遲早出事，要挑一份改。
- `assigned` 黃有三個意思（語言鍵、checkbox accent、所有主要按鈕），違反「每個顏色只有一個意思」。
- 三頁缺 `<h1>`、無 `<nav>` landmark、無 skip link；精靈裡 `h3` 出現在 `h2` 之前。
- 非 admin 開 `/settings/services` 靜默彈回，沒有訊息。
- `<summary>` 在無障礙樹上是 `generic` 而不是 `button[expanded]`。
- 窄版 Route 列把路徑尾巴截掉，三條 Route 看起來一樣。

### 票 01–10 的 Comments 掃過一遍

已處理：票 01 的「型別感知 eslint」（只開 `no-floating-promises` 與 `no-misused-promises`，
抓到兩個真的漏 await）、票 07 的 `routes.tsx` 重複兩行（收成 `requireSignedInPage`）、
票 05 的 `DESIGN.md`（本票產生）。

延後的寫進 **plan §11**（它本來就是 `/to-tickets` 的輸入，M1 / M2 開頭拆票時自然會被拆到），
不另開票：新增 **T1.9**（`openapi-typescript` 型別產生器與 CI 過期檢查、帶 job id 的結構化
日誌、Route 設定頁的「一個媒體庫多條 Route」與明確刪除動作）；§11.3 補兩條（媒體庫掛 TVDB
插件的警告成為 Issue、磁碟空間門檻）。

### 未做

- `v0.1.0` 沒有 tag。GHCR 上只有 `0.1.0-rc1`，compose 範本 pin 的 `:latest` 仍是空的
  （README 已寫明要自己 build）。發版會把 image 推成公開的 `:latest`，那是使用者的決定。

### 指令輸出（2026-09-08 收尾）

```
=== uv run ruff check . ===
All checks passed!

=== uv run ruff format --check . ===
131 files already formatted

=== uv run mypy ===
Success: no issues found in 99 source files

=== uv run lint-imports ===

Dependencies point downwards (plan 1.3) KEPT
api and pipeline call services only KEPT
parser and naming depend on domain only KEPT
adapters depend on domain only KEPT

Contracts: 4 kept, 0 broken.

=== uv run pytest ===
..................................................................       [100%]
426 passed in 38.24s

=== pnpm -C web lint ===
$ eslint .

=== pnpm -C web format:check ===
Checking formatting...
All matched files use Prettier code style!

=== pnpm -C web typecheck ===
$ tsc -b --noEmit

=== pnpm -C web test ===
 Test Files  8 passed (8)
      Tests  104 passed (104)

=== pnpm -C web build ===
dist/assets/index-B53F9yAS.css   17.09 kB │ gzip:   4.50 kB
dist/assets/index-BOP3d8T5.js   473.05 kB │ gzip: 143.64 kB

[32m✓ built in 158ms[39m
```

## 舊流程的資料

- 舊編號：M0 票 11（`.scratch/m0/issues/11-m0-acceptance.md`）
- 舊票的 Blocked by：10

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-08 | 11 M0 收尾 | 三輪驗收全過：乾淨 Linux（Docker Desktop VM 的 ext4）、乾淨 Windows（NTFS 9p bind mount）、以及「既有 Jellyfin + 套件內 qBittorrent 與 Prowlarr」，每一輪都是`docker compose up` → **只操作 Berth** → 四項綠燈；既有媒體庫是加路徑，項目 ID 與觀看紀錄五項全未變。**驗收本身抓到三個真缺陷並修掉**：入口腳本從來沒接手過 `/data`（乾淨 Linux 上精靈第 3 步必死）、qBittorrent 5.x 的登入被判成失敗（每一套預設部署健康檢查永遠紅）、Prowlarr 冷啟動`indexer/schema` 超過 5 秒逾時（實測 9.42 秒）。`/impeccable critique` 22/40、檢測器 0 findings，polish 修掉對比 3.56:1、英文大寫掉 API 端點、索引站跳過零回饋、`<summary>` 焦點環、觸控目標、窄版 carousel、精靈沒有出口；`DESIGN.md` 產生。README 與 CHANGELOG 定稿，票 01–10 的遺留逐條過完（延後的寫進 plan §11）。425 後端 + 104 前端測試綠燈 | M0 完成。`/to-tickets docs/plan.md` 拆 M1 |

### 這張票的決定與偏差

- 2026-09-08 票 11 驗收：**`deploy/entrypoint.sh` 的 `take_ownership` 參數順序寫反**，`/data` 那一次
  展開成 `chown /data berth:berth berth:berth`，所以「空的媒體根接手擁有者」（plan §9.1、票 03 的決定）
  從來沒有真的執行過。Windows 上量不到——那裡 `chown` 本來就會失敗且不影響寫入；乾淨的 Linux 宿主上
  Docker 新建的 `/data` 是 `root:root`，Berth 連 `/data/library` 都建不出來。同一輪讓腳本改讀
  `CONFIG_ROOT` / `DATA_ROOT`（它本來寫死，與 Berth 自己讀的變數對不上），回歸測試
  `tests/unit/test_entrypoint.py` 用替身 `chown` 記錄參數。
- 2026-09-08 票 11 驗收：**qBittorrent `auth/login` 的成敗形狀跨大版本不同**，brief §20.2 原本只寫了
  4.x 的那一種。實測 4.4.5 成功 `200` + `Ok.` / 失敗 `200` + `Fails.`；5.2.3 成功 `204` 空 body /
  失敗 `401`。原本「不是 `Ok.` 就是失敗」的判定讓**每一套用預設 image 的部署**，qBittorrent 那一項
  健康檢查永遠紅著——而且只有在精靈第 4 步設過密碼之後才看得到（在那之前健康檢查不呼叫 `login`）。
  判定改成只認 `Fails.`；免密白名單上的來源在 5.x 一律回 204，那是成功。brief §20.2、plan §8.1 已改，
  兩個版本的回應錄成 fixture。
- 2026-09-08 票 11 驗收：**Prowlarr 的 `indexer/schema` 不能用探測的 5 秒逾時**。容器剛起來的第一次
  呼叫要讀進 627 份 Cardigann 定義再組出 5.6 MB 回應，Windows 的 9p bind mount 上實測 **9.42 秒**
  （第二次 0.34 秒），精靈第 5 步因此在乾淨部署上直接失敗、退回「接入你自己的索引站」表單。
  這一支改用自己的 `SCHEMA_TIMEOUT_SECONDS = 60`。brief §20.7 已補。慢的儲存（NAS）只會更久。
- 2026-09-08 票 11：**「乾淨 Linux 宿主」用的是 Docker Desktop Linux VM 上的 ext4 持久磁碟**
  （`/mnt/docker-desktop-disk`），不是另一台實體 Linux，也不是 NAS。與票 04 同一個限制，brief §20.6
  的兩條仍然保留。WSL 的 Ubuntu 沒有開 Docker Desktop 整合，開它要動使用者的 Docker Desktop 設定，
  沒有為了這件事去改。
- 2026-09-08 票 11：票 01 延後的「型別感知 eslint 規則」只開 `no-floating-promises` 與
  `no-misused-promises` 兩條，不開整包 `recommendedTypeChecked`。整包在這個 repo 上抓到 36 條，
  全部是 TanStack Router 的 `throw redirect(...)`（框架慣用法）與測試裡 `RequestInit.body` /
  `JSON.parse` 的型別噪音，沒有一條是真的缺陷；而那兩條正是票 01 寫下的延後理由，開了之後抓到兩個
  真的漏 await（兩個健康頁的 `invalidateQueries`，已標成刻意的 `void`）。
- 2026-09-08 票 11：票 01–10 的 Comments 裡剩下的「留給後續」逐條過完，該延後的寫進 plan §11 而不是
  另開票——plan §11 本來就是 `/to-tickets` 的輸入，M1 開頭拆票時自然會被拆到。新增 T1.9（openapi
  型別產生器與 CI 過期檢查、帶 job id 的結構化日誌、Route 設定頁的「一個媒體庫多條 Route」與明確刪除），
  §11.3 補兩條（TVDB 插件警告成為 Issue、磁碟空間門檻）。
- 2026-09-08 票 11 `/impeccable critique`：兩個隔離的子代理（設計審查 + 檢測器與瀏覽器實測）。
  機械檢測器 31 個元件 0 findings；Nielsen 十項 22/40，最強是「診斷與復原」4 分（紅燈頁給的是
  排查順序而不只是錯誤），最弱是「使用者控制與自由」1 分（精靈沒有出口）。設計專屬性判定為
  「為這個產品寫的」。報告存在 `.impeccable/critique/2026-09-08-m0-ui.md`。
- 2026-09-08 票 11 polish：**`.label` 不可以套在機器字串上**。它對拉丁文 `uppercase`，套在 API
  端點上會印出 `POST /LIBRARY/VIRTUALFOLDERS`——而同一畫面右欄印的是正確的那一個。中文版
  `text-transform: none` 所以看不到，這是「英文是一等公民」在實作上第一次被證偽。`CutawayRow`
  新增 `code` 變體，DESIGN.md 記下這條規則。
- 2026-09-08 票 11 polish：泊位板窄版從 carousel 改回 shape brief 寫的 **2×2**。carousel 讓
  BTH 3 與 BTH 4 完全在畫面外，而這塊板的用途就是「一眼看出哪一格紅了」；捲動容器同時是一個
  沒有名字的 Tab 停留點。目前泊位另加 `aria-current="step"` 與 inset 底線（用 currentColor，
  不引入第五個顏色）。
- 2026-09-08 票 11 polish：**精靈跑完之後它就是設定入口**（plan §6 本來就這麼寫），所以它需要
  出口。新增 `?berth=1..4` 深連結（設定頁三張卡片各連自己那一格，原本三條都連裸 `/setup`）、
  頁首的返回鍵、以及一句「不會重跑一次靠泊」。`berth` 由 `routes.tsx` 讀了再當 prop 傳給
  `SetupPage`——那個元件的測試刻意不掛 router。
- 2026-09-08 票 11 polish：`status.skipped`（「已經是這樣」）是**冪等步驟**的字，被借去當「你選擇
  之後再做」的徽章會說謊。新增 `source.deferred`。索引站那一節原本連徽章都沒有，按下「之後再說」
  畫面毫無變化——兩個審查代理與驗收本人都以為按鈕壞了。原本的測試只驗「請求送出去了」，
  已改成同時驗畫面。
- 2026-09-08 票 11：M0 UI 的 `critique` / `audit` / `polish` 收尾之後由 impeccable 產生 `DESIGN.md`
  （票 05 就記過它要在這一票才寫，因為它依實際做出來的東西寫，不是依打算做的東西）。
- 2026-09-08 票 11 code-review：**`entrypoint.sh` 不可以讀 `CONFIG_ROOT` / `DATA_ROOT`**。
  同名兩義——那兩個名字在 `deploy/.env.example` 裡是**宿主**路徑（`./config`、`./data`），在
  image 的 ENV 裡才是容器路徑。compose 目前不注入它們所以安全，但誰用 `--env-file .env` 起容器，
  接手就會靜默指到錯的目錄。改成只有測試會覆寫的 `BERTH_CONFIG_DIR` / `BERTH_DATA_DIR`
  （同票 03 `BERTH_QBITTORRENT_CONF` 的先例）。
- 2026-09-08 票 11 code-review：`login()` 改成只認 `Fails.` 之後，順帶失去了「連到的不是
  qBittorrent」那道防線——位址填錯打到反向代理時它很可能回 `200` 加一頁 HTML。成功只有兩種
  形狀（空 body 或 `Ok.`），其餘 2xx 判 `ProtocolMismatchError`，補了測試。
- 2026-09-08 票 11 code-review：泊位順序一度散在四個檔案（`BERTHS`、`BERTH_CODE`、`BERTH_STEP`、
  `SERVICE_BERTH`），而 `berths.ts` 的檔頭正好寫著「各寫一份遲早會分岔」。「哪一格是哪個服務」
  收回 `BERTHS.slot`，`SLOT_SERVICE` 與 `SERVICE_BERTH` 刪除，改由 `berthNumberOf()` 導出；
  步驟號是精靈才有的事，留在 `SetupPage`。
- 2026-09-08 票 11 code-review：plan 補三處與實作對不上的敘述——§8.4 沒寫 Prowlarr 的兩個逾時、
  §8.1 寫「403 記錄並退避」但實作沒有退避（4.4.x 封 IP 也回 403，會被顯示成「帳密不對」，
  已列進 T1.9）、§10 的測試層表沒有 `deploy/` 的 shell 腳本那一層（票 03 起就有兩支）。
