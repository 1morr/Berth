"""`AGENTS.md` 每個 session 都整份讀，所以有大小上限：8,000 字（字元，Python `len`）。"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLAUDE_MD_LIMIT = 8_000


def test_claude_md_within_budget() -> None:
    size = len((ROOT / "AGENTS.md").read_text(encoding="utf-8"))
    assert size <= CLAUDE_MD_LIMIT, (
        f"AGENTS.md {size} 字，超過上限 {CLAUDE_MD_LIMIT} 字（多 {size - CLAUDE_MD_LIMIT}）："
        "先刪打開程式碼就查得到的段落，不要靠縮短措辭湊數"
    )
