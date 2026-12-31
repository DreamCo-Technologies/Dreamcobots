from tools.build_builder_bot_taxonomy_index import build_index, validate_record


def fixture_data():
    schema = {
        "required": [
            "id",
            "capability_domain",
            "role",
            "lifecycle_stage",
            "readiness_state",
            "repository",
            "modes",
            "controls",
            "permission_profile",
            "input_contract_ref",
            "output_contract_refs",
            "test_suites",
            "evidence_refs",
            "failure_families",
        ],
        "additionalProperties": False,
        "properties": {
            "id": {"type": "string"},
            "capability_domain": {"type": "string"},
            "role": {"type": "string"},
            "lifecycle_stage": {
                "enum": [
                    "CATALOGUED",
                    "DESIGNED",
                    "IMPLEMENTED",
                    "REPOSITORY_TESTED",
                    "SANDBOX_TESTED",
                    "INTEGRATION_TESTED",
                    "LIVE_VERIFIED",
                    "PRODUCTION_READY",
                ]
            },
            "readiness_state": {
                "enum": [
                    "UNCLASSIFIED",
                    "NOT_PRODUCTION_VERIFIED",
                    "BLOCKED",
                    "PARTIALLY_VERIFIED",
                    "VERIFIED",
                ]
            },
            "repository": {"pattern": "^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"},
            "modes": {"type": "array"},
            "controls": {
                "items": {
                    "enum": [
                        "inspect",
                        "start",
                        "stop",
                        "restart",
                        "pause",
                        "resume",
                        "update",
                        "train",
                        "test",
                        "monitor",
                        "deploy",
                    ]
                }
            },
            "permission_profile": {"type": "string"},
            "input_contract_ref": {},
            "output_contract_refs": {"type": "array"},
            "test_suites": {"type": "array"},
            "evidence_refs": {"type": "array"},
            "failure_families": {"items": {"enum": ["UNCLASSIFIED"]}},
        },
    }
    fleet = {
        "canonical_model_count": 120,
        "counts": {
            "masterbot_models": 65,
            "domain_specialist_models": 55,
            "total_independent_models": 120,
        },
        "masterbot_models": [
            {
                "masterbot_id": i,
                "masterbot_name": f"MasterBot{i}",
                "model_id": f"masterbot/{i}",
                "model_status": "SPECIFIED_NOT_TRAINED",
                "parameter_count_target": 54342144,
            }
            for i in range(1, 66)
        ],
    }
    domains = {
        "canonical_count": 55,
        "domains": [
            {
                "domain_id": f"domain{i}",
                "domain_name": f"Domain{i}",
                "model_id": f"domain/{i}",
                "model_status": "SPECIFIED_NOT_TRAINED",
                "parameter_count_target": 54342144,
            }
            for i in range(1, 56)
        ],
    }
    crosswalk = {
        "status": "approved",
        "counts": {
            "masterbots": 65,
            "domain_divisions": 55,
            "approved_primary_domain_mappings": 45,
            "approved_collaborator_mappings": 10,
            "approved_shared_platform_services": 20,
            "unresolved_domain_divisions": 0,
            "unresolved_masterbots": 0,
        },
    }
    audit = {
        "canonical_profiles": [
            {
                "slug": "finance-bot",
                "division": "DreamFinance",
                "category": "finance",
                "source": "App_bots/finance.json",
                "cohort": "canonical",
            }
        ],
        "supplemental_profiles": [
            {
                "slug": "creator-bot",
                "division": "DreamCreator",
                "category": "creator-tools",
                "source": "App_bots/creator.json",
                "cohort": "supplemental",
            }
        ],
        "specialist_agents": [
            {
                "file": "python.agent.md",
                "name": "Python Agent",
                "owner_division": "DreamCodeLab",
                "source": ".github/agents/python.agent.md",
            }
        ],
    }
    return audit, fleet, domains, crosswalk, schema


def test_builder_records_are_catalogued_and_unverified_by_default():
    audit, fleet, domains, crosswalk, schema = fixture_data()
    index = build_index(audit, fleet, domains, crosswalk, schema, "a" * 40)
    assert index["index_status"] == "PASS"
    assert index["summary"]["builder_bot_records"] == 3
    assert all(row["lifecycle_stage"] == "CATALOGUED" for row in index["bot_records"])
    assert all(row["readiness_state"] == "UNCLASSIFIED" for row in index["bot_records"])
    assert index["summary"]["production_ready_claims_from_this_inventory"] == 0


def test_120_model_targets_remain_separate_from_builder_bot_records():
    audit, fleet, domains, crosswalk, schema = fixture_data()
    index = build_index(audit, fleet, domains, crosswalk, schema)
    assert index["summary"]["masterbot_models"] == 65
    assert index["summary"]["domain_models"] == 55
    assert index["summary"]["independent_model_targets"] == 120
    assert len(index["model_targets"]) == 120
    assert len(index["bot_records"]) == 3
    assert index["summary"]["model_targets_claimed_trained"] == 0


def test_registry_count_mismatch_blocks_index():
    audit, fleet, domains, crosswalk, schema = fixture_data()
    fleet["masterbot_models"].pop()
    index = build_index(audit, fleet, domains, crosswalk, schema)
    assert index["index_status"] == "BLOCKED"
    assert any("expected 65 MasterBot" in error for error in index["validation_errors"])


def test_record_schema_rejects_unverified_extra_fields():
    _, _, _, _, schema = fixture_data()
    row = {
        "id": "bot:test",
        "capability_domain": "test",
        "role": "UNCLASSIFIED",
        "lifecycle_stage": "CATALOGUED",
        "readiness_state": "UNCLASSIFIED",
        "repository": "DreamCo-Technologies/Dreamcobots",
        "modes": [],
        "controls": [],
        "permission_profile": "UNVERIFIED",
        "input_contract_ref": None,
        "output_contract_refs": [],
        "test_suites": [],
        "evidence_refs": [],
        "failure_families": ["UNCLASSIFIED"],
        "made_up": True,
    }
    assert any("unexpected fields" in error for error in validate_record(row, schema))
