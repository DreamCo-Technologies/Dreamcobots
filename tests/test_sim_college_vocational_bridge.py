"""Actual local vocational reference, DreamSkill practice and asset delivery."""

import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from buddy_os.server.sim_college_api import create_app
from divisions.gaming_studio.asset_foundry import verified_pack
from divisions.gaming_studio.world_college_sim import ORIENTATION, ROLES
from scripts.import_onet_ooh_catalog import (
    Source,
    canonical,
    import_catalog,
    sha,
    verify_catalog,
)

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "test-only-" + "credential" * 4
BASE = "/api/v1/gametitan/college-world"


def source(tmp, kind, name, content):
    path = tmp / name
    path.write_text(content, encoding="utf-8")
    host = "www.bls.gov" if kind == "bls_ooh" else "www.onetcenter.org"
    return Source(
        kind, path, "31.0", f"https://{host}/reference", sha(path.read_bytes())
    )


@pytest.fixture
def sources(tmp_path):
    return [
        source(
            tmp_path,
            "occupations",
            "occupations.tsv",
            "O*NET-SOC Code\tTitle\tDescription\n49-3023.00\tAutomotive Service Technicians\tVirtual testing example.\n29-1141.00\tRegistered Nurses\tReference only.\n",
        ),
        source(
            tmp_path,
            "tasks",
            "tasks.csv",
            "O*NET-SOC Code,Task ID,Task\n49-3023.00,1,Inspect work area.\n",
        ),
        source(
            tmp_path,
            "legacy_tools",
            "Tools Used.txt",
            "O*NET-SOC Code\tExample\tCommodity Code\n49-3023.00\tChassis dynamometer\t123\n",
        ),
        source(
            tmp_path,
            "software_skills",
            "skills.json",
            json.dumps(
                [
                    {
                        "O*NET-SOC Code": "49-3023.00",
                        "Workplace Example": "Inventory software",
                        "Element ID": "1",
                    }
                ]
            ),
        ),
        source(
            tmp_path,
            "bls_ooh",
            "bls.csv",
            "soc_code,title,occupation_type\n49-3023,Automotive service technicians,line item\n49-0000,Major group,summary\n",
        ),
    ]


@pytest.fixture
def client(sources, tmp_path):
    catalog = import_catalog(sources)
    path = tmp_path / "catalog.json"
    path.write_bytes(canonical(catalog))
    with TestClient(
        create_app(path, TOKEN, tmp_path / "pack"),
        base_url="http://localhost",
        headers={"X-GameTitan-Token": TOKEN},
    ) as c:
        yield c


def test_mixed_reference_sources_and_fail_closed(sources):
    result = import_catalog(sources)
    verify_catalog(result)
    assert result["counts"]["onet_occupations"] == 2
    assert result["counts"]["bls_detailed_records"] == 1
    assert result["counts"]["bls_summary_rows_excluded"] == 1
    assert result["counts"]["distinct_tool_or_software_records"] == 2
    assert result["counts"]["occupations_with_existing_narrow_lab"] == 1
    assert result["occupations"]["49-3023.00"]["bls_soc_match"] == "49-3023"
    assert all(
        "not_independently_verified" in row["verification"] for row in result["sources"]
    )
    result["counts"]["onet_occupations"] = 1000
    with pytest.raises(ValueError, match="integrity"):
        verify_catalog(result)
    sources[0].path.write_text("wrong bytes")
    with pytest.raises(ValueError, match="SHA-256"):
        import_catalog(sources)
    with pytest.raises(ValueError, match="source set"):
        import_catalog([])


