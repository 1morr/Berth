---
status: done
phase: 6
feature: 安裝精靈
needs: [135]
---
# 只存驗過的憑證、錯誤標在欄位上

- 錯的 TMDB key 照樣存下，右欄寫「已存下，沒通過驗證」。Home Assistant 是驗過才 `create_entry`。
- 錯誤都是頁面層級的橫幅加手動步驟，不標在欄位上（只有頁 1 的帳號規則例外）。Sonarr 與 Home Assistant 都會把錯誤標到欄位：位址錯標位址，帳密錯標帳密。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼（2026-10-06 審計）

- 錯的 TMDB key 照樣存下，右欄寫「已存下，沒通過驗證」。Home Assistant 是驗過才 `create_entry`。
- 錯誤都是頁面層級的橫幅加手動步驟，不標在欄位上（只有頁 1 的帳號規則例外）。Sonarr 與 Home Assistant 都會把錯誤標到欄位：位址錯標位址，帳密錯標帳密。

## Approach

1. TMDB 與既有服務的憑證改成測過才存。`GET /setup/tmdb` 的回應語意會變，欄位可以保留，但「已存下，沒通過驗證」這個狀態要消失。記進 CHANGELOG。
2. 連線錯誤分兩類，標在各自的欄位旁：
   - 位址類：`unreachable`、`scheme_*`、`protocol_mismatch`、localhost
   - 憑證類：`auth_required`、`ip_banned`、API key 錯

   其餘的留在頁面層級。人話、手動步驟、技術細節的分層照票 21 / 25 保留。

## Done when

- [x] 整合測試（雙向）：錯的 TMDB key 不存、對的才存；既有服務的憑證同一條
- [x] vitest：位址錯時錯誤標在位址欄、帳密錯時標在帳密欄（頁 1、2、4 三頁同一個元件）；`aria-describedby` 指到錯誤
- [x] playwright 實跑三種錯誤，附截圖
- [x] 全部檢查（`pre-commit run --all-files`）、test、前端 e2e 綠燈

## References

- `docs/research/wizard-audit-2026-10-06.md`（S1 頁 5「錯的 key 也被存下」、§E 共同慣例 2 與 5、「Berth 精靈哪裡不統一」第 6、7 條、簡化方案 E-6、改進清單 P2-3）；票 21、25、31；brief §16.3；plan §9.3

## Evidence

舊流程在 `e5d3d867`（2026-10-07）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**做了什麼**

- 後端：既有服務先拿表單那一組測（`setup._candidate` + `_test_connection` 改收連線），測過才存；測不過是 `ConnectionFailedError` → 400 `connection_failed`，`ChoiceRefusalOut.attempt` 帶那一次的結論，選擇、連線、頁的結果、Route 檢查都不動。TMDB `verify_tmdb` 測不過一律不存（06i 那一條併進來），`api_key_present` 只在驗過時為真。
- qBittorrent 連錯次數改記在 `SetupQbittorrent.auth_failures`（以位址為鍵），`ServiceTest.auth_failures` 拿掉：沒存下的那一次也要數。
- 前端：`signals.connectionField`（每種理由一格的 `Record`，後端多一種理由 tsc 逼人歸類）；`ExistingForm` 位址類標位址欄、憑證類標憑證欄（qBittorrent 兩格都標、那一句寫一次、兩格的 `aria-describedby` 指到它，`Field` 多 `invalid` / `describedBy`）、其餘在表單裡；下面說「這一組沒有存下」與技術細節。補法那一句由 `fixOf` 與連線卡共用。剖面拿掉「已存下，沒通過驗證」。
- 演練伺服器 `mixed` 的既有 qBittorrent 只收 e2e 那一組帳密，主機名帶 `typo` 連不上、帶 `old` 是 4.3.9；`existing.spec` 頁 2 先各錯一次。

