"""Every division works: manifest, division smoke through the shared runtime, auditor state, prospectus + Run job."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import generate_bot_manifests as gen

from buddy.fleet_runtime import FleetExecutor
from buddy.fleet_runtime.__main__ import run_divisions
from buddy.fleet_runtime.contract import load_manifests
from buddy.fleet_runtime.customize import (
    PatchError,
    effective_customization,
    validate_division_patch,
)
from buddy.fleet_runtime.divisions import build_division_manifests, division_smoke

DIVISIONS = {
    d["name"]: d
    for d in json.loads(
        (ROOT / "config/bots/division-manifests.generated.json").read_text()
    )["divisions"]
}
APP_DIVISIONS = sorted(
    {
        json.loads(p.read_text())["division"]
        for p in (ROOT / "App_bots").glob("*.json")
        if json.loads(p.read_text()).get("bots")
    }
)
RUNTIME_DIVISIONS = sorted(DIVISIONS)


def test_every_source_division_is_reconciled_to_56_business_divisions_and_shared_workforce():
    assert len(APP_DIVISIONS) == 56
    assert len(RUNTIME_DIVISIONS) == 57
    assert "GrokTeammates" in DIVISIONS and "UNASSIGNED" not in DIVISIONS
    crosswalk = json.loads(
        (ROOT / "config/generated/masterbot-45-domain-crosswalk.json").read_text()
    )
    canonical = {row["domain_name"] for row in crosswalk["domains"]}
    assert canonical <= set(RUNTIME_DIVISIONS)
    for name in APP_DIVISIONS:
        d = DIVISIONS[name]
        assert d["bots"] > 0 and d["smoke_bots"], name
        assert d["triggerable"] is True, name
    charters = json.loads(
        (ROOT / "config/supplemental-portfolio-capability-charters.json").read_text()
    )
    for portfolio in charters["portfolios"]:
        name = portfolio["portfolio"]
        owner = portfolio["owner"]
        assert f"App_bots/{name}.json" in DIVISIONS[name]["sources"]
        if portfolio.get("classification") == "supplemental_domain_profile":
            assert DIVISIONS[name]["primary_domain_owner"] is None
            assert DIVISIONS[name]["proposed_domain_owner"] == owner
            assert DIVISIONS[name]["primary_masterbot_id"] is None
        else:
            assert DIVISIONS[name]["primary_domain_owner"] == owner
            assert DIVISIONS[name]["primary_masterbot_id"] is not None
    assert len(DIVISIONS["GrokTeammates"]["owner_routes"]) > 1


def test_division_manifests_are_generated_not_hand_edited():

    # Use a fresh source build; load_manifests() is cached and may predate a generator refresh in another test.
    text = gen.render_divisions(gen.build())
    assert (ROOT / "config/bots/division-manifests.generated.json").read_text() == text


@pytest.mark.parametrize("name", RUNTIME_DIVISIONS)
def test_division_smoke_runs_its_own_bots_end_to_end_offline(name):
    executor = FleetExecutor(env={}, customizations={})
    result = division_smoke(executor, DIVISIONS[name])
    assert result["ran"] >= 1 and result["passed"], result
    for r in result["results"]:
        assert executor.bots[r["bot"]]["division"] == name


def test_smoke_bot_selection_is_one_per_engine_preferring_runnable():
    collection = load_manifests()
    by_slug = {b["slug"]: b for b in collection["bots"]}
    for d in build_division_manifests(collection)["divisions"]:
        engines = [by_slug[s]["engine"] for s in d["smoke_bots"]]
        assert len(engines) == len(set(engines))
        for slug in d["smoke_bots"]:
            same = [
                b
                for b in collection["bots"]
                if b["division"] == d["name"] and b["engine"] == by_slug[slug]["engine"]
            ]
            if any(b["run"] == "allowed" for b in same):
                assert by_slug[slug]["run"] == "allowed"


def test_division_smoke_fails_when_a_smoke_bot_is_miswired():
    executor = FleetExecutor(env={}, customizations={})
    d = DIVISIONS["DreamContent"]
    slug = d["smoke_bots"][0]
    broken = dict(executor.manifest(slug))
    broken["capabilities"] = ["Zebra quilting", "Lunar pottery"]
    executor._expanded[slug] = broken
    assert division_smoke(executor, d)["passed"] is False


def test_division_smoke_never_ignores_unmapped_or_missing_selected_rows():
    executor = FleetExecutor(env={}, customizations={})
    division = dict(DIVISIONS["DreamContent"])
    slug = division["smoke_bots"][0]
    executor.bots["unmapped-fixture"] = {"engine": "unmapped"}
    division["smoke_bots"] = [slug, "unmapped-fixture", "missing-fixture"]
    report = division_smoke(executor, division)
    assert report["ran"] == 1
    assert report["passed"] is False
    assert [row.get("status") for row in report["results"][1:]] == [
        "unmapped",
        "missing",
    ]
    assert all(row["passed"] is False for row in report["results"][1:])


def test_auditor_reports_a_state_for_every_division():
    status = json.loads((ROOT / "website/data/fleet-runtime-status.json").read_text())
    states = {d["name"]: d for d in status["divisions"]}
    assert set(states) == set(DIVISIONS)
    for name in APP_DIVISIONS:
        # A generic division smoke proves implementation wiring, not hand-written task evidence.
        # Only evidence-qualified divisions may be TESTED; others correctly remain IMPLEMENTED.
        assert (
            states[name]["state"] in {"IMPLEMENTED", "TESTED"}
            and states[name]["smoke_passed"]
        ), name
    assert "UNASSIGNED" not in states
    assert "GrokTeammates" in states
    assert sum(status["summary"]["divisions_by_state"].values()) == len(DIVISIONS)


def test_every_division_has_a_complete_prospectus_card_and_run_job():
    import build_actions_prospectus as bap

    cards = json.loads((ROOT / "website/data/run-prospectus.json").read_text())
    by_id = {c["id"]: c for c in cards["divisions"]}
    for name in DIVISIONS:
        assert bap.card_problems(by_id["division:" + name]) == [], name
    for name in RUNTIME_DIVISIONS:
        assert (
            by_id["division:" + name]["trigger"]["command"]
            == f"/buddy run fleet_division_run division={name}"
        )
    assert "division:UNASSIGNED" not in by_id
    registry = json.loads(
        (ROOT / "config/buddy/run-with-buddy.generated.json").read_text()
    )
    job = next(j for j in registry["jobs"] if j["id"] == "fleet_division_run")
    assert job["workflow"] == "fleet-bot-run.yml" and job["risk_tier"] == "read_only"
    bots = json.loads((ROOT / "website/data/run-prospectus-bots.json").read_text())
    broken = json.loads(json.dumps(cards))
    dropped = broken["divisions"].pop(0)["id"].split(":", 1)[1]
    assert f"division {dropped}: no prospectus card" in bap.check_buttons(
        broken, registry, bots
    )


def test_division_customization_validation_and_precedence():
    assert validate_division_patch(
        "DreamContent", {"model": "dreamco/fast", "enabled": False}
    )
    for bad, msg in [
        ({"run_policy": "allowed"}, "protected"),
        ({"display_name": "Renamed"}, "not an editable division field"),
        ({"secret_token": "x"}, "protected"),
        ({"model": "gpt-4"}, "allowlist"),
    ]:
        with pytest.raises(PatchError) as info:
            validate_division_patch("DreamContent", bad)
        assert msg in str(info.value), (bad, str(info.value))
    with pytest.raises(PatchError):
        validate_division_patch("UNASSIGNED", {"enabled": False})
    merged = effective_customization(
        {
            "division:DreamContent": {"enabled": False, "model": "dreamco/fast"},
            "x-bot": {"enabled": True},
        },
        "x-bot",
        "DreamContent",
    )
    assert merged == {"enabled": True, "model": "dreamco/fast"}


def test_division_disable_reaches_runtime_but_never_money_bots():
    collection = load_manifests()
    slug = DIVISIONS["DreamContent"]["smoke_bots"][0]
    ex = FleetExecutor(
        env={}, customizations={"division:DreamContent": {"enabled": False}}
    )
    assert ex.manifest(slug).get("enabled") is False
    money = next(b for b in collection["bots"] if b["run"] == "blocked_money")
    ex2 = FleetExecutor(
        env={}, customizations={"division:" + money["division"]: {"enabled": False}}
    )
    assert ex2.manifest(money["slug"]).get("enabled") is not False


def test_division_job_refuses_unassigned_and_disabled_and_runs_otherwise(
    tmp_path, capsys
):
    ns = lambda name, out=None: argparse.Namespace(
        cmd="division-job", name=name, out=out
    )
    assert (
        run_divisions(FleetExecutor(env={}, customizations={}), ns("UNASSIGNED")) == 2
    )
    assert (
        run_divisions(
            FleetExecutor(
                env={}, customizations={"division:DreamContent": {"enabled": False}}
            ),
            ns("DreamContent"),
        )
        == 3
    )
    assert (
        run_divisions(FleetExecutor(env={}, customizations={}), ns("NoSuchDivision"))
        == 2
    )
    out = tmp_path / "d.json"
    assert (
        run_divisions(
            FleetExecutor(env={}, customizations={}), ns("DreamData", str(out))
        )
        == 0
    )
    record = json.loads(out.read_text())
    assert (
        record["status"] == "passed" and record["live_external_action_taken"] is False
    )
    assert record["smoke"]["ran"] >= 1
