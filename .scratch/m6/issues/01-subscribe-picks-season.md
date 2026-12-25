# 01 — 以作品訂閱挑對那一季，發 0.5.2

**Status:** ready-for-agent

**Blocked by:** 00

**讀:** spec〈範圍〉M5.6 遺留第 1 點、〈共同規則〉；brief §20.29、§15〈從 Media 頁訂閱〉；`docs/research/agent-slimming-2026-11-06.md` §8〈已知缺陷〉；M5.6 票 08 的 Comments（`match_bangumi` 的設計）；plan §6〈agent〉

## 為什麼

0.5.1 已經發出去的缺陷：`rss.subscribe` 只收 `media_id` 與字幕組，`services.bangumi.match_bangumi` 拿作品的 `first_air_date` 比對 Mikan 番組頁的開播日。TMDB 一個條目、Mikan 每季一頁時挑到第一季，按下確認後 backfill 把舊集送進下載（實測《黑色五葉草》100 筆、《葬送的芙莉蓮》39 筆）。送出的 torrent 收不回，所以先修、先發版。

## 做什麼

0. **先止血，發 0.5.2**（2026-11-12 M5.6 回顧，使用者同意）：作品在 TMDB 有不只一季、或 Mikan 對到不只一頁時，卡片先問使用者是哪一季，不自己挑；測試先紅再綠。發版照第 5 步（tag 與 push 先問）。完整修法照下面 1–5 步做，修完再發一次。
1. **先量**（`mattpocock-skills:prototype`，腳本留在 `scripts/experiments/`）：對 Mikan 實頁重量一次 brief §20.29 的兩部作品，另找一部 split-cour 被拆成兩頁、一部 Mikan 的頁比 TMDB 的季粗的作品。記下每一頁的開播日與 TMDB 各季的 `air_date` 怎麼對得上，結果補進 brief §20.29（附來源）。
2. **定修法**：訂閱帶上「第幾季」，或比對被推薦那一季的 `air_date`（brief §20.29 的兩個方向），照第 1 步的資料選，理由寫進 Comments。對不上任何一頁、或一季對到不只一頁時怎麼辦也要定（傾向：問人，不猜）。
3. 實作（`mattpocock-skills:tdd`）：卡片說出挑到的是哪一頁、哪一季；卡片的參數帶上番組 id 與季，核准時照用，不再重新 `match_bangumi`（現在 `services/rss.py:2938-2943` 核准時會重找一次，站上變動時訂到的可能和卡片顯示的不同；M5.6 票 08 Comments 的取捨，票 09 已有在卡片選項藏 `kind`、`term` 的先例）；給模型的工具 schema 跟著改時，`test_agent_tools.py` 一起改。
4. 用真模型重跑 S1 與 S6（`scripts/experiments/m5_acceptance_scenarios.py`，兩種接口），確認沒有送出舊集，數字補進研究文檔 §8。
5. **發 0.5.2**：CHANGELOG 收成 0.5.2、`pyproject.toml` 與 `uv.lock` 同步，tag 與 push 先問使用者（照 0.5.1 那一列的做法）。

## 驗收

- [ ] 止血版先發：多季作品卡片問季、不自己挑（整合測試），0.5.2 的 tag 與 push 已問過使用者
- [ ] 核准時用卡片帶的番組 id 與季，不重新比對（整合測試：預覽後替身 Mikan 頁變動，訂到的仍是卡片上那一頁）
- [ ] brief §20.29 的兩個情境挑到使用者要的那一季（整合測試，用替身 Mikan 頁）
- [ ] Mikan 實頁量過一次，結果與來源在 brief §20.29；split-cour 與「頁比季粗」各有一條測試
- [ ] 對不上或對到多頁時不自己挑（整合測試）
- [ ] 真模型重跑 S1、S6 沒有送出舊集，數字在研究文檔
- [ ] 全部檢查、pytest、vitest 綠；完整修法的 CHANGELOG 已收成下一版；tag 與 push 已問過使用者

## Comments

### 第 0 步「先止血」（2026-12-25，在 commit 04cc6664 上驗；之後只改了演練替身的 docstring 與本票）

第 1–5 步的完整修法還沒做，`Status:` 不改；驗收第 1 條還缺發版（tag 與 push 由協調者問），所以先不勾。

**做法**