**實跑**：`pnpm -C web e2e` 的 `existing` / `existing-390` 截圖 `2-qbittorrent-wrong-address`（位址欄紅、那一句在欄下）、`2-qbittorrent-wrong-login`（帳號與密碼兩格紅、一句）、`2-qbittorrent-outdated`（欄位都不紅、表單裡「至少要 qBittorrent 4.4，這一台是 v4.3.9」）、`4-indexers-wrong-key`（API key 欄）；右欄仍是「尚未取得」。

**code-review**

- 已修（Standards）：`_candidate` 非 Jellyfin 直接回傳入的那一組；理由 → 欄位改成 `Record<ConnectionReason, …>`。
- 已修（Spec）：補 vitest「填 localhost 而連不上，位址欄說那一句」。
- 未處理：TMDB key 被拒仍在 `StepLine`、不標到 key 欄（驗收只點名頁 1、2、4）；0.1.0 測不過時存下的那一條紅燈纜繩留著，剖面說「還沒填」、下面仍是那一次的失敗（不寫 migration，下一次測過就換掉）；`setup.py` 照服務分三支的讀寫有四處（`_candidate`、`_stored_connection`、`_remember_connection`、`_test_connection`），沒有收成一組；「Jellyfin 的 `auth_required` 不算表單的錯」前後端各寫一次；`auth_failures` 打錯又放棄的位址會留一列（量很小）。

## 舊流程的資料

- 舊編號：M4 票 45（`.scratch/m4/issues/45-verified-credentials-field-errors.md`）
- 舊票的 Blocked by：39（頁 4 用上共用表單之後，欄位錯誤一次改三頁）

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-07 | M4 45 只存驗過的憑證、錯誤標在欄位上 | **既有服務與 TMDB 測過才存**（審計 E-6、慣例 2 與 5）：既有的先拿表單那一組測，測不過 400 `connection_failed`（`setup.ConnectionFailedError`，`ChoiceRefusalOut.attempt` 是那一次的結論），什麼都不換——已經有一台在用就照舊用它；TMDB 測不過不存，`api_key_present` 與 `verified` 同真同假，「已存下，沒通過驗證」拿掉。qBittorrent 連錯次數改以位址記（`SetupQbittorrent.auth_failures`）。**錯誤標在欄位上**（`signals.connectionField`）：位址類標位址、憑證類標憑證（qBittorrent 兩格、一句、`aria-describedby`），其餘在表單裡，下面說沒有存下與技術細節。CHANGELOG 記破壞性。演練伺服器 `mixed` 演三種錯誤，`existing.spec` 附截圖。全部檢查、pytest、vitest、前端 e2e 35 條綠燈 |

### 這張票的決定與偏差

- 2026-10-07 M4 票 45：**既有服務測不過「什麼都不存」**（票面只寫「測過才存」，使用者拍板）：選擇、連線、頁的結果、Route 檢查都不動，那一次的結論只跟著 400 回去、重新整理就不在；只存 qBittorrent 連錯的次數（以位址記，`ServiceTest.auth_failures` 拿掉、升級後從 0 重數）。
- 2026-10-07 M4 票 45：**0.1.0 測不過也存下的 TMDB key 不寫 migration**（使用者拍板）：讀的時候當作沒有，下一次測過就蓋掉；那一次的紅燈纜繩留著。
- 2026-10-07 M4 票 45：**例外：擁有者之後 Jellyfin 的 `auth_required` 照樣存**（票面沒列）：說的是 Berth 自己那一把 key 被撤了，位址已經答出 ServerId；不存的話重新登入沒有地方送（票 18 的流程）。
- 2026-10-07 M4 票 45：**擁有者之後既有 Jellyfin 新位址不回答，從 409 `unverified` 改成 400 `connection_failed`**：它是位址錯，與擁有者之前同一條、標在位址欄；`unverified` 剩套件內 compose 位址換了、與原本那一台認不出。CHANGELOG 記破壞性。
- 2026-10-07 M4 票 45：**欄位分類多 `not_deployed`（位址）與 `api_key_missing`（憑證）**（票面沒列）：既有的主機名解不到是位址打錯；既有 Prowlarr 的 key 留空是那一格沒填。TMDB 頁不在範圍內（驗收只點名頁 1、2、4），key 被拒仍在纜繩上說。
