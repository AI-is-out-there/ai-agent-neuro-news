"""Track PMIDs already posted to avoid duplicates."""

from __future__ import annotations

import json
from pathlib import Path


def load_published(path: str) -> set[str]:
    file = Path(path)
    if not file.exists():
        return set()
    data = json.loads(file.read_text(encoding="utf-8"))
    return set(str(x) for x in data.get("pmids", []))


def save_published(path: str, pmids: set[str]) -> None:
    file = Path(path)
    file.write_text(
        json.dumps({"pmids": sorted(pmids)}, indent=2),
        encoding="utf-8",
    )
