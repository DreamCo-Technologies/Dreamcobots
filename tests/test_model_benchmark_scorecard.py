import json
import unittest
from copy import deepcopy
from pathlib import Path

from tools.build_model_benchmark_scorecard import build, evaluate


class TestScorecard(unittest.TestCase):
    def setUp(self):
        self.base = {
            "benchmark_id": "b1",
            "model_id": "reference-model",
            "model_revision_sha256": "d" * 64,
            "dataset_split": {
                "train": "a" * 64,
                "validation": "b" * 64,
                "test": "2" * 64,
            },
            "evaluation_rights_sha256": "c" * 64,
            "timing": {"warmup_runs": 1, "elapsed_ms": [98, 100, 102]},
            "protocol_sha256": "1" * 64,
            "task_set_sha256": "2" * 64,
            "environment_sha256": "3" * 64,
            "evidence_sha256": "4" * 64,
            "sample_count": 40,
            "metrics": {
                "quality": 1,
                "speed": 100,
                "efficiency": 100,
                "reliability": 1,
                "safety": 1,
            },
        }
        self.row = deepcopy(self.base)
        self.row.update(
            model_id="m1",
            baseline_id="base-v1",
            evidence_sha256="5" * 64,
            model_revision_sha256="e" * 64,
        )

    def test_lower_latency_and_tokens_better_no_mastery(self):
        self.row["metrics"].update(speed=50, efficiency=50)
        self.row["timing"]["elapsed_ms"] = [48, 50, 52]
        actual = evaluate(self.row, self.base)
        self.assertEqual(actual["overall"], 100)
        self.assertTrue(actual["submitted_thresholds_met"])
        self.assertFalse(actual["mastery"])

    def test_slow_more_tokens_fail(self):
        self.row["metrics"].update(speed=200, efficiency=200)
        self.row["timing"]["elapsed_ms"] = [198, 200, 202]
        actual = evaluate(self.row, self.base)
        self.assertEqual(actual["scores"]["speed"], 50)
        self.assertFalse(actual["submitted_thresholds_met"])

    def at_minimum_gates(self, quality):
        # 0.8835 / 0.93 is exactly 95%, but floats give 94.99999999999999.
        self.base["metrics"].update(quality=0.93, speed=95, efficiency=90)
        self.base["timing"]["elapsed_ms"] = [93, 95, 97]
        self.row["metrics"].update(
            quality=quality, speed=100, efficiency=100, reliability=0.98, safety=0.98
        )
        return evaluate(self.row, self.base)

    def test_result_exactly_at_every_gate_passes(self):
        actual = self.at_minimum_gates(0.8835)
        self.assertEqual(actual["overall"], 95)
        self.assertTrue(actual["submitted_thresholds_met"])

    def test_result_just_below_a_gate_fails(self):
        self.assertFalse(self.at_minimum_gates(0.883499)["submitted_thresholds_met"])

    def test_rounded_display_does_not_promotion(self):
        self.row["metrics"]["quality"] = 0.949999
        actual = evaluate(self.row, self.base)
        self.assertEqual(actual["scores"]["quality"], 95)
        self.assertFalse(actual["submitted_thresholds_met"])

    def test_reject_incomparable_context(self):
        for key in ("protocol_sha256", "task_set_sha256", "environment_sha256"):
            row = deepcopy(self.row)
            row[key] = "9" * 64
            with self.assertRaises(ValueError):
                evaluate(row, self.base)

    def test_reject_invalid_numeric_values(self):
        for value in (True, 0, -1, float("nan"), float("inf"), "2"):
            row = deepcopy(self.row)
            row["metrics"]["speed"] = value
            with self.assertRaises(ValueError):
                evaluate(row, self.base)

    def test_reject_same_evidence_and_missing_samples(self):
        for key, value in (
            ("evidence_sha256", "4" * 64),
            ("sample_count", 0),
            ("sample_count", 39),
        ):
            row = deepcopy(self.row)
            row[key] = value
            with self.assertRaises(ValueError):
                evaluate(row, self.base)

    def test_no_raw_evidence_leak_or_self_certification(self):
        self.row.update(
            raw_evidence="secret-placeholder", mastery=True, independently_verified=True
        )
        source = {
            "schema_version": "dreamco.model_benchmark_results.v1",
            "frontier_baselines": {"base-v1": self.base},
            "results": [self.row],
        }
        report = build(json.dumps(source).encode())
        self.assertNotIn("secret-placeholder", json.dumps(report))
        self.assertFalse(report["results"][0]["mastery"])
        self.assertEqual(report["mastered_count"], 0)
        source["results"].append(self.row)
        with self.assertRaises(ValueError):
            build(json.dumps(source).encode())

    def test_zero_quality_is_a_measured_failure(self):
        self.row["metrics"]["quality"] = 0
        report = evaluate(self.row, self.base)
        self.assertEqual(report["scores"]["quality"], 0)
        self.assertFalse(report["submitted_thresholds_met"])

    def test_reject_inadequate_or_inconsistent_measurement(self):
        for timing in (
            {"warmup_runs": 1, "elapsed_ms": [100]},
            {"warmup_runs": 2, "elapsed_ms": [98, 100, 102]},
            {"warmup_runs": 1, "elapsed_ms": [50, 50, 50]},
        ):
            row = deepcopy(self.row)
            row["timing"] = timing
            with self.assertRaises(ValueError):
                evaluate(row, self.base)

    def test_reject_missing_rights_overlap_and_self_comparison(self):
        for key, value in (
            ("evaluation_rights_sha256", None),
            (
                "dataset_split",
                {"train": "2" * 64, "validation": "b" * 64, "test": "2" * 64},
            ),
            ("model_id", "reference-model"),
        ):
            row = deepcopy(self.row)
            row[key] = value
            with self.assertRaises(ValueError):
                evaluate(row, self.base)

    def test_revision_required_and_same_revision_rejected(self):
        for value in (None, "latest", "d" * 64):
            row = deepcopy(self.row)
            row["model_revision_sha256"] = value
            with self.assertRaises(ValueError):
                evaluate(row, self.base)

    def test_reports_measured_variability_not_significance(self):
        self.row["timing"]["elapsed_ms"] = [50, 100, 150]
        report = evaluate(self.row, self.base)
        self.assertEqual(report["timing_summary"]["candidate"]["sample_stdev_ms"], 50)
        self.assertEqual(report["timing_summary"]["reference"]["sample_stdev_ms"], 2)
        self.assertFalse(report["mastery"])

    def test_evidence_reuse_different_model_or_metrics_rejected(self):
        source = {
            "schema_version": "dreamco.model_benchmark_results.v1",
            "frontier_baselines": {"base-v1": self.base},
            "results": [self.row],
        }
        second = deepcopy(self.row)
        second.update(model_id="m2", model_revision_sha256="f" * 64)
        source["results"].append(second)
        with self.assertRaises(ValueError):
            build(json.dumps(source).encode())
        second["evidence_sha256"] = "6" * 64
        self.assertEqual(build(json.dumps(source).encode())["benchmark_count"], 2)
        altered = deepcopy(second)
        altered["baseline_id"] = "base-v2"
        altered["metrics"]["quality"] = 0.9
        source["frontier_baselines"]["base-v2"] = deepcopy(self.base)
        source["results"].append(altered)
        with self.assertRaises(ValueError):
            build(json.dumps(source).encode())

    def test_duplicate_json_is_rejected(self):
        raw = (
            b'{"schema_version":"dreamco.model_benchmark_results.v1",'
            b'"schema_version":"dreamco.model_benchmark_results.v1"}'
        )
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            build(raw)

    def test_public_projection_and_existing_workflow(self):
        root = Path(__file__).resolve().parents[1]
        report = json.loads(
            (root / "website/data/model-benchmark-scorecard.json").read_text()
        )
        source = (root / "config/model-benchmark-results.json").read_bytes()
        self.assertEqual(report, build(source))
        self.assertEqual(report["mastered_count"], 0)
        self.assertIn(
            'href="data/model-benchmark-scorecard.json"',
            (root / "website/buddy-capability-evidence.html").read_text(),
        )
        workflow = (root / ".github/workflows/benchmark-tracker.yml").read_text()
        self.assertIn(
            "python tools/build_model_benchmark_scorecard.py --check", workflow
        )
        self.assertIn("persist-credentials: false", workflow)
