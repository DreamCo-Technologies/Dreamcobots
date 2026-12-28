"""Safety tests for the main-only, branch-only generated-evidence repair workflow."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github/workflows/buddy-ci-safe-repair.yml"


def test_safe_repair_can_be_dispatched_or_bootstrapped_only_on_main():
    workflow_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    workflow = yaml.load(workflow_text, Loader=yaml.BaseLoader)
    triggers = workflow["on"]

    assert "workflow_dispatch" in triggers
    assert triggers["push"]["branches"] == ["main"]
    assert ".github/workflows/buddy-ci-safe-repair.yml" in triggers["push"]["paths"]
    assert "Buddy Bootcamp Curriculum" in triggers["workflow_run"]["workflows"]
    assert "Buddy Sandbox Bootcamp" in triggers["workflow_run"]["workflows"]
    assert "Buddy Open-Source Weekly Bootcamp" in triggers["workflow_run"]["workflows"]
    assert "Buddy Bootcamp Curriculum" in triggers["workflow_run"]["workflows"]
    assert "Full System Certification" in triggers["workflow_run"]["workflows"]

    job = workflow["jobs"]["regenerate-and-verify"]
    checkout = next(
        step for step in job["steps"] if step.get("uses") == "actions/checkout@v4"
    )
    assert "if" not in checkout
    assert "github.ref == 'refs/heads/main'" in job["if"]
    assert "github.event_name == 'workflow_dispatch'" in job["if"]
    assert "github.event_name == 'push'" in job["if"]
    assert "github.event.workflow_run.conclusion == 'failure'" in job["if"]


def test_write_capable_repair_requires_same_repository_and_trusted_event_before_checkout():
    workflow_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    workflow = yaml.load(workflow_text, Loader=yaml.BaseLoader)
    job = workflow["jobs"]["regenerate-and-verify"]
    condition = job["if"]
    assert (
        "github.event.workflow_run.head_repository.full_name == github.repository"
        in condition
    )
    assert "github.event.workflow_run.head_sha != ''" in condition
    for event in ("push", "schedule", "workflow_dispatch"):
        assert f"github.event.workflow_run.event == '{event}'" in condition
    guard_index = next(
        i
        for i, step in enumerate(job["steps"])
        if step.get("name") == "Verify trusted repair source before checkout"
    )
    checkout_index = next(
        i
        for i, step in enumerate(job["steps"])
        if str(step.get("uses", "")).startswith("actions/checkout@")
    )
    assert guard_index < checkout_index
    guard = job["steps"][guard_index]["run"]
    assert "SOURCE_SHA" in guard and "^[0-9a-f]{40}$" in guard
    assert '"$SOURCE_REPO" == "$GITHUB_REPOSITORY"' in guard
    assert '"$SOURCE_BRANCH" == "main"' in guard
    assert "push|schedule|workflow_dispatch" in guard
    assert '*) echo "Untrusted workflow source event"; exit 1' in guard


def test_safe_repair_uses_convergent_generators_and_only_pushes_a_repair_branch():
    workflow_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "python tools/refresh_repository_evidence.py" in workflow_text
    assert "python tools/generate_command_center_data.py" in workflow_text
    assert "python tools/generate_command_center_data.py --check" in workflow_text
    assert "node --import tsx tools/generate_bot_fleet_catalog.ts" in workflow_text
    assert "npm run buddy:fleet" in workflow_text
    assert (
        "python tools/build_actions_prospectus.py --check --check-buttons"
        in workflow_text
    )
    assert "python tools/build_file_prospectus.py --check" in workflow_text
    assert "python tools/sync_freecodecamp_learning_inventory.py" in workflow_text
    assert (
        "python tools/sync_freecodecamp_learning_inventory.py --check" in workflow_text
    )
    assert "python tools/build_division_huggingface_taxonomy_map.py" in workflow_text
    assert (
        "python tools/build_division_huggingface_taxonomy_map.py --check"
        in workflow_text
    )
    assert "python tools/build_division_resource_readiness_map.py" in workflow_text
    assert (
        "python tools/build_division_resource_readiness_map.py --check" in workflow_text
    )
    assert "tests.test_freecodecamp_learning_inventory" in workflow_text
    assert "tests.test_buddy_continuous_study_policy" in workflow_text
    assert "python tools/build_file_prospectus.py" in workflow_text
    assert "REPAIR_BRANCH:" in workflow_text
    assert "github.event.workflow_run.head_sha || github.sha" in workflow_text
    assert 'git switch -c "$REPAIR_BRANCH"' in workflow_text
    assert (
        'push "https://github.com/$GITHUB_REPOSITORY.git" "HEAD:refs/heads/$REPAIR_BRANCH"'
        in workflow_text
    )
    assert "HEAD:refs/heads/main" not in workflow_text


def test_safe_repair_reuses_one_branch_for_each_exact_source_sha():
    workflow_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    workflow = yaml.load(workflow_text, Loader=yaml.BaseLoader)
    job = workflow["jobs"]["regenerate-and-verify"]
    checkout = next(
        step for step in job["steps"] if step.get("uses") == "actions/checkout@v4"
    )
    assert (
        checkout["with"]["ref"]
        == "${{ github.event.workflow_run.head_sha || github.sha }}"
    )
    assert (
        'git fetch origin "refs/heads/$REPAIR_BRANCH:refs/remotes/origin/$REPAIR_BRANCH"'
        in workflow_text
    )
    assert (
        'git merge-base --is-ancestor "$SOURCE_SHA" "origin/$REPAIR_BRANCH"'
        in workflow_text
    )
    assert (
        'git switch --track -c "$REPAIR_BRANCH" "origin/$REPAIR_BRANCH"'
        in workflow_text
    )
    assert "github.event.workflow_run.id || github.run_id" not in workflow_text
    assert 'git switch -c "$REPAIR_BRANCH"' in workflow_text


def test_safe_repair_allowlist_includes_public_evidence_and_manifests():
    workflow_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    for path in (
        "config/bots/bot-manifests.generated.json",
        "config/bots/division-manifests.generated.json",
        "config/generated/file-prospectus",
        "website/data/run-prospectus.json",
        "website/data/run-prospectus-bots.json",
        "website/data/pages-feature-audit.json",
        "command-center/data",
        "website/data/command-center",
        "config/master_bot_registry.json",
        "config/generated/bots.catalog.json",
        "website/data/bot-fleet-catalog.json",
        "website/data/buddy-routing-index.js",
        "website/data/bot-fleet",
        "reports/BOT_FLEET_PROSPECTUS.md",
        "config/freecodecamp-complete-learning-path.json",
        "config/buddy-continuous-study-policy.json",
        "config/generated/division-huggingface-taxonomy-map.json",
        "config/generated/division-resource-readiness-map.json",
        "website/data/fleet-runtime-status.json",
        "website/data/command-center",
    ):
        assert path in workflow_text
