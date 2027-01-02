"""Executable contract for original, deterministic in-game NPC behavior."""

import json

import pytest

from divisions.gaming_studio.npc_personality import (
    ACTIONS,
    DEFAULT_TRAITS,
    MAX_MEMORY,
    MAX_NPCS,
    TRAIT_CATALOG,
    NPCSimulation,
    trait_catalog,
)


def fresh_world(a=None, b=None):
    world = NPCSimulation()
    world.create_npc("learner", "Mira", a)
    world.create_npc("peer", "Pax", b)
    return world


def test_player_traits_change_routine_choices_observably():
    quiet = {key: 0 for key in TRAIT_CATALOG}
    studious = {**quiet, "conscientiousness": 100, "curiosity": 100}
    social = {**quiet, "sociability": 100}
    ambitious = {**quiet, "ambition": 100, "conscientiousness": 70}
    exploratory = {**quiet, "openness": 100, "curiosity": 100}
    helpful = {**quiet, "cooperativeness": 100, "patience": 70}
    reflective = {**quiet, "patience": 100, "resilience": 50}

    for settings, expected in (
        (studious, "study"),
        (social, "socialize"),
        (ambitious, "work"),
        (exploratory, "explore"),
        (helpful, "help"),
        (reflective, "reflect"),
    ):
        world = fresh_world(settings)
        step = world.tick("learner", {"peer_id": "peer"})
        assert step["selected_action"] == expected, step
        assert step["candidate_scores"][expected] == max(
            step["candidate_scores"].values()
        )
        assert step["needs_after"] != step["needs_before"]
        assert step["npc"]["memory"][-1]["action"] == expected
        assert step["learning"] is False


def test_update_traits_preserves_state_and_changes_next_decision():
    world = fresh_world({**dict.fromkeys(TRAIT_CATALOG, 0), "openness": 100})
    first = world.tick("learner", {"peer_id": "peer"})
    assert first["selected_action"] == "explore"
    before = world.snapshot("learner")
    edited = world.update_traits("learner", {"openness": 0, "sociability": 100})
    assert edited["traits"]["sociability"] == 100
    assert edited["traits"]["curiosity"] == 0
    assert edited["needs"] == before["needs"]
    assert edited["practice_points"] == before["practice_points"]
    assert edited["memory"][-1]["changed_traits"] == ["openness", "sociability"]
    after = world.tick("learner", {"peer_id": "peer"})
    assert after["selected_action"] == "socialize"
    assert after["social_event"]["trust_after"]["actor_toward_target"] > 50


def test_repeated_social_events_have_bounded_consequences():
    world = fresh_world({"cooperativeness": 100}, {"sociability": 100})
    one = world.interact("learner", "peer", "help")
    assert one["trust_after"]["actor_toward_target"] > 50
    assert one["trust_after"]["target_toward_actor"] > 50
    assert one["actor"]["memory"][-1]["peer_id"] == "peer"
    assert one["target"]["memory"][-1]["peer_id"] == "learner"
    for _ in range(90):
        world.interact("learner", "peer", "encourage")
    assert world.snapshot("learner")["relationships"] == [
        {"peer_id": "peer", "trust": 100}
    ]
    assert len(world.snapshot("learner")["memory"]) == MAX_MEMORY
    for _ in range(90):
        world.interact("learner", "peer", "disagree")
    assert world.snapshot("learner")["relationships"][0]["trust"] == 0
    restored = world.interact("learner", "peer", "apologize")
    assert restored["trust_after"]["actor_toward_target"] > 0
    for npc in world.snapshot()["npcs"]:
        assert len(npc["memory"]) == MAX_MEMORY
        assert all(0 <= number <= 100 for number in npc["needs"].values())


def test_patient_resilient_npc_handles_disagreement_differently():
    patient = fresh_world(b={"patience": 100, "resilience": 100})
    impatient = fresh_world(b={"patience": 0, "resilience": 0})
    a = patient.interact("learner", "peer", "disagree")
    b = impatient.interact("learner", "peer", "disagree")
    assert a["target"]["needs"]["confidence"] > b["target"]["needs"]["confidence"]
    assert (
        a["trust_after"]["target_toward_actor"]
        > b["trust_after"]["target_toward_actor"]
    )


