import hashlib
import json
from pathlib import Path

from buddy.bootcamp.daily_package_builder import LEVELS, build


def make_registry(root: Path):
    domains = [
        {
            "domain_id": f"d{i}",
            "domain_name": f"Domain{i}",
            "model_id": f"domain/{i}",
            "parameter_count_target": 54342144,
            "shared_trainable_weights": False,
            "adapter_only_qualifies": False,
        }
        for i in range(55)
    ]
    master = [
        {
            "masterbot_id": i,
            "masterbot_name": f"Master{i}",
            "model_id": f"master/{i}",
            "parameter_count_target": 54342144,
            "shared_trainable_weights": False,
            "adapter_only_qualifies": False,
        }
        for i in range(65)
    ]
    (root / "domain.json").write_text(
        json.dumps({"canonical_count": 55, "domains": domains}), encoding="utf-8"
    )
    (root / "fleet.json").write_text(
        json.dumps(
            {
                "canonical_model_count": 120,
                "masterbot_models": master,
                "domain_registry": "domain.json",
            }
        ),
        encoding="utf-8",
    )
    return root / "fleet.json"


def test_daily_builder_creates_120_independent_packages_and_1200_exercises(tmp_path):
    registry = make_registry(tmp_path)
    out = tmp_path / "out"
    result = build(
        out,
        registry,
        "2026-12-14",
        "https://github.com/example/actions",
        tmp_path / "no-progress.json",
    )
    assert result["target_count"] == 120
    assert result["masterbot_package_count"] == 65
    assert result["domain_package_count"] == 55
    assert result["exercise_count"] == 1200
    assert sum(result["exercise_counts_by_level"].values()) == 1200
    assert (out / "index.html").is_file()
    assert (out / "BUDDY_DAILY_BOOTCAMP.md").is_file()
    manifests = list(out.glob("**/package.json"))
    images = list(out.glob("**/learning-map.svg"))
    assert len(manifests) == 120
    assert len(images) == 120
    catalog = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    for entry in catalog["packages"]:
        manifest = out / entry["manifest"]
        assert (
            hashlib.sha256(manifest.read_bytes()).hexdigest()
            == entry["manifest_sha256"]
        )
    for path in manifests:
        package = json.loads(path.read_text(encoding="utf-8"))
        assert package["exercise_count"] == 10
        assert len(package["exercises"]) == 10
        assert package["image_exercise_count"] == 1
        assert all(
            any(
                "CANONICAL_120_MODEL_FLEET_54342144.md" in ref
                for ref in exercise["source_refs"]
            )
            for exercise in package["exercises"]
        )
        assert sum(item["modality"] == "image" for item in package["exercises"]) == 1
        assert package["learning_map_is_training_data"] is False
        assert {exercise["level"] for exercise in package["exercises"]} == set(LEVELS)
        assert len({exercise["prompt"] for exercise in package["exercises"]}) == 10
        required_training_unit = {
            "capability_id",
            "objective",
            "lesson",
            "practice",
            "sandbox_task",
            "transfer_task",
            "rubric",
            "benchmark",
            "provenance",
        }
        assert all(
            required_training_unit.issubset(exercise)
            for exercise in package["exercises"]
        )
        assert package["run_control"]["execution_started"] is False
        assert package["training_execution"]["automatic_training"] is False
        assert package["training_execution"]["status"] == "NOT_AUTHORIZED"
        assert len(package["exercise_set_sha256"]) == 64
        assert len(package["learning_map_sha256"]) == 64
        assert all(
            not exercise["training_eligible"] for exercise in package["exercises"]
        )


def test_daily_builder_rejects_registry_count_drift(tmp_path):
    registry = make_registry(tmp_path)
    payload = json.loads(registry.read_text(encoding="utf-8"))
    payload["masterbot_models"].pop()
    registry.write_text(json.dumps(payload), encoding="utf-8")
    try:
        build(
            tmp_path / "out",
            registry,
            "2026-12-14",
            "https://github.com/example/actions",
            tmp_path / "no-progress.json",
        )
    except ValueError as exc:
        assert "65 MasterBots" in str(exc)
    else:
        raise AssertionError("registry count drift must fail closed")


