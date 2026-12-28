"""Concrete shared-route smoke evidence does not certify independent roles."""

import copy
import unittest

from buddy.fleet_runtime.shared_diagnostics import (
    build_shared_diagnostics,
    shared_route_candidates,
    validate_shared_diagnostics,
)


class SharedDiagnosticsTests(unittest.TestCase):
    def test_actual_runtime_smoke_and_boundary(self):
        from tools.fleet_runtime_audit import audit_bots, unit_tests_pass

        self.assertTrue(unit_tests_pass(skip=False))
        rows = build_shared_diagnostics(audit_bots(True)["rows"])
        validate_shared_diagnostics(rows, True)
        self.assertEqual(len(rows), 20)
        self.assertTrue(any(row["candidates"] for row in rows))
        self.assertTrue(
            any(c["offline_smoke_passed"] for row in rows for c in row["candidates"])
        )
        self.assertTrue(all(not row["independent_runtime_verified"] for row in rows))
        self.assertTrue(
            all(
                not c["offline_smoke_passed"]
                for row in rows
                for c in row["candidates"]
                if c["run_policy"] != "allowed"
            )
        )
        for field in ("independent_runtime_verified", "candidates"):
            forged = copy.deepcopy(rows)
            forged[0][field] = True
            with self.assertRaises(ValueError):
                validate_shared_diagnostics(forged, True)
        with self.assertRaises(ValueError):
            validate_shared_diagnostics(rows, False)

    def test_no_blanket_shared_id_mapping(self):
        candidates = shared_route_candidates()
        self.assertEqual(set(candidates), set(range(46, 66)))
        # The source currently includes explicit teammate routes and genuinely
        # unmapped profiles. Do not interpret all 20 collaborator IDs as routes.
        self.assertTrue(any(not slugs for slugs in candidates.values()))
