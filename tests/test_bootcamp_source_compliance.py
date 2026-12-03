from __future__ import annotations
import sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.bootcamp.freecodecamp_github_ingest import challenge_record, is_allowed_path, parse_front_matter, split_sections
from tools.bootcamp.cleanroom_overlap import scan
class FreeCodeCampIngestTests(unittest.TestCase):
    def test_only_english_curriculum_markdown_is_allowed(self):
        self.assertTrue(is_allowed_path("curriculum/challenges/english/blocks/example/challenge.md"))
        self.assertFalse(is_allowed_path("curriculum/challenges/espanol/example.md"))
        self.assertFalse(is_allowed_path("curriculum/challenges/english/assets/logo.md"))
        self.assertFalse(is_allowed_path("curriculum/challenges/english/example-video.md"))
        self.assertFalse(is_allowed_path("curriculum/challenges/english/blocks/top-the-box-model/challenge.md"))
        self.assertFalse(is_allowed_path("curriculum/challenges/english/blocks/project-euler/challenge.md"))
        self.assertFalse(is_allowed_path("news/example.md"))
    def test_sections_and_front_matter_are_parsed(self):
        raw = """---
id: abc123
title: Example challenge
challengeType: 1
---
# --description--

Explain the task.

## --seed--

const answer = 42;

## --text--

What is the answer?

### --tests--

assert.equal(1, 1);
"""
        metadata, sections = parse_front_matter(raw), split_sections(raw)
        self.assertEqual(metadata["id"], "abc123")
        self.assertIn("Explain the task.", sections["description"])
        self.assertIn("assert.equal", sections["tests"])
        self.assertIn("What is the answer?", sections["text"])
        record = challenge_record("curriculum/challenges/english/blocks/example/abc123.md", raw, "a"*40, "b"*64)
        self.assertIn("const answer", record["starter_code"])
    def test_missing_solution_is_never_fabricated(self):
        raw = """---
id: abc123
title: Example challenge
challengeType: 1
---
# --description--

Write a function that adds two values.
"""
        record = challenge_record("curriculum/challenges/english/blocks/example/abc123.md", raw, "a"*40, "b"*64)
        self.assertIsNotNone(record); self.assertIsNone(record["target_solution"])
        self.assertFalse(record["training_approved"])
        self.assertEqual(record["solution_status"], "not_present_or_not_independently_verified")
    def test_separately_licensed_odin_content_is_excluded(self):
        raw = """---
id: abc123
---
# --description--

Study The Odin Project materials before completing this challenge.
"""
        record = challenge_record("curriculum/challenges/english/blocks/example/abc123.md", raw, "a"*40, "b"*64)
        self.assertIsNone(record)

    def test_external_urls_and_embedded_images_are_removed(self):
        raw = """---
id: abc123
---
# --description--

Read [the external guide](https://example.com/guide) and see ![logo](https://example.com/a.png).
"""
        record = challenge_record("curriculum/challenges/english/blocks/example/abc123.md", raw, "a"*40, "b"*64)
        self.assertNotIn("https://example.com", record["instruction"])
        self.assertNotIn("a.png", record["instruction"])
class CleanRoomTests(unittest.TestCase):
    def test_overlap_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); authored=root/"authored"; reference=root/"reference"
            authored.mkdir(); reference.mkdir()
            copied=" ".join(f"token{i}" for i in range(60))
            (reference/"source.md").write_text(copied, encoding="utf-8")
            (authored/"copied.md").write_text(copied, encoding="utf-8")
            result=scan(authored, reference, ngram_size=5, threshold=0.08, minimum_shared=8)
            self.assertFalse(result["screening_passed"]); self.assertGreater(result["finding_count"], 0)
            self.assertFalse(result["ownership_or_legal_clearance"])
    def test_unrelated_content_has_no_overlap_finding(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); authored=root/"authored"; reference=root/"reference"
            authored.mkdir(); reference.mkdir()
            (reference/"source.md").write_text(" ".join(f"alpha{i}" for i in range(80)), encoding="utf-8")
            (authored/"original.md").write_text(" ".join(f"bravo{i}" for i in range(80)), encoding="utf-8")
            result=scan(authored, reference, ngram_size=5, threshold=0.08, minimum_shared=8)
            self.assertTrue(result["screening_passed"]); self.assertEqual(result["finding_count"], 0)
if __name__ == "__main__": unittest.main()
