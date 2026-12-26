---
status: done
phase: 6
feature: 通知
needs: [221]
---
# Tracer：「可以看了」送到管理員的 Discord

M4 本體的第一條端到端：一筆 Job 在 Jellyfin 認出來，管理員的手機收到「可以看了」。之後的種類、每人設定、故障處理都疊在這條路上。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

M4 本體的第一條端到端：一筆 Job 在 Jellyfin 認出來，管理員的手機收到「可以看了」。之後的種類、每人設定、故障處理都疊在這條路上。

## Approach

1. **開頭先 `/impeccable shape` 通知設定頁**（`docs/specs/m4/notify-settings-shape.md`）：設定頁新的一個分頁「通知」，這張只放管理員那一半（bot token、邀請連結、我的 Discord ID、測試按鈕），票 124、125 會往上加。
2. **資料**：`notifications` 待送表（plan §11.5 列的欄位）與 migration；每位使用者的 Discord user ID 存在使用者身上（這張就定成 per-user，票 125 再開放給每個人）；bot token 存在設定裡新的通知分組，API 回應只回「已設定」不回原文。
3. **adapter**：`adapters/notify/` 的 channel 介面（送一則給一位收件人，回成功或分類過的失敗）＋ Discord 實作（照票 121 的結論）＋ Fake；契約測試用票 121 錄的回應。Discord API 的 base URL 可由環境變數覆寫（給票 133 的 e2e 指到假伺服器），寫進 `docs/development.md`。
4. **services**：寫入一則（與觸發它的狀態變更同一筆交易）、送出一輪；新模組的公開 `async def` 標 `@command`。
5. **pipeline**：新的送出迴圈，照現有迴圈的慣例掛進 lifespan。這張只做「失敗留著下一輪再送」，退避、放棄與健康頁是票 128。
6. **「可以看了」**：`jellyfin_item_resolved` 寫下時，給每位有 Discord ID 的管理員排一則；內容說得出作品、季集與 Route（電影只說作品）。
7. **測試按鈕**：送一則測試訊息給按的人，失敗時當場說出原因。
8. CONTEXT.md 加「通知」與「待送表」的詞；CHANGELOG〈Added〉。

## Done when

- [x] 一筆 Job 寫下 `jellyfin_item_resolved` → 每位有 Discord ID 的管理員各一則，內容含作品、季集、Route（pytest，Fake channel）
- [x] 觸發的交易 rollback 時沒有通知列（pytest）
- [x] 送出迴圈對 Fake 送出後狀態是已送；Discord 回 5xx 時留著、下一輪再送（pytest）
- [x] 契約測試對票 121 錄的成功與失敗回應綠
- [x] bot token 不出現在任何 API 回應與 log（pytest 捕 log 斷言；變異：在 log 印一次 token 會紅）
- [x] 通知設定頁：設 token、填 ID、按測試（vitest；playwright 實跑附截圖）
- [x] 使用者用真的 bot 收到一則「可以看了」與一則測試訊息（手動，記在 Comments）
- [x] 全部檢查、pytest、vitest 綠；import-linter 依賴方向沒破；CHANGELOG、CONTEXT.md、development.md、progress.md 已更新

## References

- plan §11.5〈通知〉、§1（依賴方向）、§3.2（背景迴圈慣例）、§3.3（交易紀律）、§8 一個 adapter 的寫法（qBittorrent）；brief §5.2（`jellyfin_item_resolved`）、§14、§20.23；`docs/research/discord-notifications.md`；`berth/services/resolver.py`（寫 `JELLYFIN_ITEM_RESOLVED` 那段，約 :621）；`berth/main.py` 的 lifespan（迴圈怎麼掛）；`berth/adapters/qbittorrent/`（client＋fake 的樣子）；`berth/models/setting.py`；CLAUDE.md〈架構規則〉的 `@command`；CONTEXT.md

## Evidence

