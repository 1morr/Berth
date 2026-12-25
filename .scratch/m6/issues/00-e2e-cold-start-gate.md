# 00: 真服務 e2e 的冷啟動閘門不再看運氣

Status: ready-for-agent
Blocked by: None
讀: `docs/development/e2e.md`〈e2e〉；`tests/e2e/stack.py`、`tests/e2e/compose.yml`、`tests/e2e/conftest.py` 的 `configured`；`tests/unit/test_e2e_stack.py`；`.github/workflows/e2e.yml`

## 為什麼

發版要真服務 e2e 綠了才推 image。`1d759694` 這一個 commit 在 2026-11-25 到 12-24 的 30 次 nightly 紅了 13 次，其中 12 次是同一行：`tests/e2e/conftest.py:128` 的「services were already up: the cold start was not exercised」，28 個測試全部停在 setup。另外 1 次（12-24）是拉 qBittorrent 的 image 被 registry 限流，不在這張票的範圍。

閘門要守的事是對的：精靈在外部服務還在啟動時就開始，照常重測到連上，使用者不必按「重新測試」（M3 票 06h）。錯的是它靠「服務剛好起得比 pytest 慢」才碰得到那幾秒；M5.5 票 20 也在本機遇過。

## What to build

e2e 自己決定哪些服務晚一點起來，所以每一輪都一定碰到「還在啟動」再連上，不看 runner 的快慢。

## 驗收

- [ ] 服務再快起來，精靈也一定先看到至少一次「還在啟動」再連上；由測試控制先後，不是固定睡幾秒賭它夠長
- [ ] 原本守的都還在：一律 `restart: false`、中間狀態只准 `ok` 或 `waiting`、等不到會紅；精靈完全沒碰到「還在啟動」仍然是失敗，不能刪掉或放寬成警告
- [ ] 服務從真的啟動過程走過來（不是只測「容器不存在」）：放行之後測的是真的 Jellyfin 與 Prowlarr 啟動
- [ ] 改動有不需要 Docker 的單元測試守著；`test_e2e_stack.py` 原本守的照舊
- [ ] 真服務實跑：精靈那一段連續 3 輪都過（每輪 `down --volumes` 之後重來，`-k` 收窄到最小的一條），另外完整跑一輪全綠；輸出摘要貼 Comments
- [ ] 重現舊的失敗：讓服務在精靈開始前就已經起好，舊寫法紅、新寫法綠，輸出貼 Comments
- [ ] 不加 pytest 重試、skip，也不把 CI 的步驟改成可失敗
- [ ] `docs/development/e2e.md`〈e2e〉、`stack.py` 與 `compose.yml` 裡講冷啟動的說明跟著改
- [ ] 全部檢查與 `pytest tests/unit` 綠燈

## Comments
