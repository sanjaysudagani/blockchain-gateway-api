from __future__ import annotations

import json
from pathlib import Path


def append_jsonl(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload) + "\n")


def read_recent_jsonl(path: Path, limit: int = 20) -> list[dict[str, object]]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()[-limit:]
    rows = [json.loads(line) for line in lines if line.strip()]
    rows.reverse()
    return rows
