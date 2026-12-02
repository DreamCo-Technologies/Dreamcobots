import base64
import json
import unittest
from io import BytesIO
from unittest.mock import patch

from buddy_os.repository_federation.catalog import (
    CatalogError,
    fetch_repository_manifest,
    fetch_repository_contract,
    validate_remote_contract,
    get_repository,
    list_capabilities,
    load_catalog,
    validate_catalog,
)

class SpecialistCatalogTests(unittest.TestCase):
    def test_canonical_catalog_has_fourteen_unique_capabilities(self):
        catalog = load_catalog()
        self.assertEqual(len(catalog["repositories"]), 14)
        rows = list_capabilities()
        self.assertEqual(len(rows), 14)
        self.assertEqual(len({row["capability_id"] for row in rows}), 14)
        self.assertIn("ROS 2", get_repository("dreamco-robotics")["supported_languages"])
        self.assertIn("CUDA", get_repository("dreamco-gpu-compute")["supported_languages"])

    def test_lookup_returns_review_state_not_false_readiness(self):
        row = get_repository("dreamco-robotics")
        self.assertEqual(row["readiness"], "review_pending")
        self.assertIn("no_credentials", row["execution_policy"])

    def test_duplicate_repository_is_rejected(self):
        payload = load_catalog()
        payload["repositories"].append(dict(payload["repositories"][0]))
        with self.assertRaises(CatalogError):
            validate_catalog(payload)

    def test_wrong_schema_is_rejected(self):
        with self.assertRaises(CatalogError):
            validate_catalog({"schema": "wrong", "repositories": []})

    def test_remote_manifest_is_fetched_read_only_and_contract_checked(self):
        row = get_repository("dreamco-rust-runtime")
        manifest = {
            "schema_version": "1.1",
            "repository": row["repository"],
            "capability_ids": row["capability_ids"],
            "status": "foundation",
            "buddy_integration": {
                "credentials": "none required for local tests",
                "execution_mode": "explicit opt-in; no autonomous production actions",
            },
        }
        encoded = base64.b64encode(json.dumps(manifest).encode()).decode()
        response = BytesIO(json.dumps({"encoding": "base64", "content": encoded}).encode())
        with patch("buddy_os.repository_federation.catalog.urlopen", return_value=response) as mocked:
            result = fetch_repository_manifest("dreamco-rust-runtime")
        self.assertEqual(result["capability_ids"], row["capability_ids"])
        self.assertEqual(mocked.call_count, 1)
        self.assertTrue(mocked.call_args.args[0].full_url.startswith("https://api.github.com/repos/"))


    def test_remote_integration_contract_is_checked_without_execution(self):
        row = get_repository("dreamco-game-simulation")
        contract = {
            "contract_version": "1.0.0",
            "contract_status": "specification_only",
            "repository": row["repository"],
            "coordinator": "DreamCo-Technologies/Dreamcobots",
            "capability_id": row["capability_ids"][0],
            "discovery": {"mode": "read_only_manifest", "code_execution_during_discovery": False},
            "invocation": {"adapter_required": True, "executable_adapter_available": False,
                           "approval": "explicit_per_invocation"},
            "safety": {"credentials": "none_by_default", "network_access": "deny_by_default",
                       "hardware_access": "deny_by_default", "production_writes": "deny_by_default"},
            "readiness": "review_pending",
        }
        validate_remote_contract(row, contract)
        contract["safety"]["hardware_access"] = "allow"
        with self.assertRaises(CatalogError):
            validate_remote_contract(row, contract)
        contract["safety"]["hardware_access"] = "deny_by_default"
        contract["discovery"] = None
        with self.assertRaises(CatalogError):
            validate_remote_contract(row, contract)

    def test_remote_contract_fetch_is_allowlisted_and_validated(self):
        row = get_repository("dreamco-game-simulation")
        contract = {
            "contract_version": "1.0.0", "contract_status": "specification_only",
            "repository": row["repository"], "coordinator": "DreamCo-Technologies/Dreamcobots",
            "capability_id": row["capability_ids"][0],
            "discovery": {"mode": "read_only_manifest", "code_execution_during_discovery": False},
            "invocation": {"adapter_required": True, "executable_adapter_available": False,
                           "approval": "explicit_per_invocation"},
            "safety": {"credentials": "none_by_default", "network_access": "deny_by_default",
                       "hardware_access": "deny_by_default", "production_writes": "deny_by_default"},
            "readiness": "review_pending",
        }
        encoded = base64.b64encode(json.dumps(contract).encode()).decode()
        response = BytesIO(json.dumps({"encoding": "base64", "content": encoded}).encode())
        with patch("buddy_os.repository_federation.catalog.urlopen", return_value=response) as mocked:
            result = fetch_repository_contract("dreamco-game-simulation")
        self.assertEqual(result["capability_id"], row["capability_ids"][0])
        self.assertIn("/contracts/buddy-integration.json?", mocked.call_args.args[0].full_url)
        with patch("buddy_os.repository_federation.catalog.urlopen") as mocked:
            with self.assertRaises(CatalogError):
                fetch_repository_contract("not-allowlisted")
        mocked.assert_not_called()

    def test_unlisted_repository_is_never_fetched(self):
        with patch("buddy_os.repository_federation.catalog.urlopen") as mocked:
            with self.assertRaises(CatalogError):
                fetch_repository_manifest("unknown-repository")
        mocked.assert_not_called()

    def test_remote_manifest_cannot_claim_another_repository(self):
        row = get_repository("dreamco-rust-runtime")
        manifest = {
            "schema_version": "1.1",
            "repository": "attacker/other-repository",
            "capability_ids": row["capability_ids"],
            "status": "foundation",
            "buddy_integration": {
                "credentials": "none",
                "execution_mode": "explicit opt-in",
            },
        }
        from buddy_os.repository_federation.catalog import validate_remote_manifest
        with self.assertRaises(CatalogError):
            validate_remote_manifest(row, manifest)

if __name__ == "__main__":
    unittest.main()
