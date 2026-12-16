from __future__ import annotations

import unittest

from buddy.gaming.gametitan_studio_core import (
    GameTitanStudioCore,
    SCENE_SCHEMA,
    StudioValidationError,
)


class GameTitanStudioCoreTests(unittest.TestCase):
    def setUp(self):
        self.core = GameTitanStudioCore()
        self.scene = self.core.new_scene(
            project_id="test-project", title="Offline CAD Test"
        )

    def test_new_scene_is_explicitly_offline_and_engine_neutral(self):
        self.assertEqual(self.scene["schema"], SCENE_SCHEMA)
        self.assertTrue(self.scene["settings"]["offline"])
        self.assertEqual(self.scene["objects"], [])

    def test_add_update_remove_and_export_object(self):
        scene = self.core.add_object(
            self.scene,
            object_id="box-1",
            kind="box",
            name="Foundation",
            position=(2, 0, 3),
            dimensions=(4, 1, 5),
            color="#123456",
        )
        scene = self.core.update_object(scene, "box-1", position=(3, 0, 4))
        self.assertEqual(scene["objects"][0]["position"], [3.0, 0.0, 4.0])
        exported = self.core.export_scene(scene)
        loaded = self.core.load_scene(exported)
        self.assertEqual(loaded, scene)
        self.assertEqual(self.core.remove_object(loaded, "box-1")["objects"], [])

    def test_duplicate_ids_are_rejected(self):
        scene = self.core.add_object(self.scene, object_id="box-1", kind="box")
        with self.assertRaisesRegex(StudioValidationError, "duplicate object id"):
            self.core.add_object(scene, object_id="box-1", kind="sphere")

    def test_invalid_geometry_is_rejected(self):
        with self.assertRaisesRegex(StudioValidationError, "greater than zero"):
            self.core.add_object(
                self.scene, object_id="bad", kind="box", scale=(1, 0, 1)
            )
        with self.assertRaisesRegex(StudioValidationError, "finite numbers"):
            self.core.add_object(
                self.scene,
                object_id="nan",
                kind="box",
                position=(0, float("nan"), 0),
            )

    def test_external_asset_fields_and_non_offline_scenes_are_rejected(self):
        scene = dict(self.scene)
        scene["settings"] = {"grid_spacing": 1, "offline": False}
        with self.assertRaisesRegex(StudioValidationError, "remain offline"):
            self.core.validate_scene(scene)
        scene_with_object = self.core.add_object(
            self.scene, object_id="remote", kind="box"
        )
        scene_with_object["objects"][0]["asset_url"] = "https://example.invalid/a.glb"
        with self.assertRaisesRegex(StudioValidationError, "exactly"):
            self.core.validate_scene(scene_with_object)

    def test_project_manifest_hashes_canonical_scene(self):
        scene = self.core.add_object(self.scene, object_id="spawn-1", kind="spawn")
        project = self.core.export_project(scene)
        self.assertEqual(project["project_id"], "test-project")
        self.assertEqual(len(project["scene_sha256"]), 64)
        self.assertEqual(project["build_boundary"]["network_access"], "disabled")
        self.assertEqual(project["scene"], scene)

    def test_unknown_updates_and_removals_fail_closed(self):
        with self.assertRaisesRegex(StudioValidationError, "unknown object id"):
            self.core.update_object(self.scene, "missing", name="No")
        with self.assertRaisesRegex(StudioValidationError, "unknown object id"):
            self.core.remove_object(self.scene, "missing")

    def test_json_import_rejects_malformed_input(self):
        with self.assertRaisesRegex(StudioValidationError, "valid JSON"):
            self.core.load_scene("{broken")


if __name__ == "__main__":
    unittest.main()
