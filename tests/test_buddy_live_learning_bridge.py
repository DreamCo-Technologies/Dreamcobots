"""Expose the Buddy live-learning bridge contract suite to root CI discovery."""

from buddy.bootcamp import live_learning_bridge_test as contract_suite


def test_live_learning_bridge_contract_suite_is_collected_from_repository_root():
    for name in (
        "test_prepare_packet_is_not_execution_or_training",
        "test_no_eligible_resource_blocks_packet",
        "test_completion_requires_holdout_in_addition_to_controller_gates",
        "test_completion_requires_all_controller_provenance_fields",
        "test_completion_rejects_malformed_artifact_references",
        "test_weight_training_claim_without_artifact_is_unverified",
        "test_weight_training_claim_with_checkpoint_reference_still_needs_independent_verification",
        "test_missing_completion_evidence_is_rejected",
        "test_completion_rejects_string_false_permission_evidence",
        "test_completion_rejects_malformed_optional_boolean_evidence",
        "test_external_assistance_can_be_recorded_but_never_promotes_native_mastery",
        "test_learning_execution_contract_requires_promotion_provenance",
    ):
        getattr(contract_suite, name)()