def test_mastery_state_is_not_claimed_without_signed_progress(tmp_path):
    registry = make_registry(tmp_path)
    out = tmp_path / "out"
    build(
        out,
        registry,
        "2026-12-14",
        "https://github.com/example/actions",
        tmp_path / "no-progress.json",
    )
    package = json.loads(next(out.glob("**/package.json")).read_text(encoding="utf-8"))
    assert package["mastery"]["source_status"] == "NOT_RECORDED"
    assert all(
        item["status"] == "NOT_STARTED"
        for item in package["mastery"]["levels"].values()
    )


def test_daily_scenarios_change_with_day_for_same_target(tmp_path):
    registry = make_registry(tmp_path)
    first = tmp_path / "first"
    second = tmp_path / "second"
    build(
        first,
        registry,
        "2026-12-14",
        "https://github.com/example/actions",
        tmp_path / "no-progress.json",
    )
    build(
        second,
        registry,
        "2026-12-15",
        "https://github.com/example/actions",
        tmp_path / "no-progress.json",
    )
    a = json.loads(next(first.glob("**/package.json")).read_text(encoding="utf-8"))
    b = json.loads(next(second.glob("**/package.json")).read_text(encoding="utf-8"))
    assert [x["scenario"] for x in a["exercises"]] != [
        x["scenario"] for x in b["exercises"]
    ]


