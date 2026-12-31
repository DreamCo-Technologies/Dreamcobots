import sys
from types import SimpleNamespace

import pytest

from reverse_engineer.parsers.treesitter import parse_tree_sitter
from reverse_engineer.policy_gate import PolicyGate
from reverse_engineer.service import analyze
from reverse_engineer.spec_builder.builder import build_blueprint


def test_tree_sitter_error_never_returns_partial_structure(monkeypatch):
    pytest.importorskip("tree_sitter_language_pack")
    # Exercise only the rejection branch; native grammar acceptance is covered separately.
    parser = SimpleNamespace(
        parse=lambda _: SimpleNamespace(root_node=SimpleNamespace(has_error=True))
    )
    monkeypatch.setitem(
        sys.modules,
        "tree_sitter_language_pack",
        SimpleNamespace(get_parser=lambda _: parser),
    )
    with pytest.raises(ValueError, match="refusing partial extraction"):
        parse_tree_sitter("invalid", "cpp")


def test_service_refuses_access_before_parser():
    with pytest.raises(PermissionError):
        analyze("no.py", "invalid Python", {}, "Not authorized")
    assert not PolicyGate.verify_equivalence([1], []).allowed


def test_builder_keeps_api_contract_as_review_required():
    blueprint = build_blueprint(
        {
            "artifact_type": "api",
            "facts": {
                "endpoints": [
                    {"path": "/items", "method": "GET", "response_codes": ["200"]}
                ]
            },
        },
        "Inventory",
    )
    assert blueprint["clean_room_constraints"]["owner_review_required"]
    assert blueprint["business_rules"][0]["verification"] == "contract_fixture_required"
