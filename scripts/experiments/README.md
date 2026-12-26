# 實驗腳本

M0 票 04、M1 票 01（brief §20.6）、M1 票 14d、M1.5 票 01 與 04、M2 票 09c 與 11、M3 票 03 的實驗。**指令在 [`docs/development/experiments.md`](../../docs/development/experiments.md)**（那份是本專案
開發指令的單一來源之一）；這裡寫的是每個腳本在回答什麼、為什麼這樣寫、有哪些坑。

結論在 [`docs/research/m0-experiments.md`](../../docs/research/m0-experiments.md)、
[`docs/research/anime-episode-source.md`](../../docs/research/anime-episode-source.md) 與
[`docs/research/profile-effect.md`](../../docs/research/profile-effect.md) 與
[`docs/research/library-browsing.md`](../../docs/research/library-browsing.md) 與
[`docs/research/large-library.md`](../../docs/research/large-library.md)，摘要進
brief §10 / §19 / §20.3 / §20.4 / §20.6 / §20.7 / §20.8。原始 JSON 落在 `.local/experiments/results/`（不進版控），
stdout 是同一份東西的人類版（`absolute_rule_cost.py` 只印 stdout）。

腳本只用 Python 標準庫，不 import `berth`，也不需要專案的虛擬環境 —— 這樣才能原封不動搬到 NAS
或別人的 Linux 宿主上跑。**例外是 `absolute_rule_cost.py`、`jellyfin_images.py`、`rss_subscribe_timing.py` 與 `sweep_loop_lag.py`**：它們量的就是 Berth
自己（解析器、圖片代理、巡檢一輪佔住事件迴圈多久），搬到別台機器上跑沒有意義，所以 import `berth`、要用 `uv run` 跑（`discord_dm.py` 不 import `berth`，但 `gateway-once` 那一步要虛擬環境裡的 `websockets`，所以也一律 `uv run`；`large_library_berth.py`
也 import `berth`，但它跑在 Berth 自己 build 出來的 image 裡，宿主不需要虛擬環境；`jellyfin_stream_probe.py` 同樣
跑在 `berth` 容器裡，讀的是那一套 Berth 的資料庫與 compose 內網的 `jellyfin`，不 import `berth`）。唯一的宿主相依是 `make_media.py` 會呼叫 `docker`（借 Jellyfin image 的
ffmpeg 產種子檔），那只影響「造測試素材」這一步，不影響 `hardlink.sh` 的可攜性。

## 每個檔案在做什麼

