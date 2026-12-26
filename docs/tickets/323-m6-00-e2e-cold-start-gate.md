---
status: done
reviewed: 07ad4253
phase: 11
feature: 下載與入庫
---
# 真服務 e2e 的冷啟動閘門不再看運氣

之前：發版前要跑的真服務測試約四成的晚上會紅，因為服務起得比測試快就算失敗，發版可能被它擋住。現在：測試自己決定服務什麼時候起來，0.5.2 發版時一次就過。

## Request

舊流程沒有留下使用者的原話；當時寫下的理由在下面的段落。

## 為什麼

發版要真服務 e2e 綠了才推 image。`1d759694` 這一個 commit 在 2026-11-25 到 12-24 的 30 次 nightly 紅了 13 次，其中 12 次是同一行：`tests/e2e/conftest.py:128` 的「services were already up: the cold start was not exercised」，28 個測試全部停在 setup。另外 1 次（12-24）是拉 qBittorrent 的 image 被 registry 限流，不在這張票的範圍。

閘門要守的事是對的：精靈在外部服務還在啟動時就開始，照常重測到連上，使用者不必按「重新測試」（M3 票 06h）。錯的是它靠「服務剛好起得比 pytest 慢」才碰得到那幾秒；M5.5 票 20 也在本機遇過。

## Approach

e2e 自己決定哪些服務晚一點起來，所以每一輪都一定碰到「還在啟動」再連上，不看 runner 的快慢。

## Done when

- [x] 服務再快起來，精靈也一定先看到至少一次「還在啟動」再連上；由測試控制先後，不是固定睡幾秒賭它夠長
- [x] 原本守的都還在：一律 `restart: false`、中間狀態只准 `ok` 或 `waiting`、等不到會紅；精靈完全沒碰到「還在啟動」仍然是失敗，不能刪掉或放寬成警告
- [x] 服務從真的啟動過程走過來（不是只測「容器不存在」）：放行之後測的是真的 Jellyfin 與 Prowlarr 啟動
- [x] 改動有不需要 Docker 的單元測試守著；`test_e2e_stack.py` 原本守的照舊
- [x] 真服務實跑：精靈那一段連續 3 輪都過（每輪 `down --volumes` 之後重來，`-k` 收窄到最小的一條），另外完整跑一輪全綠；輸出摘要貼 Comments
- [x] 重現舊的失敗：讓服務在精靈開始前就已經起好，舊寫法紅、新寫法綠，輸出貼 Comments
- [x] 不加 pytest 重試、skip，也不把 CI 的步驟改成可失敗
- [x] `docs/development/e2e.md`〈e2e〉、`stack.py` 與 `compose.yml` 裡講冷啟動的說明跟著改
- [x] 全部檢查與 `pytest tests/unit` 綠燈

## References

- `docs/development/e2e.md`〈e2e〉；`tests/e2e/stack.py`、`tests/e2e/compose.yml`、`tests/e2e/conftest.py` 的 `configured`；`tests/unit/test_e2e_stack.py`；`.github/workflows/e2e.yml`

## Evidence

舊流程在 `3922b74a`（2026-12-25）把這張票改成完成；當時的驗證寫在下面〈舊流程的紀錄〉。

## 舊流程的紀錄

**做法**：Jellyfin 與 Prowlarr 的容器照常跟著 `up` 起來，`tests/e2e/compose.yml` 的 `hold-start`（linuxserver 的 `/custom-cont-init.d`，與產品的 `qbittorrent-preseed` 同一個機制）把服務擋在啟動之前；`harness.choose_bundled` 選套件內、先測到一次 `waiting`，才在容器裡寫 `/berth-e2e-start` 放行，之後每 2 秒重測。不能改成「晚一點才起容器」：沒起的容器主機名解不到，Berth 判成 `not_deployed` / `failed`，不是還在啟動。

單元測試 `tests/unit/test_e2e_cold_start.py`：先看到還在啟動才放行、一律 `restart: false`、放行前就連得上是紅、其他狀態是紅、等不到是紅；從 compose 抽出腳本真的跑，放行檔出現之前不結束。

**精靈那一段連續 3 輪**（`adea9a5f`，`python -m tests.e2e.stack -k test_the_bundled_jellyfin_is_named_berth`，每輪前後都 `down --volumes`；機器 1 分鐘負載 43 / 172 / 265）：3 輪都是 `1 passed, 27 deselected`（60 s、67 s、54 s）。第 1 輪的時間線，第 2、3 輪的 Jellyfin 走過同樣的狀態：

