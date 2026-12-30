from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from buddy.certification.signed_evidence import canonical_bytes
from tools.review_gitleaks_findings import (
    CAPABILITY_SOURCE,
    CONFIG_SHA256,
    GATE_SUMMARY,
    MANIFEST,
    MANIFEST_SCHEMA,
    MODES,
    POLICY,
    RECOVERY,
    REGISTRY,
    REPOSITORY,
    REVIEW_SCHEMA,
    VERSION,
    ReviewError,
    digest,
    evaluate,
    finding_binding,
    history_scope,
    run_scans,
    scan_command,
    scan_once,
)

HEAD = "a" * 40
OLDER = "b" * 40
NOW = datetime(2026, 12, 29, 14, tzinfo=UTC)


class FakeTree:
    root = Path(".")

    def __init__(self, files, history=None):
        self.head = HEAD
        self.commits = {
            HEAD: files,
            OLDER: history if history is not None else dict(files),
        }

    def ancestor(self, commit):
        return commit in self.commits

    def read(self, commit, path):
        try:
            return self.commits[commit][path]
        except KeyError:
            raise ReviewError("missing_fixture_object") from None

    def blob(self, commit, path):
        data = self.read(commit, path)
        return hashlib.sha1(
            b"blob " + str(len(data)).encode() + b"\x00" + data
        ).hexdigest()

    def current_blob(self, path):
        return self.blob(self.head, path)

    def git(self, *args):
        if args == ("rev-parse", "HEAD"):
            return (self.head + "\n").encode()
        if args == (
            "for-each-ref",
            "--sort=refname",
            "--format=%(objectname)%09%(refname)",
        ):
            return (self.head + "\trefs/heads/main\n").encode()
        if args == ("rev-list", "--all", "--count"):
            return b"2\n"
        if args == ("rev-parse", "--is-shallow-repository"):
            return b"false\n"
        raise ReviewError("unsupported_fixture_git")


def reports(current=(), history=()):
    return {
        mode: {
            "ran": True,
            "tool_version": VERSION,
            "scanned_commit_sha": HEAD,
            "policy": POLICY,
            "config_ok": True,
            "history_scope_verified": True,
            "config_sha256": CONFIG_SHA256,
            "exit_code": 2 if records else 0,
            "findings": list(records),
        }
        for mode, records in zip(MODES, (current, history))
    }


def finding(
    path,
    line,
    col,
    end,
    mode="current_tree",
    rule="generic-api-key",
    match="fixture REDACTED",
):
    return {
        "File": path,
        "RuleID": rule,
        "StartLine": line,
        "EndLine": line,
        "StartColumn": col,
        "EndColumn": end,
        "Commit": "" if mode == "current_tree" else OLDER,
        "Fingerprint": f"fixture:{path}:{line}:{col}",
        "Secret": "REDACTED",
        "Match": match,
    }


def fixture_registry():
    selector = f"{42}_network_security"
    value = {
        "modules": [
            {
                "id": "GCAP-001",
                "requested_division_key": selector,
                "canonical_mapping_status": "not_in_current_main_registry_review_required",
            }
        ]
    }
    encoded = json.dumps(value, indent=2).encode()
    line = encoded.splitlines()[4]
    start = line.index(b'"requested_division_key"') + 1
    end = len(line.rstrip(b","))
    return encoded, finding(
        REGISTRY,
        5,
        start,
        end,
        match=line[start - 1 : end].decode().replace(selector, "REDACTED"),
    )


class ReviewGateTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.keys = {
            "test-owner": {
                "owner_id": "fixture-owner",
                "public_key": base64.b64encode(
                    self.key.public_key().public_bytes_raw()
                ).decode(),
            }
        }
        data, self.item = fixture_registry()
        self.tree = FakeTree({REGISTRY: data})
        self.proof = {"kind": "registry_selector", "module_id": "GCAP-001"}

    def receipt(
        self, tree=None, item=None, proof=None, mode="current_tree", **overrides
    ):
        tree = tree or self.tree
        item = item or self.item
        binding = finding_binding(item, mode, tree)
        payload = {
            "schema": REVIEW_SCHEMA,
            "repository": REPOSITORY,
            "review_id": "fixture-review",
            "reviewer_id": "fixture-owner",
            "reviewer_role": "REPOSITORY_OWNER",
            "issued_at": (NOW - timedelta(days=1)).isoformat(),
            "expires_at": (NOW + timedelta(days=1)).isoformat(),
            "decision": "NON_SECRET_FALSE_POSITIVE",
            "binding": binding,
            "binding_sha256": digest(binding),
            "reviewed_source_commit": OLDER,
            "proof": proof or self.proof,
        }
        payload.update(overrides)
        return {
            "signer_id": "test-owner",
            "payload": payload,
            "signature": base64.b64encode(
                self.key.sign(canonical_bytes(payload))
            ).decode(),
        }

    def result(self, scans, receipts=(), tree=None, keys=None):
        return evaluate(
            scans,
            {"schema": MANIFEST_SCHEMA, "reviews": list(receipts)},
            self.keys if keys is None else keys,
            tree or self.tree,
            NOW,
        )

    def test_clean_requires_two_real_scans(self):
        self.assertTrue(self.result(reports())["pass"])
        for mode in MODES:
            scans = reports()
            scans.pop(mode)
            self.assertFalse(self.result(scans)["pass"])
            scans = reports()
            scans[mode]["exit_code"] = 1
            self.assertFalse(self.result(scans)["pass"])
            scans = reports()
            scans[mode]["config_ok"] = False
            self.assertFalse(self.result(scans)["pass"])
            scans = reports()
            scans[mode]["scanned_commit_sha"] = OLDER
            self.assertFalse(self.result(scans)["pass"])

    def test_status_must_agree_with_detection_count(self):
        scans = reports([self.item])
        scans["current_tree"]["exit_code"] = 0
        self.assertFalse(self.result(scans, [self.receipt()])["pass"])
        scans = reports()
        scans["history"]["exit_code"] = 2
        self.assertFalse(self.result(scans)["pass"])

    def test_exact_signed_typed_review_preserves_raw_detection_count(self):
        r = self.result(reports([self.item]), [self.receipt()])
        self.assertTrue(r["pass"])
        self.assertEqual(
            (r["finding_count"], r["approved_count"], r["unresolved_count"]), (1, 1, 0)
        )
        self.assertEqual(r["scans"]["current_tree"]["exit_code"], 2)
        self.assertEqual(r["scans"]["history"]["finding_count"], 0)
        encoded = json.dumps(r)
        self.assertNotIn('"Secret"', encoded)
        self.assertNotIn('"Match"', encoded)
        self.assertNotIn("fixture REDACTED", encoded)

    def test_missing_key_unreviewed_and_expired_block(self):
        scans = reports([self.item])
        self.assertFalse(self.result(scans)["pass"])
        self.assertFalse(self.result(scans, [self.receipt()], keys={})["pass"])
        expired = self.receipt(expires_at=NOW.isoformat())
        self.assertFalse(self.result(scans, [expired])["pass"])
        wrong_role = self.receipt(reviewer_role="DEVELOPER")
        self.assertFalse(self.result(scans, [wrong_role])["pass"])
        wrong_id = self.receipt(reviewer_id="not-owner")
        self.assertFalse(self.result(scans, [wrong_id])["pass"])

    def test_signature_and_scope_tampering_block(self):
        scans = reports([self.item])
        signed = self.receipt()
        signed["payload"]["proof"]["module_id"] = "GCAP-002"
        self.assertFalse(self.result(scans, [signed])["pass"])
        signed = self.receipt()
        scoped = dict(self.item, StartColumn=self.item["StartColumn"] + 1)
        self.assertFalse(self.result(reports([scoped]), [signed])["pass"])
        self.assertFalse(
            self.result(scans, [self.receipt(reviewed_source_commit="c" * 40)])["pass"]
        )

    def test_same_line_changed_content_and_new_or_duplicate_detection_block(self):
        signed = self.receipt()
        self.tree.commits[HEAD][REGISTRY] += b"\n"
        self.assertFalse(self.result(reports([self.item]), [signed])["pass"])
        self.tree.commits[HEAD][REGISTRY] = self.tree.commits[OLDER][REGISTRY]
        self.assertFalse(self.result(reports([self.item, self.item]), [signed])["pass"])
        self.assertFalse(self.result(reports([self.item]), [signed, signed])["pass"])
        new = dict(self.item, StartColumn=self.item["StartColumn"] + 2)
        self.assertFalse(self.result(reports([self.item, new]), [signed])["pass"])

    def test_known_credential_rule_never_accepted(self):
        for rule in ("github-pat", "private-key", "aws-access-token"):
            item = dict(self.item, RuleID=rule)
            self.assertFalse(
                self.result(reports([item]), [self.receipt(item=item)])["pass"]
            )

    def test_unsupported_attestation_type_or_wrong_schema_not_accepted(self):
        unknown = self.receipt(proof={"kind": "owner_says_safe"})
        self.assertFalse(self.result(reports([self.item]), [unknown])["pass"])
        wrong = self.receipt(
            proof={"kind": "registry_selector", "module_id": "GCAP-002"}
        )
        self.assertFalse(self.result(reports([self.item]), [wrong])["pass"])

    def test_history_exact_commit_and_separate_review(self):
        item = dict(self.item, Commit=OLDER)
        h = self.receipt(item=item, mode="history")
        self.assertTrue(self.result(reports(history=[item]), [h])["pass"])
        self.assertFalse(self.result(reports(history=[item]), [self.receipt()])["pass"])
        self.assertFalse(
            self.result(
                reports(history=[item]),
                [self.receipt(item=item, mode="history", reviewed_source_commit=HEAD)],
            )["pass"]
        )

    def test_git_blob_reference_must_match_exact_object(self):
        path = "reverse_engineer/parsers/api.py"
        tree = FakeTree({path: b"def fixture(): return 1\n"})
        obj = tree.blob(OLDER, path)
        payload = json.dumps({"api_parser_blob_sha": obj}, indent=2).encode()
        tree.commits[HEAD][RECOVERY] = tree.commits[OLDER][RECOVERY] = payload
        line = payload.splitlines()[1]
        item = finding(
            RECOVERY, 2, 3, len(line), match=line[2:].decode().replace(obj, "REDACTED")
        )
        proof = {
            "kind": "git_blob_reference",
            "referenced_commit": OLDER,
            "referenced_path": path,
        }
        self.assertTrue(
            self.result(
                reports([item]),
                [self.receipt(tree=tree, item=item, proof=proof)],
                tree=tree,
            )["pass"]
        )
        bad = dict(proof, referenced_commit="d" * 40)
        self.assertFalse(
            self.result(
                reports([item]),
                [self.receipt(tree=tree, item=item, proof=bad)],
                tree=tree,
            )["pass"]
        )

    def test_artifact_digest_must_recompute_or_block(self):
        rel = "study_plans/01.0000_fixture.md"
        artifact = "study_packs/career_pathways/" + rel
        raw = b"nonsecret synthetic lesson\n"
        data = json.dumps({rel: hashlib.sha256(raw).hexdigest()}, indent=2).encode()
        tree = FakeTree({MANIFEST: data, artifact: raw})
        line = data.splitlines()[1]
        item = finding(
            MANIFEST,
            2,
            3,
            len(line),
            match=line[2:]
            .decode()
            .replace(hashlib.sha256(raw).hexdigest(), "REDACTED"),
        )
        proof = {"kind": "artifact_sha256", "artifact_path": artifact}
        signed = self.receipt(tree=tree, item=item, proof=proof)
        self.assertTrue(self.result(reports([item]), [signed], tree=tree)["pass"])
        tree.commits[OLDER].pop(artifact)
        self.assertFalse(self.result(reports([item]), [signed], tree=tree)["pass"])

    def test_outcome_proof_does_not_cover_failed_or_warnings_fields(self):
        stem = "01.0000_fixture"
        line = (
            stem
            + ": outcome=approved_for_private_use ceiling=approved_for_private_use "
            "failed=[] warnings=[]"
        ).encode()
        study_plan_path = "study_plans/" + stem + ".md"
        fixture_digest = hashlib.sha256(b"fixture").hexdigest()
        data = json.dumps({"study_plans": {study_plan_path: fixture_digest}}).encode()
        tree = FakeTree({GATE_SUMMARY: line, MANIFEST: data})
        proof = {"kind": "controlled_gate_outcome"}
        end = line.index(b" ceiling=")
        item = finding(
            GATE_SUMMARY,
            1,
            2,
            end,
            match=line[1:end].decode().replace("approved_for_private_use", "REDACTED"),
        )
        self.assertTrue(
            self.result(
                reports([item]),
                [self.receipt(tree=tree, item=item, proof=proof)],
                tree=tree,
            )["pass"]
        )
        bad = dict(item, EndColumn=len(line))
        self.assertFalse(
            self.result(
                reports([bad]),
                [self.receipt(tree=tree, item=bad, proof=proof)],
                tree=tree,
            )["pass"]
        )

    def test_public_capability_pair_is_exact_source_not_arbitrary_text(self):
        line = b'  cl("lab", "Lab", "Description", ["OAuth2 Client Grant", "Secure Request"], ["lib"]),'
        first = line.index(b"Grant")
        last = line.index(b"Request") + len(b"Request")
        tree = FakeTree({CAPABILITY_SOURCE: line})
        item = finding(CAPABILITY_SOURCE, 1, first + 1, last, match='Grant", "REDACTED')
        proof = {
            "kind": "public_capability_pair",
            "source_blob_sha": tree.blob(OLDER, CAPABILITY_SOURCE),
            "source_line": 1,
            "source_start_column": first + 1,
            "source_end_column": last,
        }
        self.assertTrue(
            self.result(
                reports([item]),
                [self.receipt(tree=tree, item=item, proof=proof)],
                tree=tree,
            )["pass"]
        )
        bad = dict(item, Match="different REDACTED context")
        self.assertFalse(
            self.result(
                reports([bad]),
                [self.receipt(tree=tree, item=bad, proof=proof)],
                tree=tree,
            )["pass"]
        )

    def test_scan_command_no_bypass_and_mandatory_full_history(self):
        current = scan_command("current_tree", Path("/tmp/fixture-report.json"))
        history = scan_command("history", Path("/tmp/fixture-report.json"))
        self.assertIn("--no-git", current)
        self.assertNotIn("--no-git", history)
        self.assertIn("--log-opts=--all", history)
        for args in (current, history):
            self.assertIn("--exit-code=2", args)
            self.assertIn("--redact=100", args)
            self.assertIn("--ignore-gitleaks-allow", args)
            self.assertIn("/tmp/fixture-report.json", args)
            self.assertIn(".gitleaks.toml", args)
            self.assertNotIn("--baseline-path", args)
            self.assertNotIn("--exit-code=0", args)

    def test_both_scans_attempted_after_first_error_without_raw_output(self):
        class Sink:
            def __init__(self):
                self.saved = []

            def mkdir(self, **_kwargs):
                pass

            def __truediv__(self, _name):
                return self

            def write_text(self, text, **_kwargs):
                self.saved.append(text)

        sink = Sink()
        version = SimpleNamespace(returncode=0, stdout=b"8.24.2\n", stderr=b"")
        with (
            patch(
                "tools.review_gitleaks_findings.subprocess.run", return_value=version
            ),
            patch("tools.review_gitleaks_findings.config_verified", return_value=True),
            patch(
                "tools.review_gitleaks_findings.scan_once",
                side_effect=[(1, None), (0, [])],
            ) as run,
        ):
            scans = run_scans(self.tree, sink)
        self.assertEqual(run.call_count, 2)
        self.assertIsNone(scans["current_tree"]["findings"])
        self.assertEqual(scans["history"]["findings"], [])
        self.assertTrue(scans["history"]["ran"])
        self.assertFalse(self.result(scans)["pass"])
        self.assertNotIn("private-fixture", "".join(sink.saved))

    def test_temp_report_is_private_cleaned_and_rejects_unredacted_output(self):
        seen = []

        def fake_run(args, **_):
            path = Path(args[args.index("--report-path") + 1])
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            seen.append(path)
            row = dict(self.item, Secret="synthetic-fixture")
            path.write_text(json.dumps([row]))
            return SimpleNamespace(returncode=2)

        with patch(
            "tools.review_gitleaks_findings.subprocess.run", side_effect=fake_run
        ):
            status, result = scan_once(self.tree, {}, "current_tree")
        self.assertEqual(status, 2)
        self.assertIsNone(result)
        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0].parent.exists())

    def test_unverified_scan_preserves_observed_count_but_cannot_approve(self):
        scans = reports([self.item])
        scans["current_tree"]["config_ok"] = False
        gate = self.result(scans, [self.receipt()])
        self.assertFalse(gate["pass"])
        self.assertEqual(gate["finding_count"], 1)
        self.assertEqual(gate["approved_count"], 0)
        self.assertEqual(gate["unresolved_count"], 1)
        self.assertFalse(gate["scans"]["current_tree"]["completed"])
        self.assertFalse(gate["scans"]["current_tree"]["config_verified"])
        self.assertEqual(gate["findings"][0]["blocker"], "scan_unverified")
        self.assertNotIn("Match", gate["findings"][0])

    def test_history_scope_requires_exact_head_and_complete_checkout(self):
        scope = history_scope(self.tree)
        self.assertEqual(scope["reachable_commit_count"], 2)
        self.assertEqual(scope["ref_count"], 1)
        self.assertRegex(scope["ref_snapshot_sha256"], r"^[a-f0-9]{64}$")
        with (
            patch.object(self.tree, "git", return_value=b"wrong\n"),
            self.assertRaises(ReviewError),
        ):
            history_scope(self.tree)

    def test_history_ref_drift_never_approves_even_clean_scan(self):
        scans = reports()
        scans["history"]["history_scope_verified"] = False
        gate = self.result(scans)
        self.assertFalse(gate["pass"])
        self.assertFalse(gate["scans"]["history"]["completed"])
        self.assertIn("history_scan_missing_failed_or_inconsistent", gate["blockers"])

    def test_history_timeout_is_bounded_without_reducing_scope(self):
        observed = []

        def fake_run(args, **kwargs):
            observed.append((args, kwargs["timeout"]))
            raise subprocess.TimeoutExpired(args, kwargs["timeout"])

        with (
            patch(
                "tools.review_gitleaks_findings.subprocess.run", side_effect=fake_run
            ),
            patch("tools.review_gitleaks_findings.tempfile.TemporaryDirectory") as temp,
            patch("tools.review_gitleaks_findings.os.chmod"),
        ):
            temp.return_value.__enter__.return_value = "/tmp/fixture"
            self.assertEqual(scan_once(self.tree, {}, "current_tree"), (-1, None))
            self.assertEqual(scan_once(self.tree, {}, "history"), (-1, None))
        self.assertEqual([timeout for _, timeout in observed], [600, 5400])
        self.assertIn("--log-opts=--all", observed[1][0])
        self.assertNotIn("--no-git", observed[1][0])

    def test_masked_context_mismatch_and_config_digest_block(self):
        altered = dict(self.item, Match="wrong REDACTED context")
        self.assertFalse(self.result(reports([altered]), [self.receipt()])["pass"])
        scans = reports([self.item])
        scans["current_tree"]["config_sha256"] = "0" * 64
        self.assertFalse(self.result(scans, [self.receipt()])["pass"])


if __name__ == "__main__":
    unittest.main()