| 檔案 | 回答的問題 |
| --- | --- |
| `compose.yml` | 實驗環境本身：Jellyfin 10.10 + 10.11、qBittorrent 4.4 + 5.x、Prowlarr。port 與子網都跟 `deploy/` 錯開，兩套可以並存 |
| `make_media.py` | 造 dummy 媒體樹。每個檔案都是同一段 1 秒 MKV 的複本 —— Jellyfin 會對媒體檔跑 ffprobe，零位元組的假檔測不出命名解析 |
| `prepare_qbittorrent.py` | 在容器啟動前寫好 `qBittorrent.conf`，讓腳本免密進得去 API。網段從 `compose.yml` 讀，不另外寫死一份 |
| `jellyfin_naming.py` | 初始精靈 → 建媒體庫 → 掃描 → 查解析結果 → 裝 MergeVersions → 跑合併任務 → 再查一次 |
| `qbittorrent_matrix.py` | `paused`/`stopped`、`contentLayout`、`torrents/files` 的相對基準、category 鍵名、Host 檢查、CSRF |
| `prowlarr_host_config.py` | `config/host` 的欄位名與設 Forms 帳密的完整往返 |
| `hardlink.sh` | 在單一掛載根底下真的做一次 `link()`（brief §4.4）。成功回 0，`EXDEV` 或 inode 不符回 1 |
| `anime_episode_source.py` | M1 票 01：字幕組編號換算到 TMDB 季集 / TVDB aired / TVDB absolute 的失敗率 |
| `anime_sample.json` | 上一支的樣本：10 部動漫、挑選理由、Mikan 的番組 id |
| `qbittorrent_poller.py` | M1 票 10：`sync/maindata` 的 rid 增量形狀、`torrents/files` 的相對基準（多檔）、三種處境下的 `state` / `progress` / `completion_on`，以及**連續登入失敗之後的 403 與帳密錯差在哪裡**。最後一項會封住來源 IP，所以它一定跑在最後 |
| `qbittorrent_recovery.py` | M2 票 09c：`torrents/recheck` 與 `torrents/start`（4.x 叫 `resume`）兩版回什麼、刪資料再重啟之後 torrent 是不是 `missingFiles`、救回來時 recheck 與 start 誰先誰後有沒有差。會 `docker restart` 那個容器，並重錄 `tests/fixtures/http/qbittorrent/` 的五份 fixture |
| `qbittorrent_stopped_recheck.py` | M3 票 03：**停住的** torrent（使用者或分享比率停的）送 recheck、recheck → start、start → recheck 之後的 state 序列，完整的與缺一個檔的各一組，另加做種中缺檔的兩種順序。自己起停一次性容器；上一支的四包都是 `missingFiles`，量不到這一種 |
| `absolute_rule_cost.py` | M1 票 14d：「集號 ≤ 第一季集數就送審核」擋下的是對的多還是錯的多，以及「標題有認不出的多餘字」分不分得開。正解借 `anime_episode_source.py` 的校準，Berth 的讀法是把每筆 Mikan 發佈丟進 `plan`。只印 stdout |
| `jellyfin_permissions.py` | M1.5 票 01：伺服器 API key 代讀某位使用者時，Jellyfin 哪些端點套用他的媒體庫權限（研究 §2 的表逐列，API key 與使用者 token 各一次）；`/Items` 的過濾、排序、分頁是不是真的有作用；由 TMDB id 找作品；Series / Season 標記遞迴；停用帳號。自己起停一次性容器，`--record` 重錄 `tests/fixtures/http/jellyfin/` 的權限 fixture，也錄媒體庫牆、排序篩選與繼續觀看 / 下一集（票 03–07）、Media 詳情觀看區（由 TMDB id 找作品、`/Items/{id}`、這部劇的下一集，票 08）、牆上按名字找（`searchTerm`，M2 票 14）的回應 |
| `jellyfin_images.py` | M1.5 票 04：Jellyfin 的圖經 Berth 代理要不要在 Berth 端另存一份。縮圖參數與格式協商、Jellyfin 自己的縮圖快取（冷熱延遲）、6 條並行下直連與經過 Berth（`berth serve` 子程序）各多少毫秒。自己起停一次性容器 |
| `large_library.py` | M2 票 11：1,000 部 × 12 集的媒體庫上，`GET /inventory/{id}` 的 p95 與對帳一輪各多久（plan §11.3 決定 2 的門檻），加上票上五件（整份清單、不帶 `parentId` 的 TMDB 反查、整份 `MediaSources`、篩選後的牆帶觀看狀態、被刪掉的帳號）。宿主那一半：起停 network、三個 volume、Jellyfin、qBittorrent 與 Berth 的 image |
| `large_library_berth.py` | 上一支在 Berth 的 image 裡跑的那一半：`tree` 造媒體樹，`measure` 灌觀看紀錄、1,000 個 torrent、Berth 的資料庫之後分段量 |
| `air_date_lag.py` | M3 票 14：字幕組發佈比 TMDB 播出日晚多久、播出日比對的規則二在真實 feed 上擋下幾筆，定 `BEHIND_LATEST`。import `berth`（直接呼叫 `parser.check_airing`），要用 `uv run`；會連網，TMDB 憑證讀 `TMDB_API_KEY`；結果記在 `docs/tickets/086-m3-14-air-date-check.md` 的 Comments |
| `rss_auto_bind.py` | M3 票 09：RSS Series 自動綁定的規則對真的 Mikan 與 TMDB 認得出幾部、錯幾部。import `berth`（量的就是它的判定），要用 `uv run`；會連網，TMDB 憑證讀 `TMDB_API_KEY`；`docs/research/rss-sources.md` §2.8 |
| `rss_sources.py` | M3 票 07：Mikan / Nyaa / acg.rip 三個索引站的 RSS 欄位事實——feedparser 解析結果、bencode 核對 info hash、guid / hash / 大小 / 日期一致性、pubDate 時區偏移、合集標題掃描。不用容器、不連網，只讀 `tests/fixtures/http/`；`docs/research/rss-sources.md` §7.4 |
| `runtime_gap.py` | M3 票 15：片長驗證的門檻（`RUNTIME_SLACK`、`RUNTIME_RATIO`）：真的 mediainfo 片長（AnimeTosho）對語料的 TMDB 快照，量對得上的正片比例與秒數差落在哪；兩集合併檔以相鄰兩集的真實片長相加模擬，NCOP / SP 沒有量到。不用容器、不需要憑證，只讀本地 `tests/fixtures/`，不下載任何影片內容；結果記在 `docs/tickets/088-m3-15-runtime-check.md` 的 Comments |
| `fribb_vs_chaining.py` | 2026-10-28（不是票）：AniList 的 TV 條目對到 TMDB 哪一季、第幾集到第幾集，Fribb 的 `season` / `episode_offset`、「AniList 集數照開播日串接」（`series-mapping` 的退路，作品手填）與同一套串接但作品用 AniList 標題搜 TMDB 各對幾季；正解用開播日 / 完結日對 TMDB 的播出日（±1 天）。17 部（含冷門與撞名的重製版），真打 AniList（間隔 2.5 秒）、TMDB（`TMDB_API_KEY`）與 Fribb 的表，回應快取在 `.local/experiments/cache/fribb_vs_chaining/`；只用標準庫、不經 AI 模型。結論在 `docs/research/fribb-vs-chaining-2026-10-28.md`，原始數據同名 `.json` |
| `first_batch_rule.py` | M4 票 11：第一批「證據夠強」（`parser.vouch_first_batch`）擔保了幾筆、有沒有擔保錯。語料（期望答案在手，沒有發佈時間的模擬成那一集播出後一天）、split-cour 模擬（TMDB 併成一季、第二輪從 01 重數）、`air_date_lag.py` 那一套真的 RSS fixture（沒有標準答案，列出不擔保的那幾筆）。import `berth`，要用 `uv run`；`--online` 才連網 |
| `rss_subscribe_timing.py` | M4 票 13b：前端 e2e `rss-subscribe` 的第一輪預覽 5 秒內沒回，是在等鎖、等背景的補舊集，還是自己就慢。對 `rss` 情境的演練 server（`scripts/fake_setup_server.py`，子程序）打同一串 API 逐步計時，`--settle` 先等補舊集跑完，`--profile` 改在同一個行程起 server、cProfile 包住 `preview_feed`；M4 票 121b 加 `--watch`：建好 feed 之後反覆讀預覽與 `/jobs`，看預覽的「重複」跟著 Mikan 補舊集的入庫變。import `berth` 與 httpx（量的是 Berth 自己），要在 repo 根目錄以 `uv run` 跑；不連網；結果記在票的 Comments |
| `sweep_loop_lag.py` | M4 票 129（票 130 加上帳本、作品快照與 Feed）：每日巡檢一輪（`services.sweep.sweep_once`）佔住事件迴圈最久多少毫秒——巡檢與 API 跑在同一個迴圈，M4 票 13b 量過解析 CPU 會拖慢別的請求。暫時的資料庫上灌 RSS Series、Job、事件、開著的 Issue，跑三輪，另一個 coroutine 每 1 ms 醒一次記下晚了多少。import `berth`，要用 `uv run`；不連網；結果記在票的 Comments |
| `qbittorrent_category_download_path.py` | M4 票 22：分類帶 `downloadPathEnabled` + `downloadPath` 時，autoTMM 的 torrent 下載中落在哪、完成後搬到哪；全域 temp path 開、關、分類明說停用各一包，另記讀回來的鍵名。一台做種的 5.2.3 以 `addPeers` 直連、全域限速讓「下載中」看得到；torrent 是 private 而且關掉 DHT / LSD / PeX，不會連到公網的 peer。4.4.5 的 image 是 busybox，列檔不能用 `find -printf`。自己起停一次性容器；結論在 brief §20.2 |
| `qbittorrent_visibility_probe.py` | M4 票 19：Berth 怎麼證明 qBittorrent 看得到分類路徑——寫一個小檔、做成單檔 torrent、停住加入、recheck，看 `progress`。看得到、看不到、同名空目錄、權限不足、開了 temp path、`useDownloadPath=false` 各一包；另記移除之後留下什麼。自己起停一次性容器；結論在 brief §20.2 |
| `qbittorrent_webui_login_rules.py` | M4 票 26：`setPreferences` 收什麼樣的 WebUI 帳密——帳號 2 / 3 字元、含冒號，密碼 5 / 6 字元、六個中文字，帳號與密碼一起送時密碼太短（兩種鍵序），各記狀態碼、原文與帳號有沒有被寫進去。4.4.5 什麼都收；5.2.3 擋三條、帳號先寫。自己起停一次性容器（網段固定 172.24.0.0/16）；結論在 brief §20.2 |
| `jellyfin_username_rules.py` | M4 票 29：Jellyfin 12 收什麼樣的帳號（`/Startup/User` 與 `/Users/New` 各試一組合法與不合法的，含只有空白的密碼），以及 `GET /System/Configuration` 讀回的 metadata 語言與國家；`--fixture` 把它錄成契約測試的回應。與原始碼的 `ValidUsernameRegex` 一致。自己起停一次性容器（預設 bridge，不建 network）；結論在 brief §20.7 |
| `compose_collisions.py` | M4 票 16：套件容器撞名（票 16 之前的容器名與現在的 `berth-*` 各一次）、撞 port、`COMPOSE_PROFILES=` 空字串時 `docker compose up -d` 的結束碼、錯誤訊息與每個容器的狀態，以及 `berth` 的 `extra_hosts` host-gateway 在這台 Docker 上解到哪、連不連得到宿主上的 port。從 `deploy/docker-compose.yml` 改出隔離的 compose project，改不到（compose 換了寫法）就停下；結論在 brief §20.14 |
| `compose_profile_removal.py` | M4 票 36：選了既有之後，把服務從 `COMPOSE_PROFILES` 拿掉再 `up -d`、加 `--remove-orphans`、`docker compose stop <服務>`、再 `up -d`、不帶 profile 的 `down`，各自對已經在跑的套件內容器做了什麼。與上一支同樣從 `deploy/docker-compose.yml` 改出隔離的 project，改不到就停下；結論在 brief §20.14 |
| `nested_data_mount.sh` | M4 票 63：既有服務已經把別的資料夾掛在 `/data` 底下（Unraid CA 的 Jellyfin 模板的 `/data/tvshows`），再多掛一條 `DATA_ROOT:/data` 時兩條各看到什麼、Docker 會不會在 `DATA_ROOT` 裡建出掛載點、同名資料夾會不會被蓋住；`-v` 的先後各跑一次。結論在 brief §20.14 |
| `rootless_host_probe.sh` | M4 票 42：rootless Docker 上容器 root 與容器 uid 1000 寫的檔在宿主上是誰的；`berth` 容器以 `host.docker.internal` 與宿主區網 IP 各打監聽 `0.0.0.0` / `127.0.0.1` 的程式與既有服務的 port。只讀，跑在宿主上；結論在 brief §20.14 |
| `jellyfin_stream_probe.py` | M4 票 55：入庫的那一部片 Jellyfin 認不認得、播不播得到（Unraid 上 mover 前後各問一次）。在 `berth` 容器裡以 stdin 餵進 `docker exec -i berth python - <item id>` 跑（指令在根 README），用 Berth 存的 API key、不印出；只用標準庫。結論在 `docs/research/unraid-trial-2026-10-08.md` |
| `inline_preseed.py` | M4 票 70：qBittorrent 的 preseed 腳本寫進 compose 頂層 `configs` 的 `content`（`$` 寫成 `$$`）放到 `/custom-cont-init.d/10-berth.sh`（Compose 建容器時寫進去，不是掛載），非 swarm 下 `mode` 有沒有效（linuxserver 的 init 只跑 `-x` 的檔）、內容逐位元組是否等於原腳本、init 的 log 與 tamper 警告、兩個白名單鍵各一行、宿主 / `BERTH_IP` / 同網段別的位址打 API 的狀態碼，`restart` 與 `up -d --force-recreate` 之後再量一次；不寫 `mode` 的對照組、qbittorrent 的 profile 關掉時 `up -d` 報不報錯也一起跑。`--compose-bin` 換獨立的 Compose 二進位；只用標準庫，連同 `lib.py` 與 `deploy/docker-compose.yml`（腳本取自它的 `configs.qbittorrent-preseed`）照相對位置搬到 Linux 宿主就能跑。自己起停 compose project `berth-t70`（容器 `berth-t70-qbittorrent`，名字是協調者為了與票 42 並行指定的，不是 `berth-exp-*`）；結論在 brief §20.18 |
| `single_season_marks.py` | M5.6 票 02：只有一季的作品整季缺時，索引站認「名字 第1季」／`S01`／`Season 1` 還是名字本身——單季 CJK、單季拉丁字各一，多季各一當對照，逐站數筆數、名字對得上的筆數與它自己寫的季記號（TPB 查不到會回熱門清單）。需要一台 Prowlarr（URL 與 API key 由 argv 或 `PROWLARR_URL` / `PROWLARR_API_KEY` 給）；12 次查詢、每次間隔 3.5 秒；結果 `.local/experiments/results/single_season_marks.json`，結論在 brief §20.28 |
| `season_token_compare.py` | M4 票 84：搜尋季的記號寫 `Season N` 還是 `SNN`（CJK 比 `第N季`），真的 Prowlarr 加公開站（The Pirate Bay、Mikan、dmhy）各回幾筆、其中發佈名真的含作品名的幾筆（TPB 查不到會回熱門清單），以及這些命中自己寫 `SNN` 還是 `Season N`（站有沒有做模糊比對）。需要一台 Prowlarr（URL 與 API key 由 argv 或 `PROWLARR_URL` / `PROWLARR_API_KEY` 給）；14 次查詢、每次間隔 3.5 秒，公開站會封 IP；結果 `.local/experiments/results/season_token_compare.json` |
| `jellyfin_scan_scope.py` | M4 票 62：Jellyfin 能不能只刷新一個媒體庫（`POST /Items/{媒體庫}/Refresh`，兩個 `Default`）、會不會連別的媒體庫一起掃，對第一次掃描時是空的媒體庫、兩個路徑而其中一個空的媒體庫有沒有效，以及全庫掃描任務的範圍、時間與執行中再送一次的結果。自己起停一次性容器（image 取 `deploy/` 釘的那一個，媒體庫關掉網路 fetcher）；結論在 brief §20.1 |
| `discord_dm.py` | M4 票 121：Discord bot 私訊對真的 Discord 回什麼——從沒連過 gateway 的 bot 私訊得到嗎、超長的 `400`、沒有共同伺服器與關了私訊、錯 token 的 `401`、第一個 `429` 的 body 與 header，以及只私訊的邀請連結。每一步一次 run（`invite`、`send <label>`、`baseline`、`ratelimit`、`gateway-once`、`fixtures`；M4 票 124 加 `embed-url`：九種自架網址放 embed `url` 與寫成 Markdown 連結各送一則），使用者在 Discord 上的操作夾在中間；`fixtures` 遮掉 id 與名字之後寫 `tests/fixtures/http/discord/`。token 與 user ID 只從 `DISCORD_BOT_TOKEN` / `DISCORD_USER_ID` 讀。只用標準庫，`gateway-once` 例外（要 Berth 虛擬環境的 `websockets`，所以一律 `uv run`）；結論在 brief §20.23 |
| `m5_agent_chat.py` | M5 規劃（2026-10-27）的 AI 對話 prototype：pydantic-ai 2.61 的內建 agent 加一頁 `@ai-sdk/react` 側面板（`m5_agent_chat.html`），透過 HTTP 打一台跑著的 Berth（不 import `berth`）。確認卡存成 SQLite 一列、歷史由伺服器保管、id / 網址防護、重複呼叫偵測、壓縮、斜線指令、每輪 token 與費用。PEP 723 腳本，`uv run --env-file .env scripts/experiments/m5_agent_chat.py`；`--selftest` 與 `--demo` 不需要金鑰（腳本化的假模型與假 Berth，本體在 `m5_agent_selftest.py`）。結論在 brief §20.24 與 `docs/research/m5-prototype-2026-10-27.md` |
| `m5_agent_scenarios.py` | 對一台跑著的 `m5_agent_chat.py` 逐一跑六個情境（新番推薦、Re:Zero 全系列與壓縮、為什麼沒入庫、冷門作品、貼 RSS、要 AI 自己找網址），確認卡一律按確認，所以後端要用替身 qBittorrent（`fake_setup_server.py --scenario search`）。逐字稿與 summary 寫到 `.local/experiments/results/m5_agent/`（`--out` 可改）；`--providers`、`--only S2,S4` 挑著跑。兩種接口要各自一台全新的 Berth，不然前一輪的訂閱與追蹤狀態會干擾後一輪 |
| `m5_acceptance_scenarios.py` | M5 驗收（票 23）與 M5.6 基準（票 01）：同一套情境（加無職轉生、HxH 2011 兩個整系列變體）改打**產品**的 `/agent/chat` 與 Proposal API。每種接口自己起一台全新的 `fake_setup_server.py --scenario agent-live`（真 TMDB、真索引站、真模型與動漫資料、收下就留著的替身 qBittorrent），照 `.env` 的 `AI_*` 經 `PUT /settings/ai` 填好，逐句送出、卡片全按確認，模型問 Route 時給固定回答；每輪數字讀 `GET /agent/runs/{id}`。情境 S7 是「非人少女」那段對話、S8 是它的模糊開頭（兩句都沒說要下載），舊的 Route 情境是 `S7-route`（M5 票 23b）。summary 記種子搜尋次數、skill 載入次數、要人選 Route 的列數（Route 列數 M5 票 23b 起就有）與卡片上要選幾次（M5.6 票 11：一組一個選擇，同一部作品算一次）。`uv run --env-file .env python scripts/experiments/m5_acceptance_scenarios.py [--providers openai] [--only S7,S8] [--out DIR]`；結果寫到 `.local/experiments/results/m5_acceptance/`。S8 會先跑、S7 後跑（S7 下載同一部作品，先跑 S8 才量得準）；分開跑時用不同的 `--out` 與 `--port`。結論：`docs/research/m5-acceptance-2026-10-28.md`、`docs/research/agent-slimming-2026-11-06.md`〈基準〉 |
| `agent_sources_ab.py` | 資料來源 A/B（2026-10-28）：完整組對精簡組（只有 TMDB、網路搜尋與 Berth 原本的工具）；M5 票 23d 之後產品就是精簡組，完整組、`agent-live-lean` 情境與精簡 skill 的副本拿掉，現在量的是 `agent-live`（`--no-tavily` 讓 OpenAI 接口也沒有網搜；`--set missing --groups missing` 對 `agent-live-missing` 跑補缺集；`--set subscribe` 跑票 27 的訂閱與多語言搜尋三題，逐字稿記卡上的字幕組選項與第幾句之後出卡）。新番推薦與三部整系列（Re:Zero、無職轉生、HxH 2011）× 兩種接口 × 2 次，只跑到確認卡出現。每一次一台全新的 Berth，`--budget`（預設 $1.5）到了就停；同一個 `--out` 再跑會接著跑沒做完的。`uv run --env-file .env python scripts/experiments/agent_sources_ab.py`；結果寫到 `.local/experiments/results/agent_sources_ab/`。結論：`docs/research/agent-sources-ab-2026-10-28.md` |
| `anime_sources.py` | M5 票 16：AniList GraphQL（季表）與 Bangumi `/calendar` 對真的服務回什麼，含限流標頭與 400 的 `errors`。兩步：`record`（`record-airing <週一>` 只錄時間表那一週的放送第一頁，M5.5 票 14；AniList 每次間隔 2.5 秒，原始回應在 `.local/experiments/results/anime_sources/`）、`fixtures`（只留內容型別與限流標頭，寫 `tests/fixtures/http/{anilist,bgm}/`）。**import berth 的查詢字串**（fixture 要是 adapter 真的會送的那幾句）；不錄 429（要刻意撞上限才拿得到）。結論在 brief §20.3〈動漫資料來源〉 |
| `tavily_search.py` | M5 票 17：Tavily `POST /search` 對真的服務回什麼——成功的形狀、`include_domains` 收不收子網域、錯 key 的 `401` 與參數錯的 `400`。兩步：`record`（成功那一次花 1 credit，原始回應在 `.local/experiments/results/tavily_search/`）、`fixtures`（只留內容型別標頭，寫 `tests/fixtures/http/tavily/`）。key 只從 `TAVILY_API_KEY` 讀；只用標準庫；結論在 brief §20.24 |
| `ai_models.py` | M5.5 票 02：AI 端點的模型清單帶 key 時回什麼——Anthropic 接口 `{base}/v1/models` 的 `x-api-key` 與 `Bearer` 各收不收、分頁認不認，OpenAI 接口 `{base}/models` 的形狀，兩支錯 key 的 `401`。`python3 scripts/experiments/ai_models.py record --env <.env>`：key 從那份 `.env` 的 `AI_ANTHROPIC_*`、`AI_OPENAI_*` 讀，不印、寫檔前檢查輸出裡沒有 key；原始回應在 `.local/experiments/results/ai_models/`，只留內容型別標頭的幾份寫 `tests/fixtures/http/ai_models/`。只列模型、不花 token；只用標準庫；結論在 brief §20.26 |
| `reasoning_levels.py` | M5.5 票 17：推理程度送到真的 DeepSeek 時收不收、回不回推理文字——照 Berth 的 `build_model` 與 `chat_settings` 組請求（**import berth**，量的就是產品送的那一份），兩種接口各送四級一次，記請求本體的推理參數（不記標頭）、狀態碼、推理文字長度與 output token。`uv run python scripts/experiments/reasoning_levels.py --env <.env>`：key 同 `ai_models.py`，不印、寫檔前檢查輸出裡沒有 key；結果在 `.local/experiments/results/reasoning_levels/`。8 次很短的呼叫；結論在 brief §20.26 |
| `schedule_mapping.py` | M5.5 票 14：時間表的卡片（TMDB）對得到幾成 AniList 放送與 Bangumi `/calendar`——Wikidata（`external_ids` 的 `wikidata_id` → P8729 / P5732）對原文名完全相同，分日本與國產，兩種都對到時比一致不一致，另列對到的 AniList 放送日與 TMDB 播出日差幾天。只用標準庫；憑證讀 `TMDB_API_KEY`；回應快取在 `.local/experiments/cache/schedule_mapping/`（鍵帶日期）；結論在 `docs/research/schedule-mapping-2026-11-04.md` |
| `schedule_sources.py` | M5.5 票 08：時間表用 TMDB 當主幹夠不夠——幾組 discover 條件（動畫、原文語言、產地、窗口前後放寬一天）列得出幾成 Bangumi `/calendar` 上的作品，分母分產地與「Bangumi 這一週有集」（`/v0/episodes`）；漏掉的讀 `tv/{id}` 說原因，另列反方向（discover 有、放送表沒有）。每部 Bangumi 作品先找 TMDB id 再比 id，標題只用來找；衍生作記號（迷你動畫、特別篇）兩邊不一致就不算同一部。只用標準庫；憑證讀 `TMDB_API_KEY`；回應快取在 `.local/experiments/cache/schedule_sources/`（清單與放送表的鍵帶日期）；結論在 `docs/research/schedule-sources-2026-11-04.md` |
| `mikan_season_pages.py` | 票 324：Mikan 的番組頁對得上 TMDB 的哪一季、哪一集——每一頁的「放送开始」比各季首播與各集播出日，並逐季印出使用者說第 N 季時產品（`parser.bangumi.page_of_season`）會自己挑哪一頁、或要問。**import berth**（量的是產品的搜尋詞與名字比對）。`uv run --env-file .env python scripts/experiments/mikan_season_pages.py [tv:<id> ...]`；只讀，回應快取在 `.local/experiments/cache/mikan_season_pages/`，真的打站時每次間隔 1 秒，全部重抓約 6 分鐘。結論在 brief §20.29 |
| `lib.py` | 共用的 HTTP、輪詢、bencode、報告輸出，以及索引站搜尋的比對（`prowlarr_search`、`name_hit`、`norm_title`） |

