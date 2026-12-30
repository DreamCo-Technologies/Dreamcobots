from __future__ import annotations

import unittest

from media_studio.integrations import BuddyPersonaMediaBridge, PersonaMediaError


class MediaStudioIntegrationsPersonaTests(unittest.TestCase):
    def test_persona_bridge_is_exported_from_installable_integration_package(self):
        self.assertTrue(callable(BuddyPersonaMediaBridge))
        self.assertTrue(issubclass(PersonaMediaError, RuntimeError))


if __name__ == "__main__":
    unittest.main()
