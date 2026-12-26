"""印出命令登錄表與 OpenAPI，搬移前後各跑一次來比對（票 347）。

用法（在 repo 根目錄）：`uv run python docs/evidence/347/dump_contract.py <輸出目錄>`
"""

import json
import sys
from pathlib import Path

from berth.main import create_app
from berth.services.registry import commands


def dump(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
registry = {
    name: {
        "input": spec.input.model_json_schema(),
        "injected": spec.injected,
        "effect": spec.effect,
        "flags": sorted(spec.flags),
        "inverse": spec.inverse,
        "about": spec.about,
        "refusals": [kind.__name__ for kind in spec.refusals],
        "validate": spec.validate.__name__ if spec.validate else None,
        "audience": spec.audience,
        "needs_person": spec.needs_person,
        "result": getattr(spec.result, "__name__", None),
    }
    for name, spec in commands().items()
}
(out / "registry.json").write_text(dump(registry), encoding="utf-8")
(out / "openapi.json").write_text(dump(create_app().openapi()), encoding="utf-8")
print(len(registry), "commands")
