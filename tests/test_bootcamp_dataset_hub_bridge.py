import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from buddy.bootcamp.dataset_hub_bridge import (
    record_google_discoveries,
    record_source_candidate,
    register_clean_room_lesson,
)
from buddy.bootcamp.source_registry import SourceKind, SourceRecord
from buddy.datasets.hub import DatasetHub, DatasetPolicyError


def bootcamp_source():
    raw = b"Original DreamCo lesson source"
    return SourceRecord(
        source_id="dreamco-lesson-001",
        kind=SourceKind.BOOTCAMP,
        title="DreamCo lesson",
        uri="https://dreamco.example/lesson/001",
        license_id="proprietary",
        rights_basis="DreamCo authored and owns this lesson",
        commercial_use=True,
        redistribution_allowed=False,
        permission_evidence="dreamco-authorship:lesson-001",
        content_sha256=hashlib.sha256(raw).hexdigest(),
        retrieved_at="2026-12-02T00:00:00Z",
        terms_reviewed_at="2026-12-02T00:00:00Z",
        owner_or_author="DreamCo Technologies",
    )


def lesson_rows(source, review_id="clean-room-review:lesson-001"):
    base = {
        "masterbot_id": 1,
        "category": "study_guides",
        "source_id": source.source_id,
        "source_revision": source.revision_id,
        "source_content_sha256": source.content_sha256,
        "clean_room_review_id": review_id,
    }
    return [
        {**base, "split": "train", "clean_room_lesson_id": "lesson-train-1", "text": "Train lesson"},
        {**base, "split": "validation", "clean_room_lesson_id": "lesson-validation-1", "text": "Validation lesson"},
        {**base, "split": "test", "clean_room_lesson_id": "lesson-test-1", "text": "Test lesson"},
    ]


def approval_card(source):
    return {
        "dataset_id": "dreamco-cleanroom-001",
        "name": "DreamCo clean-room lesson",
        "owner": "DreamCo Technologies",
        "license_url": "https://dreamco.example/rights/lesson-001",
        "rights_evidence": "rights-review:lesson-001",
        "owner_approval_id": "owner-approval:lesson-001",
        "clean_room_review_id": "clean-room-review:lesson-001",
        "source_id": source.source_id,
        "source_url": source.uri,
        "source_content_sha256": source.content_sha256,
        "source_revision": source.revision_id,
        "primary_masterbot_id": 1,
        "training_approved": True,
        "rights_status": "VERIFIED",
        "ai_training_allowed": True,
        "content_rights_verified": True,
        "privacy_review": "PASSED",
        "owner_assignment_verified": True,
        "contributor_rights_verified": True,
    }


