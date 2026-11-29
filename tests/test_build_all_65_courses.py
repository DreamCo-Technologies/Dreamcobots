from __future__ import annotations
import json, tempfile, unittest
from pathlib import Path
from tools.build_all_65_courses import build_manifest, canonical_map, generate, load_lanes
class BuildAll65CoursesTests(unittest.TestCase):
    def test_catalog_has_45_domain_and_20_shared_lanes(self):
        lanes=load_lanes()
        self.assertEqual(len(lanes),65)
        self.assertEqual(sum(x["role"]=="domain_division" for x in lanes),45)
        self.assertEqual(sum(x["role"]=="shared_masterbot" for x in lanes),20)
        self.assertEqual([x["lane_id"] for x in lanes],list(range(1,66)))
    def test_six_modules_and_no_false_training_or_signature_claim(self):
        m=build_manifest(load_lanes()[0],canonical_map()[1])
        self.assertEqual([x["module_code"] for x in m["modules"]],["M1","M2","M3","M4","M5","M6"])
        self.assertFalse(m["training_controls"]["training_eligible"])
        self.assertFalse(m["training_controls"]["training_started"])
        self.assertEqual(m["signature_status"],"unsigned_digest_only")
        self.assertFalse(m["content_ownership"]["exclusive_ownership_claim"])
    def test_generation_is_deterministic_and_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); a=generate(p); b=generate(p)
            self.assertEqual(a["registry_sha256"],b["registry_sha256"])
            self.assertEqual(len(list(p.glob("*.json"))),66)
            r=json.loads((p/"course_track_registry.json").read_text())
            self.assertEqual((r["lane_count"],r["domain_division_count"],r["shared_masterbot_count"]),(65,45,20))
            self.assertGreater(r["mapping_mismatch_count"],0)
    def test_strict_mode_fails_until_names_are_reconciled(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError): generate(Path(tmp),strict_names=True)
if __name__=="__main__": unittest.main()
