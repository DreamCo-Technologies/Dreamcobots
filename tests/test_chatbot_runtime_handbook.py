"""Contract checks for the chatbot runtime engineering handbook."""
from __future__ import annotations
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDBOOK = ROOT / "docs" / "CHATBOT_RUNTIME_ENGINEERING_HANDBOOK.md"

class ChatbotRuntimeHandbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = HANDBOOK.read_text(encoding="utf-8")

    def test_required_runtime_topics_are_documented(self):
        for topic in (
            "Asynchronous Redis", "Session and conversation state",
            "Provider routing and model adapters", "Streaming, cancellation and backpressure",
            "Deadlines, retries and idempotency", "Distributed rate limiting",
            "Structured logging and observability", "Security and privacy controls",
            "Test strategy", "Staged implementation and release gates",
        ):
            with self.subTest(topic=topic):
                self.assertIn(topic, self.text)

    def test_current_state_is_not_misrepresented(self):
        self.assertIn("does not declare", self.text)
        self.assertIn("not evidence that the Redis-backed chatbot runtime has been installed", self.text)
        self.assertIn("seed/content file", self.text)
        self.assertIn("not proof of a working chatbot runtime", self.text)

    def test_legacy_aioredis_is_not_recommended(self):
        self.assertIn("redis.asyncio", self.text)
        self.assertIn("Do not introduce the retired standalone `aioredis` package", self.text)

    def test_offline_unit_tests_and_explicit_integration_service(self):
        self.assertIn("deterministic fakes", self.text)
        self.assertIn("local ephemeral Redis service", self.text)
        self.assertIn("must not require a live Redis account", self.text)

if __name__ == "__main__":
    unittest.main()
