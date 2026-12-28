import base64
import hashlib
import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
ROOT=pathlib.Path(__file__).resolve().parents[1]
STAGE=ROOT/"stages/05_model_foundry"
sys.path.insert(0,str(STAGE))
from guardrails import canonical_json
spec=importlib.util.spec_from_file_location("verify_independent_benchmark",STAGE/"verify_independent_benchmark.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
class IndependentBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=pathlib.Path(self.temp.name)
        self.key=Ed25519PrivateKey.generate()
        self.report={"schema":"dreamco.foundry.teacher_student_benchmark.v1","holdout_used_for_training":False,"teacher":{"examples":20,"exact_match":0.8},"student":{"examples":20,"exact_match":0.79},"student_minus_teacher_exact_match":-0.01,"independent_verification":"NOT_YET_ATTESTED","commercial_release_eligible":False}
        self.report_path=self.root/"report.json"; self.report_path.write_text(json.dumps(self.report,sort_keys=True))
        self.attestation={"schema":"dreamco.foundry.independent_benchmark_attestation.v1","report_sha256":hashlib.sha256(self.report_path.read_bytes()).hexdigest(),"reviewer_id":"external-evaluator-1","reviewer_role":"INDEPENDENT_EVALUATOR","policy_decision_id":"EVAL-APPROVAL-1","approved":True,"max_allowed_regression":0.02}
        self.attestation_path=self.root/"attestation.json"; self.attestation_path.write_text(json.dumps(self.attestation))
        self.signature_path=self.root/"attestation.sig"; self.signature_path.write_text(base64.b64encode(self.key.sign(canonical_json(self.attestation))).decode())
        self.public_key_path=self.root/"public.pem"; self.public_key_path.write_bytes(self.key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo))
    def tearDown(self): self.temp.cleanup()
    def test_valid_independent_attestation_marks_report_verified(self):
        result=module.verify_attestation(self.report_path,self.attestation_path,self.signature_path,self.public_key_path)
        self.assertEqual(result["independent_verification"],"ATTESTED")
        self.assertFalse(result["commercial_release_eligible"])
    def test_report_tampering_is_rejected(self):
        self.report["student_minus_teacher_exact_match"]=0.1
        self.report_path.write_text(json.dumps(self.report,sort_keys=True))
        with self.assertRaises(PermissionError): module.verify_attestation(self.report_path,self.attestation_path,self.signature_path,self.public_key_path)
    def test_regression_beyond_tolerance_is_rejected(self):
        self.report["student_minus_teacher_exact_match"]=-0.2
        self.report_path.write_text(json.dumps(self.report,sort_keys=True))
        self.attestation["report_sha256"]=hashlib.sha256(self.report_path.read_bytes()).hexdigest()
        self.attestation_path.write_text(json.dumps(self.attestation))
        self.signature_path.write_text(base64.b64encode(self.key.sign(canonical_json(self.attestation))).decode())
        with self.assertRaises(PermissionError): module.verify_attestation(self.report_path,self.attestation_path,self.signature_path,self.public_key_path)
if __name__=="__main__": unittest.main()
