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


class AdvisoryIntegrationTests(unittest.TestCase):
    def fixture(self):
        from hashlib import sha256

        from scripts.recovery_controller import ADVISORY_REPO

        inv, ledger, pr = fixture()
        inv["repositories"][0]["name"] = ADVISORY_REPO
        repo = inv["failure_inventory"]["repositories"][0]
        repo["repository"] = ADVISORY_REPO
        run = repo["runs"][0]
        run["root_cause_evidence"] = []
        run["jobs"] = [{"job_id": 7, "status": "completed", "conclusion": "failure"}]
        advisory = {
            "schema": "dreamco.failure_recovery_receipts.v1",
            "receipts": [
                {
                    "receipt_id": sha256(
                        f"{ADVISORY_REPO}|5|{SHA}|7".encode()
                    ).hexdigest(),
                    "repository": ADVISORY_REPO,
                    "run_id": "5",
                    "head_sha": SHA,
                    "job_id": "7",
                    "conclusion": "failure",
                    "root_candidate_id": "rc-" + "0" * 20,
                    "observation_state": "UNCONFIRMED_SIGNATURE_CANDIDATE",
                    "repair_verified": False,
                    "training_eligible": False,
                }
            ],
        }
        return inv, ledger, pr, advisory

    def test_matching_advisory_is_counted_but_not_proof(self):
        inv, ledger, pr, advisory = self.fixture()
        state = advance(inv, ledger, initial(), NOW, advisory=advisory)
        task = next(iter(state["tasks"].values()))
        self.assertEqual(task["root_groups"], ["run:5:1"])
        self.assertEqual(task["advisory_job_receipts"], 1)
        self.assertEqual(task["stage"], "owner_assign_scope")
        self.assertEqual(summary(state)["matched_advisory_job_receipts"], 1)
        self.assertFalse(summary(state)["takeover_ready"])
        self.assertEqual(
            advance(inv, ledger, unwrap(envelope(state)), NOW, advisory=advisory), state
        )
        with self.assertRaises(ValueError):
            advance(inv, ledger, state, NOW)

        step = NOW + timedelta(minutes=2)
        inv["generated_at"] = step.isoformat()
        pr["head_sha"] = NEW
        state = advance(inv, ledger, state, step, advisory=advisory)
        self.assertEqual(summary(state)["matched_advisory_job_receipts"], 0)

    def test_invalid_advisory_and_replayed_lease_rejected(self):
        inv, ledger, _, advisory = self.fixture()
        state = advance(inv, ledger, initial(), NOW, advisory=advisory)
        for field, value in (
            ("repair_verified", True),
            ("training_eligible", True),
            ("receipt_id", "bad"),
            ("job_id", "9"),
            ("head_sha", "bad"),
        ):
            bad = copy.deepcopy(advisory)
            bad["receipts"][0][field] = value
            with self.assertRaises(ValueError):
                advance(inv, ledger, initial(), NOW, advisory=bad)
        bad = copy.deepcopy(advisory)
        bad["receipts"].append(bad["receipts"][0])
        with self.assertRaises(ValueError):
            advance(inv, ledger, initial(), NOW, advisory=bad)
        changed = copy.deepcopy(ledger)
        changed["assignments"].append(lease(SHA, "assigned"))
        with self.assertRaises(ValueError):
            advance(inv, changed, state, NOW, advisory=advisory)

    def test_unobserved_job_does_not_count(self):
        inv, ledger, _, advisory = self.fixture()
        inv["failure_inventory"]["repositories"][0]["runs"][0]["jobs"] = []
        state = advance(inv, ledger, initial(), NOW, advisory=advisory)
        self.assertEqual(summary(state)["matched_advisory_job_receipts"], 0)

    def test_cli_atomic_restart_with_advisory_document(self):
        import json
        import subprocess
        import sys
        from pathlib import Path
        from tempfile import TemporaryDirectory

        inv, ledger, _, advisory = self.fixture()
        inv["generated_at"] = datetime.now(UTC).isoformat()
        with TemporaryDirectory() as tmp:
            paths = {
                k: Path(tmp) / f"{k}.json"
                for k in ("inventory", "ledger", "advisory", "state")
            }
            for key, value in (
                ("inventory", inv),
                ("ledger", ledger),
                ("advisory", advisory),
            ):
                paths[key].write_text(json.dumps(value))
            args = [
                sys.executable,
                "-m",
                "scripts.recovery_controller",
                "--inventory",
                str(paths["inventory"]),
                "--ledger",
                str(paths["ledger"]),
                "--state",
                str(paths["state"]),
                "--advisory-receipts",
                str(paths["advisory"]),
            ]
            first = subprocess.check_output(args, text=True)
            persisted = paths["state"].read_bytes()
            second = subprocess.check_output(args, text=True)
            self.assertEqual(first, second)
            self.assertEqual(paths["state"].read_bytes(), persisted)
            self.assertEqual(json.loads(first)["matched_advisory_job_receipts"], 1)


