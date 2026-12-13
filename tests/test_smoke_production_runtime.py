from __future__ import annotations
import unittest
from tools.smoke_production_runtime import evaluate_runtime_evidence, extract_route_runtime_diagnostics


def make_health(route_initialized=True):
    return {"ok": True, "runtimeMode": "full" if route_initialized else "health-only",
            "routeRuntimeInitialized": route_initialized,
            "routeRuntimeFailure": None if route_initialized else "route_registration_failed"}


def make_readiness(route_initialized=True, database_configured=True, database_healthy=True,
                   stripe=False, webhook=False, openai=False, ready=False):
    return {"ready": ready, "checks": {
        "routeRuntimeInitialized": route_initialized,
        "routeRuntimeFailure": None if route_initialized else "route_registration_failed",
        "databaseConfigured": database_configured, "databaseHealthy": database_healthy,
        "stripeConfigured": stripe, "stripeWebhookConfigured": webhook, "openaiConfigured": openai,
    }}


class ProductionRuntimeSmokeTests(unittest.TestCase):
    def test_requires_registered_routes_and_live_database_probe(self):
        result = evaluate_runtime_evidence(make_health(), make_readiness())
        self.assertTrue(result["passed"])
        self.assertTrue(result["route_runtime_initialized"])
        self.assertTrue(result["database_healthy"])

    def test_route_registration_failure_blocks_runtime_smoke(self):
        result = evaluate_runtime_evidence(make_health(False), make_readiness(route_initialized=False))
        self.assertFalse(result["passed"])
        self.assertFalse(result["route_runtime_initialized"])

    def test_missing_database_configuration_blocks_runtime_smoke(self):
        result = evaluate_runtime_evidence(make_health(), make_readiness(database_configured=False, database_healthy=False))
        self.assertFalse(result["passed"])
        self.assertFalse(result["database_configured"])

    def test_missing_external_provider_credentials_are_not_claimed_connected(self):
        result = evaluate_runtime_evidence(make_health(), make_readiness(stripe=False, webhook=False, openai=False, ready=False))
        self.assertTrue(result["passed"])
        self.assertTrue(result["core_smoke_passed"])
        self.assertEqual(result["smoke_scope"], "isolated_ci_production_mode")
        self.assertFalse(result["application_ready"])
        self.assertEqual(result["external_configuration"], {"stripe": False, "stripe_webhook": False, "openai": False})

    def test_route_diagnostic_is_extracted_and_secret_values_are_redacted(self):
        log = ("ordinary startup line\nDreamCo full route runtime unavailable; "
               "database_url=postgresql://ci:private-password@localhost/db")
        result = extract_route_runtime_diagnostics(log, ("private-password",))
        self.assertEqual(len(result), 1)
        self.assertIn("DreamCo full route runtime unavailable", result[0])
        self.assertNotIn("private-password", result[0])
        self.assertIn("[REDACTED]", result[0])

    def test_route_diagnostic_extraction_ignores_unrelated_logs(self):
        self.assertEqual(extract_route_runtime_diagnostics("server started\nGET /api/health 200"), [])


if __name__ == "__main__":
    unittest.main()