## 幾個不明顯的地方

- **`compose.yml` 的子網 `172.29.0.0/16` 可能與這台機器上別的 docker network 撞**（`Pool overlaps`，
  2026-09-23 撞過）。不要去刪別人的網路：複製一份 compose 改子網，`prepare_qbittorrent.py --compose <那一份>`
  讓白名單跟著換，再以 `EXP_ROOT=<repo>/.local/experiments docker compose -f <那一份> up -d` 起來
  （複製出去之後相對路徑的預設值就不對了）。
- **媒體樹裡有兩組作品是故意的。** `Berth Test Show (2020) [tmdbid-1399]` 會被 TMDB 認出來，標題
  整個被遠端覆寫；`Qwxzyv Berth Probe (2099)` 對不上任何 provider，名稱完全由 Jellyfin 自己的檔名
  解析器決定。方括號 tag 有沒有滲進劇名或集名，只有在後者看得出來。
- **`jellyfin_naming.py` 不能對跑過的實例重跑。** Jellyfin 把掃描結果留在自己的 DB，刪掉媒體庫再建
  也帶得回來；插件裝過就在了，量不到「未裝插件」的基準。要重跑先砍掉 `/config`，指令見根 README。
- **`qbittorrent_matrix.py` 與 `prowlarr_host_config.py` 可以直接重跑**，它們會先清掉上一輪的
  torrent 並把 `web_ui_domain_list` 還原成 `*`。前者還會逐個試 Host 標頭找出進得去的那一個，
  所以上一輪中途壞掉也救得回來。
