"""命令登錄表（M5 票 06，plan §11.6〈分段〉第 2 段）：AI 的工具、確認卡、M7 的 MCP 讀同一份清單。

守三件事：

1. 登錄表列得出每一個非 `INTERNAL` 的命令，欄位齊（名稱、輸入模型、結果型別、拒絕理由、Effect、
   inverse、旗標、說明、`validate`）；注入的依賴不進輸入模型。
2. 閘門：每一個有標記、非 `INTERNAL` 的命令都推得出輸入模型（`collect` 沒有失敗）。
3. 閘門本身的雙向變異：以一段原始碼載成假的 service 模組，收 ORM 列的命令會紅；改無關的函式名、
   改排版、把它標成 `INTERNAL` 不紅。
"""

from __future__ import annotations

import sys
import textwrap
from types import ModuleType

import pytest
from pydantic import BaseModel, ValidationError

from berth.domain import JobRefusal, Role, RssRefusal
from berth.services import registry
from berth.services.commands import Effect, Flag, command, group_of, mark_of
from berth.services.downloading import add_manual_download
from berth.services.jobs import AddDownloadOutcome
from berth.services.rss import FeedView, add_feed
from tests.unit.test_command_marks import commands_of, service_modules


class TestTheListing:
    def test_a_command_carries_every_field(self) -> None:
        spec = registry.commands()["rss.add_feed"]

        assert spec.name == "rss.add_feed"
        assert spec.function is add_feed
        assert spec.result is FeedView
        assert spec.effect is Effect.REVERSIBLE
        assert spec.inverse == "rss.delete_feed"
        assert spec.flags == {Flag.CONNECTS_OUT, Flag.SETTINGS}
        assert spec.needs_person
        assert spec.refusals == (RssRefusal,)
        assert spec.about
        assert spec.validate is not None

    def test_the_input_model_is_the_signature_without_what_the_server_injects(self) -> None:
        spec = registry.commands()["downloading.add_manual_download"]

        assert spec.function is add_manual_download
        assert spec.result is AddDownloadOutcome
        assert set(spec.input.model_fields) == {"source", "media_id", "route_id"}
        assert set(spec.injected) == {"session", "factory", "user_id", "actor"}
        assert spec.refusals == (JobRefusal,)
        assert spec.audience is Role.USER

    def test_a_command_is_for_admins_unless_it_says_otherwise(self) -> None:
        assert registry.commands()["rss.add_feed"].audience is Role.ADMIN

    def test_the_input_model_validates_and_keeps_the_defaults(self) -> None:
        spec = registry.commands()["rss.add_feed"]

        parsed = spec.input.model_validate({"url": "https://mikanani.me/RSS/MyBangumi?token=x"})

        assert isinstance(parsed, BaseModel)
        assert parsed.model_dump() == {
            "url": "https://mikanani.me/RSS/MyBangumi?token=x",
            "name": "",
            "tv_route_id": None,
            "movie_route_id": None,
            "exclusions": (),
            "interval_sec": 900,
        }
        with pytest.raises(ValidationError):
            spec.input.model_validate({"url": "x", "interval_sec": "often"})

    def test_the_input_model_has_a_json_schema_for_the_model(self) -> None:
        schema = registry.commands()["rss.subscribe_mikan"].input.model_json_schema()

        assert set(schema["required"]) == {"bangumi_id", "subgroup_id", "media_id", "route_id"}
        assert "user_id" not in schema["properties"]
        assert "now" not in schema["properties"]

    def test_every_marked_command_but_the_internal_ones_is_listed(self) -> None:
        expected = {
            f"{group_of(module)}.{name}"
            for module in service_modules()
            for name, function in commands_of(module).items()
            if (mark := mark_of(function)) is not None and Flag.INTERNAL not in mark.flags
        }

        assert set(registry.commands()) == expected
        assert len(expected) > 100

    def test_internal_commands_are_not_listed(self) -> None:
        listed = registry.commands()

        assert "rss.poll_due" not in listed
        assert "jobs.add_download" not in listed
        assert "auth.sign_in" not in listed

    def test_a_command_without_a_validator_says_so(self) -> None:
        spec = registry.commands()["rss.list_feeds"]

        assert spec.validate is None
        assert spec.about == ""
        assert spec.refusals == ()
        assert not spec.needs_person


class TestTheGate:
    def test_every_marked_command_registers(self) -> None:
        """推不出輸入模型的（收 ORM 列、收函式、`*args`）要改成 `INTERNAL` 或改簽名。"""
        _, failures = registry.collect(service_modules())

        assert failures == []

    def test_every_validated_command_declares_its_refusals(self) -> None:
        listed = registry.commands().values()

        assert [spec.name for spec in listed if spec.validate and not spec.refusals] == []


_SOURCE = """
from collections.abc import Callable

from berth.models import Route
from berth.services.commands import Effect, Flag, command
from sqlalchemy.ext.asyncio import AsyncSession


@command(Effect.READ)
async def look(session: AsyncSession, route_id: int, *, actor: str) -> int:
    return route_id


@command(Effect.READ, flags={Flag.INTERNAL})
async def inside(session: AsyncSession, route: Route) -> int:
    return route.id


async def _helper(session: AsyncSession, route: Route) -> None: ...
"""