def test_packages_use_canonical_masterbot_missions_and_domain_profiles(tmp_path):
    registry = make_registry(tmp_path)
    mission = {
        "divisions": [
            {
                "masterbot_name": "Master0",
                "mission": "Manage safe fleet observability.",
                "focus_areas": ["telemetry", "reliability"],
                "serves": ["platform teams"],
                "outcome": "Verified service health.",
            }
        ]
    }
    (tmp_path / "masterbot-65-mission-contracts.json").write_text(
        json.dumps(mission), encoding="utf-8"
    )
    divisions = tmp_path / "divisions"
    divisions.mkdir()
    (divisions / "domain0.json").write_text(
        json.dumps(
            {
                "mission": "Study domain-specific agricultural systems.",
                "domainProfile": {
                    "focusAreas": ["soil", "crop health"],
                    "outcome": "Evidence-based crop decisions.",
                },
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    build(
        out,
        registry,
        "2026-12-14",
        "https://github.com/example/actions",
        tmp_path / "no-progress.json",
    )
    master = json.loads(
        (out / "masterbot" / "master0" / "package.json").read_text(encoding="utf-8")
    )
    domain = json.loads(
        (out / "domain" / "domain0" / "package.json").read_text(encoding="utf-8")
    )
    assert master["model"]["mission"] == "Manage safe fleet observability."
    assert "telemetry" in master["model"]["focus_areas"]
    assert domain["model"]["mission"] == "Study domain-specific agricultural systems."
    assert "soil" in domain["model"]["focus_areas"]
    assert master["curriculum_source_status"] == "MASTERBOT_MISSION_CONTRACT_FOUND"
    assert domain["curriculum_source_status"] == "MISSION_PROFILE_FOUND"


def test_domain_model_keeps_identity_while_using_mapped_mission_as_reviewable_context(
    tmp_path,
):
    registry = make_registry(tmp_path)
    domain_path = tmp_path / "domain.json"
    domain_data = json.loads(domain_path.read_text(encoding="utf-8"))
    domain_data["crosswalk"] = "crosswalk.json"
    domain_data["domains"][0]["masterbot_mapping"] = {
        "masterbot_id": 0,
        "masterbot_name": "Master0",
        "relationship": "primary",
    }
    domain_path.write_text(json.dumps(domain_data), encoding="utf-8")
    (tmp_path / "masterbot-65-mission-contracts.json").write_text(
        json.dumps(
            {
                "divisions": [
                    {
                        "masterbot_name": "Master0",
                        "mission": "Operate the approved platform safely.",
                        "focus_areas": ["platform reliability"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    build(
        out,
        registry,
        "2026-12-14",
        "https://github.com/example/actions",
        tmp_path / "no-progress.json",
    )
    domain = json.loads(
        (out / "domain" / "domain0" / "package.json").read_text(encoding="utf-8")
    )
    master = json.loads(
        (out / "masterbot" / "master0" / "package.json").read_text(encoding="utf-8")
    )
    assert domain["model"]["model_id"] == "domain/0"
    assert master["model"]["model_id"] == "master/0"
    assert domain["model"]["mission"] == "Operate the approved platform safely."
    assert (
        domain["curriculum_source_status"] == "MAPPED_MASTERBOT_CONTEXT_REVIEW_REQUIRED"
    )
    assert any("crosswalk.json" in ref for ref in domain["exercises"][0]["source_refs"])


def test_exercises_embed_ordered_g0_g6_learning_path_objectives(tmp_path):
    registry = make_registry(tmp_path)
    stages = [
        {
            "order": i + 1,
            "id": f"stage-{i}",
            "goal": f"Goal for level {i}",
            "practice": f"Practice for level {i}",
            "evidence": [f"evidence-{i}"],
        }
        for i in range(7)
    ]
    learning = {
        "stage_template": stages,
        "divisions": [
            {
                "division_name": "Domain0",
                "purpose": "Operate domain zero safely.",
                "focus_areas": ["domain zero operations"],
            }
        ],
    }
    (tmp_path / "buddy-division-masterbot-learning-paths.json").write_text(
        json.dumps(learning), encoding="utf-8"
    )
    out = tmp_path / "out"
    build(
        out,
        registry,
        "2026-12-14",
        "https://github.com/example/actions",
        tmp_path / "no-progress.json",
    )
    package = json.loads(
        (out / "domain" / "domain0" / "package.json").read_text(encoding="utf-8")
    )
    levels = {exercise["level"]: exercise for exercise in package["exercises"]}
    for level_index, level in enumerate(LEVELS):
        exercise = levels[level]
        assert exercise["curriculum_stage_id"] == f"stage-{level_index}"
        assert f"Goal for level {level_index}" in exercise["prompt"]
        assert f"Practice for level {level_index}" in exercise["prompt"]


def test_selected_package_build_is_bounded_to_one_model_and_validates_identity(
    tmp_path,
):
    registry = make_registry(tmp_path)
    out = tmp_path / "selected"
    result = build(
        out,
        registry,
        "2026-12-14",
        "https://github.com/example/actions",
        tmp_path / "no-progress.json",
        "master/0",
        "2026-12-14-masterbot-master0",
    )
    assert result["target_count"] == 1
    assert result["package_count"] == 1
    assert result["exercise_count"] == 10
    assert result["masterbot_package_count"] == 1
    assert result["domain_package_count"] == 0
    assert len(list(out.glob("**/package.json"))) == 1
    try:
        build(
            tmp_path / "invalid",
            registry,
            "2026-12-14",
            "https://github.com/example/actions",
            tmp_path / "no-progress.json",
            "master/0",
            "wrong-package-id",
        )
    except ValueError as exc:
        assert "does not match" in str(exc)
    else:
        raise AssertionError("mismatched model/package pair must fail closed")
    try:
        build(
            tmp_path / "empty",
            registry,
            "2026-12-14",
            "https://github.com/example/actions",
            tmp_path / "no-progress.json",
            "",
            "",
        )
    except ValueError as exc:
        assert "non-empty" in str(exc)
    else:
        raise AssertionError(
            "empty selected-package inputs must not trigger a full rebuild"
        )
