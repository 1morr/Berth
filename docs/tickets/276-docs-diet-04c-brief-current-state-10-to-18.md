---
status: done
phase: 8
feature: 文件
needs: [274]
---
# brief 去歷史（下）：§10–§18

同 04b。這張改寫 metadata、帳號、播放、頁面、AI 與通知、RSS、部署、里程碑、延後清單。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

同 04b。這張改寫 metadata、帳號、播放、頁面、AI 與通知、RSS、部署、里程碑、延後清單。

## Approach

照 spec〈改寫規則〉改寫 §10–§18。章節與小節號不變（§16.4、§15、§11 各被 `berth/` 引用 60–100 次）。

- §17 里程碑：已驗收的寫一句加 archive 連結，M6、M7 照現況。
- 和 04b 可以並行，但兩張都改 brief：後做的先 rebase。

## Done when

- [x] 前後大小與歷史標記數貼 Comments；剩下的標記逐條有理由
- [x] 對照表貼 Comments，§10–§18 每個【決定】、規則、數值都對到新版位置或 ADR
- [x] 收尾 code-review 的 Spec 軸照對照表逐節比對舊版，結果貼 Comments
- [x] 發現的矛盾列在 Comments 問使用者，沒有自己挑
- [x] 全部檢查與 test 綠；progress.md 記一列 session；commit；不 push

## References

- `docs/specs/docs-diet/spec.md`（〈共同規則〉〈改寫規則〉）；brief §10–§18（約 270 行 76 KB，最大是 §16.3、§16.4 共 32 KB）；`docs/adr/` 的索引（brief §19）

## Evidence

舊流程在 `e4aaec5b`（2026-10-30）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

### 前後量測（開工 commit `7a7f7419`，§10–§18 = 第 564–832 行）

| | 行數 | 位元組 | 歷史標記（票規定的 regex） |
| --- | --- | --- | --- |
| 舊版 | 269 | 82,486 | 90 |
| 新版 | 545 | 74,850 | 3 |

行數增加是因為長段落拆成清單與表。剩下 3 條都是 `docs/research/` 檔名裡的日期（`agent-sources-ab-2026-10-28`、`fribb-vs-chaining-2026-10-28`），是唯一的證據指標，留。章節與小節號不變；§15 的子標題不編號（`berth/` 引用 §15〈offset 建議〉的名稱仍在）。

### 對照表（舊版 → 新版）

| 節 | 舊版的決定 / 規則 / 數值 | 新版 |
| --- | --- | --- |
| §10 | 只用 TMDB 的三條理由；TVDB 不採用與三種來源失敗率 8.0 / 7.6 / 7.6%、三個代價；授權不是差異；弱點 573/627=91%、16%、4.4%；四種編號習慣；TVDB 插件警告；Fribb 不用；回頭重看的條件 | 同；「更正」「撤銷的第 4 條」刪（條件由四條改三條），授權併成一條 |
| §11 | 管理員登入成為 admin；user 權限；admin-only 清單與 `api/gate.py`；不自建密碼；Jellyfin 掛掉取捨 | 同，拆清單 |
| §12 | 深連結格式與不帶 `serverId`；對外網址推導；不做內嵌播放器；瀏覽由 Berth 取代；權限由 Berth 擋（`userId` 取自 session、`UserViews`） | 同 |
| §13 | 九個頁面；Media 詳情的搜尋 torrent 與「這部作品的下載」規則 | 同；後者拆成表後清單 |
| §14 | API-first；AI native 原則；三層漏斗；`needs_person`；影子；巡檢；M4–M7 表；Proposal；確認卡四條（Route、字幕組、已有的集、總覽卡）；provider | 同 |
| §15 | Feed 來源、RSS Series 鍵（含括號註記）、排除三層與格式、只往前看、逐筆放行、處理流程、綁定（有把握、Route、`lookup_retry` 1/4/12 小時、季名、14 天）、補舊集與每日補漏、預覽、季號與 offset、證據夠強七條與量測數字、offset 建議、從 Media 頁訂閱（含關鍵字只綁一組、`rss.prime_feed`、`rss.list_subscriptions`、`rss.delete_feed`、只下載現有的）、一次性連結、呈現與已完結 | 同，分九個未編號小節 |
| §16.1–16.2 | 技術棧、目標環境、bind mount、使用者文件清單；外部呼叫、DB、秘密、日誌遮蔽、安全、測試、i18n、授權 | 同 |
| §16.3 | TMDB 閘門；四個服務的預置 / 一鍵設定表；Prowlarr 站；不偵測；只存驗過的憑證；profiles 與容器名；「沿用 Jellyfin 帳密」全部規則；不存明文 | 同；Prowlarr 站與沿用規則從表格格子與長條目拆出 |
| §16.4 | 接管範圍與物件表（17 列）；換台規則；閘門；硬規則；三服務的條件與版本下限；`localhost`；不搬媒體庫；不改全域偏好；健康檢查；不支援 | 同 |
| §17 | M0–M7 與之後 | M0–M5 一句加 archive 連結（Spec 軸後補回 M0、M5 的幾項驗收條件）；M6、M7 照舊 |
| §18 | 12 列 | 同；「AI 解析」改「M5 起；背景任務在 M6」 |

