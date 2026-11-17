"""票、roadmap、封存檔與 CHANGELOG 的寫法規則（`docs/agents/` 與各檔自己的〈寫法〉段）。

- 進行中里程碑（roadmap 里程碑表狀態以「進行中」開頭）的 done 票，`## Comments` 之後有
  `Session 紀錄：<YYYY-MM-DD> <一句>`；每條 `決定：` 標一個決定者且 ≤ 160 字（Python `len`）；
  至少一行 `變更：<分類>｜<功能>｜<一句>`，或 `變更：無`；每行 `等使用者：` 後面要有一行 `決定：`
  （done 的票不留沒回答的問題）。`/1morr` 的 `ticket_notes.py` 讀這些行。
- roadmap 里程碑表每列的狀態以未開工、進行中、已驗收、不做之一開頭；以進行中開頭的最多一列。
- 有票沒做完（不是 done、wontfix、cancelled）的目錄，roadmap 那一列不是進行中，就要寫
  `排在 <表裡另一列的第一個詞> 之後`：`scripts/next_step.py` 靠它排先後。
- `docs/archive/*.md`：有〈Session 紀錄〉與〈決定〉（舊名〈偏差與決定〉）；用〈決定〉的還要有
  有字的〈使用者試〉，〈決定〉每條 `- YYYY-MM-DD …`、≤ 200 字、一個決定者。
- 每張 `.scratch/*/issues/*.md` 在第一個 `##` 之前有一行 `Status:`（粗體 `**Status:**` 也算）。
- 還沒驗收、沒取消的里程碑，每張票有 `## 驗收` 段，裡面至少一個勾選框。
- `CHANGELOG.md`：有 `## [Unreleased]`；`##` 標題是 `[Unreleased]` 或 `[<版號>] - YYYY-MM-DD`；
  `###` 是 Keep a Changelog 的六個分類；〈[Unreleased]〉頂格的條目在分類底下、寫成
  `- **<功能>**：…`。已發版的段落只查標題。
- `docs/development.md` 有〈閘門〉段，表的「閘門」欄有格式、Lint、型別、單元測試、
  端到端冒煙、密鑰掃描、依賴漏洞、依賴更新八列；有任何一張 done 票之後，每列的「指令或設定檔」
  有行內程式碼，或以「不適用：」開頭接理由。

只認標題、行首標記與計數，不比措辭；標題層級以外的版面、多出來的段落與說明文字都不影響結果。
"""

from __future__ import annotations

import importlib.util
import re
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.unit.test_progress_rules import _section

ROOT = Path(__file__).resolve().parents[2]
_NOTES_SPEC = importlib.util.spec_from_file_location(
    "ticket_notes", ROOT / "scripts" / "ticket_notes.py"
)
assert _NOTES_SPEC and _NOTES_SPEC.loader
_NOTES = importlib.util.module_from_spec(_NOTES_SPEC)
_NOTES_SPEC.loader.exec_module(_NOTES)
# the same pattern ticket_notes.py reads notes with: a list item or indented line counts
ITEM: re.Pattern[str] = _NOTES.ITEM
ROADMAP = ROOT / "docs" / "roadmap.md"
ARCHIVE = ROOT / "docs" / "archive"
SCRATCH = ROOT / ".scratch"
CHANGELOG = ROOT / "CHANGELOG.md"
DEVELOPMENT = ROOT / "docs" / "development.md"
GATES = ("格式", "Lint", "型別", "單元測試", "端到端冒煙", "密鑰掃描", "依賴漏洞", "依賴更新")
# 還沒補上的閘門寫「待補」。.scratch/gates/issues/01-secret-and-dependency-gates.md 補完三道後
# 刪掉這個常數，「待補」就跟其他沒有指令的寫法一樣會紅。
NOT_YET_FILLED = "待補"

DECIDERS = ("使用者定", "使用者同意", "Agent 定")
_DECIDER = re.compile(f"（(?:{'|'.join(DECIDERS)})）")
KINDS = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")
STATES = ("未開工", "進行中", "已驗收", "不做")
ACTIVE, CLOSED = "進行中", ("已驗收", "不做")
MAX_NOTE = 160
MAX_DECISION = 200

