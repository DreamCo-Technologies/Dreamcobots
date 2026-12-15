import json
from pathlib import Path
import tempfile
import unittest

from buddy.learning.engineering_action_trace import (
    EngineeringActionTrace,
    build_failure_recovery_examples,
    build_training_examples,
    export_training_examples,
    list_traces,
    record_trace,
    sanitize_mapping,
)


class EngineeringActionTraceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "private" / "traces.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def event(self, **overrides):
        values = {
            "event_id": "trace:ci-repair:2026-12-15:001",
            "occurred_at": "2026-12-15T15:00:00Z",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "branch": "feat/buddy-engineering-action-learning-ledger-20261215",
            "commit_sha": "a" * 40,
            "action_type": "inspect_workflow_failure",
            "tool_name": "mcp__GitHub__fetch_workflow_job_logs",
            "input_summary": {"workflow": "Training Strategy College Contract", "job_id": 123},
            "outcome_summary": "github_ci_failure",
            "status": "VERIFIED",
            "file_refs": ({"path": "training_college/core.py", "sha256": "b" * 64, "operation": "read"},),
            "curriculum_refs": ("curriculum_dora_aft",),
            "workflow_ref": {"name": "Training Strategy College Contract", "run_id": "49573342852", "job": "contract"},
            "gmail_ref": {"action": "search_threads", "thread_id": "opaque-thread-001", "classification": "github_ci_failure"},
            "evidence_refs": ("https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/49573342852",),
            "split": "train",
            "permission_approved": True,
            "source_rights_verified": True,
            "privacy_reviewed": True,
            "independent_holdout_id": "eng-trace-holdout-2026-12",
            "reviewer_label": "correct",
        }
        values.update(overrides)
        return EngineeringActionTrace(**values)

    def test_sanitizer_removes_secrets_bodies_and_personal_addresses(self):
        clean = sanitize_mapping({
            "token": "ghp_" + "x" * 40,
            "api_key": "do-not-store",
            "body": "private email body",
            "query": "from:person@example.com subject:failure",
            "tokenizer_sha256": "c" * 64,
            "job_id": 123,
            "note": "Contact person@example.com with Bearer abcdef123456789",
        })
        self.assertNotIn("token", clean)
        self.assertNotIn("api_key", clean)
        self.assertNotIn("body", clean)
        self.assertNotIn("query", clean)
        self.assertEqual(clean["tokenizer_sha256"], "c" * 64)
        self.assertEqual(clean["job_id"], 123)
        self.assertNotIn("person@example.com", clean["note"])
        self.assertNotIn("Bearer abcdef123456789", clean["note"])

    def test_recording_is_idempotent_and_preserves_failure_evidence(self):
        failed = self.event(status="FAILED", reviewer_label="incorrect", split="excluded")
        self.assertTrue(record_trace(failed, self.database))
        self.assertFalse(record_trace(failed, self.database))
        rows = list_traces(self.database, "DreamCo-Technologies/Dreamcobots")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "FAILED")
        self.assertEqual(rows[0]["gmail_ref"]["thread_id"], "opaque-thread-001")
        self.assertEqual(build_training_examples(self.database), [])

    def test_only_verified_reviewed_permissioned_train_events_export(self):
        event = self.event()
        self.assertTrue(record_trace(event, self.database))
        examples = build_training_examples(self.database)
        self.assertEqual(len(examples), 1)
        example = examples[0]
        self.assertEqual(example["task"]["tool_name"], "mcp__GitHub__fetch_workflow_job_logs")
        self.assertEqual(example["gmail_tool_category"], "search_threads")
        serialized = json.dumps(example)
        self.assertNotIn("opaque-thread-001", serialized)
        self.assertNotIn("person@example.com", serialized)

    def test_holdout_and_unverified_events_never_enter_training_export(self):
        self.assertTrue(record_trace(self.event(event_id="trace:holdout:0001", split="holdout"), self.database))
        self.assertTrue(record_trace(self.event(event_id="trace:unverified:0001", status="UNVERIFIED"), self.database))
        self.assertTrue(record_trace(self.event(event_id="trace:no-rights:0001", source_rights_verified=False), self.database))
        self.assertTrue(record_trace(self.event(event_id="trace:no-approval:0001", permission_approved=False), self.database))
        self.assertEqual(build_training_examples(self.database), [])

    def test_failure_is_paired_only_with_verified_reviewed_recovery(self):
        failed = self.event(
            event_id="trace:failed:0001",
            status="FAILED",
            split="excluded",
            reviewer_label="incorrect",
            recovery_event_id="trace:recovered:0001",
            permission_approved=True,
            source_rights_verified=True,
            privacy_reviewed=True,
            independent_holdout_id="eng-trace-holdout-2026-12",
        )
        recovered = self.event(
            event_id="trace:recovered:0001",
            action_type="add_numpy_dependency",
            outcome_summary="NumPy dependency installed and exact-head CI passed.",
            gmail_ref={},
        )
        record_trace(failed, self.database)
        record_trace(recovered, self.database)
        pairs = build_failure_recovery_examples(self.database)
        self.assertEqual(len(pairs), 1)
        self.assertEqual(pairs[0]["failure_event_id"], "trace:failed:0001")
        self.assertEqual(pairs[0]["corrective_event_id"], "trace:recovered:0001")
        self.assertNotIn("opaque-thread-001", json.dumps(pairs))
        self.assertEqual(len(build_training_examples(self.database)), 1)

    def test_failure_recovery_export_requires_approved_failure_context(self):
        failed = self.event(
            event_id="trace:unapproved-failure:0001",
            status="FAILED",
            split="excluded",
            reviewer_label="incorrect",
            recovery_event_id="trace:verified-recovery:0001",
            permission_approved=False,
            source_rights_verified=False,
            privacy_reviewed=True,
        )
        recovered = self.event(
            event_id="trace:verified-recovery:0001",
            gmail_ref={},
        )
        record_trace(failed, self.database)
        record_trace(recovered, self.database)
        self.assertEqual(build_failure_recovery_examples(self.database), [])

    def test_gmail_mutations_and_raw_message_summaries_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "read-only"):
            record_trace(self.event(gmail_ref={"action": "send_message", "classification": "reply"}), self.database)
        with self.assertRaisesRegex(ValueError, "short classification"):
            record_trace(self.event(outcome_summary="x" * 241), self.database)

    def test_invalid_commit_and_file_digest_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "commit_sha"):
            record_trace(self.event(commit_sha="not-a-sha"), self.database)
        with self.assertRaisesRegex(ValueError, "sha256"):
            record_trace(self.event(file_refs=({"path": "a.py", "sha256": "bad", "operation": "read"},)), self.database)

    def test_export_is_atomic_json_with_explicit_count(self):
        record_trace(self.event(), self.database)
        output = Path(self.temp.name) / "out" / "training.json"
        count = export_training_examples(output, self.database)
        payload = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(count, 1)
        self.assertEqual(payload["schema"], "dreamco.buddy.engineering_action_dataset.v1")
        self.assertEqual(payload["example_count"], 1)


if __name__ == "__main__":
    unittest.main()
