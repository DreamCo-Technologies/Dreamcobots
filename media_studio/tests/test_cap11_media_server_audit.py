from __future__ import annotations

import ast
import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
AUDIT_SCRIPT = ROOT / "scripts" / "cap11_media_server_audit.py"
SPEC = importlib.util.spec_from_file_location("cap11_media_server_audit", AUDIT_SCRIPT)
AUDIT = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(AUDIT)


def test_cap11_media_audit_detects_empty_function_bodies():
    node = ast.parse("def empty():\n    pass\n").body[0]
    assert AUDIT._is_empty_stub(node) is True


def test_cap11_media_audit_allows_nonempty_function_bodies():
    node = ast.parse("def implemented():\n    return True\n").body[0]
    assert AUDIT._is_empty_stub(node) is False


def test_cap11_media_audit_detects_docstring_then_ellipsis():
    node = ast.parse('def placeholder():\n    """not implemented"""\n    ...\n').body[0]
    assert AUDIT._is_empty_stub(node) is True
