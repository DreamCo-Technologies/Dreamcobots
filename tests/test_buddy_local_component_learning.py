"""Offline contracts for the opt-in local component learning ledger."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools import buddy_local_component_learning as lab


class LocalLessonsTests(unittest.TestCase):
    scope = "a" * 64
    repo = "b" * 64

    def observation(self):
        return {
            "schema": lab.INPUT,
            "owner_scope": self.scope,
            "repository_hash": self.repo,
            "revision": "c" * 40,
            "component_hash": "d" * 64,
            "category": "workflow",
            "outcome": "FAIL",
            "error_class": "syntax",
            "evidence_hash": "e" * 64,
            "error_fingerprint": "f" * 64,
        }

    def ingest(self, ledger, observation):
        return lab.reconcile(
            ledger,
            observation,
            scope=self.scope,
            repo=self.repo,
            authorized=True,
            rights_confirmed=True,
        )

    def test_consent_and_rights_required(self):
        for auth, rights in ((False, False), (True, False), (False, True)):
            with self.assertRaises(ValueError):
                lab.reconcile(
                    lab.empty(self.scope, self.repo),
                    self.observation(),
                    scope=self.scope,
                    repo=self.repo,
                    authorized=auth,
                    rights_confirmed=rights,
                )

    def test_replay_and_scope_isolation(self):
        one = self.ingest(lab.empty(self.scope, self.repo), self.observation())
        self.assertEqual(self.ingest(one, self.observation()), one)
        for key in ("owner_scope", "repository_hash"):
            bad = self.observation()
            bad[key] = "1" * 64
            with self.assertRaises(ValueError):
                self.ingest(one, bad)
        with self.assertRaises(ValueError):
            lab.validate(one, "1" * 64, self.repo)

    def test_conflicting_evidence(self):
        one = self.ingest(lab.empty(self.scope, self.repo), self.observation())
        changed = self.observation()
        changed["evidence_hash"] = "1" * 64
        with self.assertRaises(ValueError):
            self.ingest(one, changed)

    def test_reject_private_fields_and_claims(self):
        for field in ("path", "source", "log", "secret", "training_eligible"):
            obs = self.observation()
            obs[field] = "private"
            with self.assertRaises(ValueError):
                self.ingest(lab.empty(self.scope, self.repo), obs)
        one = self.ingest(lab.empty(self.scope, self.repo), self.observation())
        for field in ("training_eligible", "independently_verified"):
            row = dict(one["receipts"][0], **{field: True})
            with self.assertRaises(ValueError):
                lab.validate(dict(one, receipts=[row]), self.scope, self.repo)

    def test_other_outcomes_never_training(self):
        for outcome in ("PASS", "BLOCKED", "UNAVAILABLE", "UNTESTED"):
            obs = dict(
                self.observation(),
                outcome=outcome,
                error_class="none",
                error_fingerprint=None,
            )
            row = self.ingest(lab.empty(self.scope, self.repo), obs)["receipts"][0]
            self.assertFalse(row["lesson_candidate"])
            self.assertFalse(row["training_eligible"])
            self.assertFalse(row["independently_verified"])

    def test_component_lab_advisory_only(self):
        value = {
            "schema": lab.LAB_SCHEMA,
            "revision": "c" * 40,
            "rows": [
                {
                    "path": "PRIVATE/path.py",
                    "path_sha256": "d" * 64,
                    "categories": ["tool_or_script"],
                    "static_status": "FAIL",
                    "static_check": "python_ast",
                    "execution_status": "UNTESTED",
                    "sha256": "e" * 64,
                },
                {
                    "path": None,
                    "path_sha256": "f" * 64,
                    "categories": ["workflow"],
                    "static_status": "UNAVAILABLE",
                    "static_check": "yaml_parser_required",
                    "execution_status": "UNTESTED",
                    "sha256": None,
                },
            ],
            "counts": {"FAIL": 1, "UNAVAILABLE": 1},
            "production_ready": False,
            "training_verified": False,
        }

        def digest(v):
            return hashlib.sha256(
                (
                    json.dumps(
                        v, sort_keys=True, separators=(",", ":"), ensure_ascii=True
                    )
                    + "\n"
                ).encode()
            ).hexdigest()

        one = lab.import_component_lab(
            lab.empty(self.scope, self.repo),
            value,
            digest=digest(value),
            expected_revision="c" * 40,
            scope=self.scope,
            repo=self.repo,
            authorized=True,
            rights_confirmed=True,
        )
        self.assertEqual(len(one["receipts"]), 1)
        self.assertNotIn("PRIVATE", str(one))
        self.assertNotEqual(one["receipts"][0]["component_hash"], "d" * 64)
        self.assertFalse(one["receipts"][0]["training_eligible"])
        with self.assertRaises(ValueError):
            lab.import_component_lab(
                one,
                value,
                digest="0" * 64,
                expected_revision="c" * 40,
                scope=self.scope,
                repo=self.repo,
                authorized=True,
                rights_confirmed=True,
            )
        value["rows"][0]["execution_status"] = "PASS"
        with self.assertRaises(ValueError):
            lab.import_component_lab(
                one,
                value,
                digest=digest(value),
                expected_revision="c" * 40,
                scope=self.scope,
                repo=self.repo,
                authorized=True,
                rights_confirmed=True,
            )

    def test_community_receipt_is_local_advisory(self):
        value = {
            "schema_version": 1,
            "kind": "community-repository-static-audit",
            "commit": "c" * 40,
            "tree": "d" * 40,
            "worktree_status": "unknown",
            "complete": True,
            "production_ready": False,
            "execution_performed": False,
            "training_eligible": False,
            "items": [
                {
                    "path": "PRIVATE/project.py",
                    "kind": "tool",
                    "status": "FAIL",
                    "check": "static-parse",
                    "remediation": "PRIVATE advisory",
                }
            ],
        }
        digest = hashlib.sha256(
            json.dumps(
                value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
            ).encode()
        ).hexdigest()
        value["receipt_sha256"] = digest
        ledger = lab.import_community_lab(
            lab.empty(self.scope, self.repo),
            value,
            digest=digest,
            expected_revision="c" * 40,
            scope=self.scope,
            repo=self.repo,
            authorized=True,
            rights_confirmed=True,
        )
        self.assertEqual(len(ledger["receipts"]), 1)
        self.assertNotIn("PRIVATE", str(ledger))
        self.assertFalse(ledger["receipts"][0]["independently_verified"])
        self.assertFalse(ledger["receipts"][0]["training_eligible"])

    def test_restart_symlink_and_duplicate_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint.json"
            one = self.ingest(lab.load(path, self.scope, self.repo), self.observation())
            lab.save(path, one, self.scope, self.repo)
            self.assertEqual(lab.load(path, self.scope, self.repo), one)
            self.assertEqual(list(Path(tmp).iterdir()), [path])
            link = Path(tmp) / "link"
            link.symlink_to(path)
            with self.assertRaises(OSError):
                lab.read_json(link)
            with self.assertRaises(ValueError):
                lab.save(link, one, self.scope, self.repo)
            path.write_text('{"schema":1,"schema":2}')
            with self.assertRaises(ValueError):
                lab.read_json(path)


if __name__ == "__main__":
    unittest.main()
