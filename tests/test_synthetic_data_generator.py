import base64
import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
ROOT=pathlib.Path(__file__).resolve().parents[1]
STAGE=ROOT/"stages/05_model_foundry"
sys.path.insert(0,str(STAGE))
from guardrails import canonical_json
spec=importlib.util.spec_from_file_location("synthetic_data_generator",STAGE/"synthetic_data_generator.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
class TeacherRightsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.temp.name)
        self.private=Ed25519PrivateKey.generate()
        self.public=self.private.public_key()
        self.payload={"schema":"dreamco.teacher_output_rights.v1","model_id":"org/model","revision":"a"*40,"permitted_uses":["commercial_training"],"policy_decision_id":"RIGHTS-123","approved_by":"policy-owner","expires_at":(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()}
        self.payload_path=self.root/"rights.json"; self.payload_path.write_text(json.dumps(self.payload))
        self.signature_path=self.root/"rights.sig"; self.signature_path.write_text(base64.b64encode(self.private.sign(canonical_json(self.payload))).decode())
        self.key_path=self.root/"public.pem"; self.key_path.write_bytes(self.public.public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo))
    def tearDown(self): self.temp.cleanup()
    def test_valid_ed25519_teacher_rights_attestation(self):
        verified=module.verify_teacher_rights(self.payload_path,self.signature_path,self.key_path)
        self.assertEqual(verified["policy_decision_id"],"RIGHTS-123")
    def test_noncommercial_teacher_output_permission_is_rejected(self):
        self.payload["permitted_uses"]=["research_only"]; self.payload_path.write_text(json.dumps(self.payload))
        self.signature_path.write_text(base64.b64encode(self.private.sign(canonical_json(self.payload))).decode())
        with self.assertRaises(PermissionError): module.verify_teacher_rights(self.payload_path,self.signature_path,self.key_path)
if __name__=="__main__": unittest.main()
