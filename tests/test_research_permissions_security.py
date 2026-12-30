from __future__ import annotations

import unittest

from buddy.research.permissions import domain_allowed, mint_research_permit

KEY = "security-test-key-with-at-least-thirty-two-characters"


class ResearchPermissionSecurityTests(unittest.TestCase):
    def test_signed_research_permission_rejects_tampering_and_expiry(self):
        permit = mint_research_permit(
            approved_by="owner",
            topics=("qwen",),
            allowed_domains=("github.com",),
            signing_key=KEY,
            max_queries=2,
            valid_minutes=2,
        )
        self.assertTrue(permit.verify(KEY))
        self.assertFalse(permit.verify(KEY + "tampered"))
        self.assertFalse(permit.verify(KEY, now=permit.expires_at))
        self.assertTrue(permit.authorizes("Qwen official docs"))
        self.assertFalse(permit.authorizes("unrelated subject"))

    def test_permission_domain_filter_requires_https_and_exact_host_boundary(self):
        self.assertTrue(
            domain_allowed("https://docs.github.com/reference", ("github.com",))
        )
        self.assertFalse(
            domain_allowed("https://github.com.attacker.example/", ("github.com",))
        )
        self.assertFalse(domain_allowed("http://github.com/", ("github.com",)))
        self.assertFalse(
            domain_allowed("https://user:secret@github.com/", ("github.com",))
        )

    def test_empty_permission_scope_cannot_be_minted(self):
        with self.assertRaises(ValueError):
            mint_research_permit(
                approved_by="owner",
                topics=(),
                allowed_domains=("github.com",),
                signing_key=KEY,
            )


if __name__ == "__main__":
    unittest.main()
