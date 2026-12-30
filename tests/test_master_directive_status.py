from __future__ import annotations

from tools import generate_master_directive_status as directive


def test_checkout_location_does_not_hide_tracked_files(tmp_path, monkeypatch):
    # A checkout under a directory named ``tmp`` or ``dist`` once excluded every file.
    root = tmp_path / "tmp" / "dist" / "repo"
    (root / "docs").mkdir(parents=True)
    (root / "node_modules").mkdir()
    guide = root / "docs" / "guide.md"
    guide.write_text("# Guide\n", encoding="utf-8")
    script = root / "tool.py"
    script.write_text("pass\n", encoding="utf-8")
    vendored = root / "node_modules" / "vendored.py"
    vendored.write_text("pass\n", encoding="utf-8")
    files = [guide, script, vendored]
    monkeypatch.setattr(directive, "ROOT", root)
    monkeypatch.setattr(
        directive,
        "tracked_files",
        lambda pattern=None: [f for f in files if pattern is None or f.match(pattern)],
    )
    inventory = directive.repository_inventory()
    assert inventory["files_scanned"] == 2
    assert inventory["python_files"] == 1
    assert "docs/guide.md" in str(directive.markdown_plan())