def load(source: str) -> ModuleType:
    module = sys.modules.get("berth.services.fake") or ModuleType("berth.services.fake")
    exec(compile(textwrap.dedent(source), module.__name__, "exec"), vars(module))
    return module


def made(name: str, source: str) -> ModuleType:
    """一個新的假模組：同時要兩個時，`load` 那一個會被自己蓋掉。"""
    module = ModuleType(f"berth.services.{name}")
    exec(compile(source, module.__name__, "exec"), vars(module))
    return module


def check(source: str) -> tuple[list[str], list[str]]:
    found, failures = registry.collect([load(source)])
    return sorted(found), failures


class TestTheGateItself:
    def test_the_untouched_module_passes(self) -> None:
        assert check(_SOURCE) == (["fake.look"], [])

    def test_a_command_taking_a_row_is_caught(self) -> None:
        source = _SOURCE.replace("route_id: int, *", "route: Route, *")

        found, failures = check(source)

        assert found == []
        assert len(failures) == 1
        assert failures[0].startswith("fake.look: ")

    def test_a_command_taking_star_args_is_caught(self) -> None:
        source = _SOURCE.replace("route_id: int, *, actor: str", "*ids: int")

        assert check(source)[1][0].startswith("fake.look: ")

    def test_a_command_taking_a_function_is_caught(self) -> None:
        source = _SOURCE.replace("route_id: int, *", "pick: Callable[[int], int], *")

        found, failures = check(source)

        assert found == []
        assert failures[0].startswith("fake.look: ")

    def test_a_validator_taking_what_the_input_lacks_is_caught(self) -> None:
        source = _SOURCE.replace(
            "@command(Effect.READ)\n",
            "async def _can(session: AsyncSession, *, route: int) -> None: ...\n\n\n"
            "@command(Effect.READ, refusals=(Flag,), validate=_can)\n",
        )
        assert check(source)[1] == ["fake.look: validate takes what the input lacks: ['route']"]
        assert check(source.replace("route: int)", "route_id: int)")) == (["fake.look"], [])

    def test_taking_a_row_inside_an_internal_command_is_not_caught(self) -> None:
        assert check(_SOURCE)[1] == []
        source = _SOURCE.replace(
            "@command(Effect.READ)\n", "@command(Effect.READ, flags={Flag.INTERNAL})\n"
        )
        assert check(source) == ([], [])

    def test_renaming_and_reformatting_are_not_caught(self) -> None:
        source = (
            _SOURCE.replace("_helper", "_other")
            .replace("look", "glance")
            .replace("route_id: int, *, actor: str", "route_id: int,\n    *,\n    actor: str,\n")
        )
        assert check(source) == (["fake.glance"], [])


class TestTheGroup:
    """一個模組可以用別組的名字（`COMMAND_GROUP`，票 347）：命令搬了檔，存著的確認卡還認得它。"""

    def test_a_module_may_name_its_commands_after_another_group(self) -> None:
        found, failures = registry.collect([made("fake_moved", 'COMMAND_GROUP = "fake"' + _SOURCE)])

        assert (list(found), failures) == (["fake.look"], [])

    def test_two_modules_with_the_same_name_in_a_group_is_caught(self) -> None:
        first = made("fake", _SOURCE)
        second = made("fake_moved", 'COMMAND_GROUP = "fake"' + _SOURCE)

        found, failures = registry.collect([first, second])

        assert failures == ["fake.look: also defined in berth.services.fake"]
        assert found["fake.look"].function is vars(first)["look"]

    def test_two_modules_with_different_names_in_a_group_are_not_caught(self) -> None:
        second = 'COMMAND_GROUP = "fake"' + _SOURCE.replace("look", "glance")

        found, failures = registry.collect([made("fake", _SOURCE), made("fake_moved", second)])

        assert (sorted(found), failures) == (["fake.glance", "fake.look"], [])


class TestTheMarks:
    def test_a_validator_needs_its_refusals(self) -> None:
        async def check_it(session: object) -> None: ...

        with pytest.raises(ValueError, match="refusals"):
            command(Effect.REVERSIBLE, validate=check_it)

    def test_an_internal_command_has_nothing_for_the_model(self) -> None:
        with pytest.raises(ValueError, match="internal"):
            command(Effect.READ, flags={Flag.INTERNAL}, about="not a tool")


