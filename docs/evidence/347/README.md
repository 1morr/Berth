# 票 347 的證據

全部在 commit `712ac7ae` 上驗；比對的起點是 `b48c1447`（搬移前），改名那一步是 `fe467816`。

## 命令登錄表與 OpenAPI

在 `b48c1447`、`fe467816`、`712ac7ae` 各跑一次 `uv run python docs/evidence/347/dump_contract.py <暫存目錄>`，`cmp` 沒有差異（差異檔是空的）。登錄表含名稱、輸入 schema、注入、效果、旗標、inverse、about、拒絕理由、乾跑、誰做得了、結果型別，共 177 個命令。

```text
before/registry.json e87f82e0cedf8a1542668087811930425bdf128d3dffdd896a7eba46d2685410
before/openapi.json 9bea78028ca3852f28db01ee4450c797ce26af4a01c9f5639c3b871c90277871
renamed/registry.json e87f82e0cedf8a1542668087811930425bdf128d3dffdd896a7eba46d2685410
renamed/openapi.json 9bea78028ca3852f28db01ee4450c797ce26af4a01c9f5639c3b871c90277871
after/registry.json e87f82e0cedf8a1542668087811930425bdf128d3dffdd896a7eba46d2685410
after/openapi.json 9bea78028ca3852f28db01ee4450c797ce26af4a01c9f5639c3b871c90277871
```

## 搬移以外的改動

`uv run python docs/evidence/347/check_move.py fe467816` 逐一比對每個頂層定義：

```text
before 161 definitions; now rss 127 + subscriptions 35
in both files: []
missing: [] new: ['COMMAND_GROUP']
--- subscription_offers
@@ -17,3 +16,0 @@

-    # 本模組與 `services.bangumi` 互相 import（那一邊用 `unread` 與拒絕例外），所以延後到呼叫時。
-    from berth.services.bangumi import match_bangumi, subgroup_named
-
--- subscribe
@@ -61,7 +60,0 @@

-    # 本模組與 `services.bangumi` 互相 import（那一邊用 `unread` 與拒絕例外），所以延後到呼叫時。
-    from berth.services.bangumi import (
-        match_bangumi,
-        read_bangumi,
-        subgroup_named,
-    )
-
```

其餘不是移動的改動：

| 位置 | 改動 | 原因 |
| --- | --- | --- |
| `rss.py`（`fe467816`） | 14 個名字去掉底線或改名，10 支 async 標 `INTERNAL`，兩支 docstring 第一句說誰可以叫 | 訂閱要用；公開的 `async def` 都要有標記 |
| `rss.py`（`712ac7ae`） | 拿掉用不到的匯入與 `TYPE_CHECKING` 那一段，`only_later` 註解的指向 | 跟著搬走 |
| `subscriptions.py` | 檔頭、匯入、`COMMAND_GROUP` | 新檔 |
| `commands.py`、`registry.py` | `group_of`；同名改報失敗 | 命令名稱維持 `rss.*` |
| `agent.py`、`keeping_up.py`、`schedule.py`、`proposals.py`、`api/rss.py` | 只有匯入 | 不留轉手匯入 |

## 升級前存下的確認卡

`tests/fixtures/proposals/subscribe-cards.0-5-2.json` 是搬移前的程式（只改了名、還沒搬，內容同 `fe467816`）經 `proposals.propose` 寫出的三列 `proposals`，字幕組選項是測試給的替身；`test_a_card_stored_before_the_commands_moved_still_runs` 逐字放回資料庫再核准，三種都執行成功。把 `COMMAND_GROUP` 改掉時（變異）：

```text
FAILED tests/integration/test_subscribe_season.py::test_a_card_stored_before_the_commands_moved_still_runs[rss.subscribe]
FAILED tests/integration/test_subscribe_season.py::test_a_card_stored_before_the_commands_moved_still_runs[rss.subscribe_mikan]
FAILED tests/integration/test_subscribe_season.py::test_a_card_stored_before_the_commands_moved_still_runs[rss.subscribe_search]
16 failed, 196 passed in 5.19s
```

## 檢查

```text
$ uv run pre-commit run --all-files
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check for merge conflicts................................................Passed
check yaml...............................................................Passed
check toml...............................................................Passed
mixed line ending........................................................Passed
ruff check...............................................................Passed
ruff format..............................................................Passed
mypy.....................................................................Passed
docs rules...............................................................Passed
docs check...............................................................Passed
import-linter............................................................Passed
prettier (web)...........................................................Passed
eslint (web).............................................................Passed
knip (web)...............................................................Passed
exit 0

$ uv run pytest -n 4 -q
5883 passed, 1 skipped in 242.73s (0:04:02)
exit 0

$ pnpm -C web typecheck
typecheck 0

$ playwright：agent、agent-390、rss-subscribe、rss-subscribe-390（chromium headless shell 1260，暫時的設定檔已刪）
  38 passed (57.5s)
exit 0
```

收集到的測試：搬移前 5878 條，現在 5884 條，多的 6 條都是這張票加的，沒有少。前端沒有改，schema 沒變，所以沒跑 vitest。

## 畫面

`after-mikan-*`、`after-keyword-*`（作品頁）與 `after-agent-*`（助理）是上面那一次 e2e 訂閱完成的樣子，1280 與 390。前端程式沒有改。
