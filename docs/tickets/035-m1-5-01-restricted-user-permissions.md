---
status: done
phase: 3
feature: 媒體庫
---
# 以受限使用者實測 Jellyfin 的權限表（研究）

M1.5 的安全邊界建立在研究文件第 2 節那張表上：伺服器 API key 代讀時，哪些 Jellyfin 端點會套用使用者的媒體庫權限、哪些不會。那張表**全部是讀原始碼得來的**（當時伺服器上沒有受限使用者），研究文件與 brief§20.8 都要求逐列實測過才動工。本票就是那一輪實測，外加 M1.5 後面幾張票要用、但還沒人查過的事實。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

M1.5 的安全邊界建立在研究文件第 2 節那張表上：伺服器 API key 代讀時，哪些 Jellyfin 端點會套用使用者的
媒體庫權限、哪些不會。那張表**全部是讀原始碼得來的**（當時伺服器上沒有受限使用者），研究文件與 brief
§20.8 都要求逐列實測過才動工。本票就是那一輪實測，外加 M1.5 後面幾張票要用、但還沒人查過的事實。

在**一次性的** Jellyfin 上做（compose 釘的 `version-12.1ubu2604`，scratchpad 裡全新的 `/config` 與
dummy 媒體樹，跑完即刪）：兩個媒體庫、一個管理員、一個只開放其中一個媒體庫的一般使用者。不碰正式
部署與 e2e 那一套的任何容器。

要回答的：

1. 研究第 2 節的表逐列實測（API key + 受限使用者的 `userId`），每一列記下實際的狀態碼與筆數。
2. M1.5 要用的每個 `/Items` 過濾與排序參數，伺服器是不是**真的有過濾**（`/Items` 靜默忽略不存在的參數，
   研究 §2 末）：`parentId`、`includeItemTypes`、`genres`、`years`、`sortBy`、`startIndex` / `limit`。
3. **從 TMDB id 找到這位使用者看得到的 Jellyfin 作品**（Media 詳情的觀看區要用，票 08）：哪一種查法會套
   權限、伺服器真的有過濾。查不到會套權限的，就寫出「先找到、再用 `/Items/{id}?userId=` 驗可見性」的兩段法。
4. 對 Series 與 Season 標已看 / 未看，會不會遞迴到底下的集（研究 §5 只是原始碼推論）。
5. 帳號被 Jellyfin 停用之後，API key 代讀這位使用者的 `UserViews`、`/Items`、Resume 是否照樣回資料；
   `GET /Users/{id}` 讀得到 `Policy.IsDisabled` 與 `EnabledFolders`。
6. 12.1 與研究當時的 12.0.0 有沒有不一樣的地方（研究只測過 12.0.0）。

## Done when

- [x] 實驗腳本留在 `scripts/experiments/`（plan §10 的實驗層），可重跑，起停一次性容器
- [x] 研究第 2 節的表逐列有實測結果（狀態碼、筆數），推論錯的列標出來並改正
- [x] 上面第 2–6 點各有結論與實測證據
- [x] 結論寫回 `docs/research/library-browsing.md` 與 brief §20.8，拿掉【只讀原始碼】的註記或改成實測標記
- [x] 錄下後面契約測試要用的 HTTP fixture（`UserViews`、`/Users/{id}`、帶 `UserData` 的 `/Items`、
      `/Items/Filters`、Resume、NextUp、Seasons、Episodes、`UserPlayedItems`、圖片回應的標頭），
      受限使用者那一組要看得出「沒權限時回什麼」
- [x] 實測結果若推翻 plan §11.2b 或 brief §12 的做法，同一個 commit 改文件並在 progress.md 記一行
- [x] 一次性容器與 volume 已刪除（貼 `docker ps -a` 與 `docker volume ls` 的過濾結果）

## References

- plan §11.2b（前置那一段）；brief §20.8、§20.9；`docs/research/library-browsing.md` §2、§3、§5、§9

## Evidence

舊流程在 `99dbc771`（2026-09-17）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-09-17 收尾：一次性容器與 volume 已刪。`docker ps -a --filter name=berth-exp-jellyfin` 只剩表頭
  （`CONTAINER ID   IMAGE ... NAMES`），`docker volume ls --filter name=berth-exp` 只剩表頭（`DRIVER    VOLUME NAME`）；
  另外 `docker volume ls -q | sort` 與開工前的快照逐字相同（18 個，都不是本票建的）。腳本自己的 ffmpeg 容器是
  `--rm`，Jellyfin 容器以 `rm -f -v` 刪，所以 image 宣告的 `VOLUME /config` 沒有留下匿名 volume。
- 2026-09-17 範圍：票面寫兩個媒體庫，實際建三個（TV、Movies 允許，Anime 無權），理由見 progress.md 偏差與決定。
  沒有推翻 plan §11.2b 或 brief §12 的做法；plan §11.2b 補了兩條約束（`parentId` 只放驗證過的媒體庫 id、`userId`
  在 adapter 是必要參數）。
- 2026-09-17 code-review（Spec）處理了的：無權的**季**當 `parentId` 原本沒測卻寫成實測（補一列，實測同樣洩漏）；
  「`UserPlayedItems` 沒有寫入」的讀回原本在 DELETE 之後，證明不了（改成每次 POST 後立刻讀回）；brief §20.8 說
  「使用者 token 只有 `parentId=<無權的媒體庫>` 回 401」寫成適用所有端點（改成只對 `/Items`，其餘帶 `parentId` 的
  端點使用者 token 也照回）；表上補 200 與 `/Genres`、`/Years` 的筆數；brief §20.9 的 `includeItemTypes` 遞迴改標實測；
  排序「每個鍵都有作用」寫得比證據強（改列出證明不了的三個）；`PG < PG-13 < R` 也是字串順序、撐不起「照分級高低」
  （只留劇集那組）；CORS 標頭在 12.0.0 沒記請求有沒有帶 `Origin`，「兩版沒差異」改成判定不了；「四條洩漏」改成
  「六列【新】，其中兩列洩漏」。
