import copy

import pytest

from divisions.gaming_studio.unified_game_ir import validate_game_ir


def sample():
    return {
        "entities": [{"id": "player", "position": [0, 1, 0], "estimated_bytes": 64}],
        "events": [{"target": "player"}],
        "budget": {"max_entities": 1, "max_estimated_bytes": 64},
    }


def test_valid_graph():
    assert validate_game_ir(sample()) == {"entities": 1, "estimated_bytes": 64}


@pytest.mark.parametrize("case", ["duplicate", "dangling", "memory", "negative", "nan"])
def test_invalid_graph(case):
    doc = sample()
    if case == "duplicate":
        doc["budget"]["max_entities"] = 2
        doc["entities"].append(copy.deepcopy(doc["entities"][0]))
    elif case == "dangling":
        doc["events"][0]["target"] = "missing"
    elif case == "memory":
        doc["budget"]["max_estimated_bytes"] = 63
    elif case == "negative":
        doc["entities"][0]["estimated_bytes"] = -1
    else:
        doc["entities"][0]["position"][0] = float("nan")
    with pytest.raises(ValueError):
        validate_game_ir(doc)
