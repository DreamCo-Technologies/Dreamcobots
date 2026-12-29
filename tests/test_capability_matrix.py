from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "stages" / "02_curriculum" / "capability_matrix.py"
SPEC = importlib.util.spec_from_file_location("capability_matrix", SOURCE)
matrix = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(matrix)


def test_default_matrix_is_valid():
    assert matrix.validate_capability_matrix(matrix.default_capability_matrix()) == []


@pytest.mark.parametrize("executor", ["ai_buddy", "robots"])
def test_machines_cannot_own_human_judgment(executor):
    value = matrix.default_capability_matrix()
    index = next(i for i, layer in enumerate(value["layers"]) if layer["task_layer"] == "judgment_empathy")
    value["layers"][index]["primary_executor"] = executor
    errors = matrix.validate_capability_matrix(value)
    assert f"invalid:capability_matrix.layers[{index}].primary_executor" in errors


def test_unknown_layer_reports_errors_instead_of_crashing():
    value = matrix.default_capability_matrix()
    value["layers"][0]["task_layer"] = "unknown"
    assert "capability_matrix_missing_required_layer" in matrix.validate_capability_matrix(value)
