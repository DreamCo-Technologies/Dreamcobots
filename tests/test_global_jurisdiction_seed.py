"""Tests for the UN M49 statistical jurisdiction seed normalizer."""
import importlib.util
from datetime import date
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "stages/09_watchtower/global_jurisdiction_seed.py"
SPEC = importlib.util.spec_from_file_location("global_jurisdiction_seed", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class GlobalJurisdictionSeedTests(unittest.TestCase):
    def test_country_area_row_preserves_m49_and_iso_codes(self):
        rows = MODULE.normalize_m49_rows([{
            "Country or Area": "Canada",
            "M49 Code": "124",
            "Region Code": "019",
            "Region Name": "Americas",
            "Sub-region Code": "021",
            "Sub-region Name": "Northern America",
            "ISO-alpha2 Code": "CA",
            "ISO-alpha3 Code": "CAN",
        }], source_checked_on=date(2026, 12, 9))
        row = rows[0]
        self.assertEqual(row["jurisdiction_id"], "M49-124")
        self.assertEqual(row["jurisdiction_type"], "statistical_seed")
        self.assertEqual(row["m49_record_kind"], "unclassified")
        self.assertEqual(row["iso_alpha2"], "CA")
        self.assertEqual(row["iso_alpha3"], "CAN")
        self.assertEqual(row["source_checked_on"], "2026-12-09")
        self.assertFalse(row["sovereignty_or_recognition_determined"])
        self.assertEqual(row["government_portal_status"], "not_discovered")
        self.assertEqual(MODULE.validate_m49_seed(rows), rows)

    def test_region_row_is_not_misclassified_without_explicit_row_kind(self):
        rows = MODULE.normalize_m49_rows([{
            "Country or Area": "Northern America",
            "M49 Code": "021",
            "Region Code": "019",
            "Region Name": "Americas",
            "Sub-region Code": "021",
            "Sub-region Name": "Northern America",
            "ISO-alpha2 Code": "",
            "ISO-alpha3 Code": "",
        }])
        self.assertEqual(rows[0]["jurisdiction_type"], "statistical_seed")
        self.assertEqual(rows[0]["m49_record_kind"], "unclassified")
        self.assertIsNone(rows[0]["iso_alpha2"])
        self.assertIsNone(rows[0]["iso_alpha3"])

    def test_numeric_m49_codes_are_zero_padded(self):
        rows = MODULE.normalize_m49_rows([{
            "country_or_area_name": "Example Area",
            "m49_code": "12",
            "iso_alpha2": "XA",
            "iso_alpha3": "XAA",
        }])
        self.assertEqual(rows[0]["m49_code"], "012")

    def test_duplicate_m49_codes_are_rejected(self):
        row = {"Country or Area": "Canada", "M49 Code": "124", "ISO-alpha2 Code": "CA", "ISO-alpha3 Code": "CAN"}
        with self.assertRaisesRegex(ValueError, "duplicate M49"):
            MODULE.normalize_m49_rows([row, dict(row, **{"Country or Area": "Different Area"})])

    def test_invalid_iso_codes_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "iso_alpha2"):
            MODULE.normalize_m49_rows([{
                "Country or Area": "Example Area", "M49 Code": "999",
                "ISO-alpha2 Code": "CAN", "ISO-alpha3 Code": "XAA",
            }])

    def test_seed_cannot_claim_government_or_sovereignty_status(self):
        rows = MODULE.normalize_m49_rows([{
            "Country or Area": "Canada", "M49 Code": "124",
            "ISO-alpha2 Code": "CA", "ISO-alpha3 Code": "CAN",
        }])
        rows[0]["sovereignty_or_recognition_determined"] = True
        with self.assertRaisesRegex(ValueError, "sovereignty"):
            MODULE.validate_m49_seed(rows)


    def test_official_m49_overview_table_parses_country_area_and_region_fields(self):
        headers = [
            "Global Code", "Global Name", "Region Code", "Region Name",
            "Sub-region Code", "Sub-region Name", "Intermediate Region Code",
            "Intermediate Region Name", "Country or Area", "M49 Code",
            "ISO-alpha2 Code", "ISO-alpha3 Code",
            "Least Developed Countries (LDC)", "Land Locked Developing Countries (LLDC)",
            "Small Island Developing States (SIDS)",
        ]
        cells = ["001", "World", "019", "Americas", "021", "Northern America", "", "",
                 "Canada", "124", "CA", "CAN", "", "", ""]
        html = "<html><table><tr>" + "".join(f"<th>{x}</th>" for x in headers) + "</tr><tr>" + "".join(f"<td>{x}</td>" for x in cells) + "</tr></table></html>"
        rows = MODULE.parse_m49_overview_html(html, source_checked_on=date(2026, 12, 9))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["country_or_area_name"], "Canada")
        self.assertEqual(rows[0]["region_name"], "Americas")
        self.assertEqual(rows[0]["subregion_name"], "Northern America")
        self.assertEqual(rows[0]["m49_record_kind"], "country_or_area")

    def test_m49_fetcher_uses_fixed_official_https_host_and_normalizes_rows(self):
        headers = [
            "Global Code", "Global Name", "Region Code", "Region Name",
            "Sub-region Code", "Sub-region Name", "Intermediate Region Code",
            "Intermediate Region Name", "Country or Area", "M49 Code",
            "ISO-alpha2 Code", "ISO-alpha3 Code",
            "Least Developed Countries (LDC)", "Land Locked Developing Countries (LLDC)",
            "Small Island Developing States (SIDS)",
        ]
        cells = ["001", "World", "019", "Americas", "021", "Northern America", "", "",
                 "Canada", "124", "CA", "CAN", "", "", ""]
        html = ("<table><tr>" + "".join(f"<th>{x}</th>" for x in headers) + "</tr><tr>" +
                "".join(f"<td>{x}</td>" for x in cells) + "</tr></table>").encode()

        class FakeHeaders:
            def get_content_type(self):
                return "text/html"

        class FakeResponse:
            headers = FakeHeaders()
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def geturl(self):
                return MODULE.M49_URL
            def read(self, limit):
                return html[:limit]

        class FakeOpener:
            def open(self, request, timeout):
                self.request = request
                self.timeout = timeout
                return FakeResponse()

        opener = FakeOpener()
        rows = MODULE.fetch_m49_overview_seed(opener=opener, source_checked_on=date(2026, 12, 9))
        self.assertEqual(rows[0]["iso_alpha3"], "CAN")
        self.assertEqual(opener.request.full_url, MODULE.M49_URL)
        self.assertEqual(opener.timeout, 15)

    def test_m49_fetcher_rejects_external_final_host(self):
        class FakeHeaders:
            def get_content_type(self):
                return "text/html"

        class FakeResponse:
            headers = FakeHeaders()
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def geturl(self):
                return "https://example.com/m49"
            def read(self, limit):
                return b"x" * 1100

        class FakeOpener:
            def open(self, request, timeout):
                return FakeResponse()

        with self.assertRaisesRegex(ValueError, "outside the official"):
            MODULE.fetch_m49_overview_seed(opener=FakeOpener())


    def test_m49_fetcher_rejects_oversized_response(self):
        class FakeHeaders:
            def get_content_type(self):
                return "text/html"

        class FakeResponse:
            headers = FakeHeaders()
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def geturl(self):
                return MODULE.M49_URL
            def read(self, limit):
                return b"x" * limit

        class FakeOpener:
            def open(self, request, timeout):
                return FakeResponse()

        with self.assertRaisesRegex(ValueError, "response-size limit"):
            MODULE.fetch_m49_overview_seed(opener=FakeOpener(), max_bytes=1024)

    def test_empty_and_non_row_inputs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "cannot be empty"):
            MODULE.normalize_m49_rows([])
        with self.assertRaisesRegex(ValueError, "iterable"):
            MODULE.normalize_m49_rows("not rows")

    def test_one_shot_iterables_are_consumed_once_and_empty_ones_rejected(self):
        with self.assertRaisesRegex(ValueError, "cannot be empty"):
            MODULE.normalize_m49_rows(iter(()))
        rows = MODULE.normalize_m49_rows(iter([{"Country or Area": "Example", "M49 Code": "4"}]))
        self.assertEqual([row["m49_code"] for row in rows], ["004"])


if __name__ == "__main__":
    unittest.main()
