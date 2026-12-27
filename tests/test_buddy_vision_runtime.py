from __future__ import annotations
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from buddy.vision.biometrics import MediaPipeLipMotionAdapter
from buddy.vision.cache import VisionCache
from buddy.vision.contracts import VisualSession
from buddy.vision.detectors import Detection, OnnxDetector
from buddy.vision.engine import BuddyVisionEngine
from buddy.vision.voice_bridge import VisionVoiceBridge

def make_session(**overrides):
    values=dict(session_id="s-1",tenant_id="tenant-a",owner_id="owner-a",purpose="visual task help",modalities=frozenset({"still_image","live_camera","screen"}),consent_receipt_id="receipt-1",expires_at=datetime.now(timezone.utc)+timedelta(minutes=5),status="active",capture_indicator_visible=True)
    values.update(overrides); return VisualSession(**values)

class Provider:
    revision="vision-model@sha256:fixture"
    def __init__(self): self.calls=0
    def analyze(self,image_bytes,prompt):
        self.calls+=1
        return {"summary":"A red mug is on a table.","uncertainty":"The label is not readable.","confidence":0.91}

class FakeOnnxSession:
    def get_inputs(self): return [SimpleNamespace(name="images")]
    def run(self,_outputs,feeds):
        assert "images" in feeds
        return ["fixture"]