_STATUS = re.compile(r"^\**Status(?::\**|\**:)\s*(\S.*?)\s*$", re.I)
_SESSION_NOTE = re.compile(r"^Session 紀錄：\d{4}-\d{2}-\d{2} \S")
_CHANGE = re.compile(rf"^變更：(?:{'|'.join(KINDS)})｜[^｜]*\S[^｜]*｜\s*\S")
_CHECKBOX = re.compile(r"^\s*[-*] \[[ xX]\]")
_ARCHIVE_DECISION = re.compile(r"^- \d{4}-\d{2}-\d{2} \S")
_VERSION = re.compile(r"^\[[^\]\s]+\] - \d{4}-\d{2}-\d{2}(?:\s.*)?$")
_ENTRY = re.compile(r"^- \*\*[^*]+\*\*[：:]")
_CELL_SPLIT = re.compile(r"(?<!\\)\|")


def sections(text: str) -> dict[str, list[str]]:
    """標題 -> 該段的行；程式碼區塊裡的 `##` 不算，重複的標題取第一個。"""
    found: dict[str, list[str]] = {}
    current: list[str] | None = None
    fenced = False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        if not fenced and line.startswith("## "):
            current = found.setdefault(line[3:].strip(), [])
        elif current is not None:
            current.append(line)
    return found


# ── roadmap ──────────────────────────────────────────────────────────────


def _milestone_table(roadmap: str) -> list[tuple[str, list[str]]]:
    """里程碑表的資料列：(目錄名, 欄位)；表頭與分隔列不算。目錄名取票目錄欄裡的目錄。"""
    rows = []
    for line in _section(roadmap, "里程碑"):
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in _CELL_SPLIT.split(line.strip().strip("|"))]
        if re.fullmatch(r"[\s:|-]+", line.strip()) or cells[0] == "里程碑":
            continue
        where = re.search(r"\.scratch/([^/`]+)/", cells[2]) if len(cells) > 2 else None
        rows.append((where.group(1) if where else cells[0].split()[0].lower(), cells))
    return rows


def _state(cells: list[str]) -> str:
    return cells[-1] if cells else ""


def roadmap_problems(roadmap: str) -> list[str]:
    rows = _milestone_table(roadmap)
    found = [
        f"roadmap 的 {name} 狀態要以 {'、'.join(STATES)} 之一開頭：{_state(cells)[:40]}"
        for name, cells in rows
        if not _state(cells).startswith(STATES)
    ]
    active = [name for name, cells in rows if _state(cells).startswith(ACTIVE)]
    if len(active) > 1:
        found.append(f"狀態以「{ACTIVE}」開頭的最多一個，實際有 {active}")
    return found


def active_directories(roadmap: str) -> set[str]:
    return {name for name, cells in _milestone_table(roadmap) if _state(cells).startswith(ACTIVE)}


def unfinished_directories(roadmap: str) -> set[str]:
    """里程碑表列出、狀態不是已驗收也不是不做的目錄。"""
    return {
        name for name, cells in _milestone_table(roadmap) if not _state(cells).startswith(CLOSED)
    }


_AFTER = re.compile(r"排在\s*`?([^\s`，。；、]+)`?\s*之後")
_FINISHED = re.compile(r"(done|wontfix|cancelled|canceled)\b", re.I)


def ordering_problems(scratch: Path, roadmap: str) -> list[str]:
    """有票沒做完、狀態又不是進行中的列，要寫明排在表裡哪一列之後。"""
    rows = _milestone_table(roadmap)
    labels = {cells[0].split()[0] for _, cells in rows if cells and cells[0]}
    found = []
    for name, cells in rows:
        state = _state(cells)
        if state.startswith((ACTIVE, *CLOSED)):
            continue
        open_tickets = [
            ticket
            for ticket in (scratch / name / "issues").glob("*.md")
            if not _FINISHED.match(_status_of(ticket.read_text(encoding="utf-8")) or "")
        ]
        after = _AFTER.search(state)
        if open_tickets and not (after and after.group(1) in labels - {cells[0].split()[0]}):
            found.append(
                f"roadmap 的 {name} 有票沒做完，狀態又不是「{ACTIVE}」："
                "寫明 `排在 <表裡另一列的第一個詞> 之後`"
            )
    return found


