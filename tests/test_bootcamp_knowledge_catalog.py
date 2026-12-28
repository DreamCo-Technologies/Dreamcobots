import unittest

from buddy.bootcamp.knowledge_catalog import (
    content_processing_allowed,
    model_training_allowed,
    validate_catalog,
    validate_resource,
)


def resource(**overrides):
    row = {
        "schema_version": "dreamco.bootcamp_knowledge_resource.v1",
        "resource_id": "open-book-001",
        "title": "Open Systems Engineering",
        "source_type": "textbook",
        "canonical_url": "https://example.org/book",
        "language": "en",
        "subjects": ["engineering", "computer-science"],
        "masterbot_targets": [4, 41],
        "rights_status": "public_domain",
        "license_id": "public-domain",
        "attribution": "Public-domain source",
        "access_mode": "authorized_copy",
        "learning_modes": ["human", "ai", "human_ai"],
        "content_status": "authorized",
        "privacy_scope": "public",
        "revocable": False,
        "training_eligible": True,
        "provenance": {
            "retrieved_at": "2026-12-04T12:00:00Z",
            "source_version": "edition-1",
            "content_sha256": "a" * 64,
            "attribution_url": "https://example.org/credits"
        }
    }
    row.update(overrides)
    return row


class KnowledgeCatalogTests(unittest.TestCase):
    def test_approved_public_domain_resource_is_valid(self):
        self.assertEqual(validate_resource(resource()), [])

    def test_unknown_rights_cannot_be_copied_or_trained(self):
        row = resource(rights_status="unknown", access_mode="authorized_copy")
        codes = {item.code for item in validate_resource(row)}
        self.assertIn("rights_access_block", codes)
        self.assertIn("rights_training_block", codes)
        self.assertFalse(content_processing_allowed(row))
        self.assertFalse(model_training_allowed(row))

    def test_metadata_only_catalog_entry_is_not_training_data(self):
        row = resource(
            rights_status="metadata_only",
            access_mode="metadata_only",
            content_status="discovered",
            training_eligible=False,
        )
        self.assertEqual(validate_resource(row), [])
        self.assertFalse(content_processing_allowed(row))
        self.assertFalse(model_training_allowed(row))

    def test_private_user_material_must_be_revocable(self):
        row = resource(
            rights_status="permission_granted",
            access_mode="user_private",
            privacy_scope="owner_private",
            revocable=False,
            content_status="authorized",
        )
        self.assertIn("private_revocation", {item.code for item in validate_resource(row)})

    def test_private_user_material_can_be_processed_but_not_implicitly_trained(self):
        row = resource(
            rights_status="permission_granted",
            access_mode="user_private",
            privacy_scope="owner_private",
            revocable=True,
            training_eligible=False,
            content_status="authorized",
        )
        self.assertEqual(validate_resource(row), [])
        self.assertTrue(content_processing_allowed(row))
        self.assertFalse(model_training_allowed(row))

    def test_masterbot_target_out_of_range_is_rejected(self):
        row = resource(masterbot_targets=[66])
        self.assertIn("masterbot_targets", {item.code for item in validate_resource(row)})

    def test_duplicate_ids_are_rejected(self):
        self.assertIn("duplicate_resource_id", {item.code for item in validate_catalog([resource(), resource()])})

    def test_training_requires_explicit_item_rights_and_permission_basis(self):
        row = resource(rights_status="permission_granted", license_id="", training_eligible=True)
        self.assertEqual(validate_resource(row), [])
        row["rights_status"] = "unknown"
        self.assertFalse(model_training_allowed(row))


if __name__ == "__main__":
    unittest.main()