### code-review（Spec 軸，opus，逐節比對 `git show 7a7f7419:docs/design-brief.md`）

沒有丟現行識別符與數值。指出 2 處計畫被寫成現況（§13 設定列「之後加」、§16.2「未來」）與 5 處小細節，已修：兩處改回；offset 建議的「M5 驗收之後」、三層漏斗的 M3 / M4、§17 M0 與 M5 驗收條件補回；§17「M6、M7 是進行中」改「尚未驗收」。其餘（M1.5、M4 驗收欄的縮短、`之後` 列括號）屬已驗收里程碑的歷史，不補。

### 發現的矛盾（舊版就有，沒有自己挑，請使用者決定）

1. §18 「AI 助理（側面板、外部對話、MCP）｜M6 / M7」對 §14、§17 的側面板對話在 M5（已驗收）。新版照舊寫 M6 / M7 並註明 M5 核心先到。
2. §18 「AI 解析｜M5」：M5 只做 AI 核心，背景 AI 任務在 M6；新版改成「M5 起；背景任務在 M6」是我的推論，請確認。
3. §20.1 仍寫「不納入第一階段」，與新 §10 不用「第一階段」的說法不一致（不在本票範圍）。

### 驗證

`uv run pre-commit run --all-files` 全過；`pytest tests/unit` 2180 passed。

### 補驗證（最後一個 commit `4e79324a` 之上）

- `uv run pytest -q`（含 integration；`pyproject.toml` 預設排除 `e2e` 標記）：5280 passed, 1 skipped, 28 deselected。
- `uv run pre-commit run --all-files`：13 項全 Passed。

### 「§19 列名」舊引用（04a 留下的）

- **brief §10–§18**：已無「§19 某列」引用（grep 為 0），本票範圍完成。
- **`CONTEXT.md`**（04a 指定 04b/04c 一併改，04b 沒動）：兩處「brief §19 D1、D2」「§19 D1」改連 ADR-0013，本次補改。
- **brief §20.x 約 6 處**（第 1482、1674、1741 行附近的「結論維持 §19」「§19『精靈改為每個服務手動選擇』那一列」「§19 E4」等）：屬 03a/03b 範圍、那兩張已封，沒人接手。建議併入票 08 收尾，改連 ADR-0001 / 0010 / 0009。
- **plan 約 23 處 §19 引用**：05c–05e 改寫各節時改連 ADR（04a 已指明對應：D1–D7→0012/0013/0001、E4→0009、手動選擇→0010、RSS 呈現→0007）。
- **`berth/`（約 40 處，如 `models/setting.py`「§19『M5 的方向』⑧」）**：spec 規則 5 這輪不改程式碼，只有兩個 docstring 例外。建議票 08 驗收時列為「後續程式碼註解清理」交使用者排。

## 舊流程的資料

- 舊編號：docs-diet 票 04c（`.scratch/docs-diet/issues/04c-brief-current-state-10-to-18.md`）
- 舊票的 Blocked by：04a

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-30 | docs-diet 04c brief §10–§18 去歷史 | 歷史標記 90 → 3（只剩研究檔名）；269 行 82 KB → 545 行 75 KB；號碼不變；Spec 軸補回 8 項；對照表與 3 條矛盾（§18 的 AI 里程碑等）在票 Comments 問使用者 | `/implement` 票 05c |