# ── 票 ───────────────────────────────────────────────────────────────────


def _head(text: str) -> list[str]:
    """第一個 `## ` 之前的行。"""
    return text.split("\n## ", 1)[0].split("\n")


def _status_of(text: str) -> str | None:
    for line in _head(text):
        match = _STATUS.match(line)
        if match:
            return match.group(1)
    return None


def _after_comments(text: str) -> list[str]:
    parts = re.split(r"(?m)^## Comments[ \t]*$", text, maxsplit=1)
    return parts[1].split("\n") if len(parts) == 2 else []


def done_ticket_problems(name: str, text: str) -> list[str]:
    """一張 done 票留在 Comments 之後的紀錄。"""
    notes = [ITEM.sub("", line) for line in _after_comments(text)]
    found = []
    if not any(_SESSION_NOTE.match(line) for line in notes):
        found.append(f"{name}：`## Comments` 之後要有一行 `Session 紀錄：<YYYY-MM-DD> <做了什麼>`")
    changes = [line for line in notes if line.startswith("變更：")]
    if not changes:
        found.append(f"{name}：`## Comments` 之後要有至少一行 `變更：`（沒有改動寫 `變更：無`）")
    for line in notes:
        if line.startswith("決定："):
            if len(_DECIDER.findall(line)) != 1:
                found.append(f"{name}：`決定：` 那一行要標一個決定者 {DECIDERS}：{line[:40]}")
            if len(line) > MAX_NOTE:
                found.append(
                    f"{name}：`決定：` 那一行 {len(line)} 字，上限 {MAX_NOTE}：{line[:40]}"
                )
    for line in changes:
        if line.strip() != "變更：無" and not _CHANGE.match(line):
            found.append(f"{name}：`變更：` 要寫成 `變更：<分類>｜<功能>｜<一句>`：{line[:40]}")
    for index, line in enumerate(notes):
        if line.startswith("等使用者：") and not any(
            later.startswith("決定：") for later in notes[index + 1 :]
        ):
            found.append(
                f"{name}：done 的票還有沒回答的 `等使用者：`（下面記 `決定：`）：{line[:40]}"
            )
    return found


def ticket_problems(scratch: Path, roadmap: str) -> list[str]:
    """票的 Status 行、進行中里程碑 done 票的紀錄、未驗收里程碑的〈驗收〉勾選框。"""
    active, unfinished = active_directories(roadmap), unfinished_directories(roadmap)
    found: list[str] = []
    for ticket in sorted(scratch.glob("*/issues/*.md")):
        milestone = ticket.parent.parent.name
        name = f"{milestone}/issues/{ticket.name}"
        text = ticket.read_text(encoding="utf-8")
        status = _status_of(text)
        if status is None:
            found.append(f"{name}：第一個 `##` 之前要有一行 `Status:`")
        elif milestone in active and re.match(r"done\b", status):
            found += done_ticket_problems(name, text)
        if milestone in unfinished:
            criteria = sections(text).get("驗收", [])
            if not any(_CHECKBOX.match(line) for line in criteria):
                found.append(f"{name}：要有 `## 驗收` 段，驗收條件寫成裡面的勾選框")
    return found


# ── 封存檔 ───────────────────────────────────────────────────────────────


def archive_problems(name: str, text: str) -> list[str]:
    found = []
    parts = sections(text)
    if "Session 紀錄" not in parts:
        found.append(f"{name}：缺〈Session 紀錄〉段")
    if "決定" in parts:
        for line in (line for line in parts["決定"] if line.strip()):
            if not _ARCHIVE_DECISION.match(line):
                found.append(f"{name}：〈決定〉每條一行，寫成 `- YYYY-MM-DD …`：{line[:40]}")
            elif len(_DECIDER.findall(line)) != 1:
                found.append(f"{name}：〈決定〉每條標一個決定者 {DECIDERS}：{line[:40]}")
            if len(line) > MAX_DECISION:
                found.append(
                    f"{name}：〈決定〉有一條 {len(line)} 字，上限 {MAX_DECISION}：{line[:40]}"
                )
        if not any(line.strip() for line in parts.get("使用者試", [])):
            found.append(f"{name}：用〈決定〉的封存檔要有〈使用者試〉段，段裡至少一行字")
    elif "偏差與決定" not in parts:
        found.append(f"{name}：缺〈決定〉段（舊檔是〈偏差與決定〉）")
    return found


