# 票 347 的證據

除了最後一節，全部在 commit `712ac7ae` 上驗；比對的起點是 `b48c1447`（搬移前），改名那一步是 `fe467816`。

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

## 送審前補的：註解指向與依賴方向

驗的是這一節所在的 commit（`test: keep rss from importing the subscriptions`）。

- 12 處程式註解與測試 docstring 改指現在的位置：`subscriptions.subscribed_media`、`subscriptions.KeywordSubscription`、`subscriptions.keyword_terms`、`submit_waiting`。只動註解文字與因此過長的折行。
- import-linter 多兩條：`rss` 不准匯入 `bangumi` 與 `subscriptions`，`bangumi` 不准匯入 `subscriptions`（間接的也擋）。

暫時在 `rss.py` 結尾匯入 `bangumi`、`subscriptions`，在 `bangumi.py` 結尾匯入 `subscriptions`，`uv run lint-imports` 結束碼 1：

```text
rss does not depend on bangumi or subscriptions BROKEN
bangumi does not depend on subscriptions BROKEN
adapters depend on domain only KEPT

Contracts: 6 kept, 2 broken.

----------------
Broken contracts
----------------

rss does not depend on bangumi or subscriptions
-----------------------------------------------

berth.services.rss is not allowed to import berth.services.bangumi:

-   berth.services.rss -> berth.services.bangumi (l.2615)

-   berth.services.rss -> berth.services.subscriptions (l.2616)
    berth.services.subscriptions -> berth.services.bangumi (l.40)

berth.services.rss is not allowed to import berth.services.subscriptions:

-   berth.services.rss -> berth.services.bangumi (l.2615)
    berth.services.bangumi -> berth.services.subscriptions (l.308)

-   berth.services.rss -> berth.services.subscriptions (l.2616)

bangumi does not depend on subscriptions
----------------------------------------

berth.services.bangumi is not allowed to import berth.services.subscriptions:

-   berth.services.bangumi -> berth.services.rss (l.28)
    berth.services.rss -> berth.services.subscriptions (l.2616)

-   berth.services.bangumi -> berth.services.subscriptions (l.308)
```

拿掉之後結束碼 0：

```text
Dependencies point downwards (plan 1.3) KEPT
api and pipeline call services only KEPT
parser and naming depend on domain only KEPT
naming does not depend on parser KEPT
parser and naming do no IO KEPT
rss does not depend on bangumi or subscriptions KEPT
bangumi does not depend on subscriptions KEPT
adapters depend on domain only KEPT

Contracts: 8 kept, 0 broken.
```

檢查：`uv run pre-commit run --all-files` 全過；被改到的五個測試檔（`test_agent_write_tools`、`test_rss_backfill`、`test_rss_release`、`test_rss_subscribe_work`、`test_sweep_overdue`）95 passed。

審查後補的（這兩行所在的 commit）：`test_command_marks.py` 改看函式自己的標記，訊息說出檔名；同一組裡另一個檔標了同名的命令不再遮掉沒標的。
在 `subscriptions.py` 結尾加沒標記的 `async def set_series_overdue_days(session)`：改之前 166 passed，改之後 1 failed（`subscriptions.set_series_overdue_days: public command without a mark`）；拿掉後兩個測試檔 167 passed，含新增的一條。
