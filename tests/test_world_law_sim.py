import pytest

from divisions.gaming_studio.world_law_sim import (
    SCENARIOS,
    US_STATES,
    coverage,
    evaluate,
    scenario_catalog,
)


def test_jurisdiction_and_source_coverage_not_inflated():
    result = coverage()
    assert len(US_STATES) == 50
    assert len({s.topic for s in SCENARIOS}) == 20
    assert not result["all_laws_imported"]
    assert result["scenario_count"] == 21 and result["source_reference_count"] == 4
    wi = next(
        s
        for s in scenario_catalog("WI")["scenarios"]
        if s["id"] == "campus-intersection"
    )
    il = next(
        s
        for s in scenario_catalog("IL")["scenarios"]
        if s["id"] == "campus-intersection"
    )
    ca = next(
        s
        for s in scenario_catalog("CA")["scenarios"]
        if s["id"] == "campus-intersection"
    )
    assert wi["references"][0]["reference_id"] == "wi-stop"
    assert il["references"][0]["reference_id"] == "il-stop"
    assert ca["coverage"] == "fictional_game_rule_only"
    assert all(
        not s["references"] for s in scenario_catalog("DREAMCO-FICTIONAL")["scenarios"]
    )


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_every_game_law_has_observable_consequences(scenario):
    good = evaluate("WI", scenario.scenario_id, scenario.safe_choice)
    assert good["simulation_rule_satisfied"] and good["virtual_points"] == 10
    assert not good["real_legal_determination"] and not good["real_penalty_imposed"]
    for choice in scenario.choices:
        if choice != scenario.safe_choice:
            bad = evaluate("WI", scenario.scenario_id, choice)
            assert (
                not bad["simulation_rule_satisfied"]
                and bad["virtual_consequence"] == "pause_and_review"
            )


def test_invalid_inputs_are_rejected():
    with pytest.raises(ValueError):
        scenario_catalog("global")
    with pytest.raises(ValueError):
        evaluate("WI", "campus-intersection", "made-up")
