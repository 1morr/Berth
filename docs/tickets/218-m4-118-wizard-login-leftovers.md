---
status: done
phase: 6
feature: 安裝精靈
---
# 精靈介面登入的兩個小尾巴

協調者審查（2026-10-20）票 104 留下的兩件小事：

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

協調者審查（2026-10-20）票 104 留下的兩件小事：

1. 票 104 起，頁 2／4 的「已沿用 Jellyfin 帳密」改讀後端記錄，重新整理後也留著。中文「已沿用」是完成式，英文 `Reusing the Jellyfin login (…)` 是進行式，讀起來像在說現況；擁有者事後在 Berth 以外改了密碼時，英文更容易誤導。
2. 帳號欄預填擁有者名字是票 07 定的設計（頁 2、4 共用同一個 hook）。但擁有者名字不合 qBittorrent 的帳號規則（`ownerUnfit`）時，頁 2 仍預填這個不合格的帳號，要送出才報錯。Prowlarr 沒有規則，頁 4 不受影響。

## Approach

1. en 改成完成式，說的是「設定成」而不是「正在沿用」，例如 `Set to your Jellyfin login ({{user}})`；zh-Hant 不動。
2. `ownerUnfit` 時不預填帳號，其餘照舊。

## Done when

- [x] en 的已沿用句是完成式（vitest）
- [x] 擁有者名字不合 qBittorrent 規則時，頁 2 帳號欄是空的；合規則時照舊預填（vitest，zh-Hant 與 en）
- [x] 全部檢查、vitest 綠；CHANGELOG、progress.md 已更新

## References

- 票 07、80、104；`web/src/setup/interfaceLogin.ts`（:196、:219 預填、`ownerUnfit`）；`web/src/i18n/resources.ts`（:4138 附近 `Reusing the Jellyfin login`）；`web/src/setup/QbittorrentStep.tsx`、`IndexerStep.tsx`

## Evidence

舊流程在 `d26440d6`（2026-10-21）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- code-review（2026-10-20）沒有擋的發現；`reset` 的註解已補。未處理的建議：
  - Standards：en 完成式那一條測試是釘文案（改措辭會紅、抓不到行為錯）；驗收要求 vitest，照留。
  - Standards：預填的 `it.each` 每列重複 legend 與 label，可讀性尚可，照留。
  - Spec：沒有測「頁 4 擁有者名字不合 qBittorrent 規則時照舊預填」——Prowlarr 沒有規則（`LOGIN_RULES.prowlarr` 是 `null`），靠程式碼推理成立。
  - 精靈的 fake 後端情境裡擁有者都是合規則的名字，不合規則的那一格只有 vitest 守；playwright 跑了 `wizard`、`wizard-390`、`existing` 三條照舊通過。

## 舊流程的資料

- 舊編號：M4 票 118（`.scratch/m4/issues/118-wizard-login-leftovers.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-20 | M4 118 精靈介面登入的兩個小尾巴 | 只改前端與文案。`useInterfaceLogin` 的帳號預填改看 `prefill`：擁有者名字不合這個服務的規則（`ownerUnfit`）時是空字串，`reset` 同一個；頁 4 Prowlarr 沒有規則、設定頁傳空的擁有者，都照舊。en `interfaceLogin.carried.set` → `Set to your Jellyfin login ({{owner}})`，zh-Hant 不動。vitest 七條（頁 2 預填 zh-Hant／en 各三種擁有者、en 完成式）；e2e `wizard`、`wizard-390`、`existing` 綠。CHANGELOG Fixed 一條。驗證：pre-commit 全過、vitest 2075、pytest 4102 passed / 24 deselected（b85a126）。code-review 兩軸無阻擋項，補了 `reset` 註解，其餘記在票的 Comments | 下一張 M4 票 |