# ── CHANGELOG ────────────────────────────────────────────────────────────


def changelog_problems(text: str) -> list[str]:
    found: list[str] = []
    version: str | None = None
    kind: str | None = None
    fenced = seen = False
    for number, line in enumerate(text.split("\n"), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        if fenced:
            continue
        if line.startswith("## "):
            version, kind = line[3:].strip(), None
            seen = seen or version == "[Unreleased]"
            if version != "[Unreleased]" and not _VERSION.match(version):
                found.append(
                    f"CHANGELOG.md:{number}：`##` 標題寫成 `[Unreleased]` 或 `[版號] - 日期`"
                )
        elif line.startswith("### ") and version is not None:
            kind = line[4:].strip()
            if kind not in KINDS:
                found.append(f"CHANGELOG.md:{number}：分類只能是 {'、'.join(KINDS)}")
        elif version == "[Unreleased]" and line.startswith("- "):
            if kind is None:
                found.append(f"CHANGELOG.md:{number}：條目要放在某個分類（`### Added` 這類）底下")
            elif not _ENTRY.match(line):
                found.append(f"CHANGELOG.md:{number}：條目寫成 `- **<功能>**：<一句>`，續行縮排")
    if not seen:
        found.append("CHANGELOG.md：缺 `## [Unreleased]`")
    return found


# ── 真的 repo ────────────────────────────────────────────────────────────


# ── docs/development.md ───────────────────────────────────────────────────


def gates_problems(text: str, any_done: bool) -> list[str]:
    lines = sections(text).get("閘門")
    if lines is None:
        return ["docs/development.md 缺〈閘門〉段"]
    rows = []
    for line in lines:
        cells = [c.strip() for c in _CELL_SPLIT.split(line.strip().strip("|"))]
        if line.strip().startswith("|") and not re.fullmatch(r"[\s:|-]+", line.strip()):
            rows.append(cells)
    if not rows or rows[0][:2] != ["閘門", "指令或設定檔"]:
        return ["〈閘門〉的表要有「閘門」「指令或設定檔」兩欄"]
    found = []
    for gate in GATES:
        row = next((cells for cells in rows[1:] if cells[0].startswith(gate)), None)
        if row is None:
            found.append(f"〈閘門〉表缺「{gate}」那一列")
        elif any_done and len(row) > 1:
            where = row[1]
            if not ("`" in where or where.startswith("不適用：") or where == NOT_YET_FILLED):
                found.append(
                    f"〈閘門〉「{gate}」要寫指令或設定檔（行內程式碼），或「不適用：<理由>」"
                )
    return found


def _any_done(scratch: Path) -> bool:
    return any(
        _status_of(path.read_text(encoding="utf-8")) == "done"
        for path in scratch.glob("*/issues/*.md")
    )


def test_roadmap_states_follow_the_rules() -> None:
    assert roadmap_problems(ROADMAP.read_text(encoding="utf-8")) == []


def test_unfinished_work_says_what_it_waits_for() -> None:
    assert ordering_problems(SCRATCH, ROADMAP.read_text(encoding="utf-8")) == []


def test_tickets_follow_the_rules() -> None:
    assert ticket_problems(SCRATCH, ROADMAP.read_text(encoding="utf-8")) == []


def test_archives_follow_the_rules() -> None:
    found = [
        item
        for path in sorted(ARCHIVE.glob("*.md"))
        for item in archive_problems(path.name, path.read_text(encoding="utf-8"))
    ]
    assert found == []


def test_changelog_follows_the_rules() -> None:
    assert changelog_problems(CHANGELOG.read_text(encoding="utf-8")) == []


def test_the_gates_table_lists_every_gate() -> None:
    assert gates_problems(DEVELOPMENT.read_text(encoding="utf-8"), _any_done(SCRATCH)) == []


# ── 閘門本身：違規會紅，無關的改動不會 ──────────────────────────────────────

ROADMAP_TEXT = """\
# Roadmap

## 里程碑

| 里程碑 | 目標 | 票目錄 | 拆票前讀 | 狀態 |
| --- | --- | --- | --- | --- |
| M1 | 甲 | `.scratch/m1/issues/` | — | 已驗收（2026-01-01），封存 |
| M2 | 乙 | `.scratch/m2/issues/` | — | 進行中，已拆 2 張票 |
| M3 | 丙 | `.scratch/m3/issues/` | — | 未開工。之後 |
| M4 | 丁 | `.scratch/m4/issues/` | — | 不做 |
"""

DONE_TICKET = """\
# 01 — 做事

**Status:** done

## 驗收

- [x] 好了

## Comments

code-review 留了一條沒處理的發現。
Session 紀錄：2026-11-14 做完了。
決定：用 X 不用 Y（Agent 定）
變更：Added｜搜尋｜可以搜作品。
"""


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class TestRoadmapStates:
    def test_a_row_with_an_unknown_state_is_caught(self) -> None:
        assert roadmap_problems(ROADMAP_TEXT.replace("未開工。之後", "做到一半")) != []

    def test_a_second_active_milestone_is_caught(self) -> None:
        assert roadmap_problems(ROADMAP_TEXT.replace("未開工。之後", "進行中")) != []

    def test_rewording_notes_and_extra_sections_are_not_caught(self) -> None:
        text = ROADMAP_TEXT.replace("進行中，已拆 2 張票", "進行中").replace(
            "# Roadmap", "# 路線圖"
        )
        text = (
            text.replace("## 里程碑", "### 里程碑\n\n說明文字。")
            + "\n## M3 丙\n\n進行中 的字樣。\n"
        )
        assert roadmap_problems(text) == []


class TestOrdering:
    def check(self, tmp_path: Path, state: str, status: str = "ready-for-agent") -> list[str]:
        write(tmp_path, "m3/issues/01-x.md", f"# 01 — x\n\nStatus: {status}\n\n## 驗收\n")
        return ordering_problems(tmp_path, ROADMAP_TEXT.replace("未開工。之後", state))

    def test_open_tickets_without_an_order_are_caught(self, tmp_path: Path) -> None:
        assert self.check(tmp_path, "未開工。之後") != []

    def test_waiting_for_an_unknown_row_or_itself_is_caught(self, tmp_path: Path) -> None:
        assert self.check(tmp_path, "未開工，排在 M9 之後") != []
        assert self.check(tmp_path, "未開工，排在 M3 之後") != []

    def test_a_named_order_passes_whatever_the_wording(self, tmp_path: Path) -> None:
        assert self.check(tmp_path, "未開工，排在 M2 之後") == []
        assert self.check(tmp_path, "未開工。票已拆好；排在 `M2` 之後跑") == []

    def test_finished_or_missing_tickets_need_no_order(self, tmp_path: Path) -> None:
        assert self.check(tmp_path, "未開工。之後", status="done") == []
        assert ordering_problems(tmp_path, ROADMAP_TEXT) == []


class TestDoneTickets:
    def check(self, tmp_path: Path, ticket: str, directory: str = "m2") -> list[str]:
        write(tmp_path, f"{directory}/issues/01-x.md", ticket)
        return ticket_problems(tmp_path, ROADMAP_TEXT)

    def test_a_complete_done_ticket_passes(self, tmp_path: Path) -> None:
        assert self.check(tmp_path, DONE_TICKET) == []

    @pytest.mark.parametrize(
        "old, new",
        [
            ("Session 紀錄：2026-11-14 做完了。", "Session 紀錄：做完了。"),
            ("Session 紀錄：2026-11-14 做完了。", ""),
            ("決定：用 X 不用 Y（Agent 定）", "決定：用 X 不用 Y"),
            ("決定：用 X 不用 Y（Agent 定）", "決定：用 X（Agent 定）（使用者定）"),
            ("決定：用 X 不用 Y（Agent 定）", "決定：" + "字" * 160 + "（Agent 定）"),
            ("變更：Added｜搜尋｜可以搜作品。", "變更：新增了搜尋"),
            ("變更：Added｜搜尋｜可以搜作品。", "變更：Fix｜搜尋｜一句"),
            ("變更：Added｜搜尋｜可以搜作品。", ""),
        ],
    )
    def test_a_violation_is_caught(self, tmp_path: Path, old: str, new: str) -> None:
        assert self.check(tmp_path, DONE_TICKET.replace(old, new)) != []

    def test_the_limit_is_160_characters_of_the_whole_line(self, tmp_path: Path) -> None:
        line = "決定：" + "字" * (MAX_NOTE - len("決定：（Agent 定）")) + "（Agent 定）"
        assert len(line) == MAX_NOTE
        assert (
            self.check(tmp_path, DONE_TICKET.replace("決定：用 X 不用 Y（Agent 定）", line)) == []
        )

    @pytest.mark.parametrize(
        "edit",
        [
            lambda t: t.replace("做完了", "改寫過的一句話"),
            lambda t: t + "\n隨手寫的一段說明，沒有任何標記。\n\n### 備註\n\n更多字。\n",
            lambda t: t.replace("**Status:** done", "Status: done"),
            lambda t: t.replace("變更：Added｜搜尋｜可以搜作品。", "變更：無"),
            lambda t: t.replace("好了", "別的說法").replace("[x]", "[X]"),
            lambda t: "決定：Comments 之前的行不算（沒標決定者）\n" + t,
        ],
    )
    def test_unrelated_changes_are_not_caught(
        self, tmp_path: Path, edit: Callable[[str], str]
    ) -> None:
        assert self.check(tmp_path, edit(DONE_TICKET)) == []

    def test_list_and_indented_notes_are_read_like_ticket_notes_does(self, tmp_path: Path) -> None:
        listed = (
            DONE_TICKET.replace("Session 紀錄", "- Session 紀錄")
            .replace("決定：用 X", "  - 決定：用 X")
            .replace("變更：Added", "* 變更：Added")
        )
        assert self.check(tmp_path, listed) == []

    def test_a_listed_decision_without_a_decider_is_caught(self, tmp_path: Path) -> None:
        listed = DONE_TICKET.replace("決定：用 X 不用 Y（Agent 定）", "- 決定：用 X 不用 Y")
        assert any("決定者" in p for p in self.check(tmp_path, listed))
        too_long = DONE_TICKET.replace(
            "決定：用 X 不用 Y（Agent 定）", "- 決定：" + "字" * 160 + "（Agent 定）"
        )
        assert any("上限" in p for p in self.check(tmp_path, too_long))

    def test_a_listed_decision_with_a_decider_is_accepted(self, tmp_path: Path) -> None:
        listed = DONE_TICKET.replace("決定：用 X 不用 Y（Agent 定）", "- 決定：用 X（使用者定）")
        assert self.check(tmp_path, listed) == []

    def test_an_unanswered_question_on_a_done_ticket_is_caught(self, tmp_path: Path) -> None:
        waiting = DONE_TICKET + "等使用者：門檻要多少\n"
        assert any("等使用者" in p for p in self.check(tmp_path, waiting))

    def test_an_answered_question_on_a_done_ticket_passes(self, tmp_path: Path) -> None:
        answered = DONE_TICKET + "- 等使用者：門檻要多少\n  - 決定：門檻 5%（使用者定）\n"
        assert self.check(tmp_path, answered) == []

    def test_a_ticket_that_is_not_done_needs_no_notes(self, tmp_path: Path) -> None:
        ticket = DONE_TICKET.split("## Comments")[0].replace("done", "ready-for-agent")
        assert self.check(tmp_path, ticket) == []

    def test_a_done_ticket_outside_the_active_milestone_needs_no_notes(
        self, tmp_path: Path
    ) -> None:
        ticket = DONE_TICKET.split("## Comments")[0]
        assert self.check(tmp_path, ticket, directory="m1") == []


class TestTicketStatusAndCriteria:
    def check(self, tmp_path: Path, ticket: str, directory: str = "m3") -> list[str]:
        write(tmp_path, f"{directory}/issues/01-x.md", ticket)
        return ticket_problems(tmp_path, ROADMAP_TEXT)

    TICKET = "# 01 — x\n\n**Status:** ready-for-agent\n\n## 驗收\n\n- [ ] 條件\n"

    def test_a_ticket_without_a_status_line_is_caught(self, tmp_path: Path) -> None:
        assert any("Status" in p for p in self.check(tmp_path, "# 01\n\n## 驗收\n\n- [ ] a\n"))

    def test_a_status_line_after_the_first_section_is_caught(self, tmp_path: Path) -> None:
        late = "# 01\n\n## 驗收\n\n- [ ] a\n\n**Status:** done\n"
        assert any("Status" in p for p in self.check(tmp_path, late))

    @pytest.mark.parametrize("status", ["Status: ready-for-agent", "**Status:** needs-info"])
    def test_either_status_style_is_accepted(self, tmp_path: Path, status: str) -> None:
        assert self.check(tmp_path, f"# 01\n\n{status}\n\n## 驗收\n\n- [x] a\n") == []

    @pytest.mark.parametrize("body", ["", "一般文字，沒有勾選框。\n", "- 條件但不是勾選框\n"])
    def test_an_unfinished_milestone_ticket_without_a_checkbox_is_caught(
        self, tmp_path: Path, body: str
    ) -> None:
        ticket = f"# 01\n\n**Status:** ready-for-agent\n\n## 驗收\n\n{body}"
        assert any("勾選框" in p for p in self.check(tmp_path, ticket))

    def test_a_ticket_without_the_section_is_caught(self, tmp_path: Path) -> None:
        assert any("勾選框" in p for p in self.check(tmp_path, "# 01\n\n**Status:** x\n"))

    def test_a_checkbox_outside_the_section_does_not_count(self, tmp_path: Path) -> None:
        ticket = "# 01\n\n**Status:** x\n\n## 做什麼\n\n- [ ] 這不是驗收\n\n## 驗收\n\n無\n"
        assert any("勾選框" in p for p in self.check(tmp_path, ticket))

    def test_unrelated_extra_content_is_not_caught(self, tmp_path: Path) -> None:
        ticket = (
            self.TICKET.replace("- [ ] 條件", "- [x] 別的措辭\n* [X] 另一個") + "\n## 別的\n\n字\n"
        )
        assert self.check(tmp_path, ticket) == []

    def test_closed_milestones_need_no_checkbox(self, tmp_path: Path) -> None:
        for directory in ("m1", "m4"):
            assert self.check(tmp_path, "# 01\n\n**Status:** done\n", directory) == []

    def test_directories_missing_from_the_roadmap_need_no_checkbox(self, tmp_path: Path) -> None:
        assert self.check(tmp_path, "# 01\n\n**Status:** done\n", "someday") == []


class TestArchives:
    GOOD = (
        "# m\n\n## 閱讀指引\n\n字\n\n## Session 紀錄\n\n| a |\n\n## 決定\n\n"
        "- 2026-11-14 M6（使用者定）：選了 X。\n\n## 使用者試\n\n使用者親手試過。\n"
    )
    OLD = "# m\n\n## Session 紀錄\n\n| a |\n\n## 偏差與決定\n\n隨便寫。\n"

    def test_good_and_old_style_archives_pass(self) -> None:
        assert archive_problems("m.md", self.GOOD) == []
        assert archive_problems("m.md", self.OLD) == []

    @pytest.mark.parametrize(
        "old, new",
        [
            ("## Session 紀錄", "## 紀錄"),
            ("## 決定", "## 別的"),
            ("- 2026-11-14 M6（使用者定）：選了 X。", "選了 X（使用者定）"),
            ("- 2026-11-14 M6（使用者定）：選了 X。", "- 2026-11-14 M6：選了 X。"),
            ("- 2026-11-14 M6（使用者定）：選了 X。", "- 2026-11-14 M6（使用者定）（Agent 定）：X"),
            ("- 2026-11-14 M6（使用者定）：選了 X。", "- 2026-11-14 M6（使用者定）：" + "字" * 200),
            ("使用者親手試過。", ""),
            ("## 使用者試", "## 試用"),
        ],
    )
    def test_a_violation_is_caught(self, old: str, new: str) -> None:
        assert archive_problems("m.md", self.GOOD.replace(old, new)) != []

    def test_the_old_name_needs_no_user_trial(self) -> None:
        assert archive_problems("m.md", self.OLD + "\n## 使用者試\n") == []

    def test_unrelated_changes_are_not_caught(self) -> None:
        text = self.GOOD.replace("### ", "## ").replace("## 閱讀指引", "### 閱讀指引")
        text = text.replace("選了 X。", "改寫過的決定，換了說法。") + "\n## 附錄\n\n多的一段。\n"
        assert archive_problems("m.md", text) == []
        assert archive_problems("m.md", self.OLD + "\n## 別的\n\n字\n") == []


class TestChangelog:
    GOOD = (
        "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- **搜尋**：可以搜作品，\n"
        "  續行縮排。\n\n## [0.5.1] - 2026-11-08\n\n### Fixed\n\n- 舊格式的條目，不查。\n"
    )

    def test_a_good_changelog_passes(self) -> None:
        assert changelog_problems(self.GOOD) == []

    @pytest.mark.parametrize(
        "old, new",
        [
            ("## [Unreleased]", "## 未發版"),
            ("## [0.5.1] - 2026-11-08", "## 0.5.1"),
            ("## [0.5.1] - 2026-11-08", "## [0.5.1] - 11/08"),
            ("### Fixed", "### Bugfix"),
            ("### Added", "### added"),
            ("- **搜尋**：可以搜作品，", "- 可以搜作品，"),
            ("- **搜尋**：可以搜作品，", "- **搜尋** 可以搜作品，"),
        ],
    )
    def test_a_violation_is_caught(self, old: str, new: str) -> None:
        assert changelog_problems(self.GOOD.replace(old, new)) != []

    def test_an_entry_outside_a_category_is_caught(self) -> None:
        text = self.GOOD.replace("### Added\n\n", "- **功能**：沒分類。\n\n### Added\n\n")
        assert changelog_problems(text) != []

    def test_unrelated_changes_are_not_caught(self) -> None:
        text = (
            self.GOOD.replace("## [0.5.1]", "## [0.5.1]")
            + "\n\n舊的說明文字。\n- 舊版的條目隨便寫。\n"
        )
        text = text.replace("可以搜作品", "換了說法").replace("# Changelog", "# 變更紀錄\n\n前言。")
        text = text.replace("### Added", "### Added\n\n```\n## 程式碼區塊裡的標題\n```")
        assert changelog_problems(text) == []


GATES_TEXT = (
    "# 開發\n\n## 閘門\n\n說明。\n\n| 閘門 | 指令或設定檔 | 擋什麼 |\n| --- | --- | --- |\n"
    + "".join(f"| {gate} | `make {index}` | 某事 |\n" for index, gate in enumerate(GATES))
)


class TestGates:
    def test_a_complete_table_passes(self) -> None:
        assert gates_problems(GATES_TEXT, any_done=True) == []

    @pytest.mark.parametrize(
        "old, new",
        [
            ("## 閘門", "### 閘門"),
            ("| 密鑰掃描 | `make 5` | 某事 |\n", ""),
            ("| 指令或設定檔 |", "| 指令 |"),
            ("`make 6`", "之後再說"),
        ],
    )
    def test_a_violation_is_caught(self, old: str, new: str) -> None:
        assert gates_problems(GATES_TEXT.replace(old, new), any_done=True) != []

    def test_undecided_rows_pass_until_a_ticket_is_done(self) -> None:
        assert gates_problems(GATES_TEXT.replace("`make 6`", "待定"), any_done=False) == []

    def test_not_applicable_with_a_reason_passes(self) -> None:
        text = GATES_TEXT.replace("`make 7`", "不適用：沒有第三方依賴")
        assert gates_problems(text, any_done=True) == []