def test_food_rest_and_action_availability_have_real_simulation_effects():
    world = fresh_world({"ambition": 100, "conscientiousness": 100})
    steps = [world.tick("learner") for _ in range(20)]
    chosen = [step["selected_action"] for step in steps]
    assert "work" in chosen and "rest" in chosen and "eat" in chosen
    assert world.snapshot("learner")["completed_tasks"] > 0
    for step in steps:
        assert step["candidate_scores"][step["selected_action"]] == max(
            step["candidate_scores"].values()
        )
        assert all(0 <= value <= 100 for value in step["needs_after"].values())
        assert "socialize" not in step["candidate_scores"]  # no peer observed
    restricted = world.tick(
        "learner", {"allowed_actions": ["work"], "work_available": False}
    )
    assert restricted["selected_action"] == "wait"
    assert restricted["candidate_scores"] == {"wait": -50}
    assert world.tick("learner", {"allowed_actions": []})["selected_action"] == "wait"


def test_deterministic_replay_and_json_snapshots_do_not_leak_state():
    def replay():
        world = fresh_world({"ambition": 72}, {"patience": 91})
        for _ in range(50):
            world.tick("learner", {"peer_id": "peer"})
            world.tick("peer", {"peer_id": "learner"})
        world.interact("learner", "peer", "disagree")
        return world

    world = replay()
    original = world.snapshot()
    assert world.snapshot() == replay().snapshot()
    assert json.loads(json.dumps(original)) == original
    detached = world.snapshot()
    detached["npcs"][0]["traits"]["openness"] = 0
    detached["npcs"][0]["memory"][0]["action"] = "modified"
    detached["npcs"][0]["relationships"][0]["trust"] = -1
    assert world.snapshot() == original
    edited = world.update_traits("learner", {"openness": 61})
    edited["memory"][-1]["changed_traits"].append("fake")
    assert world.snapshot("learner")["memory"][-1]["changed_traits"] == ["openness"]


@pytest.mark.parametrize(
    "scores",
    [
        {"unknown": 50},
        {"patience": -1},
        {"openness": 101},
        {"sociability": True},
        {"ambition": 75.2},
        {"resilience": "100"},
        ["openness"],
    ],
)
def test_rejects_invalid_traits_without_mutation(scores):
    world = fresh_world()
    before = world.snapshot()
    with pytest.raises(ValueError):
        world.create_npc("bad", "Bad", scores)
    with pytest.raises(ValueError):
        world.update_traits("learner", scores)
    assert world.snapshot() == before


@pytest.mark.parametrize(
    "context",
    [
        {"unknown": True},
        {"work_available": 1},
        {"peer_id": "learner"},
        {"peer_id": "missing"},
        {"allowed_actions": "work"},
        {"allowed_actions": ["work", "work"]},
        {"allowed_actions": ["unknown"]},
        {"allowed_actions": [{"unsafe": True}]},
        {"social_available": "yes"},
    ],
)
def test_invalid_context_does_not_advance_simulation(context):
    world = fresh_world()
    before = world.snapshot()
    with pytest.raises(ValueError):
        world.tick("learner", context)
    assert world.snapshot() == before


def test_creation_budget_duplicate_ids_and_names():
    world = NPCSimulation(max_npcs=1)
    assert world.create_npc("npc", "Player")["traits"] == DEFAULT_TRAITS
    for npc_id, name in (
        ("npc", "Other"),
        ("other", "Other"),
        ("invalid/path", "Other"),
        ("", "Other"),
        ("other", "  "),
        ("other", "a\x00b"),
    ):
        with pytest.raises(ValueError):
            world.create_npc(npc_id, name)
    for limit in (0, MAX_NPCS + 1, True, 0.5):
        with pytest.raises(ValueError):
            NPCSimulation(limit)
    assert len(world.snapshot()["npcs"]) == 1
    with pytest.raises(ValueError):
        world.interact("npc", "npc", "chat")
    with pytest.raises(ValueError):
        world.update_traits("missing", {"ambition": 60})


def test_catalog_is_fresh_and_supports_ui_slider_generation():
    catalog = trait_catalog()
    assert {row["id"] for row in catalog["traits"]} == set(TRAIT_CATALOG)
    assert all(
        (row["min"], row["max"], row["default"]) == (0, 100, 50)
        for row in catalog["traits"]
    )
    assert catalog["actions"] == list(ACTIONS) and catalog["learning"] is False
    catalog["traits"][0]["default"] = 0
    assert trait_catalog()["traits"][0]["default"] == 50
