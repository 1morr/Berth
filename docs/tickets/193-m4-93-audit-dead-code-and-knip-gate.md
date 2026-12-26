---
status: done
phase: 6
feature: 開發基礎
---
# 簡化：清掉沒人用的東西，knip 加進 pre-commit

票 86 審計找到一批確定沒人用的東西。knip 在前端的誤報率是 13%，而且兩行設定就能全部排除，值得當成閘門，以後就不用再靠人審。前提是先把它現在抓到的清掉，否則閘門一開就是紅的。vulture 誤報 75%～91%，不加。使用者（2026-10-13）照協調者建議要做。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

票 86 審計找到一批確定沒人用的東西。knip 在前端的誤報率是 13%，而且兩行設定就能全部排除，值得當成閘門，以後就不用再靠人審。前提是先把它現在抓到的清掉，否則閘門一開就是紅的。vulture 誤報 75%～91%，不加。使用者（2026-10-13）照協調者建議要做。

## Approach

1. **S20**：刪前端沒讀的 `SetupStatusOut.completed`、`RouteSetupOut.completed` 與 services 端的來源。資料庫的 `SetupSettings.completed` 不動。
2. **S21**：刪 knip 抓到的 12 項；另外 23 項同檔有用的拿掉 `export`。不設 `ignoreExportsUsedInFile`，讓 export 面保持最小。
3. **S22**：刪 `Config.data_root` 與 Dockerfile 的那行 ENV。compose 的 `${DATA_ROOT}` 掛載與 `.env.example` 照留；`development.md`、`plan.md` 改成明講 `DATA_ROOT` 只給 compose 掛載用。
4. **S23**：刪 `IndexerResult.leechers`、`FakeIndexerSearch.closed`。
5. **S24**：刪 `Waiter`；pipeline 四份 `Sleeper` / `Clock` 別名收到 `pipeline/ticks.py`。
6. **knip 閘門**：
   - `web/package.json` 加 knip devDependency，鎖當前 stable。
   - `web/knip.json` 加 `ignoreBinaries: ["uv"]`，以及 `schema.d.ts` 的 `exports`、`types` 排除。
   - pre-commit 加一條 `pnpm -C web exec knip`，`files: ^web/`。
   - `docs/development.md`〈全部檢查〉寫進去。

## Done when

- [x] `pnpm -C web exec knip` 在現在的樹上 0 條
- [x] 閘門的雙向驗證寫成測試（例如在暫存目錄造一個沒人用的 export，斷言 knip 報它；改一次無關的命名，斷言它不報），不只是手動驗證
- [x] S20、S22 的變動 CHANGELOG 有記（S22 是設定項的變動，行為不變）；`gen:api` 重跑
- [x] 全部檢查（含新的 knip）、pytest、vitest 綠；progress.md 已更新

## References

- `docs/research/simplification-audit-2026-10-13.md` 的 S20–S24、〈閘門建議〉的 knip 一節、附錄 A；`docs/development.md`〈全部檢查〉；全域規則「規則要有閘門」（新閘門要在測試檔內做雙向變異驗證）

## Evidence

舊流程在 `31b3da6e`（2026-10-13）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- code-review（Standards）建議 `pipeline/ticks.py` 的 `Sleeper` 改從 `services/indexer.py` 取，少一份定義：沒採用。pipeline 依賴 services 是允許的，但為了一個型別別名讓四個迴圈都 import 索引站的 service，耦合方向不對；`ticks.py` 的註解寫明另外兩份為什麼不能反過來 import。
- knip 鎖精確版本 `6.41.0`（其他依賴是 `^`）：票面要「鎖當前 stable」；報什麼由 knip 的版本決定，用 `^` 的話重新裝依賴就可能換版，閘門在沒人改程式碼時變紅。升級時改版號並重跑 `web/gates/knip.test.ts`。

## 舊流程的資料

- 舊編號：M4 票 93（`.scratch/m4/issues/93-audit-dead-code-and-knip-gate.md`）
- 舊票的 Blocked by：None — can start immediately

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-10-13 | M4 93 簡化：清掉沒人用的東西，knip 加進 pre-commit | **S20** 刪 `SetupStatusOut.completed`、`RouteSetupOut.completed` 與 services 的 `SetupStatus.completed`、`RouteSetupStatus.completed`（資料庫的 `SetupSettings.completed` 不動），`gen:api`，前端替身拿掉 `completed`。**S21** knip 現況 34 條（與審計時差兩條：票 89 新的 `PROBLEM_TEXT`、已刪的 `parseRematchRefusal`）：刪 11 項加 `TOTAL_STEPS` 與它那行 expect，23 項拿掉 `export`。**S22** 刪 `Config.data_root`、`DEFAULT_DATA_ROOT`、Dockerfile 的 `ENV DATA_ROOT`；`fake_setup_server` 改用 `config_root/data`；`development.md` 環境變數表與 `plan.md` §1 改說 `DATA_ROOT` 只給 compose 掛載。**S23** 刪 `IndexerResult.leechers`、`FakeIndexerSearch.closed`。**S24** 刪 `Waiter`，四份 `Sleeper` / `Clock` 收到 `pipeline/ticks.py`。**閘門**：`knip@6.41.0`（鎖死）、`web/knip.json`（`ignoreBinaries: ["uv"]`、`schema.d.ts` 排除 `exports` / `types`）、pre-commit `web-knip`、CI web job 多一步 `pnpm exec knip`、`development.md`〈全部檢查〉。雙向驗證是 `web/gates/knip.test.ts`：用真的 `knip.json` 對暫存小專案跑 knip CLI，沒人 import 的 export 與只在同檔用的 export 各紅一次，合規的樹與改名改排版的樹不紅；手動把設定改成開 `ignoreExportsUsedInFile`、拿掉 `uv`、拿掉 `schema.d.ts` 排除，各有測試紅。`gates/` 要 node API，vitest 拆成 `web`（jsdom）與 `gates`（node、不跑 `setupTests.ts`）兩個 project，`tsconfig.node.json` 收 `gates/`。驗證：pre-commit 全綠（含 knip）、**3863 passed**、vitest 91 檔 1507 條綠。順手：`scripts/experiments/` 傳給 `load_config` 與 `berth serve` 的 `DATA_ROOT` 一併拿掉（compose 那兩支照留）。 |

### 這張票的決定與偏差

- 2026-10-13 M4 票 93：**根目錄的 `.env.example` 也拿掉 `DATA_ROOT`**（票面寫 compose 的掛載與 `.env.example` 照留）：照留的是 compose 讀的 `deploy/.env.example`；根目錄那份只給 `berth serve`，Berth 不讀這個變數，留著就是說它有作用。
- 2026-10-13 M4 票 93：**CI 的 web job 也跑 knip**（票面只寫 pre-commit）：`.pre-commit-config.yaml` 開頭寫它與 CI 一致，只加一邊就分岔。
- 2026-10-13 M4 票 93：**knip 閘門的雙向測試放在 `web/gates/`，不在 `src/`**：要 `node:child_process` 跑 knip CLI，`tsconfig.app.json` 沒有 node 型別、`setupTests.ts` 要 DOM；vitest 因此拆成 `web` 與 `gates` 兩個 project。
