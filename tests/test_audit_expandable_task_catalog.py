import copy
import json
import unittest
from pathlib import Path

from tools.audit_expandable_task_catalog import audit

ROOT = Path(__file__).resolve().parents[1]


class ExpandableTaskCatalogTest(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads(
            (ROOT / "config/buddy-expandable-task-catalog.json").read_text()
        )
        self.reference = json.loads(
            (ROOT / "config/huggingface-task-taxonomy.json").read_text()
        )

    def test_actual_baseline_and_preserved_rows(self):
        self.assertEqual(
            audit(self.catalog, self.reference),
            {"count": 100, "preserved": 37, "errors": []},
        )
        rows = self.catalog["task_families"]
        self.assertEqual(
            sum(r["origin"] == "hf_current_task_addition" for r in rows), 13
        )
        self.assertEqual(sum(r["origin"] == "dreamco_extension" for r in rows), 50)

    def test_current_official_task_page_coverage(self):
        # HF official Tasks page observed 2026-12-28, not model/dataset filters.
        official = {
            "any-to-any",
            "audio-text-to-text",
            "document-question-answering",
            "visual-document-retrieval",
            "image-text-to-text",
            "image-text-to-image",
            "image-text-to-video",
            "video-text-to-text",
            "visual-question-answering",
            "feature-extraction",
            "fill-mask",
            "question-answering",
            "sentence-similarity",
            "summarization",
            "table-question-answering",
            "text-classification",
            "text-generation",
            "text-ranking",
            "token-classification",
            "translation",
            "zero-shot-classification",
            "depth-estimation",
            "image-classification",
            "image-feature-extraction",
            "image-segmentation",
            "image-to-image",
            "image-to-text",
            "image-to-video",
            "keypoint-detection",
            "mask-generation",
            "object-detection",
            "video-classification",
            "text-to-image",
            "text-to-video",
            "unconditional-image-generation",
            "video-to-video",
            "zero-shot-image-classification",
            "zero-shot-object-detection",
            "text-to-3d",
            "image-to-3d",
            "audio-classification",
            "audio-to-audio",
            "automatic-speech-recognition",
            "text-to-speech",
            "tabular-classification",
            "tabular-regression",
            "reinforcement-learning",
        }
        self.assertEqual(len(official), 47)
        baseline = {
            row["id"]
            for row in self.catalog["task_families"]
            if row["origin"] != "dreamco_extension"
        }
        self.assertEqual(
            baseline,
            official
            | {
                "text2text-generation",
                "background-removal",
                "zero-shot-audio-classification",
            },
        )

    def test_catalog_is_not_a_cap(self):
        row = copy.deepcopy(self.catalog["task_families"][-1])
        row["id"] = "new-test-category"
        self.catalog["task_families"].append(row)
        self.catalog["task_family_count"] += 1
        self.assertFalse(audit(self.catalog, self.reference)["errors"])

    def test_fail_closed(self):
        self.catalog["task_families"][0]["training_authorized"] = True
        self.catalog["task_families"].pop()
        self.assertTrue(audit(self.catalog, self.reference)["errors"])


if __name__ == "__main__":
    unittest.main()
