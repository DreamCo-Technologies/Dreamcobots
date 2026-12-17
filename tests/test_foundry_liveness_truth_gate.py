"""CPU tests proving that all four signed Foundry signals are mandatory."""
import base64, hashlib, os, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from buddy.foundry.liveness_truth_gate import evaluate_foundry_truth
from buddy.training.training_gate import canonical_json

class LivenessGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        self.key = Ed25519PrivateKey.generate(); self.eval_key = Ed25519PrivateKey.generate()
        self.pub = self.key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo); self.eval_pub = self.eval_key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
        os.environ["BUDDY_FOUNDRY_WORKER_PUBLIC_KEY_SHA256"] = hashlib.sha256(self.pub).hexdigest(); os.environ["BUDDY_FOUNDRY_EVALUATOR_PUBLIC_KEY_SHA256"] = hashlib.sha256(self.eval_pub).hexdigest()
        self.ids = ["masterbot_001", "domain_001"]
        (self.root/"artifacts/foundry_truth").mkdir(parents=True)
        (self.root/"artifacts/foundry_truth/worker_public_key.pem").write_bytes(self.pub)
        for mid in self.ids:
            d=self.root/"artifacts/telemetry"/mid; d.mkdir(parents=True)
            (d/"worker_public_key.pem").write_bytes(self.pub); (d/"evaluator_public_key.pem").write_bytes(self.eval_pub)
    def tearDown(self):
        self.tmp.cleanup(); os.environ.pop("BUDDY_FOUNDRY_WORKER_PUBLIC_KEY_SHA256", None); os.environ.pop("BUDDY_FOUNDRY_EVALUATOR_PUBLIC_KEY_SHA256", None)
    def sign(self, rel, value, sigrel):
        p=self.root/rel; p.parent.mkdir(parents=True,exist_ok=True); raw=canonical_json(value); p.write_bytes(raw)
        (self.root/sigrel).write_text(base64.b64encode((self.eval_key if "/eval_receipt." in rel else self.key).sign(raw)).decode("ascii"), encoding="ascii")
    def heartbeat(self):
        self.sign("artifacts/foundry_truth/worker_heartbeat.json",
            {"schema":"dreamco.foundry.runtime-proof.v1","host_id":"remote-worker","worker_pid":1234,
             "timestamp_utc":datetime.now(timezone.utc).isoformat()},
            "artifacts/foundry_truth/worker_heartbeat.sig")
    def proofs(self, mid, with_eval=True):
        base="artifacts/telemetry/"+mid; p=self.root/base/"weights.bin"; p.write_bytes(b"checkpoint bytes")
        digest=hashlib.sha256(p.read_bytes()).hexdigest()
        self.sign(base+"/learning_receipt.json",
            {"schema":"dreamco.foundry.runtime-proof.v1","model_id":mid,"tokens_processed":32,
             "step_count":4,"loss":1.0,"gradient_l2_norm":0.1,"weight_l2_delta":0.2,
             "pre_weights_sha256":"a"*64,"post_weights_sha256":digest,
             "checkpoint_path":str(p.relative_to(self.root)),"git_sha":"b"*40},
            base+"/learning_receipt.sig")
        if with_eval:
            self.sign(base+"/eval_receipt.json",
                {"schema":"dreamco.foundry.runtime-proof.v1","model_id":mid,
                 "evaluated_checkpoint_sha256":digest,"independent_holdout_verified":True,
                 "passed_holdout_gate":True,"holdout_sha256":"c"*64,"metrics":{"holdout_loss":0.9}},
                base+"/eval_receipt.sig")
    def verdict(self): return evaluate_foundry_truth(self.root,fleet_target=2,model_ids=self.ids)
    def test_static_config_is_not_learning(self):
        v=self.verdict(); self.assertFalse(v.is_continuously_learning); self.assertEqual(v.models_with_verified_checkpoints,0)
    def test_missing_eval_is_not_trained(self):
        self.heartbeat(); self.proofs(self.ids[0],False); v=self.verdict()
        self.assertFalse(v.is_continuously_learning); self.assertFalse(v.models[0].trained); self.assertEqual(v.models_trained_and_evaluated,0)
    def test_four_signals_and_matching_eval_pass(self):
        self.heartbeat(); self.proofs(self.ids[0]); v=self.verdict()
        self.assertTrue(v.models[0].continuously_learning); self.assertTrue(v.models[0].trained); self.assertEqual(v.models_trained_and_evaluated,1)
    def test_checkpoint_tampering_fails(self):
        self.heartbeat(); self.proofs(self.ids[0]); (self.root/"artifacts/telemetry/masterbot_001/weights.bin").write_bytes(b"tampered")
        self.assertEqual(self.verdict().models_with_verified_checkpoints,0)
if __name__ == "__main__": unittest.main()
