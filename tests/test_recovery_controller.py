import copy
import unittest
from datetime import UTC, datetime, timedelta

from scripts.recovery_controller import advance, envelope, initial, summary, unwrap

NOW = datetime(2026, 12, 28, 12, tzinfo=UTC)
SHA = "a" * 40
BASE = "b" * 40
NEW = "c" * 40
REPO = "owner/repo"


def fixture():
    pr = {
        "number": 1,
        "head_sha": SHA,
        "base_sha": BASE,
        "head_branch": "fix/test",
        "base_branch": "main",
        "draft": False,
        "readiness": "checks_failing",
    }
    cause = {
        "repository": REPO,
        "run_id": 5,
        "observed_head_sha": SHA,
        "root_cause_id": "RC-1",
        "remediation_owner_pr": 1,
    }
    run = {
        "run_id": 5,
        "run_attempt": 1,
        "classification": "failed",
        "head_sha": SHA,
        "matching_open_prs": [1],
        "root_cause_evidence": [cause],
    }
    repo = {
        "name": REPO,
        "default_branch": "main",
        "default_branch_sha": BASE,
        "open_pr_count": 1,
        "pull_requests": [pr],
    }
    inventory = {
        "schema": "dreamco.buddy.repository_recovery.v1",
        "mode": "read_only_inventory",
        "generated_at": NOW.isoformat(),
        "repositories": [repo],
        "failure_inventory": {
            "schema": "dreamco.buddy.actions_failure_inventory.v1",
            "registered_root_causes": [cause],
            "repositories": [
                {"repository": REPO, "visibility": "public", "runs": [run]}
            ],
        },
    }
    ledger = {"schema": "dreamco.coding_agent_coordination.v1", "assignments": []}
    return inventory, ledger, pr


def lease(head, status):
    return {
        "task_id": "repair",
        "provider": "codex",
        "repository": REPO,
        "issue": None,
        "pr": 1,
        "branch": "fix/test",
        "status": status,
        "head_sha": head,
        "base_sha": BASE,
        "allowed_paths": ["scripts/"],
        "changed_paths": ["scripts/test.py"] if status == "ready_for_review" else [],
        "tests": (
            [{"id": "regression", "result": "passed", "head_sha": head, "url": None}]
            if status == "ready_for_review"
            else []
        ),
        "handoff": (
            "review_requested" if status == "ready_for_review" else "not_started"
        ),
        "next_owner": "maintainer" if status == "ready_for_review" else None,
        "owner_review": {
            "reviewer": "owner",
            "comment_url": "https://github.com/owner/repo/pull/1#issuecomment-5",
        },
    }


class RecoveryControllerTests(unittest.TestCase):
    def test_failure_to_owner_review_and_restart(self):
        inv, ledger, pr = fixture()
        run = copy.deepcopy(inv["failure_inventory"]["repositories"][0]["runs"][0])
        run["run_attempt"] = 2
        inv["failure_inventory"]["repositories"][0]["runs"].append(run)
        state = advance(inv, ledger, initial(), NOW)
        self.assertEqual(next(iter(state["tasks"].values()))["root_groups"], ["RC-1"])
        self.assertEqual(summary(state)["stage_counts"], {"owner_assign_scope": 1})
        self.assertEqual(advance(inv, ledger, unwrap(envelope(state)), NOW), state)
        ledger["assignments"] = [lease(SHA, "assigned")]
        step = NOW + timedelta(minutes=2)
        inv["generated_at"] = step.isoformat()
        state = advance(inv, ledger, state, step)
        self.assertEqual(summary(state)["stage_counts"], {"validate_repair_receipt": 1})
        step += timedelta(minutes=2)
        inv["generated_at"] = step.isoformat()
        pr.update(
            head_sha=NEW, readiness="checks_completed_successfully_review_required"
        )
        ledger["assignments"] = [lease(NEW, "ready_for_review")]
        state = advance(inv, ledger, state, step)
        self.assertEqual(summary(state)["stage_counts"], {"owner_review": 1})
        self.assertFalse(summary(state)["merge_authorized"])

    def test_stale_or_tampered_evidence_blocked(self):
        inv, ledger, pr = fixture()
        state = advance(inv, ledger, initial(), NOW)
        pr["base_sha"] = "d" * 40
        with self.assertRaises(ValueError):
            advance(inv, ledger, state, NOW)
        with self.assertRaises(ValueError):
            advance(inv, ledger, initial(), NOW + timedelta(hours=3))
        data = envelope(state)
        data["state"]["last_digest"] = "x"
        with self.assertRaises(ValueError):
            unwrap(data)

    def test_backoff_owner_actions_and_missing_inventory(self):
        inv, ledger, pr = fixture()
        state = advance(inv, ledger, initial(), NOW)
        step = NOW + timedelta(minutes=2)
        inv["generated_at"] = step.isoformat()
        state = advance(inv, ledger, state, step)
        row = next(iter(state["tasks"].values()))
        self.assertEqual(row["attempts"], 1)
        step += timedelta(minutes=2)
        inv["generated_at"] = step.isoformat()
        pr["readiness"] = "checks_action_required"
        state = advance(inv, ledger, state, step)
        self.assertEqual(summary(state)["stage_counts"], {"owner_workflow_approval": 1})
        inv["generated_at"] = (step + timedelta(minutes=2)).isoformat()
        inv["repositories"] = []
        state = advance(inv, ledger, state, step + timedelta(minutes=2))
        self.assertEqual(summary(state)["stage_counts"], {"refresh_inventory": 1})

    def test_quota_and_atomic_disk_round_trip(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from scripts.recovery_controller import atomic_write, read_inventory

        inv, ledger, pr = fixture()
        other = {**pr, "number": 2, "head_branch": "fix/another"}
        inv["repositories"][0]["pull_requests"].append(other)
        inv["repositories"][0]["open_pr_count"] = 2
        state = advance(inv, ledger, initial(), NOW, limit=1)
        self.assertEqual(summary(state)["deferred_tasks"], 1)
        with TemporaryDirectory() as tmp:
            destination = Path(tmp) / "state.json"
            atomic_write(destination, envelope(state))
            self.assertEqual(unwrap(read_inventory(destination)), state)
            self.assertEqual(list(Path(tmp).iterdir()), [destination])
