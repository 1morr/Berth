# Berth

自託管的媒體取得與入庫協調器：索引站 / RSS → qBittorrent → 解析 → 硬鏈接入 Jellyfin。

## 動手前先讀

- `docs/STATUS.md`：現在做到哪、下一步、什麼在等使用者。
- `docs/WORKFLOW.md`：一張票怎麼做、怎麼算做完、誰檢查。
- `docs/tickets/`：票。檔名是 `<新編號>-<舊里程碑>-<舊票號>-<名稱>.md`；程式碼註解與 CHANGELOG 寫的「M4 票 34」用 `ls docs/tickets/*-m4-34-*` 找。
- `docs/decisions/`：決定。編號 0001–0016 就是註解裡的 ADR 0001–0016。
- `docs/ARCHITECTURE.md`：模組怎麼合作。細節在 `docs/plan.md` 與 `docs/design-brief.md`，只讀票列出的章節；兩份正在拆（第 12 階段），不新增指向它們章節號的引用（`tests/unit/test_doc_ratchets.py`）。
- `GLOSSARY.md`：命名一律用它的詞。`PRODUCT.md`、`DESIGN.md`：產品定位與畫面風格。

## 啟動與檢查

- 啟動：`pnpm -C web build && uv run --env-file .env berth serve`（<http://localhost:8383>）。沒有真服務時用替身：`docs/development/fake-backend.md`。
- 全部檢查：`uv run pre-commit run --all-files && uv run pytest -n auto && pnpm -C web typecheck && pnpm -C web test && pnpm -C web e2e`。
- 其他指令只寫在 `docs/development.md` 與 `docs/development/`；改了指令就同輪改那裡。
- 腳本用 `uv run python`：系統的 `python3` 可能太舊（macOS 內建是 3.9）。

## 踩過的坑

- pre-commit 不含前端的型別檢查，改了 `web/` 要另外跑 `pnpm -C web typecheck`。
- shell 有 SOCKS proxy 變數時 httpx 會 `ImportError`：跑測試前先 unset `ALL_PROXY`、`HTTP_PROXY`、`HTTPS_PROXY`（大小寫都要）。
- 前端 e2e 會重寫 `docs/evidence/` 裡週報那張票的兩張截圖，跑完還原，不要 commit。

## commit

- Conventional Commits，英文，標題最多 72 字元（commit-msg hook 會擋）。
- 改了程式碼的 commit，結尾要有一行：合併一張票寫 `Ticket: 004`；沒有票的小改動寫 `Evidence: <命令> -> <結果>`。沒寫的會被列成沒經過票的改動。
- 票、`docs/` 的紀錄與 `CHANGELOG.md` 在合併那張票時一起改，做票的分支只改程式碼、測試與證據，平行的票才不會互撞。
- `CHANGELOG.md` 已發版的段落不改（`tests/unit/test_changelog_released.py`）。

## 架構規則

- 依賴方向 `api → services → domain / parser / naming / adapters / models`；`pipeline → services`；`parser` 與 `naming` 是純函式；`adapters` 不 import `services`。import-linter 強制。
- 改狀態的操作都是 `services` 內的命令函式；API 與 pipeline 只呼叫 services。每一支公開的 `async def` 都要標 `@command(Effect..., inverse=..., flags={Flag...})`（`tests/unit/test_command_marks.py`）；「要不要人」只由 `services/commands.py` 的 `needs_person` 決定。
- 非 `internal` 的命令進命令登錄表（`services/registry.py`），簽名要推得出 pydantic 輸入：收 ORM 列或函式的改成注入或標 `internal`（`tests/unit/test_command_registry.py`）。
- 解析器改動必跑 `berth bench`，`auto_wrong` 不得上升。
- 檔名 token、log、識別符英文；UI 文案一律走 i18n key，zh-Hant 與 en 並列。
- `README.md` 與 `README.zh-Hant.md` 內容相同，改一份就同輪改另一份（`tests/unit/test_readme_docs.py`）。

## 事實與查證

- 外部服務的端點、參數、版本行為只信 `docs/research/facts-*.md`（節號 §20.x）與現查的官方文件。沒寫的先查再用，查到的補進對應主題的檔、接著編號、附來源，並在 brief §20 的索引加一列。
- 實驗腳本留在 `scripts/experiments/`，換版本時要重量。
- `tests/fixtures/` 是逐字錄下的服務回應，不重排格式。
- 文件與程式對不上時單獨列出來問，不自行挑一邊當真。

## 公開 repo

repo 是公開的。commit、文件、票、fixture、log 摘錄與截圖：

- 不含個人資訊：使用者名稱、email、手機號、帳號名稱。
- cookie、token、API key、簽名網址的值寫成 `***`。
- 本機路徑用代稱：`<資料目錄>`、`<暫存目錄>`、`<repo>`。
