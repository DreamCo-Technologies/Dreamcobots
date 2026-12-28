import json
import tempfile
import unittest
from pathlib import Path

from scripts import train_buddy_bootcamp as bootstrap


class BuddyBootcampBootstrapTests(unittest.TestCase):
    def make_sources(self, root: Path):
        config = root / "config"
        domain_root = config / "divisions"
        domain_root.mkdir(parents=True)
        names = [f"Domain{i:02d}" for i in range(1, 46)] + [f"Platform{i:02d}" for i in range(46, 66)]
        registry = {"canonical_count": 65, "divisions": [{"id": i, "name": name} for i, name in enumerate(names, 1)]}
        registry_path = config / "masterbot-65-registry.json"
        registry_path.write_text(json.dumps(registry), encoding="utf-8")
        for name in names[:45]:
            profile = {"identity": {"division": name}, "mission": f"Mission for {name}", "capabilities": []}
            (domain_root / f"{name.lower()}.json").write_text(json.dumps(profile), encoding="utf-8")
        policy = {
            "core_division_count": 45,
            "total_domain_division_count": 55,
            "additional_divisions": {f"Extra{i}": {} for i in range(10)},
            "platform_masterbots": {"first_id": 46, "last_id": 65}
        }
        policy_path = config / "division-reconciliation-policy.json"
        policy_path.write_text(json.dumps(policy), encoding="utf-8")
        profiles = {"masterbots": [{"id": i, "name": names[i - 1]} for i in range(46, 66)]}
        profiles_path = config / "masterbot_profiles" / "masterbots-46-65.json"
        profiles_path.parent.mkdir(parents=True)
        profiles_path.write_text(json.dumps(profiles), encoding="utf-8")
        return registry_path, policy_path, profiles_path, domain_root

    @staticmethod
    def fake_plan(bot, *, run_id, run_attempt, lifecycle):
        return {
            "masterbot_id": bot["id"],
            "masterbot": bot["name"],
            "status": "PLAN_ONLY_NOT_EXECUTED",
            "artifact_kind": "PLAN_ONLY_NOT_A_MODEL_CHECKPOINT",
            "weights_trained": False,
            "training_job_executed": False,
            "compute_consumed": False
        }

    def test_generates_65_plan_only_lanes_without_claiming_training(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, policy, profiles, domain_root = self.make_sources(root)
            output = root / "out"
            report = bootstrap.build_bootstrap(
                output,
                registry_path=registry,
                policy_path=policy,
                platform_profiles_path=profiles,
                domain_profile_root=domain_root,
                plan_builder=self.fake_plan
            )
            self.assertEqual(report["canonical_masterbot_count"], 65)
            self.assertEqual(report["lane_plans_written"], 65)
            self.assertEqual(report["status"], "PLAN_ONLY_NOT_EXECUTED")
            self.assertEqual(report["certification_status"], "NOT_CERTIFIED")
            self.assertFalse(report["execution"]["model_weights_updated"])
            self.assertFalse(report["execution"]["training_rights_claimed"])
            self.assertEqual(len(list((output / "lanes").glob("*/latest-plan.json"))), 65)
            self.assertTrue((output / "bootstrap-report.json").is_file())

    def test_rejects_missing_canonical_domain_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, policy, profiles, domain_root = self.make_sources(root)
            (domain_root / "domain01.json").unlink()
            with self.assertRaisesRegex(ValueError, "required source file is missing"):
                bootstrap.validate_sources(registry, policy, profiles, domain_root)

    def test_rejects_platform_profile_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, policy, profiles, domain_root = self.make_sources(root)
            data = json.loads(profiles.read_text())
            data["masterbots"][0]["name"] = "WrongName"
            profiles.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "platform profile catalog must match"):
                bootstrap.validate_sources(registry, policy, profiles, domain_root)

    def test_rejects_duplicate_registry_names(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, policy, profiles, domain_root = self.make_sources(root)
            data = json.loads(registry.read_text())
            data["divisions"][1]["name"] = data["divisions"][0]["name"]
            registry.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "names must be unique"):
                bootstrap.validate_sources(registry, policy, profiles, domain_root)


if __name__ == "__main__":
    unittest.main()