class TestPublicArguments:
    """標了 `Private` 的格子不出伺服器（M5 票 13）：卡片的參數給瀏覽器與模型看之前去掉。"""

    def test_the_download_link_of_a_submit_row_is_dropped(self) -> None:
        spec = registry.commands()["downloading.add_manual_download"]
        row = {
            "source": {"url": "http://prowlarr/dl?apikey=k", "title": "[Sub] Show - 01"},
            "media_id": "tv:1",
            "route_id": 3,
        }

        public = registry.public_arguments(spec, row)

        assert public == {"source": {"title": "[Sub] Show - 01"}, "media_id": "tv:1", "route_id": 3}

    def test_it_follows_lists_and_optional_fields(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # dataclass 與 pydantic 都向 `sys.modules` 找定義它的模組。
        monkeypatch.setitem(sys.modules, "berth.services.fake", ModuleType("berth.services.fake"))
        module = load(
            """
            from dataclasses import dataclass
            from typing import Annotated
            from berth.services.commands import PRIVATE, Effect, command

            @dataclass(frozen=True)
            class Secretive:
                token: Annotated[str, PRIVATE]
                label: str

            @command(Effect.REVERSIBLE)
            async def keep(items: list[Secretive], extra: Secretive | None = None) -> None:
                pass
            """
        )
        found, failures = registry.collect([module])
        assert failures == []
        spec = found["fake.keep"]

        public = registry.public_arguments(
            spec,
            {
                "items": [{"token": "a", "label": "x"}, {"token": "b", "label": "y"}],
                "extra": {"token": "c", "label": "z"},
            },
        )

        assert public == {"items": [{"label": "x"}, {"label": "y"}], "extra": {"label": "z"}}

    def test_an_unmarked_field_is_left_alone(self) -> None:
        spec = registry.commands()["rss.add_feed"]
        row = {"url": "https://mikanani.me/RSS/MyBangumi?token=t", "name": "Mikan"}

        assert registry.public_arguments(spec, row) == row


class TestAnnotatedLimits:
    """簽名上 `Annotated[..., Field(...)]` 的限制與說明進輸入模型（M5 票 26b）：模型看得到上下限，
    伺服器也照它擋。"""

    _SOURCE = """
    from typing import Annotated
    from pydantic import Field
    from berth.services.commands import Effect, command

    @command(Effect.READ)
    async def read_some(
        limit: Annotated[int, Field(ge=1, le=50, description="How many to read.")] = 10,
    ) -> int:
        return limit
    """

    def spec(self) -> registry.CommandSpec:
        found, failures = registry.collect([load(self._SOURCE)])
        assert failures == []
        return found["fake.read_some"]

    def test_the_input_model_refuses_what_the_limits_refuse(self) -> None:
        model = self.spec().input

        assert model.model_validate({"limit": 1}).limit == 1  # type: ignore[attr-defined]  # 動態推出的 model
        assert model.model_validate({"limit": 50}).limit == 50  # type: ignore[attr-defined]  # 同上
        for wrong in (0, 51):
            with pytest.raises(ValidationError):
                model.model_validate({"limit": wrong})

    def test_the_json_schema_carries_the_limits_and_the_description(self) -> None:
        field = self.spec().input.model_json_schema()["properties"]["limit"]

        assert field["minimum"] == 1
        assert field["maximum"] == 50
        assert field["description"] == "How many to read."
        assert field["default"] == 10

    def test_an_annotated_injected_parameter_stays_injected(self) -> None:
        source = _SOURCE.replace(
            "session: AsyncSession, route_id",
            "session: Annotated[AsyncSession | None, 'db'], route_id",
        ).replace("from sqlalchemy", "from typing import Annotated\nfrom sqlalchemy", 1)

        found, failures = registry.collect([load(source)])

        assert failures == []
        assert found["fake.look"].injected == ("session", "actor")
        assert set(found["fake.look"].input.model_fields) == {"route_id"}

    def test_a_work_subscription_asks_for_the_work_and_a_subgroup(self) -> None:
        """`rss.subscribe`（M5.6 票 08、09）：番組與關鍵字站由伺服器找，命令的輸入只有作品、
        推薦的字幕組、使用者說的第幾季（票 324）與 Route（`kind`、`term`、`bangumi_id`、
        `first_batch` 是卡片上的選項帶回來的，模型不給）。"""
        model = registry.commands()["rss.subscribe"].input

        assert set(model.model_fields) == {
            "media_id",
            "subgroup",
            "route_id",
            "kind",
            "term",
            "bangumi_id",
            "season",
            "first_batch",
        }
        parsed = model.model_validate({"media_id": "tv:1", "subgroup": "ANi", "route_id": 1})
        assert parsed.subgroup == "ANi"  # type: ignore[attr-defined]  # 動態推出的 model
        for blank in ("", "  "):
            with pytest.raises(ValidationError):
                model.model_validate({"media_id": "tv:1", "subgroup": blank, "route_id": 1})

    def test_a_keyword_subscription_without_a_subgroup_is_refused_by_its_input(self) -> None:
        model = registry.commands()["rss.subscribe_search"].input
        row = {"kind": "nyaa", "term": "Kimi", "media_id": "tv:1", "route_id": 1}

        assert model.model_validate({**row, "subgroup": "ANi"}).subgroup == "ANi"  # type: ignore[attr-defined]  # 動態推出的 model
        for blank in ("", "  "):
            with pytest.raises(ValidationError):
                model.model_validate({**row, "subgroup": blank})
