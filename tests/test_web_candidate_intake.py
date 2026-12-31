import json
import unittest
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from buddy.training.web_candidate_intake import _digest, _receipt_digest, prepare

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / "config/model-fleet-120-registry.json").read_text())
NOW = datetime(2026, 12, 28, tzinfo=UTC)
MODEL = REGISTRY["masterbot_models"][0]


def fixture(split="train", source="a"):
    review = {
        "schema": "dreamco.authorized_web_review.v1",
        "provider": "wikipedia",
        "source_id": source,
        "source_revision": "1",
        "overlap": {
            "shared_fivegrams": 0,
            "review_fivegrams": 7,
            "ownership_proof": False,
        },
        "source_sha256": source * 64,
        "rights_manifest_sha256": "b" * 64,
        "review_sha256": "c" * 64,
        "rights": {
            "license": "FIRST-PARTY-SYNTHETIC",
            "rights_reviewed": True,
            "training_consent": True,
            "provider_permission_ref": "fixture",
            "commercial_clearance_ref": "fixture",
            "sharealike_reviewed": False,
            "permission_ref": "local-authorized-fixture",
            "reviewer_ref": "local-fixture-reviewer",
            "attribution": "first-party fixture authored for this test",
            "expires_at": "2027-01-01T00:00:00Z",
            "permitted_uses": ["local_review", "training_candidate"],
        },
        "facts": ["Never export this source fact café"],
        "steps": ["Local synthetic step"],
        "rationale": "Local synthetic review",
        "split": split,
        "training_candidate_eligible": split == "train",
        "production_ready": False,
        "independently_verified": False,
        "raw_content_exported": False,
    }
    review["receipt_sha256"] = _receipt_digest(review)
    consent = {
        key: review[key]
        for key in (
            "receipt_sha256",
            "source_sha256",
            "rights_manifest_sha256",
            "review_sha256",
            "split",
        )
    }
    consent.update(
        model_id=MODEL["model_id"],
        model_version=MODEL["model_version"],
        language="rust",
        method="qlora",
        expires_at="2027-01-01T00:00:00Z",
        user_consented=True,
        registry_sha256=_digest(REGISTRY),
    )
    return review, consent


def rebind(review, consent):
    review.pop("receipt_sha256")
    review["receipt_sha256"] = _receipt_digest(review)
    consent["receipt_sha256"] = review["receipt_sha256"]


class WebCandidateIntakeTests(unittest.TestCase):
    def test_real_registry_candidate_and_holdout(self):
        r, c = fixture()
        h, hc = fixture("holdout", "d")
        result = prepare([r, h], [c, hc], REGISTRY, now=NOW)
        self.assertEqual(len(result["candidates"]), 1)
        self.assertTrue(result["candidates"][0]["signed_manifest_required"])
        self.assertFalse(result["candidates"][0]["full_weight_target_credit"])
        self.assertNotIn("Never export", str(result))
        summary = result["public_summary"]
        self.assertEqual(summary["holdouts_excluded"], 1)
        self.assertEqual(summary["languages"]["rust"], 1)
        self.assertEqual(summary["weight_updates"], 0)
        self.assertFalse(summary["training_authorized"])
        self.assertNotIn("sha256", str(summary))

    def test_digest_tamper_and_no_consent_fail(self):
        r, c = fixture()
        r["facts"].append("tampered")
        with self.assertRaises(PermissionError):
            prepare([r], [c], REGISTRY, now=NOW)
        r, c = fixture()
        c["user_consented"] = False
        with self.assertRaises(PermissionError):
            prepare([r], [c], REGISTRY, now=NOW)

    def test_expired_rights_and_expired_consent(self):
        r, c = fixture()
        r["rights"]["expires_at"] = "2026-01-01T00:00:00Z"
        rebind(r, c)
        with self.assertRaises(PermissionError):
            prepare([r], [c], REGISTRY, now=NOW)
        r, c = fixture()
        c["expires_at"] = "2026-01-01T00:00:00Z"
        with self.assertRaises(PermissionError):
            prepare([r], [c], REGISTRY, now=NOW)

    def test_split_leak_and_wrong_assignment_fail(self):
        r, c = fixture()
        h, hc = fixture("holdout")
        with self.assertRaises(PermissionError):
            prepare([r, h], [c, hc], REGISTRY, now=NOW)
        for key, value in (
            ("language", "unknown"),
            ("model_id", "fake"),
            ("split", "holdout"),
            ("method", "arbitrary"),
            ("model_version", "wrong"),
        ):
            altered = deepcopy(c)
            altered[key] = value
            with self.assertRaises(PermissionError):
                prepare([r], [altered], REGISTRY, now=NOW)

    def test_missing_rights_and_source_pin_fail(self):
        r, c = fixture()
        r["rights"]["permitted_uses"] = ["local_review"]
        rebind(r, c)
        with self.assertRaises(PermissionError):
            prepare([r], [c], REGISTRY, now=NOW)
        r, c = fixture()
        c["source_sha256"] = "e" * 64
        with self.assertRaises(PermissionError):
            prepare([r], [c], REGISTRY, now=NOW)


if __name__ == "__main__":
    unittest.main()
