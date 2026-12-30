from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy.knowledge.open_source_harvester import (
    OpenSourceKnowledgeVault,
    OpenSourceResource,
)
from buddy.research.google_search_adapter import GoogleCustomSearchAdapter
from buddy.research.permissions import domain_allowed, mint_research_permit
from dreamco_platform.customization import (
    BuddyProfile,
    CulturalContext,
    PersonalityProfile,
)
from dreamco_platform.customization.persona import (
    AvatarAppearance,
    CustomBuddyPersona,
    PersonaRegistry,
    VoicePreferences,
)

KEY = "test-signing-key-that-is-at-least-thirty-two-characters-long"


class ResearchPermissionTests(unittest.TestCase):
    def setUp(self):
        self.permit = mint_research_permit(
            approved_by="test-owner",
            topics=("qwen", "coder"),
            allowed_domains=("github.com", "huggingface.co"),
            signing_key=KEY,
            max_queries=1,
            valid_minutes=5,
        )

    def test_hmac_permit_verifies_and_expires(self):
        self.assertTrue(self.permit.verify(KEY))
        self.assertFalse(self.permit.verify(KEY + "wrong"))
        self.assertFalse(self.permit.verify(KEY, now=self.permit.expires_at))
        self.assertTrue(self.permit.authorizes("Qwen coder official docs"))

    def test_domain_allowlist_rejects_lookalike_hosts(self):
        self.assertTrue(domain_allowed("https://docs.github.com/a", ("github.com",)))
        self.assertFalse(
            domain_allowed("https://github.com.attacker.example/a", ("github.com",))
        )
        self.assertFalse(domain_allowed("http://github.com/a", ("github.com",)))

    def test_google_adapter_requires_scoped_permit(self):
        adapter = GoogleCustomSearchAdapter(api_key="test-key", cx_id="test-cx")
        with self.assertRaises(PermissionError):
            adapter.search("Qwen coder")

    def test_google_adapter_uses_correct_endpoint_and_filters_domains(self):
        adapter = GoogleCustomSearchAdapter(
            api_key="test-key", cx_id="test-cx", permit=self.permit, signing_key=KEY
        )

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(
                    {
                        "items": [
                            {
                                "title": "Allowed",
                                "link": "https://huggingface.co/model",
                                "snippet": "card",
                            },
                            {
                                "title": "Lookalike",
                                "link": "https://github.com.attacker.example/repo",
                                "snippet": "bad",
                            },
                        ]
                    }
                ).encode()

        with patch("urllib.request.urlopen", return_value=Response()) as opened:
            results = adapter.search("Qwen coder", max_results=5)
        self.assertEqual([x["title"] for x in results], ["Allowed"])
        self.assertIn(
            "customsearch.googleapis.com/customsearch/v1",
            opened.call_args.args[0].full_url,
        )
        self.assertEqual(adapter._queries_used, 1)
        with self.assertRaises(PermissionError):
            adapter.search("Qwen coder second query")