舊流程在 `daf49e02`（2026-10-21）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- 2026-10-21 實作（session 紀錄見 progress.md）。截圖在本票目錄（演練後端，1280 / 390 各五格）。
- 2026-10-21 **驗收第 7 條（手動）通過**：本分支在 `tests/e2e/compose.yml` 那一套（真的 qBittorrent 5.2、Jellyfin 12.1、本分支 build 的 Berth）上，精靈走完、使用者在設定 → 通知貼上 berth-exp-121（Reset 後的新 token，bot 已在 berth-test 伺服器）、填自己的 ID、按測試，手機收到「Berth 測試訊息」。之後觸發 Frieren 7ACG BD 合集入庫（17:28:53 放進下載路徑並 recheck），Job `imported`、Jellyfin 認完全部正片，17:30:51 待送表那一則 `sent`（`attempts` 0），使用者確認手機收到「可以看了：葬送的芙莉蓮」，季集 `S00E01–E11, S01E01–E28`（合集附的 11 支特典歸第 0 季）、`Route: Anime`。從 Berth 容器打 Discord 要帶 `DiscordBot (…)` 的 User-Agent：urllib 預設的 UA 被回 403（Cloudflare），Berth 的 adapter 本來就帶。驗收完 `down -v` 拆掉。
- **log 的 token 檢查捕的是 Berth 實際寫出的等級（INFO）**：DEBUG 底下 aiosqlite 會印 SQL 參數，`settings` 那一列的整份 JSON（每一種憑證都在裡面）就在其中。root level 固定 INFO、沒有開關，所以不寫出去；之後若加「調 log 等級」的開關，要先處理這件事。不是這張票特有的。
- `GET /applications/@me` 沒有錄製回應（回應裡有 application 擁有者的帳號，票 121 不存），契約測試只用文件上的 `id`、`name`（brief §20.23 補了來源）。
- code-review 已改：README 兩份「還沒有通知」、brief 決定列少一欄、plan §6 的 settings 列欄位錯置、`send` 在 200 缺 channel id 時會丟 `KeyError`、一輪遇到管道層級的失敗（401、429、連不上）不停下、先存再移除 token 時狀態句還說「已儲存」、API 手抄欄位改 `from_attributes`、`DEFAULT_API_URL` 別名、補電影只說作品的測試。
- code-review 未處理（歸屬）：
  - 沒設 token、或收件人清掉 Discord ID 時，待送表的列一直是 pending，之後設好就把舊的一次送出 → 票 128 的放棄條件（太舊的不送）。
  - 一輪不控速：Discord 送訊息的 bucket 一次 5 則，積壓多時後面的會 429（現在一遇到就停這一輪）→ 票 128。
  - `set_bot_token` 收 `user_id` 只為了回這個人看到的 view；票 125 開放給每個人、拆「我的 Discord」端點時一起看。
  - `domain.Language`（通知語言）與 `parser.Lang`（字幕語言）兩個「語言」並存，CONTEXT.md 沒分；名字目前不衝突，沒改。
  - 假的 Discord 替身共用一個可變的 `token`：同時拿兩把會互相蓋掉，只影響測試與演練。
  - 前端的小決定（子代理實作時定、shape 沒列）：空 token 按儲存不送出（清掉只走「移除 token」）、已存的語言與介面不同時多一句、邀請連結的開啟鍵叫「開啟邀請連結」。

## 舊流程的資料

- 舊編號：M4 票 123（`.scratch/m4/issues/123-ready-to-watch-tracer.md`）
- 舊票的 Blocked by：121

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-21 | M4 123 Tracer：「可以看了」送到管理員的 Discord | 先 `/impeccable shape`（`docs/specs/m4/notify-settings-shape.md`，使用者選「每人一個通知語言」）。**資料**：`notifications` 待送表、`users.discord_user_id` / `notify_language`（migration `d5e8a2c7f914`）、`NotifySettings`（token 只寫不讀，順手存 application id 與名字）。**adapter** `adapters/notify/`：`NotifyChannel`（送一則回 `Delivery`，不丟例外）、`DiscordBot`、`discord.HttpDiscordBot`（兩步私訊、`allowed_mentions` 不解析、`DISCORD_API_URL` 可換）、`FakeDiscordBot`；契約測試吃票 121 的九份錄製回應。**services** `notify`：`queue_ready` 在 `resolver._announce` 寫 `jellyfin_item_resolved` 的同一筆交易、`send_due`（逐則送逐則 commit，管道層級失敗停這一輪）、設定命令與測試；後端第一次自己組人話（zh-Hant／en）。**pipeline** `notify_sender` 每 10 秒。**API** `/settings/notifications`（GET、PUT bot、PUT me、POST test）。**前端**（sonnet 子代理照 shape）：設定分頁「通知」（不是泊位，隔一條線）、vitest 27 條、e2e `notify` / `notify-390`，截圖在票目錄。變異手跑：拿掉 queue、失敗也標已送、log 印一次 token、拿掉停輪、狀態句不重設，各紅。CONTEXT.md、CHANGELOG、brief §19／§20.23、plan §3.2／§6／§11.5、development.md、`.env.example`、README 兩份、DESIGN.md 同步。pre-commit 全過、pytest 4162 passed / 2 skipped、vitest 2109 passed、e2e `notify` / `notify-390` 綠；code-review 已改與未處理的見票的 Comments | 票 124、125（開新 session） |
| 2026-10-21 | M4 123 驗收第 7 條（手動） | 本分支起 `tests/e2e/compose.yml` 那一套（不拆，驗收完才 `down -v`），精靈走完；使用者以 berth-exp-121 的新 token 收到測試訊息；Frieren 7ACG BD 合集入庫後約 2 分鐘「可以看了：葬送的芙莉蓮」（`S00E01–E11, S01E01–E28`、`Route: Anime`）送達、待送表 `sent`，使用者確認手機收到。票 123 done | 票 124、125（開新 session） |

### 這張票的決定與偏差

- 2026-10-21 M4 票 123：**通知用每個人自己的語言寫**（使用者選），票面沒說：存 Discord ID 的那一刻記下介面語言，待送表存事實、送出時組字（brief §19）。
- 2026-10-21 M4 票 123：**一輪遇到管道層級的失敗（401、429、連不上）就停這一輪**，票面只說「失敗留著下一輪再送」：限速時失敗的請求也扣額度（brief §20.23），連送只會把每一則的次數灌高。退避與放棄仍在票 128。
