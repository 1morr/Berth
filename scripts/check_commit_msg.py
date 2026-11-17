"""commit-msg hook: subject follows Conventional Commits, has no trailing period, fits in 72.

    check_commit_msg.py <commit message file>    for the commit-msg hook
    check_commit_msg.py --subject "<subject>"

Exempt: git's default `Merge ...` / `Revert "..."` messages, `fixup!` / `squash!` / `amend!`,
and any message while a merge is in progress (MERGE_HEAD exists; hook mode only).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

MAX_SUBJECT = 72
EXEMPT_PREFIXES = ("Merge ", 'Revert "', "fixup! ", "squash! ", "amend! ")
PATTERN = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert|merge)"
    r"(\([^)]+\))?!?: [^A-Z\s]"
)


def subject_of(message: str) -> str:
    """The first line that is neither blank nor a `#` comment; empty if there is none."""
    for line in message.splitlines():
        if line.strip() and not line.startswith("#"):
            return line.rstrip()
    return ""


def merging() -> bool:
    """Whether the current repo is in the middle of a `git merge` (MERGE_HEAD exists)."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], capture_output=True, check=False
        )
    except OSError:
        return False
    return result.returncode == 0


def problems(subject: str) -> list[str]:
    if subject.startswith(EXEMPT_PREFIXES):
        return []
    found: list[str] = []
    if len(subject) > MAX_SUBJECT:
        found.append(f"subject is {len(subject)} characters, the limit is {MAX_SUBJECT}")
    if not PATTERN.match(subject):
        found.append(
            "expected `<type>(<scope>)?!?: <lowercase description>` with type one of "
            "feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert|merge"
        )
    if subject.rstrip().endswith("."):
        found.append("the subject does not end with a period")
    return found


def main(argv: list[str]) -> int:
    """`<script> <message file>` for the hook, or `<script> --subject "<subject>"`."""
    if len(argv) == 3 and argv[1] == "--subject":
        subject = argv[2]
    elif len(argv) == 2:
        if merging():  # the merge message is checked by the merge flow, not here
            return 0
        subject = subject_of(Path(argv[1]).read_text(encoding="utf-8"))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    found = problems(subject)
    if not found:
        return 0
    print(f"commit message rejected: {subject!r}", file=sys.stderr)
    for reason in found:
        print(f"  - {reason}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