- `services.bangumi.match_bangumi` 不再替人挑：TMDB 不只一季（特別篇不算）、名字對得上的番組不只一頁、或有一次搜尋讀不到時，把每一頁都交出去。只有一季一頁時流程照舊。
- 卡片的字幕組選項多了 `bangumi`（番組名、開播日、打不打得開）。先選是哪一季，再列那一頁的字幕組；什麼都不預選，沒選就不畫確認鍵，伺服器也擋（`subgroup_required`）。
- 選項的 `key` 是 `mikan:<番組>:<字幕組>`，核准時 `rss.subscribe` 收 `bangumi_id`、只讀那一頁。沒有加資料表欄位。
- 直接叫命令而該問卻沒帶番組是新的拒絕 `bangumi_required`。模型的卡片列（`WorkSubscriptionRow`）沒有這一格，給了連卡都不出。
- **關鍵字站那條路查過，會送出舊季**：搜尋詞是不帶季名的作品名，第一批又預設全部下載（改之前 `TestTheKeywordRoute` 紅在舊集變成 `downloaded`）。可能不只一季時改成預設「只追之後的」，要下載列出的那幾筆得自己選。

**證據**

- 測試：`tests/integration/test_subscribe_season.py`（兩個情境、讀不到、關鍵字站、舊卡）、`test_agent_write_tools.py::TestWhichSeasonOnTheCard`（卡片、預覽後站上變動、模型不能帶番組）、`ConfirmCard.test.tsx`（鍵盤、選項念得出來）、`web/e2e/agent.spec.ts`「以作品訂閱」（1280 與 390）。
- 畫面在 [`01-subscribe-picks-season/`](01-subscribe-picks-season/)：`before-*` 是同一份替身資料在舊程式上的樣子（只列 2022 年那一季的字幕組，沒說是哪一季）、`after-unpicked-*` 沒選時沒有確認鍵、`after-picked-*` 選好之後。
- 真的 Mikan 與 TMDB，只讀跑一次卡片預覽用的 `rss.subscription_offers`（暫時資料庫，沒有設 qBittorrent、沒有按確認；括號是番組頁上列的筆數）：

```text
tv:73223 黑色五葉草: TMDB seasons S0 2016-11-27, S1 2017-10-03 (170), S2 2026-10-03 (26)
asks which season: True
  bangumi 4074 黑色五叶草 第二季 premiere 2026-10-03: Kirara Fantasia(15), 沸班亚马制作组(15), NEO·QSW(13), ANi(12), 生肉/不明字幕(2), Nix-Raws(11)
  bangumi 1433 黑色五叶草 premiere 2017-10-03: 动漫花园(15), 生肉/不明字幕(6), 八重樱字幕组(15), 追新番字幕组(15), 极影字幕社(15)
tv:209867 葬送的芙莉蓮: TMDB seasons S0 2023-10-11, S1 2023-09-29 (38)
asks which season: True
  bangumi 3821 葬送的芙莉莲 第二季 premiere 2026-01-16: 19 subgroups（LoliHouse(10)、ANi(10)、喵萌奶茶屋(15)……）
  bangumi 3141 葬送的芙莉莲: 番組頁 404，列出來、選不了
```

全部檢查：`pre-commit run --all-files` 全過；`pytest -n 5` 6006 passed、1 skipped；`pnpm -C web test` 2465 passed；`pnpm -C web e2e` 102 passed、1 skipped。

e2e 第一輪有兩條紅（`agent`「斜線指令」、`rss-subscribe`「詳情頁訂閱」），單獨跑兩次與整套重跑一次都過。兩條都是 spec 原有的時序洞，當時機器負載約 30：前者在上一輪回覆收尾之前就按 Enter；後者的按鈕名沒加 `exact`，搜尋結果先回來就對到 9 顆。這一輪沒改它們。

**送審前補的一處**（2026-12-25，驗的是這一行所在的 commit）：番組頁把某一組列滿 15 筆時，卡片「送出」那一行與字幕組選項都寫「至少 15」，沒列滿的照舊寫確切數字。畫面是 `after-at-least-1280.png`（替身第一季的一組有 25 集、頁上列 15 筆）。測試在 `test_rss_mikan.py`（14 與 15 筆）、`test_agent_write_tools.py`、`test_subscribe_season.py`（舊卡沒有這一格）、`ConfirmCard.test.tsx` 與 `agent.spec.ts`。跑了訂閱、agent、proposals 相關的 pytest 1131 passed，vitest 2466 passed，e2e 的 `agent` 與 `agent-390` 36 passed，pre-commit 全過。

**第一輪審查打回後補的**（2026-12-25，驗的是這一行所在的 commit）：規則收成一句——**確認得了只有一季才不問**，確認不了的一律問、把看到的每一頁都列出來，關鍵字站預設只追之後的。

