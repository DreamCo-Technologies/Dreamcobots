"""CPU-only safety and integration-contract tests for Stage 3 orchestration."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "stages" / "08_media_studio"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot_load:{path}")
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


DIRECTOR = load_module("dreamco_media_stage3_director", STAGE / "core" / "director_engine.py")


class ConsentStub:
    def __init__(self):
        self.calls = []
        self.fail_after = None

    def require(self, reference, kind, purpose):
        self.calls.append((str(reference), kind, purpose))
        if self.fail_after is not None and len(self.calls) > self.fail_after:
            raise PermissionError("consent revoked")
        return object()


class Stage3ContractTests(unittest.TestCase):
    def test_scene_plan_requires_lead_in_cast_before_adapters(self):
        class Never:
            def compose(self, **kwargs):
                raise AssertionError("must not run")
        with tempfile.TemporaryDirectory() as folder:
            engine = DIRECTOR.BuddyDirectorEngine(
                consent_registry=ConsentStub(), music=Never(), voice=Never(), image=Never(),
                video=Never(), lip_sync=Never(), output_dir=folder)
            plan = DIRECTOR.ScenePlan("scene-1", "movie", "prompt", "dialogue",
                                      ("cast-a",), "not-in-cast", "orchestral")
            with self.assertRaisesRegex(DIRECTOR.DirectorError, "lead_vocalist_must_be_in_cast"):
                engine.produce_scene(plan, cast_profiles={}, rights_manifest=[],
                    model_records=[], license_evidence_root=folder)

    def test_real_person_requires_exact_image_and_voice_consent(self):
        class Never:
            def compose(self, **kwargs):
                raise AssertionError("must not run")
        consent = ConsentStub()
        with tempfile.TemporaryDirectory() as folder:
            engine = DIRECTOR.BuddyDirectorEngine(
                consent_registry=consent, music=Never(), voice=Never(), image=Never(),
                video=Never(), lip_sync=Never(), output_dir=folder)
            plan = DIRECTOR.ScenePlan("scene-2", "movie", "prompt", "dialogue",
                                      ("person-1",), "person-1", "orchestral")
            profile = {"person-1": {"subject_type": "real_person",
                                    "image_reference": "face.png", "voice_reference": "voice.wav"}}
            with self.assertRaises(PermissionError):
                engine.produce_scene(plan, cast_profiles=profile, rights_manifest=[],
                    model_records=[], license_evidence_root=folder)
            self.assertEqual(consent.calls, [
                ("face.png", "image", "commercials"),
                ("voice.wav", "voice", "commercials"),
            ])

    def test_control_plane_module_loads_with_dataclass_registration(self):
        control = DIRECTOR._load_control_plane()
        self.assertTrue(callable(control.authorize_render_assets))


    def test_project_scoped_stage1_vault_supplies_verified_cast_embeddings(self):
        class VaultStub:
            def __init__(self):
                self.calls = []
            def load_verified_embeddings(self, identity_id, project_id, device="cpu"):
                self.calls.append((identity_id, project_id, device))
                return {"identity_id": identity_id, "identity_type": "self",
                        "face_emb": object(), "voice_emb": object()}
        vault = VaultStub()
        with tempfile.TemporaryDirectory() as folder:
            engine = DIRECTOR.BuddyDirectorEngine(
                consent_vault=vault, project_id="project-1", music=object(), voice=object(),
                image=object(), video=object(), lip_sync=object(), output_dir=folder)
            plan = DIRECTOR.ScenePlan("scene-vault", "movie", "prompt", "dialogue",
                                      ("identity-1",), "identity-1", "orchestral")
            with self.assertRaises(PermissionError):
                engine.produce_scene(plan, rights_manifest=[], model_records=[],
                                     license_evidence_root=folder)
        self.assertEqual(vault.calls, [("identity-1", "project-1", "cpu")])

    def test_synthetic_cast_does_not_require_biometric_enrollment(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = DIRECTOR.BuddyDirectorEngine(
                consent_registry=ConsentStub(), music=object(), voice=object(), image=object(),
                video=object(), lip_sync=object(), output_dir=folder)
            plan = DIRECTOR.ScenePlan("scene-3", "movie", "prompt", "dialogue",
                                      ("synthetic-1",), "synthetic-1", "orchestral")
            with self.assertRaises(PermissionError):
                engine.produce_scene(plan, cast_profiles={"synthetic-1": {"subject_type": "synthetic"}},
                    rights_manifest=[], model_records=[], license_evidence_root=folder)
            self.assertEqual(engine.consent_registry.calls, [])




    def test_consent_revocation_during_render_discards_all_scene_outputs(self):
        class Control:
            def authorize_render_assets(self, assets, purpose):
                return []
            def authorize_model_checkpoints(self, records, root, required_components):
                self.required = set(required_components)
                return [{"component": item} for item in required_components]

        class Music:
            def compose(self, *, genre, bpm, lyrics, output_dir):
                path = output_dir / "music.wav"
                path.write_bytes(b"music")
                return {"audio_path": str(path)}

        class Voice:
            def synthesize(self, *, text, identity_id, speaker_embedding, music, output_dir):
                path = output_dir / "voice.wav"
                path.write_bytes(b"voice")
                return path

        class Image:
            def generate(self, *, prompt, cast, output_dir):
                path = output_dir / "frame.png"
                path.write_bytes(b"frame")
                return path

        class Video:
            def animate(self, *, image, audio, output_dir):
                path = output_dir / "video.mp4"
                path.write_bytes(b"video")
                return path

        class LipSync:
            def synchronize(self, *, video, audio, output_dir):
                path = output_dir / "synced.mp4"
                path.write_bytes(b"synced")
                return path

        consent = ConsentStub()
        consent.fail_after = 2  # Initial image/voice checks pass; the post-render recheck fails.
        with tempfile.TemporaryDirectory() as folder:
            engine = DIRECTOR.BuddyDirectorEngine(
                consent_registry=consent, music=Music(), voice=Voice(), image=Image(),
                video=Video(), lip_sync=LipSync(), output_dir=folder,
            )
            plan = DIRECTOR.ScenePlan(
                "scene-revoked", "movie", "cinematic scene", "spoken dialogue",
                ("person-1",), "person-1", "jazz",
            )
            profiles = {
                "person-1": {
                    "subject_type": "real_person",
                    "image_reference": "face.png",
                    "voice_reference": "voice.wav",
                }
            }
            with patch.object(DIRECTOR, "_load_control_plane", return_value=Control()):
                with self.assertRaisesRegex(DIRECTOR.DirectorError, "consent_revoked_or_invalid_during_render"):
                    engine.produce_scene(
                        plan, cast_profiles=profiles, rights_manifest=[{}],
                        model_records=[{}], license_evidence_root=folder,
                    )
            self.assertEqual(len(consent.calls), 3)
            self.assertEqual(list(Path(folder).iterdir()), [])

if __name__ == "__main__":
    unittest.main()