- **torrent 是腳本現造的**（`lib.py` 的 `make_torrent`），磁碟上沒有對應資料，加進 qBittorrent 後
  永遠不會真的下載。
- **深連結那一項是手動的**：`#!/details?id=…` 是前端路由，伺服器端測不到。`jellyfin_naming.py`
  會把兩種候選網址與可用的 item id 印出來並寫進報告的 `deep_link_candidates`，人開瀏覽器登入後
  貼上去看。實測結果記在 research 文件的 §1.8。
- **`anime_episode_source.py` 不需要容器，但需要一把 TMDB 憑證。** 跑之前設好環境變數
  `TMDB_API_KEY`（v3 API key 或 v4 read access token 都可以，themoviedb.org 的「設定 → API」
  申請）——Berth 不內建任何 provider 的 key，腳本也不留一把（票 02b）。TVDB 資料走 Sonarr 的
  Skyhook 代理，字幕組的實際釋出來自 Mikan 的 RSS。**Skyhook 只能這樣用在實驗裡**——它是 Sonarr 自營
  的封閉服務，不是給第三方的公開 API，理由寫在 research 文件的 §5。
- **它會把抓到的東西快取在 `.local/experiments/cache/`。** Mikan 的頁面動輒 500 KB 以上、
  連線常常中途被掐掉，第一次跑要十來分鐘；重跑分析（例如換 `--gap-days`）則是秒級。要重新
  抓一次就砍掉那個目錄。