- 「第2部分」這一類：名字以作品名開頭、後面還有字就列出來（`parser.bangumi.name_ahead`），不加季名寫法。最多讀 8 頁（`MAX_BANGUMI_PAGES`），名字最像的先讀，沒讀的在卡片上說出名字（畫面 `after-unlisted-*.png`，暫時把上限調成 2 拍的）。
- Mikan 只搜得到第二季那一頁：列出來問，也給關鍵字站的選項。
- 有一次搜尋讀不到、其餘沒結果：關鍵字選項預設只追之後的；關鍵字站也沒有時說讀不到。
- 升級前的關鍵字舊卡、直接叫命令帶 `kind=nyaa`：沒說第一輪就由伺服器照同一個規則定（`bangumi.confirmed_one_season`）；明說「全部」的照送。
- 先紅再綠：五條都在舊程式上重現過，其中三條紅在舊集變成 `downloaded`。補了審查點名的兩處（一季兩頁走關鍵字站、選項參數帶 `first_batch`）。fixture 是真站的 `home-search.86.html`、`home-bangumi.2456.html`、`home-bangumi.2586.html`。
- 真站只讀重跑：《86》列出 2586 與 2456；《芙莉蓮》3821 與打不開的 3141，另列 nyaa 的字幕組、預設只追之後的；《黑色五葉草》4074、1433，多列出 1321「OAD」。
- 兩條 e2e 的時序洞在另一個 commit（e233ea6c）修了根因：「斜線指令」等「停止」換回「送出」再送下一則（回覆還沒收尾時輸入欄會擋下 Enter）；「詳情頁訂閱」的按鈕名加 `exact`。連跑 5 次都過；這台不忙時原本也多半會過，所以根因是照程式與失敗紀錄判斷的。
- e2e 用的是本機已有的 chromium headless shell 1260（鎖定版是 1243，沒有下載）。
- 檢查：訂閱、agent、proposals 相關的 pytest 1159 passed；vitest 2468 passed；e2e 的 `agent`、`agent-390`、`rss-subscribe`、`rss-subscribe-390` 38 passed；pre-commit 全過。整批由審查者重跑。

**留給下一輪**

- 整季真正的筆數還是不知道：番組頁每組最多列 15 筆（`mikan.PAGE_RELEASE_LIMIT`，1433 的字幕組 16 頁上 15 筆、feed 有 100 筆），列滿時卡片只說「至少 15 個」。要說出確切數字得多讀一次單一 feed。作品頁的 Mikan 訂閱共用同一行字幕組，還是寫「15 筆」。
- 只有一季一頁、但那一頁是《芙莉蓮》這種併季作品的第一季時（Mikan 還沒開第二頁）照舊不問。
- 名字不是以作品名開頭的頁（「劇場版 X」、只寫篇章名、或 TMDB 沒有的譯名）認不出來，不會出現在清單上；其餘帶篇章名的頁都會列。
- 選「只追之後的」之後，搜尋結果才冒出來的舊集，下一輪輪詢仍會送：輪詢只看有沒有見過，不看發佈日。

決定：TMDB 剛好一季、只搜到一頁、名字相等、開播日對得上、每次搜尋都有回應才不問，其餘一律問（Agent 定）
決定：搜尋列著但番組頁打不開的一季照樣列出來、選不了，不讓整張卡失敗；每一頁都打不開才是 `feed_unreachable`（Agent 定）
決定：選番組不另加決定欄位，字幕組選項的 `key` 帶番組 id，所以不改資料表（Agent 定）
決定：升級前存下的卡按下去時該問的作品一律拒絕（`bangumi_required`），請助理重新提一張；一季一頁的照常訂（Agent 定）
決定：舊卡上選關鍵字站的，畫面預設改成「只追之後的」：分不出有沒有舊季，照收得回來的那一邊（Agent 定）
決定：關鍵字站不擋下，確認不了只有一季時第一輪預設只追之後的，現有的由人自己選（Agent 定）
決定：Mikan 上沒有的作品也算確認不了只有一季，改用關鍵字站時預設只追之後的（Agent 定）
決定：名字像的番組一次最多讀 8 頁，名字最像的先讀，沒讀的在卡片上說出名字（Agent 定）
變更：Fixed｜以作品訂閱｜作品不只一季時，確認卡先問要訂哪一季，不再自己挑到第一季而下載整批舊集
變更：Fixed｜以作品訂閱｜按下確認訂到的就是卡片上選的那一頁番組；那一頁讀不到就說讀不到，不改訂別的
變更：Fixed｜以作品訂閱｜Mikan 番組頁沒把整季列完時，確認卡寫「至少 15 個」，不再把它說成會送出的確切數量
變更：Changed｜以作品訂閱｜改用 nyaa、acg.rip 訂閱時，除非確認得了作品只有一季，預設只追之後的，不先下載搜到的舊集
變更：Fixed｜以作品訂閱｜Mikan 把後半季寫成「第2部分」這類名字時，確認卡也會列出那一頁讓你選
Session 紀錄：2026-12-25 做第 0 步止血：訂閱先問是哪一季、核准照番組 id 走，關鍵字站預設只追之後的；完整修法還沒做
