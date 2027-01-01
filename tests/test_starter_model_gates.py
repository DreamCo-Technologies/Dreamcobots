"""Regression tests for the starter-model and course training gates (PR #21207 review).

Each test builds a small throwaway repository with its own rights registry, so the
real registry (still pending the owner's approval) is never touched or needed.
"""

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools/starter_model"))

import build_corpus
import courses
import rights
import train_tester

KEY = rights.APPROVAL_KEY
WORDS = (
    "check the spare tire before a long drive loosen each lug nut half a turn "
    "set the parking brake and place a wedge behind the wheel lift the car slowly "
    "read the pressure on the door sticker and fill the tire to that number"
).split()


def sentence(n: int) -> str:
    return " ".join(WORDS[(n * 7 + i * 3) % len(WORDS)] for i in range(12)) + f" (note {n})."


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def set_registry(root: Path, **changes) -> None:
    entry = {
        "status": "APPROVED_PROPRIETARY",
        "approved_by": "test-owner",
        "approved_at": "2027-01-01",
        "scope": "test fixture text only",
        "paths": [
            "docs/**/*.md",
            "website/data/dreamco-institute-programs.json",
            "website/data/division-jobs.json",
            "data/dreamco_training/division_curricula/*.json",
        ],
    }
    entry.update(changes)
    entry = {k: v for k, v in entry.items() if v is not None}
    write(
        root / "data/training/source_registry.json",
        json.dumps({"schema_version": 1, "sources": {KEY: entry}}),
    )


def fake_repo(tmp: Path) -> Path:
    for i in range(60):
        write(tmp / f"docs/guide-{i:02d}.md", "\n".join(sentence(i * 40 + j) for j in range(40)))
    write(
        tmp / "website/data/dreamco-institute-programs.json",
        json.dumps({"programs": [{"id": "division-tirecare", "name": "TireCare", "goal": "Change a tire safely."}]}),
    )
    write(tmp / "website/data/division-jobs.json", json.dumps({"sims": []}))
    write(
        tmp / "data/dreamco_training/division_curricula/tirecare.json",
        json.dumps({"lessons": [f"Course line {n}: " + sentence(9000 + n) for n in range(500)]}),
    )
    write(
        tmp / "config/bot-training-courses.json",
        json.dumps(
            {
                "courses": [
                    {
                        "id": "domain-tirecare",
                        "name": "TireCare",
                        "kind": "domain",
                        "limit": "Standard gates",
                        "program_ids": ["division-tirecare"],
                        "sources": ["data/dreamco_training/division_curricula/tirecare.json"],
                        "practice_job": None,
                    }
                ]
            }
        ),
    )
    set_registry(tmp)
    return tmp


def manifest_path(root: Path) -> Path:
    return root / "data/buddy-authorized-corpora/starter-v1-manifest.json"


def train(root: Path, steps: int = 15) -> None:
    train_tester.main(
        ["--confirm-authorized-training", "--steps", str(steps), "--vocab-size", "290",
         "--methods", "next_token", "--batch", "64"],
        root=root,
    )


