---
status: done
phase: 6
feature: 安裝精靈
---
# 套件內 Jellyfin 的伺服器名稱設成「Berth」

- 精靈沒設 ServerName，套件內 Jellyfin 的伺服器名稱是空的，用戶端顯示成容器 ID（例如 `d6c8b33ddada`）。
- **2026-10-06 使用者決定**名稱用「Berth」。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼（2026-10-06 審計，實測）

- 精靈沒設 ServerName，套件內 Jellyfin 的伺服器名稱是空的，用戶端顯示成容器 ID（例如 `d6c8b33ddada`）。
- **2026-10-06 使用者決定**名稱用「Berth」。

## Approach

1. Jellyfin 初始化序列（plan §9.4）在套件內那一台寫 ServerName = `Berth`。端點與欄位先查 Jellyfin 12 的 OpenAPI，寫進 brief §20.9（附來源）。
2. 只在 Berth 跑初始化的那一次寫。已初始化的套件內 Jellyfin 與既有 Jellyfin 都不改（33 的定義：伺服器名稱是全域設定）。

## Done when

- [x] 整合測試（雙向）：套件內未初始化 → 寫 ServerName；已初始化或既有 → 不寫
- [x] 33 的寫入白名單閘門同步更新，仍綠
- [x] 實跑一次全新套件內 Jellyfin，`/System/Info/Public` 的 `ServerName` 是 `Berth`（輸出貼在 Comments）
- [x] plan §9.4、brief §20.9 已改
- [x] 全部檢查（`pre-commit run --all-files`）、test、真服務 e2e 綠燈

## References

- `docs/research/wizard-audit-2026-10-06.md`（S4 Jellyfin 第一點、改進清單 P2-11）；brief §20.7、§20.9；plan §9.4

## Evidence

舊流程在 `6c402e21`（2026-10-07）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

2026-10-07 實跑：`uv run --env-file .env python -m tests.e2e.stack` 起的全新套件內 Jellyfin（`lscr.io/linuxserver/jellyfin:version-12.1ubu2604`，容器 hostname `82c2326baf4b`），精靈跑完後：

```
$ curl -s http://localhost:28096/System/Info/Public
{"LocalAddress":"http://[::1]:8096","ServerName":"Berth","Version":"12.1.0","ProductName":"Jellyfin Server","OperatingSystem":"","Id":"1013b29dcd9c41cc8a3167b022b936c4","StartupWizardCompleted":true}
```

e2e 24 passed（含新的 `test_the_bundled_jellyfin_is_named_berth`）。那一輪的 image 是 code-review 修正前 build 的；修正只改了 `_Runner` 收參數的方式與替身，送給 Jellyfin 的請求不變，整合測試（3620 passed）守著。

2026-10-07 code-review（Standards 與 Spec 兩軸）沒有處理的發現：

- `test_a_bundled_jellyfin_is_named_berth` 斷言寫字面值 `"Berth"` 而不是 `BUNDLED_SERVER_NAME`：刻意釘住使用者拍板的那個名字，常數改了這條要紅。
- 既有而還沒初始化的 Jellyfin，`system.xml` 事先放的名字仍會被第 2 步清空（票 52 之前就是如此）。要保住得先讀 `GET /Startup/Configuration`，不在本票；記在 plan §9.4 與 progress.md「偏差與決定」。

## 舊流程的資料

- 舊編號：M4 票 52（`.scratch/m4/issues/52-bundled-jellyfin-server-name.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-07 | M4 52 套件內 Jellyfin 的伺服器名稱設成「Berth」 | **第 2 步 `/Startup/Configuration` 在套件內那一台多帶 `ServerName`**（`jellyfin.BUNDLED_SERVER_NAME`；`_run` 依頁 1 的選擇算好交給 `_Runner`，既有的送 `None` 不帶那一格）。查 12.1 / 12.2 原始碼與 OpenAPI（brief §20.9 新增一條）：那一格整格覆寫、沒送就是空字串、空字串時 `/System/Info/Public` 報容器 hostname——審計 S4 看到的容器 ID 就是這樣來的。adapter 的 `start_configuration` 多一個必填的 `server_name: str | None`，替身照真的整格清空、報 `hostname`（新欄位）。**票 33 的寫入白名單**：`start_configuration` 從 `_always` 改成 `_named_only_when_fresh_and_bundled`，套件內整輪另斷言真的送了名字；變異測試覆蓋既有而還沒初始化、套件內但已初始化、別的名字三種紅與換語言不紅。e2e `test_1` 多一條 `ServerName == Berth`。brief §16.4 物件表、`CONTEXT.md` 的 Bundled / Existing service、plan §9.4、CHANGELOG 同步。pre-commit 綠、`pytest` 3620 passed、真服務 e2e 綠（見票的 Comments） |

### 這張票的決定與偏差

- 2026-10-07 M4 票 52：**既有而還沒初始化的 Jellyfin 仍會被清成空名字**（票面「既有不改」只做到「不給名字」）：`/Startup/Configuration` 沒送 `ServerName` 就寫空字串（brief §20.9），票 52 之前就是如此；要保住事先放在 `system.xml` 的名字得先讀回 `GET /Startup/Configuration`（12.x 已標 deprecated），目前不做，記在 plan §9.4。