- **`absolute_rule_cost.py` 直接 import 同目錄的 `anime_episode_source.py`**（`uv run` 跑腳本時，腳本所在的目錄就在
  `sys.path` 上），吃的是同一份快取，所以也要 `TMDB_API_KEY`（`uv run --env-file .env`）。為了它，後者的 `Trial` 多帶
  一個 Mikan 原始標題；那一支自己的數字不受影響。它的近似——Mikan 只有標題、沒有檔案清單，每筆當成以標題為檔名的
  單檔 torrent，合集逐集重問 `map_episode`——與限制寫在研究文件 `profile-effect.md` §6.1.1。
- **判斷「字幕組寫的 12 是哪一集」靠的是發佈時間，不是編號規則。** 為什麼要這樣做、三道校準
  閘在擋什麼，見 research 文件的 §4.1。動過 `calibrate_offset` 就要重跑 `--self-test`。
- **`jellyfin_permissions.py` 不用 compose，自己 `docker run` 一台再刪掉**（image 從 `deploy/docker-compose.yml`
  讀，跟著套件釘的版本走）。`--record` 只在伺服器是 12.1.0 時錄：fixture README 的規則是新版本開新檔名，
  版本變了就停下來由人決定，不悄悄蓋掉舊的證據。`--only a.json,b.json` 只寫這幾個檔名：加錄新的 fixture 時，
  既有那一組的使用者 id、`ServerId` 與日期不會跟著換掉（item id 由路徑決定，兩輪相同）。工作目錄預設是系統暫存目錄下的新目錄，跑完連同容器與匿名 volume 一起刪；
  `--workdir` 指定的目錄必須是空的，因為結束時整個刪掉。`--keep` 留著除錯；下次跑時腳本開頭會自己砍掉同名容器，
  但那個工作目錄要自己清。它 import 同目錄的 `jellyfin_naming.py`
  借初始精靈與等掃描，那一支的 `/Startup/*` 在 12.x 標 deprecated 但還能用。
