"""Existence evidence for documents whose implementation has no focused
behaviour test yet. Proves presence, not behaviour."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "config/generated/markdown-implementation-gap-audit.json"


def test_documented_implementation_paths_exist():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    missing = []
    for doc in data["documents"]:
        for path in doc.get("implementation_paths", []):
            if not (ROOT / path).is_file():
                missing.append(f"{doc['path']} -> {path}")
    assert not missing, "Documented implementation paths missing:\n" + "\n".join(missing[:50])