def test_boundaries(client):
    assert (
        client.get(BASE + "/curriculum", headers={"X-GameTitan-Token": ""}).status_code
        == 401
    )
    assert (
        client.get(
            BASE + "/curriculum", headers={"Origin": "https://untrusted.invalid"}
        ).status_code
        == 403
    )
    assert (
        client.get(
            BASE + "/curriculum", headers={"Host": "untrusted.invalid"}
        ).status_code
        == 400
    )
    assert client.get("/").status_code == 200
    assert client.get(BASE + "/occupations", params={"q": "automotive"}).json()[0][
        "lab_ids"
    ]
    for payload in (
        {"occupation_code": "unknown", "role": "human_player"},
        {"occupation_code": "49-3023.00", "role": "admin"},
        {"occupation_code": "49-3023.00", "role": "human_player", "lab_id": "other"},
    ):
        assert client.post(BASE + "/sessions", json=payload).status_code == 400
    s = client.post(
        BASE + "/sessions",
        json={"occupation_code": "29-1141.00", "role": "human_player"},
    ).json()
    path = BASE + "/sessions/" + s["session_id"] + "/act"
    for q in ORIENTATION:
        assert (
            client.post(
                path, json={"action": "orientation", "choice": q["correct"]}
            ).status_code
            == 200
        )
    assert client.post(path, json={"action": "start_lab"}).status_code == 400
    assert client.post(path, json={"action": "virtual_work"}).status_code == 403
    assert client.post(path, json={"action": "rest", "score": 100}).status_code == 400
    assert client.post(path, content=b"x" * 10001).status_code == 413


@pytest.mark.parametrize("role", ROLES)
def test_actual_authored_assessment_and_virtual_work(client, role):
    s = client.post(
        BASE + "/sessions",
        json={
            "occupation_code": "49-3023.00",
            "role": role,
            "lab_id": "change-flat-tire",
        },
    ).json()
    path = BASE + "/sessions/" + s["session_id"]

    def act(action, choice=None, expected=200):
        response = client.post(path + "/act", json={"action": action, "choice": choice})
        assert response.status_code == expected, response.text
        return response.json()

    act("start_lab", expected=403)
    act("virtual_work", expected=403)
    for q in ORIENTATION:
        act("orientation", q["correct"])
    s = act("start_lab")
    authored = next(
        x
        for x in json.loads((ROOT / "website/data/skill-sims.json").read_text())["sims"]
        if x["id"] == "change-flat-tire"
    )
    act("act", authored["steps"][0]["wrong"][0]["do"])
    act("start_lab", expected=403)
    for q in ORIENTATION:
        act("orientation", q["correct"])
    act("start_lab")
    for step in authored["steps"]:
        for tool in step.get("uses", []):
            act("pick", tool)
        s = act("act", step["do"])
    assert s["practice"]["score"]["clean"] and s["virtual_work_unlocked"]
    s = act("virtual_work")
    assert s["simulated_wallet_cents"] == 62000 and s["virtual_work_shifts"] == 1
    receipt = client.get(path + "/receipt").json()
    assert receipt["receipt_sha256"] == sha(
        canonical({k: v for k, v in receipt.items() if k != "receipt_sha256"})
    )
    assert receipt["training_status"] == "review_pending_not_training_approved"
    assert (
        receipt["model_learning_proven"] is False
        and receipt["robot_hardware_tested"] is False
    )
    assert client.delete(path).status_code == 200
    assert client.get(path).status_code == 404


def test_real_assets_integrity_and_zip(client, tmp_path):
    assert client.get(BASE + "/assets/catalog").status_code == 409
    generated = client.post(BASE + "/assets/generate-pack")
    assert generated.status_code == 200, generated.text
    manifest = generated.json()
    assert manifest["total_assets"] == 125
    asset = manifest["assets"][0]
    for kind, record in asset["files"].items():
        r = client.get(BASE + "/assets/" + asset["asset_id"] + "/" + kind)
        assert r.status_code == 200
        assert sha(r.content) == record["sha256"]
        assert "attachment" in r.headers["content-disposition"]
    r = client.get(BASE + "/assets/download")
    assert r.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert len(z.namelist()) == 627
        assert all(
            not n.startswith("/") and ".." not in Path(n).parts for n in z.namelist()
        )
        assert (
            sha(z.read(asset["files"]["glb"]["path"]))
            == asset["files"]["glb"]["sha256"]
        )
    root = tmp_path / "pack"
    verified_pack(root)
    (root / asset["files"]["glb"]["path"]).write_bytes(b"tampered")
    assert client.get(BASE + "/assets/download").status_code == 409