```text
test +  0.1s jellyfin=bundled/waiting/unreachable
test +  0.1s jellyfin released
test +  0.2s jellyfin=bundled/waiting/unreachable
test +  2.7s jellyfin=bundled/waiting/protocol_mismatch
test +  4.7s jellyfin=bundled/waiting/starting
test +  6.8s jellyfin=bundled/ok/setup_pending
test +  4.9s qbittorrent=bundled/ok/connected
test +  0.0s prowlarr=bundled/waiting/unreachable
test +  0.1s prowlarr released
test +  0.2s prowlarr=bundled/waiting/unreachable
test +  2.3s prowlarr=bundled/ok/connected
```

**重現舊的失敗**：同一支 repo 外的包裝腳本，`up` 之後晚 90 秒才跑 pytest（服務起得比 pytest 快的極端），`LATE` 是那一刻從宿主問到的：

```text
舊 60e61ef2
LATE jellyfin 200 | prowlarr 200 | qbittorrent 200
E  AssertionError: ('services were already up: the cold start was not exercised', ...)
27 deselected, 1 error in 14.82s

新 adea9a5f
LATE jellyfin ConnectionResetError | prowlarr ConnectionResetError | qbittorrent 200
test +  0.4s jellyfin=bundled/waiting/unreachable
test +  0.6s jellyfin released
test +  4.7s jellyfin=bundled/waiting/protocol_mismatch
test +  6.7s jellyfin=bundled/waiting/starting
test +  8.7s jellyfin=bundled/ok/setup_pending
1 passed, 27 deselected in 51.48s
```

**完整一輪**（`adea9a5f`）：`28 passed in 1991.30s (0:33:11)`，exit 0；跑完 `berth-e2e` 的容器、網路、volume 都是 0。

**全部檢查**：`pre-commit run --all-files` 全部 Passed；`pytest tests/unit` 2599 passed。

**不算數的一次**：第一次跑 3 輪都紅在 setup，原因是 shell 帶著 SOCKS proxy 變數而 httpx 沒裝 `socksio`（`ImportError`），還沒連到 Berth；執行時拿掉 proxy 變數後重跑，就是上面那 3 輪。

**順手修的**（`09674035`）：`tests/unit/test_docs_moved_lines.py` 沒清 `GIT_*`，從 worktree commit 時 pre-commit 跑它，暫存 repo 的 `git init` / `git config` / `git add` 會打到外面的 repo。這次真的發生：共用的 `.git/config` 被寫成 `core.bare=true` 與測試用的 `user.name` / `user.email`，這個 worktree 的 index 被清空。已還原，沒有 commit 用到那個身分；測試改成與 `test_commit_msg.py` 同樣先清 `GIT_*`。

**獨立審查**：沒參與實作的新 session 核准 `07ad4253`，沒有要修的問題。親自跑了真服務的精靈那一段一輪、兩支探針（不放行會逾時紅、早就起好會紅、停掉再起不會又被擋住）、12 個變異與 `tests/unit`；`GIT_*` 外洩在暫存 repo 重現過，修正後不再發生。沒驗：GitHub 的 runner 要等 push 之後的 nightly。

決定：只擋 Jellyfin 與 Prowlarr，qBittorrent 照常跟著起來，維持這道閘門原本守的兩台（Agent 定）
決定：用映像的 custom-cont-init.d 擋在服務啟動之前，不用晚起容器或 pause，走的才是真的首次啟動（Agent 定）
決定：閘門改成逐台判：被擋的每一台放行前都要測到一次還在啟動，取代原本三頁合計的輪數（Agent 定）
決定：test_docs_moved_lines.py 的 GIT_* 外洩在這張票修，不修就不能從 worktree 安全 commit（Agent 定）
變更：無
Session 紀錄：2026-12-25 e2e 自己擋住並放行 Jellyfin 與 Prowlarr，冷啟動閘門不再看運氣；真服務三輪與完整一輪全綠

## 舊流程的資料

- 舊編號：M6 票 00（`.scratch/m6/issues/00-e2e-cold-start-gate.md`）
- 舊票的 Blocked by：None