- 2026-09-17 code-review（Standards）處理了的：`--record` 換版本會覆寫 fixture，違反 fixture README「新版本開新檔案」
  （拿掉用不到的 `--image`，`--record` 在伺服器不是 12.1.0 時停下）；研究 §11 對 12.0.0 沒量過的兩件事（provider id 過濾、
  不帶 `recursive` 的遞迴）寫成「兩版相同 / 仍然」；fixture README 的「item id 由路徑決定」補上來源（brief §20.9）與兩輪
  實測；研究 §0 寫 scratchpad 但預設是系統暫存目錄；`Title.age_days` 的註解與劇的 `DateCreated` 實測矛盾；
  `AuthenticateByName` 寫了兩次（收成 `Server.login`）；`Catalog.id` 改名 `title_id`；實驗 README 的新段落插在
  `jellyfin_naming.py` 的說明前面。另外自查到兩句沒實測的說法（共用 DeviceId 會作廢 token）改成「預防，沒有實測」。
- 2026-09-17 code-review（Standards）**沒處理**（判斷題，一次性實驗腳本不值得）：`Credential.header` / `Server.json` /
  `create_library` 與 `jellyfin_naming.py` 的同名方法形狀重複；`(srv, api, c, user_id, report, fixtures)` 一路傳進每個
  `run_*`；`Row.expected` / `Outcome.verdict` 用字串混放判定與狀態碼；`run_regression` 一次做好幾件事；圖片與舊式驗證
  因為要自訂標頭而繞過 `Server`；`c` / `catalog` 兩種寫法、`FORBIDDEN`（媒體庫名）與 `forbidden`（id 集合）。

## 舊流程的資料

- 舊編號：M1.5 票 01（`.scratch/m1.5/issues/01-restricted-user-permissions.md`）
- 舊票的 Blocked by：無 —— 可立即開工

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-17 | M1.5 01 受限使用者權限實測 | `scripts/experiments/jellyfin_permissions.py` 在一次性的 Jellyfin **12.1.0**（`version-12.1ubu2604`）上建 TV / Movies / Anime 三個媒體庫與只開放 TV、Movies 的使用者，41 秒跑完並刪容器。**研究 §2 原本推論的每一列都成立**（API key 與使用者 token 各打一次）；另補六列：**劇或季當 `parentId` 連使用者 token 都洩漏**、`/Items/Filters` 不帶 `parentId` 回空清單、`/Items/Latest` 帶 `parentId` 洩漏；`/Shows/{id}/Seasons|Episodes` **漏帶 `userId` 回 200 並略過權限**。`parentId`、`includeItemTypes`、`genres`（`\|` 或）、`years`（逗號或）、分頁與劇集 / 電影庫的排序鍵逐一驗過伺服器真的有作用（劇的 `DateCreated` 證明不了）。**由 TMDB id 找作品**：`/Items` 沒有 provider id 參數，但不帶 `parentId` 的 `hasTmdbId=true&fields=ProviderIds` 會套權限，Berth 端比對即可（研究 §10）。**Series / Season 標記會遞迴**，標未看連之前單獨看過的集一起清。**停用帳號後 API key 照常代讀代寫**，只有使用者自己的 token 401、重新登入 403；`GET /Users/{id}` 讀得到 `Policy.IsDisabled` 與 `EnabledFolders`（與 `UserViews` 同格式）。12.0.0 量過的行為在 12.1.0 沒看到不同（圖片 CORS 條件判定不了）。錄了 21 份 fixture（含 404 形狀與 `parentId` 洩漏）。研究文件 §0 / §2 / §3 / §5 / §6 / §9 / §10 / §11、brief §19 / §20.8 / §20.9、plan §11.2b、fixture README、實驗 README、根 README、CHANGELOG 已改。code-review 兩軸處理完（票的 Comments）；lint / mypy / import-linter 綠燈，`pytest` 1341 passed | `/implement docs/tickets/036-m1-5-02-display-title-language.md`（新 session；票 03 等 02） |

### 這張票的決定與偏差

- 2026-09-17 M1.5 票 01：**實測環境是三個媒體庫**（TV、Movies 允許，Anime 無權），不是票面的兩個。多一個電影庫才量得到 `includeItemTypes=Movie`、電影的排序鍵（`CriticRating`、`PlayCount`、`Runtime`）與由 TMDB id 找電影；另在 TV 與 Anime 放同一個 TMDB id 的劇，驗「反查不會找到無權的那一份」。
- 2026-09-17 M1.5 票 01：實測**沒有推翻** plan §11.2b 或 brief §12 的做法（研究 §2 推論全數成立、停用帳號確實要 Berth 自己讀 `Policy`），但 plan §11.2b 的前置補兩條約束：**`parentId` 只放對 `UserViews` 驗證過的媒體庫 id**（劇或季當 parent 連使用者 token 都擋不住，季集一律走 `/Shows/{id}/Seasons|Episodes?userId=`），**`userId` 在 adapter 是必要參數**（`Seasons` / `Episodes` 漏帶是無聲洩漏，用型別擋比用審查擋可靠）。後者是設計決定，票 03 起的 adapter 照做。
- 2026-09-17 M1.5 票 01 code-review：**`--record` 只在伺服器是 12.1.0 時錄**。fixture README 的規則是新版本開新檔名，而 fixture 檔名沒帶版本；`deploy/` 換版本之後重跑會悄悄蓋掉這組證據，所以停下來由人決定。原本的 `--image` 沒有需求，一併拿掉。