class BuddyVisionRuntimeTests(unittest.TestCase):
    def test_capture_indicator_required_for_live_camera_but_not_uploaded_image(self):
        p=Provider(); c=VisionCache(); e=BuddyVisionEngine(provider=p,cache=c,consent_verifier=lambda _s:True)
        self.assertIsNotNone(e.analyze(b"upload",session=make_session(capture_indicator_visible=False),prompt="describe"))
        with self.assertRaises(PermissionError): e.analyze(b"frame",session=make_session(capture_indicator_visible=False),prompt="describe",modality="live_camera")

    def test_expired_and_unverified_sessions_are_rejected(self):
        p=Provider(); c=VisionCache(); e=BuddyVisionEngine(provider=p,cache=c,consent_verifier=lambda _s:True)
        with self.assertRaises(PermissionError): e.analyze(b"frame",session=make_session(expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)),prompt="describe")
        denied=BuddyVisionEngine(provider=p,cache=c,consent_verifier=lambda _s:False)
        with self.assertRaises(PermissionError): denied.analyze(b"frame",session=make_session(),prompt="describe")

    def test_cache_is_scoped_and_stores_observation_not_media(self):
        p=Provider(); c=VisionCache(); e=BuddyVisionEngine(provider=p,cache=c,consent_verifier=lambda _s:True)
        first=e.analyze(b"synthetic-frame",session=make_session(),prompt="describe"); second=e.analyze(b"synthetic-frame",session=make_session(),prompt="describe")
        self.assertEqual(first.observation_id,second.observation_id); self.assertEqual(p.calls,1); self.assertNotIn("image_bytes",vars(first))
        other=e.analyze(b"synthetic-frame",session=make_session(session_id="s-2"),prompt="describe")
        self.assertNotEqual(first.session_id,other.session_id); self.assertEqual(p.calls,2)

    def test_rechecks_consent_after_inference_before_cache_write(self):
        class SlowProvider(Provider):
            def analyze(self,image_bytes,prompt):
                self.calls+=1
                return {"summary":"Frame analyzed.","uncertainty":"Some details unclear.","confidence":0.7}
        checks={"count":0}
        def consent(_session):
            checks["count"]+=1
            return checks["count"]==1
        cache=VisionCache(); provider=SlowProvider()
        engine=BuddyVisionEngine(provider=provider,cache=cache,consent_verifier=consent)
        with self.assertRaises(PermissionError):
            engine.analyze(b"frame",session=make_session(),prompt="describe")
        self.assertEqual(provider.calls,1)
        self.assertEqual(cache._db.execute("SELECT COUNT(*) FROM vision_observations").fetchone()[0],0)

    def test_provider_must_return_uncertainty_and_bounded_confidence(self):
        class Bad(Provider):
            def analyze(self,_image,_prompt): return {"summary":"guess","confidence":4}
        e=BuddyVisionEngine(provider=Bad(),cache=VisionCache(),consent_verifier=lambda _s:True)
        with self.assertRaises(ValueError): e.analyze(b"frame",session=make_session(),prompt="describe")

    def test_onnx_adapter_uses_injected_session_and_filters(self):
        d=OnnxDetector(session=FakeOnnxSession(),model_sha256="a"*64,preprocess=lambda _raw:[0],decode=lambda _out:[Detection("mug",0.8,(0.1,0.2,0.8,0.9)),Detection("noise",0.1,(0,0,1,1))])
        self.assertTrue(d.revision.startswith("onnx:")); self.assertEqual([x.label for x in d.detect(b"frame")],["mug"])
        with self.assertRaises(ValueError): d.detect(b"")

    def test_cache_key_changes_when_detector_revision_changes(self):
        class RevisionedDetector:
            def __init__(self, revision): self.revision=revision
            def detect(self,_image): return []
        provider=Provider(); cache=VisionCache()
        first=BuddyVisionEngine(provider=provider,cache=cache,consent_verifier=lambda _s:True,detector=RevisionedDetector("detector-v1"))
        second=BuddyVisionEngine(provider=provider,cache=cache,consent_verifier=lambda _s:True,detector=RevisionedDetector("detector-v2"))
        first.analyze(b"frame",session=make_session(),prompt="describe")
        second.analyze(b"frame",session=make_session(),prompt="describe")
        self.assertEqual(provider.calls,2)

    def test_detector_without_immutable_revision_is_rejected(self):
        class UnversionedDetector:
            def detect(self,_image): return []
        with self.assertRaises(ValueError):
            BuddyVisionEngine(provider=Provider(),cache=VisionCache(),consent_verifier=lambda _s:True,detector=UnversionedDetector())

    def test_lip_motion_is_non_identifying_and_not_speech(self):
        pts=[SimpleNamespace(x=.5,y=.5) for _ in range(300)]; pts[13]=SimpleNamespace(x=.5,y=.45); pts[14]=SimpleNamespace(x=.5,y=.55); pts[61]=SimpleNamespace(x=.4,y=.5); pts[291]=SimpleNamespace(x=.6,y=.5)
        mesh=SimpleNamespace(process=lambda _frame:SimpleNamespace(multi_face_landmarks=[SimpleNamespace(landmark=pts)]))
        cue=MediaPipeLipMotionAdapter(mesh).estimate(object()); self.assertTrue(cue.activity_detected)
        self.assertEqual(cue.semantic_limit,"lip_motion_is_not_speech_transcription")

    def test_voice_bridge_requires_explicit_output_and_uncertainty(self):
        spoken=[]; bridge=VisionVoiceBridge(spoken.append); obs={"provenance":"vision_provider","summary":"Object detected.","uncertainty":"Partially occluded."}
        self.assertFalse(bridge.speak_observation(obs,voice_output_enabled=False)); self.assertTrue(bridge.speak_observation(obs,voice_output_enabled=True)); self.assertEqual(len(spoken),1)

    def test_persistent_cache_file_is_owner_only(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            path=os.path.join(directory,"vision-cache.sqlite")
            cache=VisionCache(path)
            try:
                mode=os.stat(path).st_mode & 0o777
                self.assertEqual(mode,0o600)
            finally:
                cache.close()

    def test_persistent_cache_rejects_shared_directory_and_symlink(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            shared=os.path.join(directory,"shared")
            os.mkdir(shared,0o755)
            with self.assertRaises(PermissionError):
                VisionCache(os.path.join(shared,"cache.sqlite"))
            private=os.path.join(directory,"private")
            os.mkdir(private,0o700)
            target=os.path.join(private,"target.sqlite")
            with open(target,"wb") as handle: handle.write(b"")
            link=os.path.join(private,"link.sqlite")
            os.symlink(target,link)
            with self.assertRaises(PermissionError):
                VisionCache(link)

    def test_revocation_purges_only_matching_tenant_session(self):
        c=VisionCache(); c.put("a",{"summary":"one"},tenant_id="tenant-a",session_id="s-1"); c.put("b",{"summary":"two"},tenant_id="tenant-a",session_id="s-2")
        self.assertEqual(c.revoke_session(tenant_id="tenant-a",session_id="s-1"),1)
        self.assertIsNone(c.get("a",tenant_id="tenant-a",session_id="s-1")); self.assertIsNotNone(c.get("b",tenant_id="tenant-a",session_id="s-2"))

if __name__=="__main__": unittest.main()