- **它的媒體庫把網路 fetcher 全關了，metadata 只來自 NFO**：類型、年份、評分、分級、片長刻意排成彼此不同的順序，
  「伺服器真的有過濾 / 排序」才判得出來，結果也不隨 TMDB 變動。`TypeOptions` 列出型別但 fetcher 清單留空才是
  「全關」（實測：集沒有截圖、劇沒有背景圖與簡介），整個留空是「用預設」（`jellyfin_naming.py` 就是那樣）。
  圖只來自資料夾裡的 jpg：每部都有 `poster.jpg`，幾部另有 `landscape.jpg`（Jellyfin 讀成 Thumb）與 `fanart.jpg`
  （Backdrop），繼續觀看與下一集的橫卡取圖順序才錄得到（`Title.art`，M1.5 票 07）。
- **`/System/Info/Public` 回 200 不代表 Jellyfin 載入完了**：這時精靈的端點是 503，所以它先等
  `/Startup/Configuration` 回 200。每種身分（管理員、API key、受限使用者）用自己的 `DeviceId`：
  Jellyfin 以裝置管理 session，這是預防同一個裝置重新登入時作廢別的身分的 token（沒有實測過會不會）。
- **`jellyfin_images.py` 的 Berth 是另一個程序**（`python -m berth.cli serve`）：量測用 6 條執行緒並行打圖，與伺服器同一個
  程序的話兩邊搶同一把 GIL，量到的是 Python 而不是代理。資料庫直接寫好「精靈跑完、Jellyfin 位址」兩格，登入走真的
  `POST /api/auth/login`（對一次性 Jellyfin 的管理員）。海報是 ffmpeg `testsrc2` 加雜訊的 1000×1500 JPEG：純色圖幾 KB，
  縮圖的大小與時間都會失真。
