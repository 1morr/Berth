---
status: done
phase: 1
feature: 開發基礎
---
# Repo 骨架、工具鏈與 CI

把只有文件的 repo 變成一個可以 lint、type check、跑測試、build 前端的專案。後端是 `uv` 專案，套件名 `berth`，有一個至少支援 `--version` 的 CLI；前端在 `web/`，pnpm + Vite + React + TypeScript。CI 在 push 與 PR 上跑 lint、type、test、前端 build。從這張票起，README 是所有指令的單一來源。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## Approach

把只有文件的 repo 變成一個可以 lint、type check、跑測試、build 前端的專案。後端是 `uv` 專案，套件名 `berth`，有一個至少支援 `--version` 的 CLI；前端在 `web/`，pnpm + Vite + React + TypeScript。CI 在 push 與 PR 上跑 lint、type、test、前端 build。從這張票起，README 是所有指令的單一來源。

`berth/` 底下的空套件目錄照 plan §1.2 一次建好（`db/`、`models/`、`domain/`、`parser/`、`naming/`、`adapters/`、`services/`、`pipeline/`、`api/`），讓 import-linter 的契約從第一天就有東西可管。

## Done when

- [x] `uv run berth --version` 印出版本
- [x] `uv run ruff check .` 與 `uv run ruff format --check .` 綠燈
- [x] `uv run mypy` 在 strict 設定下綠燈
- [x] `uv run pytest` 綠燈（至少一個 smoke 測試）
- [x] `uv run lint-imports` 綠燈，契約檔編碼 plan §1.3 的依賴方向：`api → services`、`pipeline → services`、`parser` 與 `naming` 不 import `adapters` / `services` / `models`、`adapters` 不 import `services` / `models`
- [x] `pnpm -C web build` 產出 `web/dist`
- [x] `pnpm -C web lint` 與 `pnpm -C web test`（vitest smoke）綠燈
- [x] GitHub Actions 在 PR 上跑完上述全部並綠燈
- [x] `pre-commit run --all-files` 綠燈
- [x] LICENSE（MIT）與 CHANGELOG.md（Keep a Changelog 骨架）存在
- [x] README 含專案一句話、環境需求、全部開發指令（後端 / 前端 / 測試 / lint）、目錄結構

## References

- plan §0、§1.2、§1.3、§1.4、§11.1（T0.1）；brief §16.1、§16.2

## Evidence

舊流程在 `f05d241c`（2026-09-07）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

- `GitHub Actions 在 PR 上跑完上述全部並綠燈`：**未驗證**。repo 目前沒有 GitHub remote，
  無法開 PR 實跑。`.github/workflows/ci.yml` 已寫好，action 版本與 input 名稱都對照各
  action 的 `action.yml` 查證過（checkout v7、setup-node v7、setup-uv v10、
  pnpm/action-setup v6），YAML 通過 `check-yaml`；workflow 內的每一條指令都在本機跑過綠燈。
  建立 remote 後第一個 PR 要回來勾掉這條。
- 依賴契約在 code review 補了一條：`layers` 只擋「往上」import，所以 plan §1.3 的
  「API 與 pipeline 不直接碰 adapters 或 models」原本沒被擋住（`api → adapters` 合法）。
  已加 `api and pipeline call services only` 契約，並以刻意違規的 import 實測會 BROKEN。
- `layers` 把 `api | pipeline` 放同一層（獨立），順帶禁止兩者互相 import。這比 plan §1.3
  嚴一點，plan 沒明說；判斷是正確的收緊，若日後擋到再改成 `:`。
- `web/src/App.tsx` 只是不做任何設計決定的佔位頁，因此沒跑 `/impeccable`。第一張 UI 票是
  票 05（見 progress.md 的里程碑表），`hooks on` 與 `init` 在那時跑。
- `.pre-commit-config.yaml` 刻意保持純 ASCII：pre-commit 用系統語系（本機是 cp950）讀自己的
  設定檔，繁中註解會讓它以 `UnicodeDecodeError` 崩潰。原因寫在該檔開頭。
- 型別感知的 eslint 規則（`typescript-eslint` 的 `recommendedTypeChecked`）暫未啟用，
  現在只有 `recommended`。等 TanStack Query 進來、floating promise 變成真風險時再開。
- 前端測試只有一個 render smoke test；`tests/integration`、`tests/e2e`、`tests/fixtures`
  等目錄留給需要它們的票建立（空目錄 git 也存不住）。

## 舊流程的資料

- 舊編號：M0 票 01（`.scratch/m0/issues/01-repo-skeleton.md`）
- 舊票的 Blocked by：無 —— 可立即開工

### Session 紀錄

| 日期 | 票 | 結果 | 下一步 |
| --- | --- | --- | --- |
| 2026-09-07 | 01 骨架 | uv 後端 + `berth --version`、pnpm/Vite/React 前端、ruff / mypy / pytest / import-linter / eslint / prettier / vitest、pre-commit、CI、LICENSE / CHANGELOG / README 完成。票留在 `ready-for-human`：唯一未過的驗收是「CI 在 PR 上綠燈」，repo 還沒有 GitHub remote | 建 remote 並開 PR 勾掉票 01 最後一條；之後 `/implement docs/tickets/002-m0-02-app-skeleton.md` |
| 2026-09-07 | 01 / 03 收尾 | GitHub remote 建好（`1morr/Berth`，public，預設分支 `main`）。CI 原本一次都沒跑過：`ci.yml` 觸發條件寫 `main` 但分支是 `master`，且 `astral-sh/setup-uv` 沒有 `v10` major tag。兩者修好後 push 與 PR（#1）皆四個 job 全綠；`v0.1.0-rc1` 觸發 release workflow，image 推上 GHCR 且未動 `:latest`。票 01 與 03 皆為 done | `/implement docs/tickets/004-m0-04-experiments.md` |

### 這張票的決定與偏差

- 2026-09-07 票 01：前端裝 React 19（現行 stable，`create vite` 的預設），推翻 plan §1.4 的「React 18」，已回寫 plan。
- 2026-09-07 票 01：plan 沒寫的四件事補進 plan §1.2 / §1.3 / §1.4 —— Python 3.13 與 Node 24 為執行環境、CLI 用 stdlib argparse、`db` 在 import-linter 契約中位於 `models` 之下 `domain` 之上、Alembic 的 `env.py` 從 `db/` 移到 `migrations/`（它要 import `models`，留在 `db/` 會違反契約）。
- 2026-09-07 票 01：CI workflow 已寫但未實跑，repo 還沒有 GitHub remote。建 remote 後第一個 PR 要回票 01 勾掉該條驗收，票在那之前維持 `ready-for-human`。
- 2026-09-07 票 01：brief §16.1 / §16.2 要求 README 寫的部署前提（硬鏈接限制、qBittorrent 版本下限、MergeVersions、TMDB 歸屬、秘密不加密）延到票 03，已記在該票的 Comments。
