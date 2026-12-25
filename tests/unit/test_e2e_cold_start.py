"""真服務 e2e 的冷啟動閘門（M6 票 00）：先看到「還在啟動」、才放行、再等到連上。

閘門要守的是「精靈在外部服務還在啟動時就開始，照常重測到連上」。原本靠服務剛好起得比 pytest 慢
才碰得到那幾秒，nightly 因此時紅時綠。現在 `compose.yml` 把服務擋在容器裡（`hold-start`），
由 `harness.choose_bundled` 決定什麼時候放行。

Berth 在這裡是一個 `httpx.MockTransport`；擋住服務的那一支腳本是從 compose 抽出來真的跑。
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

from tests.e2e import harness, stack
from tests.unit.test_e2e_stack import load


class _Berth:
    """精靈的服務頁：`states` 是每一次測試依序的結論，用完之後停在最後一個。"""

    def __init__(self, *states: str) -> None:
        self.states = list(states)
        self.requests: list[tuple[str, Any]] = []
        self.client = httpx.Client(
            base_url="http://berth.test/api", transport=httpx.MockTransport(self._answer)
        )

    def _answer(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api")
        self.requests.append((path, json.loads(request.content)))
        state = self.states[0]
        if path.endswith("/test") and len(self.states) > 1:
            self.states.pop(0)
        row = {"kind": "jellyfin", "origin": "bundled", "state": state, "reason": "-"}
        return httpx.Response(200, json={"services": [row]})

    def tests(self) -> int:
        return sum(path.endswith("/test") for path, _ in self.requests)


def _choose(berth: _Berth, release: Callable[[], None] | None, seconds: float = 5) -> Any:
    return harness.choose_bundled(
        berth.client, "jellyfin", release=release, seconds=seconds, every=0
    )


def test_the_service_is_released_only_after_it_was_seen_starting() -> None:
    berth = _Berth("waiting", "waiting", "ok")
    released_after: list[int] = []

    row = _choose(berth, lambda: released_after.append(berth.tests()))

    assert released_after == [1]
    assert row["state"] == "ok"
    assert berth.requests[0] == ("/setup/services/jellyfin", {"origin": "bundled"})
    # 使用者不必按「重新測試」：每一次都是 `restart: false`。
    assert berth.requests[1:] == [("/setup/services/jellyfin/test", {"restart": False})] * 3


def test_a_service_that_was_already_up_fails_the_gate() -> None:
    berth = _Berth("ok")
    released: list[bool] = []

    with pytest.raises(AssertionError, match="cold start was not exercised"):
        _choose(berth, lambda: released.append(True))

    assert not released


@pytest.mark.parametrize("states", [("failed",), ("waiting", "timeout"), ("waiting", "failed")])
def test_any_other_state_on_the_way_fails(states: tuple[str, ...]) -> None:
    with pytest.raises(AssertionError):
        _choose(_Berth(*states, "ok"), lambda: None)


def test_a_service_that_never_comes_up_fails() -> None:
    with pytest.raises(AssertionError, match="timed out"):
        _choose(_Berth("waiting"), lambda: None, seconds=0)


def test_choosing_again_later_does_not_ask_for_a_cold_start() -> None:
    """服務已經起來之後再選一次（從既有換回套件內），一次就連上是對的。"""
    assert _choose(_Berth("ok"), None)["state"] == "ok"


# --- compose 那一側：服務真的被擋住，放行檔出現才往下走 ---


def _hold_script() -> str:
    script: str = load(stack.E2E_COMPOSE.read_text(encoding="utf-8"))["configs"]["hold-start"][
        "content"
    ]
    return script.replace("$$", "$")


@pytest.mark.parametrize("kind", sorted(harness.HELD_CONTAINERS))
def test_the_held_services_run_the_script_before_they_start(kind: str) -> None:
    """linuxserver 的映像在服務啟動之前跑 `/custom-cont-init.d`，而且只跑可執行的檔案。"""
    service = load(stack.E2E_COMPOSE.read_text(encoding="utf-8"))["services"][kind]

    assert service["container_name"] == harness.HELD_CONTAINERS[kind]
    (mount,) = [row for row in service["configs"] if row["source"] == "hold-start"]
    assert mount["target"].startswith("/custom-cont-init.d/")
    assert mount["mode"] & 0o111


def test_the_script_blocks_until_the_start_file_appears(tmp_path: Path) -> None:
    start = tmp_path / "start"
    script = _hold_script()
    assert harness.START_FILE in script

    held = subprocess.Popen(["bash", "-c", script.replace(harness.START_FILE, str(start))])
    try:
        with pytest.raises(subprocess.TimeoutExpired):
            held.wait(timeout=1)
        start.touch()
        assert held.wait(timeout=30) == 0
    finally:
        held.kill()
        held.wait()
