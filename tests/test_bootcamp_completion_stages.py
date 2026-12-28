import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

clean = load("clean", "stages/02_clean_room_synth/clean_room.py")
learn = load("learn", "stages/03_learning_engine/learning_engine.py")
matrix = load("matrix", "stages/04_division_matrix/division_matrix.py")
foundry = load("foundry", "stages/05_model_foundry/holdout.py")
dash = load("dash", "stages/07_dashboard/dashboard.py")

class TestCompletionStages(unittest.TestCase):
    def test_clean_room_contract_and_similarity(self):
        guide = {"guide_id":"g1","title":"Original lesson","learning_objectives":["Explain a process"],"lesson":"Write a new explanation.","practice_lab":"Use synthetic data.","assessment":"Solve a new case.","safety_notes":["No live actions"]}
        self.assertEqual(clean.validate_guide(guide), [])
        copied = "g1 Original lesson Explain a process Write a new explanation. Use synthetic data. Solve a new case. No live actions"
        self.assertFalse(clean.clean_room_gate(guide, [copied])["accepted"])
        rejected = clean.clean_room_gate(guide, [])
        self.assertFalse(rejected["accepted"])
        self.assertIn("missing_reference_corpus", rejected["validation_errors"])

    def test_learning_requires_lab_and_teachback_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            engine = learn.LearningEngine(Path(directory) / "p.db")
            with self.assertRaises(ValueError):
                engine.record_teach_back("l","g",.9,{"reviewer":"r","unseen_question_id":"q"})
            self.assertEqual(engine.record_lab("l","g",.9,{"sandbox_run_id":"run1"}),"LAB_PASSED")
            self.assertEqual(engine.record_teach_back("l","g",.9,{"reviewer":"r","unseen_question_id":"q"}),"TEACH_BACK_VERIFIED")
            engine.close()

    def test_division_matrix_enumerates_all_120_independent_divisions(self):
        out = matrix.build_matrix(ROOT / "config/generated/canonical-120-division-catalog.json",
                                  ROOT / "config/dreamco-division-curricula-manifest.json")
        self.assertEqual(out["division_count"],120)
        self.assertEqual(out["masterbot_division_count"],65)
        self.assertEqual(out["domain_division_count"],55)
        self.assertEqual(out["inventory_scope"],"all_120_divisions")
        self.assertEqual(len({row["division_id"] for row in out["divisions"]}),120)
        self.assertEqual(out["mapped_curricula"],55)
        self.assertEqual(out["verified_onet_mappings"],0)
        self.assertTrue(all(row["onet_mapping_status"]=="unverified_not_mapped" for row in out["divisions"]))
        self.assertTrue(all(row["curriculum_status"]=="not_yet_mapped" for row in out["divisions"] if row["division_type"]=="masterbot"))

    def test_holdout_is_deterministic_and_disjoint(self):
        tasks=[{"task_id":f"t{i}","prompt":str(i)} for i in range(100)]
        first=foundry.split_tasks(tasks); second=foundry.split_tasks(tasks)
        self.assertEqual(first,second)
        train,validation,holdout=map(set,(first["train_ids"],first["validation_ids"],first["holdout_ids"]))
        self.assertFalse(train&validation); self.assertFalse(train&holdout); self.assertFalse(validation&holdout)
        self.assertEqual(train|validation|holdout,{row["task_id"] for row in tasks})

    def test_dashboard_reports_120_divisions_without_unproven_training(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path=Path(directory)/"p.db"
            engine=learn.LearningEngine(db_path); engine.close()
            result=dash.build_dashboard(ROOT/"config/generated/canonical-120-division-catalog.json",
                                        db_path,Path(directory)/"truth.json")
            self.assertEqual(result["canonical_divisions"],120)
            self.assertEqual(result["masterbot_divisions"],65)
            self.assertEqual(result["domain_divisions"],55)
            self.assertEqual(result["inventory_scope"],"all_120_divisions")
            self.assertFalse(result["trained_model_claim"])

if __name__=="__main__":
    unittest.main()
