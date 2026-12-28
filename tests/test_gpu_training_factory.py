import json, tempfile, unittest
from pathlib import Path
from tools.gpu_job_scheduler import plan_queue, estimate_job
from tools.build_training_dataset import compile_mixture, validate_record

class GPUQueueTests(unittest.TestCase):
    def test_cost_ceiling_and_authorization_gates(self):
        jobs=[
          {"job_id":"a","authorization_status":"SIGNED_APPROVED","run_ticket":"R1","rights_status":"VERIFIED","dataset_manifest_sha256":"a"*64,"estimated_gpu_hours":2,"max_cost_usd":3,"class":"course"},
          {"job_id":"b","authorization_status":"PENDING","estimated_gpu_hours":1,"max_cost_usd":10}]
        plan=plan_queue(jobs,provider="runpod",budget_usd=10)
        self.assertEqual([x["job_id"] for x in plan["selected"]],["a"])
        self.assertEqual(len(plan["blocked"]),1)
        self.assertFalse(plan["truth_boundary"]["jobs_dispatched"])
    def test_queue_global_budget(self):
        base={"authorization_status":"SIGNED_APPROVED","run_ticket":"R","rights_status":"VERIFIED","dataset_manifest_sha256":"b"*64,"estimated_gpu_hours":0.5,"max_cost_usd":10}
        plan=plan_queue([{**base,"job_id":"1"},{**base,"job_id":"2"}],provider="runpod",budget_usd=0.5)
        self.assertEqual(len(plan["selected"]),1)
        self.assertEqual(len(plan["blocked"]),1)
    def test_rejects_bad_costs(self):
        with self.assertRaises(ValueError): estimate_job({"estimated_gpu_hours":-1},"runpod")
    def test_dataset_compiler_filters_unapproved_and_bad_synthetic(self):
        rows=[
          {"record_id":"1","prompt":"Explain a concept","response":"A sufficiently detailed answer.","division_id":2,"source_kind":"dreamco_original","source_ref":"repo:path","rights_status":"APPROVED","training_permission":"GRANTED","ai_training_allowed":True,"rights_evidence_ref":"rights-1","approved_by":"owner","source_sha256":"c"*64},
          {"record_id":"2","prompt":"Prompt","response":"Synthetic output with enough words.","division_id":2,"source_kind":"synthetic","source_ref":"teacher","rights_status":"APPROVED","training_permission":"GRANTED","ai_training_allowed":True,"rights_evidence_ref":"rights-2","approved_by":"owner","source_sha256":"d"*64,"teacher_model_id":"m","teacher_output_rights_ref":"r","generator_version":"v1","quality_review":"PASS"},
          {"record_id":"3","prompt":"Prompt","response":"Unapproved text long enough","division_id":2,"source_kind":"licensed","source_ref":"x","rights_status":"PENDING","training_permission":"NOT_GRANTED"}]
        with tempfile.TemporaryDirectory() as d:
            inp=Path(d)/"in.jsonl"; out=Path(d)/"out.jsonl"
            inp.write_text("\n".join(json.dumps(x) for x in rows)+"\n")
            report=compile_mixture(inp,out,division_id=2)
            self.assertEqual(report["output_records"],2); self.assertEqual(report["rejected_records"],1)
            self.assertEqual(len(out.read_text().splitlines()),2)
    def test_synthetic_requires_teacher_rights_and_quality(self):
        row={"record_id":"s","prompt":"p","response":"A long enough answer here.","division_id":1,"source_kind":"synthetic","source_ref":"s","rights_status":"APPROVED","training_permission":"GRANTED"}
        self.assertIn("synthetic_missing_teacher_output_rights_ref",validate_record(row))
if __name__=="__main__": unittest.main()