- **觀看紀錄要在縮權之前寫**：縮權之後 API key 也寫不進沒權限的媒體庫（那正是要量的一列）。
- **`large_library.py` 的 Berth 一定要跑在容器裡**：帳本的路徑要與 Jellyfin 回報的 `Path` 一字不差（brief §20.1），
  Windows 宿主上的 Berth 拿到的是 `C:\...`，反查與對帳會整份對不上。所以它 build `deploy/Dockerfile` 的 `backend`
  那一層、把 `/data` volume 同時掛給 Jellyfin（唯讀）、qBittorrent 與 Berth，與正式部署同形。
- **媒體樹不寫 NFO**：TMDB id 只從資料夾名的 `[tmdbid-N]` 來（網路 fetcher 全關），與 Berth 入庫的樣子相同；寫了
  `tvshow.nfo` 的話它會被對帳當成媒體庫裡 Berth 不認得的檔案。每一集在 complete 裡各自一個 inode，媒體庫那一份是它的硬鏈接。
- **`measure` 冪等**：`viewer` / `gone` 兩個帳號每次先刪再建，重複的 torrent 回 409 照樣算。所以 `--keep` 之後可以
  `--reuse` 只重 build image 再量——改 Berth 的程式碼之後不必再等 6 分鐘的掃描。每一段量完就寫一次報告，只跑一部分時
  報告檔名帶段名（`large-library-inventory.json`）。
- **2026-09-23 這台機器（i9-13900HX）在長時間滿載下，Python 與 Jellyfin 的 .NET 都會隨機 segfault**（VM 核心 log
  有 `segfault at 0 ip 0`、崩在 `libpython` 與 `libc`，沒有 OOM）。所以容器裡的 Python 帶 `-X faulthandler`，
  Jellyfin 被 s6 無聲拉起來的次數由宿主數 `docker logs` 裡的 `Startup complete` 寫進報告，斷線的請求重打一次、不計入延遲。
  在別台機器上重量時先看 `jellyfin_startups` 是不是 1、`dropped_connections` 是不是空的。
