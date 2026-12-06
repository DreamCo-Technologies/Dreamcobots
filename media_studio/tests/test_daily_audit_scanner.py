from __future__ import annotations

import scripts.buddy_daily_audit as audit


def _scan(tmp_path, monkeypatch, source):
    monkeypatch.setattr(audit, "REPO_ROOT", tmp_path)
    root = tmp_path / "media_studio"
    root.mkdir()
    (root / "sample.py").write_text(source, encoding="utf-8")
    return audit.scan_for_placeholders(root)


def test_protocol_ellipsis_is_an_interface_not_an_unimplemented_function(tmp_path, monkeypatch):
    source = """
from typing import Protocol as Contract
import typing as t

class Renderer(Contract):
    def render(self, request: dict) -> bytes: ...

class QualifiedRenderer(t.Protocol):
    def render(self, request: dict) -> bytes: ...
"""
    assert _scan(tmp_path, monkeypatch, source) == []


def test_concrete_empty_function_is_still_reported(tmp_path, monkeypatch):
    source = """
class ConcreteRenderer:
    def render(self, request: dict) -> bytes:
        ...
"""
    violations = _scan(tmp_path, monkeypatch, source)
    assert len(violations) == 1
    assert violations[0]["rule"] == "empty_function_body"
    assert violations[0]["function"] == "render"


def test_explicit_not_implemented_raise_is_still_reported(tmp_path, monkeypatch):
    source = """
class ConcreteRenderer:
    def render(self, request: dict) -> bytes:
        raise NotImplementedError
"""
    violations = _scan(tmp_path, monkeypatch, source)
    assert len(violations) == 1
    assert violations[0]["rule"] == "not_implemented_raise"
