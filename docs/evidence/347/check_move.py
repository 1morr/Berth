"""比對改名之後、搬移之後的 `rss.py`：每一個頂層定義要逐字相同，只列出不同的行（票 347）。

用法（在 repo 根目錄）：`uv run python docs/evidence/347/check_move.py <改名的 commit>`
"""

import ast
import difflib
import subprocess
import sys
from pathlib import Path


def pieces(source: str) -> dict[str, str]:
    """頂層的函式、類別與常數 → 原始碼（含裝飾器）。"""
    lines = source.splitlines()
    found = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            name, first = node.name, min([node.lineno, *(d.lineno for d in node.decorator_list)])
        elif isinstance(node, ast.Assign | ast.AnnAssign):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            name, first = ast.unparse(target), node.lineno
        else:
            continue
        found[name] = "\n".join(lines[first - 1 : node.end_lineno])
    return found


old = pieces(
    subprocess.check_output(["git", "show", f"{sys.argv[1]}:berth/services/rss.py"], text=True)
)
rss = pieces(Path("berth/services/rss.py").read_text(encoding="utf-8"))
moved = pieces(Path("berth/services/subscriptions.py").read_text(encoding="utf-8"))
now = rss | moved
print(f"before {len(old)} definitions; now rss {len(rss)} + subscriptions {len(moved)}")
print("in both files:", sorted((rss.keys() & moved.keys()) - {"COMMAND_GROUP"}))
print("missing:", sorted(old.keys() - now.keys()), "new:", sorted(now.keys() - old.keys()))
for name in old:
    if name in now and old[name] != now[name]:
        print(f"--- {name}")
        diff = list(difflib.unified_diff(old[name].splitlines(), now[name].splitlines(), n=0))
        print("\n".join(diff[2:]))