class DatasetHubBridgeTests(unittest.TestCase):
    def test_source_candidate_is_metadata_only_and_not_training_approved(self):
        with tempfile.TemporaryDirectory() as temp:
            hub = DatasetHub(temp)
            source = bootcamp_source()
            result = record_source_candidate(hub, source, 1, "DreamCo lesson")
            self.assertFalse(result["content_stored"])
            rows = hub.external_candidates(1)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["rights_status"], "TRAINING_CANDIDATE")
            metadata = rows[0]["metadata"]["metadata"]
            self.assertFalse(metadata["content_stored"])
            self.assertEqual(metadata["content_sha256"], source.content_sha256)

    def test_google_results_are_recorded_as_discovery_only(self):
        with tempfile.TemporaryDirectory() as temp:
            hub = DatasetHub(temp)
            recorded = record_google_discoveries(hub, [
                {"title": "Article", "uri": "https://publisher.example/article", "publisher": "Publisher"},
                {"title": "Unsafe", "uri": "http://publisher.example/article"},
            ], 1, "science")
            self.assertEqual(len(recorded), 1)
            candidate = hub.external_candidates(1)[0]
            self.assertEqual(candidate["rights_status"], "DISCOVERY_ONLY")
            self.assertEqual(candidate["source"], "google_search")

    def test_clean_room_lesson_registers_with_split_hashes_and_final_hub_gates(self):
        with tempfile.TemporaryDirectory() as temp:
            hub = DatasetHub(Path(temp) / "hub")
            source = bootcamp_source()
            lesson_file = Path(temp) / "clean-room.jsonl"
            rows = lesson_rows(source)
            lesson_file.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                encoding="utf-8",
            )
            result = register_clean_room_lesson(
                hub, source, 1, lesson_file, approval_card(source)
            )
            self.assertEqual(result["training_status"], "APPROVED_PENDING_TRAINING")
            self.assertTrue(result["training_approved"])
            self.assertEqual(result["source_content_sha256"], source.content_sha256)
            self.assertEqual(set(result["split_manifest"]), {
                "train_sha256", "validation_sha256", "test_sha256"
            })
            stored = hub.get(result["dataset_id"], result["version"])
            self.assertEqual(stored["content_sha256"], hashlib.sha256(lesson_file.read_bytes()).hexdigest())

    def test_clean_room_ingestion_rejects_wrong_source_hash_and_duplicate_lesson_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            hub = DatasetHub(Path(temp) / "hub")
            source = bootcamp_source()
            lesson_file = Path(temp) / "bad.jsonl"
            rows = lesson_rows(source)
            rows[0]["source_content_sha256"] = "0" * 64
            lesson_file.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            with self.assertRaisesRegex(DatasetPolicyError, "source content hash"):
                register_clean_room_lesson(hub, source, 1, lesson_file, approval_card(source))
            rows = lesson_rows(source)
            rows[1]["clean_room_lesson_id"] = rows[0]["clean_room_lesson_id"]
            lesson_file.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            with self.assertRaisesRegex(DatasetPolicyError, "unique clean-room lesson ID"):
                register_clean_room_lesson(hub, source, 1, lesson_file, approval_card(source))

    def test_hugging_face_apache_dataset_can_register_after_exact_revision_and_gated_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            hub = DatasetHub(Path(temp) / "hub")
            raw = b"HF dataset source bytes"
            source = SourceRecord(
                source_id="hf-owner-dataset",
                kind=__import__("buddy.bootcamp.source_registry", fromlist=["SourceKind"]).SourceKind.HUGGING_FACE,
                title="HF dataset",
                uri="https://huggingface.co/datasets/owner/dataset",
                license_id="apache-2.0",
                rights_basis="Dataset card license and owner approval",
                commercial_use=True,
                redistribution_allowed=True,
                permission_evidence="https://huggingface.co/datasets/owner/dataset",
                content_sha256=hashlib.sha256(raw).hexdigest(),
                retrieved_at="2026-12-02T00:00:00Z",
                terms_reviewed_at="2026-12-02T00:00:00Z",
                owner_or_author="Dataset owner",
                attribution_text="Dataset owner",
                revision_id="a" * 40,
                access_gated=True,
                gated_access_approved=True,
            )
            lesson_file = Path(temp) / "hf-clean-room.jsonl"
            rows = lesson_rows(source)
            lesson_file.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                encoding="utf-8",
            )
            card = approval_card(source)
            card.update({
                "dataset_id": "hf-cleanroom-001",
                "owner": "DreamCo Technologies",
                "license_url": "https://www.apache.org/licenses/LICENSE-2.0",
                "owner_approval_id": "owner-approval:hf-dataset-1",
                "rights_evidence": "rights-review:hf-dataset-1",
            })
            result = register_clean_room_lesson(hub, source, 1, lesson_file, card)
            self.assertEqual(result["training_status"], "APPROVED_PENDING_TRAINING")
            self.assertEqual(result["source"], "huggingface")
            self.assertEqual(result["license"], "apache-2.0")
            self.assertEqual(result["source_revision"], "a" * 40)

    def test_share_alike_source_cannot_bypass_dataset_hub_license_policy(self):
        with tempfile.TemporaryDirectory() as temp:
            hub = DatasetHub(Path(temp) / "hub")
            source = SourceRecord(
                source_id="wiki-1", kind=SourceKind.WIKIPEDIA,
                title="Wikipedia article", uri="https://en.wikipedia.org/wiki/Example",
                license_id="CC BY-SA 4.0", rights_basis="Wikipedia text license",
                commercial_use=True, redistribution_allowed=True,
                permission_evidence="https://creativecommons.org/licenses/by-sa/4.0/",
                content_sha256=hashlib.sha256(b"wiki").hexdigest(),
                retrieved_at="2026-12-02T00:00:00Z",
                terms_reviewed_at="2026-12-02T00:00:00Z",
                owner_or_author="Wikipedia contributors", attribution_text="Wikipedia contributors",
                revision_id="12345", share_alike_required=True,
                share_alike_review_evidence="rights-review:wiki-1",
            )
            lesson_file = Path(temp) / "wiki.jsonl"
            lesson_file.write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(DatasetPolicyError, "did not approve training"):
                register_clean_room_lesson(hub, source, 1, lesson_file, approval_card(source))


if __name__ == "__main__":
    unittest.main()
