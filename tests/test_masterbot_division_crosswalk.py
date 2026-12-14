import importlib.util
import json
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools/build_masterbot_division_crosswalk.py"
spec = importlib.util.spec_from_file_location("masterbot_crosswalk", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class MasterBotDivisionCrosswalkTests(unittest.TestCase):
    def test_authoritative_domain_taxonomy_contains_55_domains(self):
        source = module.DOMAIN_SOURCE.read_text(encoding="utf-8")
        names = module.load_domain_names(source)
        self.assertEqual(len(names), 55)
        self.assertIn("CommandCore", names)
        self.assertIn("DreamAffiliate", names)
        self.assertIn("DreamAgency", names)
        self.assertIn("DreamFoundry", names)
        self.assertNotIn("officialSources", names)
        self.assertNotIn("memberDirectory", names)

    def test_unapproved_synthetic_inputs_remain_proposals(self):
        bots = [{"id": i + 1, "name": name} for i, name in enumerate(
            ["DreamFinance"] + [f"Unmapped{i}" for i in range(64)]
        )]
        result = module.build_crosswalk({"canonical_count": 65, "divisions": bots},
                                        ["DreamFinance", "DreamHealth"])
        self.assertEqual(result["domains"][0]["mapping_status"], "proposed_exact_name_match")
        self.assertEqual(result["domains"][0]["masterbot_id"], 1)
        self.assertEqual(result["domains"][1]["mapping_status"], "unresolved")
        self.assertIsNone(result["domains"][1]["masterbot_id"])
        self.assertTrue(all(row["review_required"] for row in result["domains"]))

    def test_current_owner_approval_resolves_45_primary_10_collaborator_20_platform(self):
        bots = json.loads(module.MASTERBOTS.read_text(encoding="utf-8"))
        domains = module.load_domain_names(module.DOMAIN_SOURCE.read_text(encoding="utf-8"))
        approvals = json.loads(module.APPROVALS.read_text(encoding="utf-8"))
        result = module.build_crosswalk(bots, domains, approvals)
        self.assertEqual(result["counts"]["masterbots"], 65)
        self.assertEqual(result["counts"]["domain_divisions"], 55)
        self.assertEqual(result["counts"]["approved_primary_domain_mappings"], 45)
        self.assertEqual(result["counts"]["approved_collaborator_mappings"], 10)
        self.assertEqual(result["counts"]["approved_shared_platform_services"], 20)
        self.assertEqual(result["counts"]["unresolved_domain_divisions"], 0)
        self.assertEqual(result["counts"]["unresolved_masterbots"], 0)
        self.assertTrue(all(not row["review_required"] for row in result["domains"]))
        self.assertTrue(all(not row["review_required"] for row in result["masterbots"]))
        self.assertTrue(all(row["mapping_status"] == "approved_shared_platform_service"
                            for row in result["masterbots"] if row["shared_platform_service"]))
        self.assertIn("Domain division numbers are a separate namespace from MasterBot numeric IDs; the user-authorized biomedical IDs do not reassign MasterBot identities.", result["rules"])
        self.assertIn("DreamHealth domain division 48 and DreamScience domain division 47 retain MasterBot primary mappings 25 and 30; MasterBot IDs 47 and 48 remain DreamBenchmark and DreamKnowledge.", result["rules"])
        dream_health = next(row for row in result["domains"] if row["domain_name"] == "DreamHealth")
        dream_science = next(row for row in result["domains"] if row["domain_name"] == "DreamScience")
        self.assertEqual(dream_health["masterbot_id"], 25)
        self.assertEqual(dream_science["masterbot_id"], 30)
        masterbot_47 = next(row for row in result["masterbots"] if row["masterbot_id"] == 47)
        masterbot_48 = next(row for row in result["masterbots"] if row["masterbot_id"] == 48)
        self.assertEqual(masterbot_47["masterbot_name"], "DreamBenchmark")
        self.assertEqual(masterbot_48["masterbot_name"], "DreamKnowledge")

    def test_no_masterbot_is_given_two_primary_domains(self):
        bots = json.loads(module.MASTERBOTS.read_text(encoding="utf-8"))
        domains = module.load_domain_names(module.DOMAIN_SOURCE.read_text(encoding="utf-8"))
        approvals = json.loads(module.APPROVALS.read_text(encoding="utf-8"))
        result = module.build_crosswalk(bots, domains, approvals)
        primary_ids = [row["masterbot_id"] for row in result["domains"] if row["mapping_status"] == "approved_exact_name_match"]
        self.assertEqual(len(primary_ids), len(set(primary_ids)))


if __name__ == "__main__":
    unittest.main()
