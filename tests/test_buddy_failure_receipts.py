"""Offline contracts for restart-safe failure observation receipts."""

import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from tools.buddy_failure_receipts import (
    REPOSITORY,
    empty_ledger,
    load_ledger,
    reconcile,
    save_ledger,
    validate_ledger,
)


def failed_run():
    return {
        "repository": REPOSITORY,
        "databaseId": 12,
        "url": f"https://github.com/{REPOSITORY}/actions/runs/12",
        "headSha": "a" * 40,
        "conclusion": "failure",
        "jobs": [
            {
                "databaseId": 3,
                "conclusion": "failure",
                "log_text": "sensitive",
                "sanitized_error_signature": "b" * 64,
                "log_fetch_status": "EXACT_JOB_LOG_DIGEST",
            },
            {"databaseId": 4, "conclusion": "success"},
        ],
    }


class ReceiptTests(unittest.TestCase):
    def test_untrusted_input_cannot_supply_group_or_raw_log(self):
        receipt = reconcile(empty_ledger(), failed_run())["receipts"][0]
        self.assertIsNone(receipt["root_candidate_id"])
        self.assertEqual(receipt["observation_state"], "NEEDS_TRUSTED_LOG")
        self.assertNotIn("sensitive", str(receipt))
        self.assertFalse(receipt["repair_verified"])
        self.assertFalse(receipt["training_eligible"])

    def test_restart_deduplicates_and_can_upgrade(self):
        first = reconcile(empty_ledger(), failed_run())
        actual = reconcile(first, failed_run(), exact_fetch_performed=True)
        self.assertEqual(len(actual["receipts"]), 1)
        self.assertTrue(actual["receipts"][0]["root_candidate_id"].startswith("rc-"))
        self.assertEqual(reconcile(actual, failed_run()), actual)
        self.assertEqual(
            reconcile(actual, failed_run(), exact_fetch_performed=True), actual
        )
        self.assertIsNone(first["receipts"][0]["root_candidate_id"])

    def test_conflicting_signature_rejected(self):
        actual = reconcile(empty_ledger(), failed_run(), exact_fetch_performed=True)
        changed = failed_run()
        changed["jobs"][0]["sanitized_error_signature"] = "c" * 64
        with self.assertRaises(ValueError):
            reconcile(actual, changed, exact_fetch_performed=True)

    def test_wrong_url_or_repository_rejected(self):
        for key, value in (
            ("url", "https://example.org"),
            ("repository", "bad/repo"),
            ("headSha", "main"),
        ):
            run = failed_run()
            run[key] = value
            with self.assertRaises(ValueError):
                reconcile(empty_ledger(), run)

    def test_same_job_new_commit_rejected(self):
        first = reconcile(empty_ledger(), failed_run())
        changed = failed_run()
        changed["headSha"] = "c" * 40
        with self.assertRaises(ValueError):
            reconcile(first, changed)

    def test_tampered_training_or_identity_rejected(self):
        existing = reconcile(empty_ledger(), failed_run())
        for key, value in (
            ("training_eligible", True),
            ("repair_verified", True),
            ("receipt_id", "unknown"),
            ("raw_log", "bad"),
        ):
            changed = deepcopy(existing)
            changed["receipts"][0][key] = value
            with self.assertRaises(ValueError):
                validate_ledger(changed)

    def test_job_bound_and_missing_id_fail_closed(self):
        run = failed_run()
        run["jobs"] *= 51
        with self.assertRaises(ValueError):
            reconcile(empty_ledger(), run)
        run = failed_run()
        run["jobs"][0].pop("databaseId")
        with self.assertRaises(ValueError):
            reconcile(empty_ledger(), run)

    def test_atomic_restart_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            self.assertEqual(load_ledger(path), empty_ledger())
            ledger = reconcile(empty_ledger(), failed_run(), exact_fetch_performed=True)
            save_ledger(path, ledger)
            restored = load_ledger(path)
            self.assertEqual(restored, ledger)
            save_ledger(path, reconcile(restored, failed_run()))
            self.assertEqual(load_ledger(path), ledger)
            self.assertEqual(list(Path(directory).iterdir()), [path])


if __name__ == "__main__":
    unittest.main()