- **`qbittorrent_stopped_recheck.py` 的 start 一定要在校驗還沒做完時送到**：5.x 的問題只發生在這個窗口裡，
  校驗一瞬間就做完的話 start 會落在「已經又停住」之後、照常生效，量出來是一片正常。所以每包預設 8 GiB
  （`--size-gib`），用 `truncate` 造稀疏的全零檔：宿主不寫任何資料、piece 雜湊只算一次，而 qBittorrent 照樣
  要讀完、雜湊完（這台機器上約 17 秒）。報告裡的 `first_check_seconds` 是加入時那一次校驗的長度，看它是不是
  遠大於 `requests_seconds`（兩支請求之間隔多久）。
- **Host 標頭帶的是容器裡的 port（`localhost:8080`），不是宿主發佈的 18093**：qBittorrent 比對 Host 的 port 與它
  自己聽的那一個，對不上時 log 是 `Invalid Host header, port mismatch`、回應是 401（不是 403）。
- **`runtime_gap.py` 對 AnimeTosho 的每個檔案頁面要自己節流**：連續無延遲地打 `/file/<id>` 會被 AT 的限速器
  擋下 HTTP 429（回應是 nginx 的預設錯誤頁，長得完全不像 mediainfo，第一版沒特判過就整份快取下來，
  量出 0 筆資料才發現）。腳本每次活的請求前都會 `_pace()`（最少間隔 0.5 秒），429 另外照 `Retry-After`
  或退避重試、不快取；要重新驗證這段邏輯，刪 `.local/experiments/cache/runtime_gap/` 裡對應的 `.bin` 重跑即可。
- **AT 對批次（多檔）種子常回 `status: "skipped"`，哪怕種子本身沒事**：不是只有失效種子才這樣，這次量到
  的 fixture 本身種子有 6+ 個屬於這種情況，腳本因此改抓同一部作品、同一段集數的另一個發佈（`is_alt=True`）
  ——集數對得上、正片內容一樣，但不是 fixture JSON 字面上那個種子／字幕組／編碼。
  fixtures 沒有的一定得靠這招時要留意這一點。
- **TMDB 有些長壽番的季集號不是每季從 1 開始**：One Piece（`tv-37854`）season 22 的 67 集直接沿用全劇累計
  的絕對集號（`episode_number` 從 1089 起），season 內找不到 episode 1；「這一季的第一集」要用
  `season_first_episode()`（該季 `episode_number` 的最小值）動態算，不能寫死 1，否則 runtime 查詢回 `None`。
- **Frieren 的 TMDB season 0「Specials」跟字幕組批次裡的 S00 特典是兩批完全不同的內容**：字幕組把 BD 特典
  編成 S00E01-11（每集長度接近正片），TMDB 的 season 0 卻是另一組 26 支 1-2 分鐘的短篇「OO 魔法」，兩邊
  集號沒有對應關係；就算真的量得到特典時長也不能拿 TMDB season 0 直接比，腳本刻意把 season-0/SP 資料整段
  排除在「正確對應正片」的分析之外，不是「拿不到」而是「這樣比較沒有意義」。
- **AnimeTosho 官方公告 2026 年 10 月初到中旬停止服務**：`runtime_gap.py` 抓到的原始資料快取在
  `.local/experiments/cache/runtime_gap/`，關站後還能對著快取重跑分析，但要擴大樣本（目前只解到 8 部
  作品，`SKIPPED_SHOWS` 裡還有幾組沒 drill down 完）要趁它還在的時候做。
- **`discord_dm.py` 量「沒連過 gateway」要用新建的 bot**：`gateway-once` 跑過一次，那個 bot 就再也回答不了這題。
  2026-10-21 第一個 bot 為了排查連過一次，那一題是另建第二個 bot 量的。
- **送之前先確認收件人在共同伺服器開著「私人訊息」**（對伺服器圖示按右鍵 → 隱私設定）。它跟著使用者的全域設定
  「加入伺服器後允許私訊」，關著時新建的伺服器也是關的，而 Discord 回的 `50278` 與「沒有共同伺服器」一字不差——
  2026-10-21 就是被它誤導，才以為是 gateway 的問題。
- **`discord_dm.py` 的每一步之間要使用者在 Discord 上動手**（邀請、關私訊、踢 bot），順序在
  [`docs/development/experiments.md`](../../docs/development/experiments.md)。`baseline` 與 `ratelimit` 會私訊收件人約 10 則。
  `fixtures` 只收 `FIXTURE_NAMES` 那九份，其他 `send` 的結果只留在 `.local/experiments/results/discord_dm/`。
- **`m5_agent_chat.py` 的對話紀錄在 `.local/experiments/m5-agent-PROTOTYPE-wipe-me.db`**，跨重啟保留（重啟後按舊卡片正是要驗的）；
  要從頭來就刪掉它。頁面的 React 與 AI SDK 從 esm.sh 載入：`ai` 與 `@ai-sdk/react` 要帶 `deps=zod@3.25.76`，
  不帶或帶 zod 4 時 esm.sh 解出來的 `zod/v4` 缺匯出，頁面一片空白。