class OpenSourceHarvesterTests(unittest.TestCase):
    def setUp(self):
        self.vault = OpenSourceKnowledgeVault()
        self.base = {
            "resource_id": "github:example/repo",
            "ecosystem": "github",
            "name": "Example Repo",
            "url": "https://github.com/example/repo",
            "spdx_license": "MIT",
            "division": "software_engineering",
            "summary": "A sample library for parsing structured data.",
            "license_evidence_url": "https://github.com/example/repo/blob/main/LICENSE",
            "capabilities": ("parser", "python"),
        }

    def test_unknown_license_is_blocked(self):
        with self.assertRaises(PermissionError):
            self.vault.ingest_resource(
                OpenSourceResource(**{**self.base, "spdx_license": "UNKNOWN"})
            )

    def test_malformed_resource_ids_are_rejected(self):
        for resource_id in ("", "a", "/x", "github:a/", "github:a//b", "github:a/../b"):
            with self.subTest(resource_id=resource_id), self.assertRaises(ValueError):
                self.vault.ingest_resource(
                    OpenSourceResource(**{**self.base, "resource_id": resource_id})
                )

    def test_copyleft_is_reference_only(self):
        record = self.vault.ingest_resource(
            OpenSourceResource(**{**self.base, "spdx_license": "GPL-3.0-only"})
        )
        self.assertEqual(record["policy_tier"], "copyleft_reference_only_no_copy")
        self.assertFalse(record["training_eligible"])

    def test_permissive_license_is_only_a_candidate_not_automatic_training_permission(
        self,
    ):
        record = self.vault.ingest_resource(OpenSourceResource(**self.base))
        self.assertTrue(record["reuse_candidate"])
        self.assertFalse(record["training_eligible"])
        approved = self.vault.ingest_resource(
            OpenSourceResource(
                **{
                    **self.base,
                    "resource_id": "github:example/approved",
                    "license_evidence_verified": True,
                    "rights_review_passed": True,
                    "training_consent": True,
                }
            )
        )
        self.assertTrue(approved["training_eligible"])

    def test_cc_by_requires_attribution_and_manual_review(self):
        with self.assertRaises(PermissionError):
            self.vault.ingest_resource(
                OpenSourceResource(**{**self.base, "spdx_license": "CC-BY-4.0"})
            )
        record = self.vault.ingest_resource(
            OpenSourceResource(
                **{
                    **self.base,
                    "resource_id": "dataset:ccby",
                    "spdx_license": "CC-BY-4.0",
                    "attribution": "Author, title, license and source URL",
                }
            )
        )
        self.assertFalse(record["training_eligible"])

    def test_non_https_or_credentials_in_source_url_are_blocked(self):
        for url in (
            "http://github.com/example/repo",
            "https://user:pass@github.com/example/repo",
        ):
            with self.subTest(url=url), self.assertRaises(PermissionError):
                self.vault.ingest_resource(
                    OpenSourceResource(**{**self.base, "url": url})
                )

    def test_vault_persists_metadata_atomically(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = OpenSourceKnowledgeVault(Path(tmp) / "vault.json")
            vault.ingest_resource(OpenSourceResource(**self.base))
            path = vault.save()
            payload = json.loads(path.read_text())
            self.assertEqual(payload["total_indexed_resources"], 1)
            self.assertFalse(
                payload["resources"]["github:example/repo"]["raw_source_content_stored"]
            )


def make_persona():
    profile = BuddyProfile(
        "owner-1",
        "Ari",
        PersonalityProfile({"warmth": 0.9, "respect": 1.0}),
        cultural_context=CulturalContext(
            self_described_race_ethnicity=("user described",)
        ),
    )
    return CustomBuddyPersona(
        "ari-main",
        profile,
        AvatarAppearance(skin_tone="deep brown", hair_style="locs"),
        VoicePreferences(
            voice_preset_id=profile.voice_preset_id,
            language="en-US",
            pronunciation_guide={"DreamCo": "Dream Co"},
        ),
    )


class PersonaTests(unittest.TestCase):
    def test_named_persona_keeps_identity_appearance_and_voice_separate(self):
        persona = make_persona()
        payload = persona.to_dict()
        self.assertEqual(payload["display_name"], "Ari")
        self.assertEqual(payload["avatar"]["skin_tone"], "deep brown")
        self.assertFalse(payload["avatar"]["identity_to_appearance_inference"])
        self.assertFalse(payload["voice"]["voice_cloning_authorized"])

    def test_registry_is_owner_scoped_and_supports_multiple_characters(self):
        registry = PersonaRegistry()
        registry.add(make_persona())
        second_profile = BuddyProfile(
            "owner-1", "Mika", PersonalityProfile({"warmth": 0.3})
        )
        registry.add(CustomBuddyPersona("mika-main", second_profile))
        self.assertEqual(len(registry.list_for_owner("owner-1")), 2)
        with self.assertRaises(KeyError):
            registry.get("owner-2", "ari-main")

    def test_speech_adapter_receives_user_preferences(self):
        persona = make_persona()

        class Adapter:
            def synthesize(self, text, *, voice):
                return {"text": text, "voice": voice}

        result = PersonaRegistry.speak(persona, "Hello", Adapter())
        self.assertEqual(result["voice"]["language"], "en-US")
        self.assertEqual(result["voice"]["pronunciation_guide"]["DreamCo"], "Dream Co")


if __name__ == "__main__":
    unittest.main()