def test_asset_coverage_distinguishes_reference_from_visual(client):
    result = client.get(
        BASE + "/assets/coverage", params={"kind": "occupation", "limit": 1}
    ).json()
    assert result["total"] == 3 and result["with_linked_visual_props"] == 1
    assert result["complete_working_assets"] == 0
    assert result["next_offset"] == 1
    tools = client.get(BASE + "/assets/coverage", params={"kind": "tool"}).json()
    assert tools["total"] == 2 and all(
        row["status"] == "asset_authoring_required" for row in tools["items"]
    )
    assert (
        client.get(BASE + "/assets/coverage", params={"kind": "invalid"}).status_code
        == 400
    )


def test_equipment_and_software_separate(client):
    equipment = client.get(
        BASE + "/assets/coverage", params={"kind": "equipment", "q": "chassis"}
    ).json()
    assert equipment["total"] == 1
    assert equipment["items"][0]["title"] == "Chassis dynamometer"
    software = client.get(BASE + "/assets/coverage", params={"kind": "software"}).json()
    assert (
        software["total"] == 1
        and software["items"][0]["source_kind"] == "software_skills"
    )


def test_world_law_api_uses_reference_and_simulation_boundaries(client):
    catalog = client.get(
        BASE + "/world-laws/catalog", params={"jurisdiction": "WI"}
    ).json()
    assert len(catalog["scenarios"]) == 21
    result = client.post(
        BASE + "/world-laws/evaluate",
        json={
            "jurisdiction": "WI",
            "scenario_id": "campus-intersection",
            "choice": "Proceed without stopping",
        },
    )
    assert result.status_code == 200
    assert result.json()["virtual_consequence"] == "pause_and_review"
    assert not result.json()["real_legal_determination"]
    assert not client.get(BASE + "/world-laws/coverage").json()["all_laws_imported"]


def test_npc_personality_api_controls_and_observable_behavior(client):
    traits = client.get(BASE + "/npc/traits").json()
    assert len(traits["traits"]) == 8 and not traits["learning"]
    first = client.post(
        BASE + "/npc",
        json={
            "npc_id": "alex",
            "name": "Alex",
            "traits": {"sociability": 100, "cooperativeness": 90},
        },
    ).json()
    assert first["traits"]["sociability"] == 100
    second = client.post(
        BASE + "/npc",
        json={"npc_id": "sam", "name": "Sam", "traits": {"sociability": 0}},
    ).json()
    assert second["traits"]["sociability"] == 0
    assert (
        client.patch(
            BASE + "/npc/alex/traits", json={"traits": {"sociability": True}}
        ).status_code
        == 400
    )
    changed = client.patch(
        BASE + "/npc/alex/traits", json={"traits": {"curiosity": 95}}
    ).json()
    assert (
        changed["traits"]["curiosity"] == 95 and changed["traits"]["sociability"] == 100
    )
    tick = client.post(BASE + "/npc/alex/tick", json={"context": {"peer_id": "sam"}})
    assert tick.status_code == 200, tick.text
    assert tick.json()["selected_action"] and not tick.json()["learning"]
    social = client.post(
        BASE + "/npc/alex/interact", json={"target_id": "sam", "action": "help"}
    )
    assert social.status_code == 200, social.text
    assert all(
        social.json()["trust_after"][direction]
        > social.json()["trust_before"][direction]
        for direction in ("actor_toward_target", "target_toward_actor")
    )
    assert len(client.get(BASE + "/npc").json()["npcs"]) == 2


def test_existing_gametitan_ci_lane_runs_all_new_focused_contracts():
    workflow = (ROOT / ".github/workflows/gametitan-studio-core.yml").read_text()
    required = (
        "tests/test_asset_foundry.py",
        "tests/test_import_onet_ooh_catalog.py",
        "tests/test_npc_personality.py",
        "tests/test_sim_college_vocational_bridge.py",
        "tests/test_world_law_sim.py",
        "tests/skill-sim.test.mjs",
    )
    for path in required:
        assert workflow.count(f'"{path}"') == 2
        assert any(path in line for line in workflow.splitlines() if "run:" in line)
    assert "contents: read" in workflow
    assert "persist-credentials: false" in workflow


def test_owner_only_dashboard_is_not_a_public_pages_asset(client):
    assert (ROOT / "buddy_os/server/local_templates/sim-college-labs.html").is_file()
    assert not (ROOT / "website/sim-college-labs.html").exists()
    page = client.get("/")
    assert page.status_code == 200
    assert "NPC" in page.text
    assert page.headers["Cache-Control"] == "no-store"
