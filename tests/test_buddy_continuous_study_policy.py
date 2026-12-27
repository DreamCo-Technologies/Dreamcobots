import unittest

from tools.validate_buddy_continuous_study_policy import validate


def crosswalk_fixture():
    domains = []
    for index in range(1, 46):
        domains.append({"domain_id": f"core-{index}", "mapping_status": "approved_exact_name_match"})
    for index in range(1, 11):
        domains.append({"domain_id": f"supplemental-{index}", "mapping_status": "approved_collaborator_mapping"})
    return {"domains": domains}


def fixture():
    return {
        "schema": "dreamco.buddy_continuous_study_policy.v1",
        "schedule": {
            "mode": "continuous_24x7_with_resource_governors",
            "domain_count": 55,
            "masterbot_count": 65,
            "shared_platform_masterbot_count": 20,
            "daily_lesson_slots_per_domain": 5,
            "daily_planned_slots": 275,
            "model_target_count": 120,
            "daily_lesson_slots_per_model": 5,
            "domain_model_count": 55,
            "masterbot_model_count": 65,
        },
        "mastery": {"require_holdout_for_mastery": True, "regression_must_pass": True},
        "resource_governors": {
            "paid_compute_requires_separate_approval": True,
            "pause_when_no_authorized_work_exists": True,
            "max_concurrent_training_jobs": 1,
            "no_infinite_retry_loops": True,
        },
        "source_permissions": {
            "transcript_download_default": False,
            "media_download_default": False,
            "model_training_default": False,
            "unknown_rights": "BLOCKED",
            "require_item_level_rights_evidence": True,
            "evaluation_permission_separate_from_training_permission": True,
        },
        "model_build": {
            "parameter_count_targets_by_family": {"masterbot": 54_342_144, "domain": 45_038_208},
            "no_claim_of_gpt5_equivalence": True,
            "division_specific_data_and_evaluation": True,
        },
        "model_training": {
            "canonical_model_count": 120,
            "masterbot_models": 65,
            "domain_specialist_models": 55,
            "parameter_count_targets_by_family": {"masterbot": 54_342_144, "domain": 45_038_208},
            "parameter_count_tolerance": 0,
            "full_weight_training_required": True,
            "shared_trainable_weights_allowed": False,
            "training_status": "BLOCKED_UNTIL_RUNTIME_MIGRATION_AND_PER_MODEL_RIGHTS_APPROVAL",
        },
    }


class ContinuousStudyPolicyTests(unittest.TestCase):
    def test_valid_policy_separates_domains_masterbots_and_model_targets(self):
        self.assertEqual(validate(fixture(), crosswalk_fixture()), [])

    def test_rejects_wrong_slot_count(self):
        policy = fixture()
        policy["schedule"]["daily_planned_slots"] = 320
        self.assertIn("daily_planned_slots must equal per-domain slots times the 55 domain profiles", validate(policy, crosswalk_fixture()))

    def test_rejects_wrong_domain_and_masterbot_counts(self):
        policy = fixture()
        policy["schedule"]["domain_count"] = 65
        policy["schedule"]["shared_platform_masterbot_count"] = 10
        errors = validate(policy, crosswalk_fixture())
        self.assertIn("domain_count must be 55; shared-platform MasterBots are not divisions", errors)
        self.assertIn("65 MasterBots must remain separate from the 55 domain divisions", errors)

    def test_rejects_unknown_rights_or_auto_training(self):
        policy = fixture()
        policy["source_permissions"]["model_training_default"] = True
        policy["source_permissions"]["unknown_rights"] = "ALLOW"
        errors = validate(policy, crosswalk_fixture())
        self.assertIn("model_training_default must remain false by default", errors)
        self.assertIn("unknown rights must be blocked", errors)

    def test_rejects_missing_domains_and_gpt5_claim(self):
        policy = fixture()
        policy["model_build"]["no_claim_of_gpt5_equivalence"] = False
        errors = validate(policy, {"domains": crosswalk_fixture()["domains"][:54]})
        self.assertIn("canonical crosswalk must contain exactly 55 domain divisions", errors)
        self.assertIn("parameter count must not be presented as GPT-5 equivalence", errors)

    def test_rejects_changed_45_10_mapping_counts(self):
        domains = crosswalk_fixture()
        domains["domains"][0]["mapping_status"] = "approved_collaborator_mapping"
        errors = validate(fixture(), domains)
        self.assertIn("crosswalk must preserve 45 approved primary mappings", errors)
        self.assertIn("crosswalk must preserve 10 approved collaborator mappings", errors)

    def test_rejects_wrong_family_specific_parameter_targets(self):
        policy = fixture()
        policy["model_build"]["parameter_count_targets_by_family"]["masterbot"] = 45_038_208
        self.assertIn(
            "model-build parameter targets must preserve 54,342,144 MasterBots and 45,038,208 domain models",
            validate(policy, crosswalk_fixture()),
        )
        policy = fixture()
        policy["model_training"]["parameter_count_targets_by_family"]["domain"] = 54_342_144
        self.assertIn(
            "model-training parameter targets must preserve 54,342,144 MasterBots and 45,038,208 domain models",
            validate(policy, crosswalk_fixture()),
        )

    def test_rejects_missing_holdout_even_when_regression_is_enabled(self):
        policy = fixture()
        policy["mastery"]["require_holdout_for_mastery"] = False
        self.assertIn("holdout must be required for mastery", validate(policy, crosswalk_fixture()))

    def test_rejects_wrong_120_model_fleet_counts(self):
        policy = fixture()
        policy["model_training"]["canonical_model_count"] = 65
        self.assertIn("canonical model target must remain exactly 120 (55 domain + 65 MasterBot)", validate(policy, crosswalk_fixture()))

    def test_rejects_shared_weights_or_adapter_only_training(self):
        policy = fixture()
        policy["model_training"]["shared_trainable_weights_allowed"] = True
        policy["model_training"]["full_weight_training_required"] = False
        errors = validate(policy, crosswalk_fixture())
        self.assertIn("each model must require independently trained full weights", errors)
        self.assertIn("shared trainable weights must remain disallowed", errors)

    def test_rejects_training_unblocked_before_runtime_and_rights_gates(self):
        policy = fixture()
        policy["model_training"]["training_status"] = "READY"
        self.assertIn("model training must remain blocked until runtime migration and per-model rights approval", validate(policy, crosswalk_fixture()))

    def test_rejects_unbounded_or_parallel_training(self):
        policy = fixture()
        policy["resource_governors"]["max_concurrent_training_jobs"] = 4
        policy["resource_governors"]["no_infinite_retry_loops"] = False
        errors = validate(policy, crosswalk_fixture())
        self.assertIn("training concurrency must remain limited to one job", errors)
        self.assertIn("unbounded training retry loops must be disabled", errors)


if __name__ == "__main__":
    unittest.main()