class DeferredQueueTests(unittest.TestCase):
    def test_deferred_round_robin_preserves_rows_across_partial_inventory(self):
        inv, ledger, pr = fixture()
        inv["repositories"][0]["pull_requests"].extend(
            {**pr, "number": number, "head_branch": f"fix/{number}"}
            for number in (2, 3)
        )
        inv["repositories"][0]["open_pr_count"] = 3
        state = advance(inv, ledger, initial(), NOW, limit=1)
        self.assertEqual(len(state["deferred_tasks"]), 2)
        seen = {next(iter(state["tasks"]))}
        for offset in (2, 4):
            step = NOW + timedelta(minutes=offset)
            inv["generated_at"] = step.isoformat()
            state = advance(inv, ledger, unwrap(envelope(state)), step, limit=1)
            seen.add(next(iter(state["tasks"])))
        self.assertEqual(len(seen), 3)
        inv["repositories"] = []
        step = NOW + timedelta(minutes=6)
        inv["generated_at"] = step.isoformat()
        state = advance(inv, ledger, unwrap(envelope(state)), step, limit=1)
        rows = {**state["tasks"], **state["deferred_tasks"]}
        self.assertEqual(set(rows), seen)
        self.assertTrue(all(x["stage"] == "refresh_inventory" for x in rows.values()))
        self.assertTrue(all(x["provider"] is None for x in rows.values()))

    def test_legacy_state_is_restored_and_base_change_resets_backoff(self):
        inv, ledger, pr = fixture()
        state = advance(inv, ledger, initial(), NOW)
        state.pop("deferred_tasks")
        state = unwrap(envelope(state))
        step = NOW + timedelta(minutes=2)
        inv["generated_at"] = step.isoformat()
        state = advance(inv, ledger, state, step)
        self.assertEqual(next(iter(state["tasks"].values()))["attempts"], 1)
        step += timedelta(minutes=2)
        inv["generated_at"] = step.isoformat()
        inv["repositories"][0]["default_branch_sha"] = NEW
        pr["base_sha"] = NEW
        state = advance(inv, ledger, state, step)
        self.assertEqual(next(iter(state["tasks"].values()))["attempts"], 0)

    def test_deferred_state_boundary_validation(self):
        inv, ledger, _ = fixture()
        state = advance(inv, ledger, initial(), NOW)
        state["deferred_tasks"] = dict(state["tasks"])
        state["deferred_count"] = 1
        with self.assertRaises(ValueError):
            unwrap(envelope(state))

    def test_cli_retains_overflow_after_process_restart(self):
        import json
        import subprocess
        import sys
        from pathlib import Path
        from tempfile import TemporaryDirectory

        inv, ledger, pr = fixture()
        inv["repositories"][0]["pull_requests"].extend(
            {**pr, "number": number, "head_branch": f"fix/{number}"}
            for number in range(2, 102)
        )
        inv["repositories"][0]["open_pr_count"] = 101
        observed = datetime.now(UTC) - timedelta(minutes=4)
        inv["generated_at"] = observed.isoformat()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "inventory.json").write_text(json.dumps(inv))
            (root / "ledger.json").write_text(json.dumps(ledger))
            path = root / "state.json"
            command = [
                sys.executable,
                "-m",
                "scripts.recovery_controller",
                "--inventory",
                str(root / "inventory.json"),
                "--ledger",
                str(root / "ledger.json"),
                "--state",
                str(path),
            ]
            first = subprocess.check_output(command, text=True)
            initial_state = unwrap(json.loads(path.read_text()))
            self.assertEqual(json.loads(first)["deferred_tasks"], 1)
            deferred = set(initial_state["deferred_tasks"])
            inv["generated_at"] = (observed + timedelta(minutes=2)).isoformat()
            (root / "inventory.json").write_text(json.dumps(inv))
            second = subprocess.check_output(command, text=True)
            restarted = unwrap(json.loads(path.read_text()))
            self.assertEqual(json.loads(second)["queued_tasks"], 100)
            self.assertTrue(deferred <= set(restarted["tasks"]))
            self.assertFalse(json.loads(second)["merge_authorized"])