class GateTests(unittest.TestCase):
    def setUp(self):
        self.root = fake_repo(Path(tempfile.mkdtemp()))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)

    # Finding 1: the manifest's rights flags come from the registry, never hardcoded.
    def test_corpus_build_fails_closed_and_records_the_approval_it_used(self):
        for change in ({"status": "PENDING_OWNER_APPROVAL"}, {"revoked_at": "2027-01-01"}, {"approved_by": None}):
            with self.subTest(change=change):
                set_registry(self.root, **change)
                with self.assertRaises(rights.RightsError):
                    build_corpus.build(20_000, root=self.root)
                self.assertFalse(manifest_path(self.root).exists())
        set_registry(self.root)
        manifest = build_corpus.build(20_000, root=self.root)
        registry_sha = hashlib.sha256(rights.registry_path(self.root).read_bytes()).hexdigest()
        for entry in manifest["corpora"] + manifest["holdout"]:
            self.assertEqual(entry["rights_approval"]["approved_by"], "test-owner")
            self.assertEqual(entry["rights_approval"]["registry_sha256"], registry_sha)
            self.assertEqual(entry["privacy_review_method"], "secret_like_text_scan")
        self.assertTrue(manifest["holdout"], "the fixture needs held-out text")

    def test_narrowed_approval_keeps_files_out_of_the_corpus(self):
        set_registry(self.root, paths=["docs/guide-0*.md"])
        manifest = build_corpus.build(20_000, root=self.root)
        used = manifest["source_files"]["train"] + manifest["source_files"]["holdout"]
        self.assertTrue(used)
        self.assertTrue(all(p.startswith("docs/guide-0") for p in used))
        with self.assertRaises(rights.RightsError):
            rights.authorize_sources(["docs/guide-15.md"], root=self.root)
        with self.assertRaises(rights.RightsError):
            rights.corpus_flags({"status": "PENDING_OWNER_APPROVAL"}, split="train", secret_scanned=True)

    def test_course_reads_nothing_outside_the_approval(self):
        course = json.loads((self.root / "config/bot-training-courses.json").read_text())["courses"][0]
        self.assertIn(courses.PROGRAMS_REL, courses.course_files(course))
        set_registry(self.root, paths=["data/dreamco_training/division_curricula/*.json"])
        with self.assertRaises(rights.RightsError) as caught:
            courses.course_text(course, self.root)
        self.assertIn("dreamco-institute-programs.json", str(caught.exception))

    # Finding 2: a cached tokenizer never skips the corpus check.
    def test_every_run_checks_the_corpus_even_with_a_cached_tokenizer(self):
        build_corpus.build(20_000, root=self.root)
        train(self.root)
        self.assertTrue((self.root / "artifacts/starter_model/tokenizer.json").exists())
        manifest = json.loads(manifest_path(self.root).read_text())

        set_registry(self.root, revoked_at="2027-01-02")
        with self.assertRaisesRegex(SystemExit, "revoked"):
            train(self.root)
        set_registry(self.root, approved_at="2027-02-01")
        with self.assertRaisesRegex(SystemExit, "different approval"):
            train(self.root)
        set_registry(self.root)

        held = self.root / manifest["holdout"][0]["path"]
        original = held.read_bytes()
        held.write_bytes(original + b" changed")
        with self.assertRaisesRegex(SystemExit, "held-out SHA-256 mismatch"):
            train(self.root)
        held.write_bytes(original)

        corpus = self.root / manifest["corpora"][0]["path"]
        corpus.write_bytes(corpus.read_bytes() + b" changed")
        with self.assertRaisesRegex(SystemExit, "SHA-256 mismatch"):
            train(self.root)
        build_corpus.build(20_000, root=self.root)

        moved = json.loads(manifest_path(self.root).read_text())
        outside = self.root / "elsewhere.txt"
        outside.write_bytes(corpus.read_bytes())
        moved["corpora"][0]["path"] = "data/buddy-authorized-corpora/../../elsewhere.txt"
        manifest_path(self.root).write_text(json.dumps(moved))
        with self.assertRaisesRegex(SystemExit, "escapes|inside"):
            train(self.root)

    # Finding 5: a kept checkpoint is re-scored on today's held-out text, and every number says so.
    def test_kept_checkpoint_is_rescored_on_the_current_holdout(self):
        build_corpus.build(20_000, root=self.root)
        train(self.root)
        report = json.loads((self.root / "artifacts/starter_model/report.json").read_text())
        first = report["methods"]["next_token"]
        self.assertEqual(first["holdout_sha256"], report["data"]["holdout_sha256"])
        self.assertIn("train_sha256", report["data"])

        # New held-out documents arrive; a run with no training keeps the old checkpoint.
        extra = [f"docs/new-{i:03d}.md" for i in range(400) if build_corpus.is_holdout(f"docs/new-{i:03d}.md")][:3]
        for rel in extra:
            write(self.root / rel, "\n".join(f"Fresh held-out line {rel} {n}." for n in range(30)))
        build_corpus.build(20_000, root=self.root)
        train(self.root, steps=0)
        report = json.loads((self.root / "artifacts/starter_model/report.json").read_text())
        kept = report["methods"]["next_token"]
        self.assertTrue(kept["holdout_changed_since_last_save"])
        self.assertEqual(kept["holdout_sha256"], report["data"]["holdout_sha256"])
        self.assertNotEqual(kept["holdout_sha256"], first["holdout_sha256"])
        self.assertNotEqual(kept["heldout_bits_per_byte"], first["heldout_bits_per_byte"])
        # The saved nats and bits describe the same measurement on the same text.
        bits = kept["heldout_nats_per_token"] / 0.6931471805599453 / report["data"]["bytes_per_token"]
        self.assertAlmostEqual(bits, kept["heldout_bits_per_byte"], places=2)

    # Findings 3 and 4: course checkpoints must match the tokenizer; first runs use the course's own baseline.
    def test_course_checkpoints_match_the_tokenizer_and_first_runs_use_the_course_holdout(self):
        build_corpus.build(20_000, root=self.root)
        train(self.root)
        starter_dir = self.root / "artifacts/starter_model"
        starter_meta = train_tester.read_meta(starter_dir / "next_token.npz")

        report = courses.run("domain-tirecare", 0, 0, self.root)
        self.assertFalse(report["improved_this_run"])
        self.assertEqual(report["kept_bits_per_byte"], report["starter_bits_per_byte"])
        self.assertNotEqual(report["kept_bits_per_byte"], round(starter_meta["best_bits_per_byte"], 4))

        report = courses.run("domain-tirecare", 0, 40, self.root)
        ckpt = self.root / "artifacts/courses/domain-tirecare/model.npz"
        if report["improved_this_run"]:
            meta = train_tester.read_meta(ckpt)
            self.assertNotIn("steps_total", meta, "course checkpoints don't carry the starter's scores")
            self.assertEqual(meta["holdout_sha256"], report["heldout_sha256"])
        else:
            model = train_tester.TinyLM(290)
            model.load(starter_dir / "next_token.npz")
            model.save(ckpt, {"course_steps": 1})

        # A course checkpoint from another tokenizer is set aside, not resumed.
        model = train_tester.TinyLM(290)
        model.load(ckpt)
        model.save(ckpt, train_tester.read_meta(ckpt) | {"tokenizer_sha256": "0" * 64})
        report = courses.run("domain-tirecare", 0, 0, self.root)
        self.assertIn("different tokenizer", report["checkpoint_rejected"])
        self.assertEqual(report["course_steps_total"], 0)

        # A starter checkpoint from another tokenizer stops the course before it trains or scores.
        model = train_tester.TinyLM(290)
        meta = model.load(starter_dir / "next_token.npz")
        model.save(starter_dir / "next_token.npz", meta | {"tokenizer_sha256": "0" * 64})
        with self.assertRaisesRegex(SystemExit, "Retrain the starter"):
            courses.run("domain-tirecare", 0, 0, self.root)


if __name__ == "__main__":
    unittest.main()
