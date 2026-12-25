"""commit-msg hook (`scripts/check_commit_msg.py`) 雙向驗證：違規會紅，合法與無關格式不會紅。"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "check_commit_msg", Path(__file__).parents[2] / "scripts" / "check_commit_msg.py"
)
assert _SPEC and _SPEC.loader
check = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check)


@pytest.mark.parametrize(
    "subject",
    [
        "feat: add thing",
        "fix(parser): handle empty title",
        "feat(api)!: drop the old route",
        "merge: ticket 62 jellyfin scan scope",
        "chore: release 0.2.7",
        "fix: read names like v1.2.3 and s01.e02",
        "Merge branch 'main' into x",
        'Revert "feat: add thing"',
        "fixup! feat: add thing",
        "squash! feat: add thing",
        "amend! feat: add thing",
        "feat: " + "x" * 66,  # exactly 72
    ],
)
def test_valid_subjects_pass(subject: str) -> None:
    assert len(subject) <= 72
    assert check.problems(subject) == []


@pytest.mark.parametrize(
    "subject",
    [
        "feat: " + "x" * 67,  # 73
        "feat: Add thing",
        "add thing",
        "wip: add thing",
        "feat:add thing",
        "feat:  add thing",
        "feat(): add thing",
        "(feat): add thing",
        "add feat: thing",
        "feat: Add thing",
        "feat:  add thing",
        "feat: add thing.",
        "fix(parser): handle empty title. ",
        "",
    ],
)
def test_invalid_subjects_fail(subject: str) -> None:
    assert check.problems(subject)


def test_subject_is_first_non_comment_line() -> None:
    message = (
        "# Please enter the commit message\n# more\nfix: real subject\n\nBody Line.\n# trailing\n"
    )
    assert check.subject_of(message) == "fix: real subject"
    assert check.problems(check.subject_of(message)) == []


def test_body_and_blank_lines_do_not_matter() -> None:
    bad = "Fix: Bad subject\n\nfeat: looks fine in the body\n"
    assert check.problems(check.subject_of(bad))


def test_main_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # 合併途中 pre-commit 也會跑這一條：外面的 repo 有沒有 MERGE_HEAD 不能影響結果。
    monkeypatch.setattr(check, "merging", lambda: False)
    good = tmp_path / "good"
    good.write_text("fix: ok\n", encoding="utf-8")
    bad = tmp_path / "bad"
    bad.write_text("Fix: nope\n", encoding="utf-8")
    assert check.main(["x", str(good)]) == 0
    assert check.main(["x", str(bad)]) == 1
    assert "Fix: nope" in capsys.readouterr().err


def test_subject_skips_leading_blank_lines() -> None:
    assert check.subject_of("\n\n# comment\n\nfeat: add thing\n") == "feat: add thing"
    assert check.subject_of("\n\n") == ""


def test_length_limit_is_72() -> None:
    assert check.problems("feat: " + "a" * 66) == []
    assert check.problems("feat: " + "a" * 67)


def test_git_default_messages_pass_even_when_long() -> None:
    assert check.problems("Merge branch '" + "a" * 100 + "'") == []
    assert check.problems('Revert "' + "a" * 100 + '"') == []


def test_subject_flag(capsys: pytest.CaptureFixture[str]) -> None:
    assert check.main(["x", "--subject", "fix: handle empty input"]) == 0
    assert check.main(["x", "--subject", "Fix stuff"]) == 1
    assert "Fix stuff" in capsys.readouterr().err


def test_main_rejects_bad_usage() -> None:
    assert check.main(["x"]) == 2


@pytest.fixture
def hook_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A throwaway repo with the commit-msg hook installed."""
    # hook runs export GIT_DIR / GIT_INDEX_FILE; they would point git at the outer repo
    for name in [n for n in os.environ if n.startswith("GIT_")]:
        monkeypatch.delenv(name)
    for key, value in {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    hook = hooks / "commit-msg"
    script = Path(__file__).parents[2] / "scripts" / "check_commit_msg.py"
    hook.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$1"\n', encoding="utf-8")
    hook.chmod(0o755)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "core.hooksPath", str(hooks))
    _commit(repo, "a.txt", "docs: start")
    return repo


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )


def _commit(repo: Path, name: str, message: str) -> subprocess.CompletedProcess[str]:
    (repo / name).write_text(name, encoding="utf-8")
    _git(repo, "add", name)
    return _git(repo, "commit", "-q", "-m", message)


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
class TestMergeHead:
    def test_merging_is_false_outside_a_merge(
        self, hook_repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(hook_repo)
        assert check.merging() is False

    def test_ticket_merge_message_passes_while_merging(self, hook_repo: Path) -> None:
        _git(hook_repo, "checkout", "-q", "-b", "t01")
        assert _commit(hook_repo, "b.txt", "feat: add b").returncode == 0
        _git(hook_repo, "checkout", "-q", "main")
        merged = _git(hook_repo, "merge", "--no-ff", "-m", "Add b with a bad subject", "t01")
        assert merged.returncode == 0, merged.stdout + merged.stderr
        assert _git(hook_repo, "log", "-1", "--format=%s").stdout.strip() == (
            "Add b with a bad subject"
        )

    def test_same_message_outside_a_merge_is_rejected(self, hook_repo: Path) -> None:
        result = _commit(hook_repo, "c.txt", "Add b with a bad subject")
        assert result.returncode != 0
        assert _git(hook_repo, "log", "-1", "--format=%s").stdout.strip() == "docs: start"
