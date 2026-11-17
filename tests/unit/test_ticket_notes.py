"""`scripts/ticket_notes.py`：票上留的紀錄都印得出來，日期有來源，票的其他內容不影響。"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "ticket_notes", Path(__file__).parents[2] / "scripts" / "ticket_notes.py"
)
assert _SPEC and _SPEC.loader
tn: Any = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(tn)

HEAD = (
    "# {n} — {title}\n\n**Status:** done\n\n## What to build\n\n"
    "決定：這一行在 Comments 之前，不算。\n\n## 驗收\n\n- [x] 好了\n\n## Comments\n\n"
)


def ticket(repo: Path, rel: str, title: str, *lines: str) -> Path:
    path = repo / ".scratch" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    head = HEAD.format(n=path.name.split("-")[0], title=title)
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    return path


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = int(tn.main(list(args)))
    return code, capsys.readouterr().out


def test_each_ticket_prints_its_notes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ticket(
        tmp_path,
        "m0/issues/01-gates.md",
        "閘門",
        "code-review 留了一條沒處理的發現。",
        "Session 紀錄：2026-01-04 閘門就位。",
        "決定：用 X 不用 Y（Agent 定）",
        "決定：埠由系統挑（使用者同意）",
    )
    ticket(tmp_path, "m0/issues/02-m0-acceptance.md", "M0 驗收")
    assert run(capsys, "m0", str(tmp_path)) == (
        0,
        "M0 01 閘門（2026-01-04）\n  Session 紀錄：閘門就位。\n"
        "  決定：用 X 不用 Y（Agent 定）\n  決定：埠由系統挑（使用者同意）\n",
    )


def test_list_and_indented_notes_are_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ticket(
        tmp_path,
        "m0/issues/01-gates.md",
        "閘門",
        "- Session 紀錄：2026-01-04 閘門就位。",
        "  - 決定：用 X 不用 Y（Agent 定）",
        "* 變更：Added｜閘門｜多了一道閘門。",
        "  等使用者：要不要加第二道？",
    )
    assert run(capsys, "m0", str(tmp_path)) == (
        0,
        "M0 01 閘門（2026-01-04）\n  Session 紀錄：閘門就位。\n"
        "  決定：用 X 不用 Y（Agent 定）\n  變更：Added｜閘門｜多了一道閘門。\n"
        "  等使用者：要不要加第二道？\n",
    )


def test_the_ticket_number_and_dash_are_not_part_of_the_title(tmp_path: Path) -> None:
    path = ticket(tmp_path, "m6/issues/12-m6-acceptance.md", "M6 驗收", "變更：無")
    assert tn.ticket_notes(path)["title"] == "M6 驗收"


def test_archive_lines_carry_date_milestone_and_ticket(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ticket(
        tmp_path,
        "m1.5/issues/02-b.md",
        "乙",
        "Session 紀錄：2026-01-05 做完 a | b。",
        "決定：用 X（Agent 定）",
    )
    ticket(tmp_path, "m1.5/issues/01-a.md", "甲", "Session 紀錄：2026-01-06 做完甲。")
    ticket(tmp_path, "m1.5/issues/14b-c.md", "丙", "Session 紀錄：2026-01-05 做完丙。")
    assert tn.archive(tmp_path, "m1.5") == (
        [
            "| 2026-01-05 | M1.5 02 | 做完 a \\| b。 | |",
            "| 2026-01-05 | M1.5 14b | 做完丙。 | |",
            "| 2026-01-06 | M1.5 01 | 做完甲。 | |",
        ],
        ["- 2026-01-05 M1.5 票 02（Agent 定）：用 X"],
    )
    code, out = run(capsys, "m1.5", str(tmp_path), "--archive")
    lines = out.strip().split("\n")
    assert (code, lines[0], lines[-2:]) == (
        0,
        "## Session 紀錄",
        ["## 決定", "- 2026-01-05 M1.5 票 02（Agent 定）：用 X"],
    )


def test_changelog_entries_are_grouped_by_category(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ticket(
        tmp_path,
        "m0/issues/01-a.md",
        "甲",
        "Session 紀錄：2026-01-04 做完甲。",
        "變更：Fixed｜候選列｜整季缺時問得到。",
        "變更：Added｜搜尋｜可以搜作品。",
    )
    ticket(
        tmp_path,
        "m0/issues/02-b.md",
        "乙",
        "Session 紀錄：2026-01-05 做完乙。",
        "變更： Added ｜ 搜尋 ｜ 不合格式的不印",
        "變更：Added｜匯出｜可以匯出。",
        "變更：無",
        "變更：新增了一些東西",
    )
    ticket(tmp_path, "m0/issues/03-c.md", "丙", "Session 紀錄：2026-01-06 做完丙。", "變更：無")
    assert tn.changelog(tmp_path, "m0") == [
        "### Added",
        "- **搜尋**：可以搜作品。",
        "- **匯出**：可以匯出。",
        "",
        "### Fixed",
        "- **候選列**：整季缺時問得到。",
    ]
    code, out = run(capsys, "m0", str(tmp_path), "--changelog")
    assert (code, out.split("\n")[0]) == (0, "### Added")
    assert "  變更：Fixed｜候選列｜整季缺時問得到。\n" in run(capsys, "m0", str(tmp_path))[1]
    assert run(capsys, "m0", str(tmp_path), "--archive", "--changelog")[0] == 2


def test_an_effort_that_is_not_a_milestone_keeps_its_directory_name(tmp_path: Path) -> None:
    ticket(tmp_path, "docs-diet/issues/01-trim.md", "瘦身", "Session 紀錄：2026-01-04 瘦了。")
    assert tn.archive(tmp_path, "docs-diet")[0] == ["| 2026-01-04 | docs-diet 01 | 瘦了。 | |"]


def test_an_undated_ticket_takes_the_date_of_its_file(tmp_path: Path) -> None:
    path = ticket(tmp_path, "m0/issues/01-gates.md", "閘門", "Session 紀錄：閘門就位。")
    os.utime(path, (1767614400, 1767614400))  # 2026-01-05 中午（UTC），±11 小時內的時區都是這一天
    assert tn.notes(tmp_path, "m0")[0]["date"] == "2026-01-05"


@pytest.mark.skipif(shutil.which("git") is None, reason="要 git")
def test_an_undated_ticket_in_git_takes_the_date_of_its_last_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # pre-commit 的 hook 會設 GIT_DIR 等變數，在暫存 repo 跑的 git 繼承了就會改到外面的 repo。
    for name in [n for n in os.environ if n.startswith("GIT_")]:
        monkeypatch.delenv(name)
    ticket(tmp_path, "m0/issues/01-gates.md", "閘門", "Session 紀錄：閘門就位。")
    stamp = "2026-01-03T12:00:00"
    env = dict(
        os.environ,
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@example.com",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@example.com",
        GIT_AUTHOR_DATE=stamp,
        GIT_COMMITTER_DATE=stamp,
    )
    for args in (
        ("init", "-q"),
        ("add", "-A"),
        ("-c", "core.hooksPath=/dev/null", "commit", "-qm", "t"),
    ):
        subprocess.run(
            ["git", "-C", str(tmp_path), *args], env=env, check=True, capture_output=True
        )
    assert tn.notes(tmp_path, "m0")[0]["date"] == "2026-01-03"


def test_questions_for_the_user_are_printed_until_a_decision_follows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ticket(
        tmp_path,
        "m0/issues/01-a.md",
        "甲",
        "等使用者：上限寫死還是做成設定？",
        "Session 紀錄：2026-01-04 停在這一題。",
    )
    ticket(
        tmp_path,
        "m0/issues/02-b.md",
        "乙",
        "等使用者：早先的題。",
        "決定：寫死（使用者定）",
        "等使用者：",
        "等使用者：之後又問的題。",
    )
    ticket(
        tmp_path,
        "m0/issues/03-c.md",
        "丙",
        "等使用者：答過了。",
        "Session 紀錄：2026-01-05 接著做完。",
        "決定：做成設定（使用者定）",
    )
    found = {t["number"]: t["waiting"] for t in tn.notes(tmp_path, "m0")}
    assert found == {"01": ["上限寫死還是做成設定？"], "02": ["之後又問的題。"], "03": []}
    out = run(capsys, "m0", str(tmp_path))[1]
    assert "  等使用者：上限寫死還是做成設定？\n" in out
    assert "答過了" not in out
    assert "等使用者：\n" not in out
    assert "等使用者" not in run(capsys, "m0", str(tmp_path), "--archive")[1]


def test_no_notes_and_wrong_usage(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ticket(tmp_path, "m0/issues/01-gates.md", "閘門")
    assert run(capsys, "m0", str(tmp_path)) == (0, "M0 的票還沒有留紀錄\n")
    assert run(capsys, "m9", str(tmp_path))[0] == 1
    assert run(capsys)[0] == 2
    assert run(capsys, "m0", str(tmp_path), "--nope")[0] == 2
