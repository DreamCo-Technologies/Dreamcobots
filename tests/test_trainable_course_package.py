import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from tools.export_trainable_course import build_course_package

class TrainableCoursePackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for name in ("manifest.json", "manifest.sig", "policy.pub", "recipe.json"):
            (self.root / name).write_text("{}\n", encoding="utf-8")
        (self.root / "tokenizer").mkdir()
        self.request = {
            "schema": "dreamco.trainable_course_package_request.v1",
            "course": {"course_id": "course-python-101", "title": "Python 101", "division_id": 12,
                       "learning_objectives": ["Write tested Python programs"]},
            "training": {"stage": "sft", "recipe": str(self.root / "recipe.json"), "tokenizer": str(self.root / "tokenizer")},
            "inputs": {"manifest": str(self.root / "manifest.json"), "signature": str(self.root / "manifest.sig"),
                       "public_key": str(self.root / "policy.pub")},
            "compute_budget": {"max_cost_usd": 25, "max_wall_hours": 3, "accelerator": "NVIDIA GPU", "max_gpu_memory_gb": 24},
            "rights_review": {"review_ticket": "RIGHTS-123", "reviewer": "reviewer@example.invalid",
                              "training_permission": "APPROVED_BY_SIGNED_DATASET_MANIFEST"}}
    def tearDown(self):
        self.temp.cleanup()
    def test_exports_preflight_package_without_training(self):
        preflight = {"schema": "dreamco.foundry.training_preflight.v1", "stages": ["sft"],
                     "authorized_train_records": {"sft": 4}, "excluded_splits": ["validation", "holdout"],
                     "weight_updates_started": False}
        with patch("tools.export_trainable_course.subprocess.run") as run:
            run.return_value.returncode, run.return_value.stdout, run.return_value.stderr = 0, json.dumps(preflight) + "\n", ""
            output = self.root / "out"
            result = build_course_package(self.request, output_dir=output)
        self.assertEqual(result["status"], "PREFLIGHT_PASSED_READY_FOR_EXPLICIT_GPU_JOB_APPROVAL")
        self.assertFalse(result["truth_boundary"]["training_started"])
        self.assertFalse(result["truth_boundary"]["weights_updated"])
        self.assertTrue((output / "course-package.json").is_file())
        self.assertTrue((output / "README.md").is_file())
        self.assertIn("--authorize-weight-updates", result["execution_command_template"])
    def test_rejects_missing_training_permission_before_preflight(self):
        request = json.loads(json.dumps(self.request))
        request["rights_review"]["training_permission"] = "PENDING"
        with patch("tools.export_trainable_course.subprocess.run") as run:
            with self.assertRaises(PermissionError):
                build_course_package(request, output_dir=self.root / "out")
        run.assert_not_called()
    def test_rejects_missing_signature_file(self):
        request = json.loads(json.dumps(self.request))
        request["inputs"]["signature"] = str(self.root / "missing.sig")
        with self.assertRaises(FileNotFoundError):
            build_course_package(request, output_dir=self.root / "out", run_preflight=False)
    def test_preflight_failure_never_exports_package(self):
        with patch("tools.export_trainable_course.subprocess.run") as run:
            run.return_value.returncode, run.return_value.stdout, run.return_value.stderr = 1, "", "invalid rights signature"
            with self.assertRaisesRegex(RuntimeError, "no optimizer steps"):
                build_course_package(self.request, output_dir=self.root / "out")
        self.assertFalse((self.root / "out" / "course-package.json").exists())
    def test_rejects_unknown_division_and_empty_curriculum(self):
        request = json.loads(json.dumps(self.request))
        request["course"]["division_id"] = 66
        with self.assertRaisesRegex(ValueError, "division_id"):
            build_course_package(request, output_dir=self.root / "out", run_preflight=False)
        request = json.loads(json.dumps(self.request))
        request["course"]["learning_objectives"] = []
        with self.assertRaisesRegex(ValueError, "learning objectives"):
            build_course_package(request, output_dir=self.root / "out", run_preflight=False)

if __name__ == "__main__":
    unittest.main()
