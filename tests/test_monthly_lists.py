from __future__ import annotations

import unittest

from buddy.learning.monthly_lists import MINIMUM_RESOURCES, check_report


def report(**changes) -> dict:
    return {"resources": 676, "catalog_rows": 676, "needs_practice": 7, **changes}


class MonthlyListReportTests(unittest.TestCase):
    def test_a_catalog_that_grew_is_accepted(self):
        check_report(report())

    def test_a_row_without_its_own_version_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "675 written, 676 cataloged"):
            check_report(report(resources=675))

    def test_a_catalog_that_shrank_is_rejected(self):
        short = MINIMUM_RESOURCES - 1
        with self.assertRaisesRegex(RuntimeError, "incomplete"):
            check_report(report(resources=short, catalog_rows=short))

    def test_an_empty_practice_list_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "practice"):
            check_report(report(needs_practice=0))


if __name__ == "__main__":
    unittest.main()
