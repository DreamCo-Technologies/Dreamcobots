import importlib.util
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module

scheduler=load("gpu_job_scheduler",pathlib.Path("stages/05_model_foundry/gpu_job_scheduler.py"))
pipeline=load("synthetic_data_pipeline",pathlib.Path("stages/05_model_foundry/synthetic_data_pipeline.py"))

class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.job={"job_id":"run-1","division_id":4,"estimated_hours":2,"min_vram_gb":24,"budget_usd":8,"max_cost_usd":7,"max_runtime_hours":3,"authorization_reference":"APPROVED-RUN-1"}
        self.offers=[{"provider":"a","instance_type":"gpu-a","hourly_usd":4,"vram_gb":24,"relative_throughput":1,"available":True},{"provider":"b","instance_type":"gpu-b","hourly_usd":2,"vram_gb":48,"relative_throughput":1,"available":True}]
    def test_selects_cheapest_feasible(self):
        plan=scheduler.plan_job(self.job,self.offers)
        self.assertEqual(plan["selected_worker"]["provider"],"b")
        self.assertFalse(plan["provisioning_started"])
        self.assertFalse(plan["training_started"])
    def test_rejects_missing_approval(self):
        job=dict(self.job); job["authorization_reference"]=""
        with self.assertRaises(PermissionError): scheduler.plan_job(job,self.offers)
    def test_rejects_budget_overrun(self):
        with self.assertRaises(RuntimeError): scheduler.plan_job({**self.job,"budget_usd":1},self.offers)
    def test_queue_respects_priority_and_finite_worker_slots(self):
        offer={"provider":"gpu-cloud","instance_type":"gpu-24gb","hourly_usd":2,"vram_gb":24,"relative_throughput":1,"available":True,"slots":1}
        jobs=[{**self.job,"job_id":"low","priority":1},{**self.job,"job_id":"high","priority":10}]
        plan=scheduler.plan_queue(jobs,[offer])
        self.assertEqual([item["job_id"] for item in plan["scheduled_jobs"]],["high","low"])
        self.assertEqual(plan["scheduled_jobs"][0]["start_after_hours"],0.0)
        self.assertEqual(plan["scheduled_jobs"][1]["start_after_hours"],2.0)
        self.assertFalse(plan["training_started"])

    def test_queue_caps_initial_parallelism_at_twenty(self):
        offer={"provider":"gpu-cloud","instance_type":"gpu-80gb","hourly_usd":2,"vram_gb":80,"relative_throughput":1,"available":True,"slots":30}
        jobs=[{**self.job,"job_id":f"lane-{index:02d}","division_id":index+1,"estimated_hours":1,"max_runtime_hours":2} for index in range(25)]
        plan=scheduler.plan_queue(jobs,[offer])
        self.assertEqual(len(plan["scheduled_jobs"]),25)
        self.assertEqual(plan["max_parallel_jobs"],20)
        self.assertEqual(plan["available_parallel_slots"],20)
        self.assertEqual(plan["peak_parallel_jobs"],20)
        self.assertEqual(sum(item["start_after_hours"] == 0 for item in plan["scheduled_jobs"]),20)
        self.assertFalse(plan["training_started"])
        self.assertFalse(plan["provisioning_started"])

    def test_queue_rejects_parallelism_above_approved_ceiling(self):
        with self.assertRaisesRegex(ValueError,"between 1 and 20"):
            scheduler.plan_queue([self.job],self.offers,max_parallel_jobs=21)

class SyntheticPipelineTests(unittest.TestCase):
    def row(self,**kw):
        base={"id":"1","division_id":2,"category":"lesson","prompt":"Explain recursion","response":"A function calls itself.","training_permission":True,"rights_status":"APPROVED","teacher_output_rights":True,"privacy_review":"PASSED","quality_score":0.95}
        return {**base,**kw}
    def test_accepts_approved_and_rejects_unapproved(self):
        rows,counts=pipeline.filter_records([self.row(),self.row(id="2",training_permission=False)])
        self.assertEqual(len(rows),1); self.assertEqual(counts["rights_not_approved"],1)
    def test_rejects_pii_and_duplicates(self):
        rows,counts=pipeline.filter_records([self.row(response="Email me at person@example.com"),self.row(id="2"),self.row(id="3")])
        self.assertEqual(len(rows),1); self.assertEqual(counts["secret_or_personal_data"],1); self.assertEqual(counts["duplicate"],1)
    def test_mixture_is_deterministic(self):
        rows=[self.row(category="lesson"),self.row(id="2",category="exercise")]
        a=pipeline.build_mixture(rows,{"lesson":0.5,"exercise":0.5},seed=9)
        b=pipeline.build_mixture(rows,{"lesson":0.5,"exercise":0.5},seed=9)
        self.assertEqual(a,b)

if __name__=="__main__": unittest.main()
