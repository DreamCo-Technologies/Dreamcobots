import tempfile
import unittest
from pathlib import Path

from buddy.opportunities.catalog import OpportunityCatalog
from buddy.opportunities.feeds import (
    parse_ics_calendar,
    parse_json_opportunity_feed,
)


class OpportunityFeedTests(unittest.TestCase):
    def test_parses_utc_ics_events_and_folded_lines(self):
        ics = (
            "BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:expo-1\r\nSUMMARY:Wisconsin Tech\r\n"
            "DESCRIPTION:Networking event\r\nLOCATION:Green Bay, WI\r\n"
            "DTSTART:20270110T150000Z\r\nDTEND:20270110T180000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        rows = parse_ics_calendar(
            ics,
            source_name="Organizer",
            source_url="https://example.org/events.ics",
            state_code="WI",
        )
        self.assertEqual(len(rows), 1)
        self.assertRegex(rows[0].opportunity_id, r"^ics:[0-9a-f]{64}$")
        self.assertEqual(rows[0].source_record_id, "expo-1")
        self.assertEqual(rows[0].dedupe_key, rows[0].opportunity_id)
        self.assertEqual(rows[0].metadata["feed_url"], "https://example.org/events.ics")
        repeated = parse_ics_calendar(
            ics,
            source_name="Organizer",
            source_url="https://example.org/events.ics",
            state_code="WI",
        )
        self.assertEqual(repeated[0].opportunity_id, rows[0].opportunity_id)
        self.assertEqual(rows[0].location, "Green Bay, WI")

    def test_rejects_floating_ics_datetime_instead_of_guessing_timezone(self):
        ics = "BEGIN:VEVENT\nSUMMARY:Local event\nDTSTART:20270110T090000\nEND:VEVENT"
        with self.assertRaises(ValueError):
            parse_ics_calendar(
                ics,
                source_name="Organizer",
                source_url="https://example.org/events.ics",
            )

    def test_maps_authorized_json_feed_and_keeps_provenance(self):
        payload = {
            "items": [
                {
                    "id": "auction-7",
                    "title": "County plow truck",
                    "url": "https://example.gov/item/7",
                    "location": "Madison, WI",
                    "state_code": "WI",
                    "price_cents": 100000,
                }
            ]
        }
        rows = parse_json_opportunity_feed(
            payload,
            source_name="County",
            source_url="https://example.gov/feed.json",
            kind="auction",
        )
        self.assertRegex(rows[0].opportunity_id, r"^json:[0-9a-f]{64}$")
        self.assertEqual(rows[0].source_record_id, "auction-7")
        self.assertEqual(rows[0].dedupe_key, rows[0].opportunity_id)
        repeated = parse_json_opportunity_feed(
            payload,
            source_name="County",
            source_url="https://example.gov/feed.json",
            kind="auction",
        )
        self.assertEqual(repeated[0].opportunity_id, rows[0].opportunity_id)
        self.assertEqual(rows[0].metadata["feed_url"], "https://example.gov/feed.json")

    def test_multiple_items_without_individual_urls_remain_distinct(self):
        payload = {
            "items": [
                {"id": "one", "title": "Truck"},
                {"id": "two", "title": "Tractor"},
            ]
        }
        rows = parse_json_opportunity_feed(
            payload,
            source_name="County",
            source_url="https://example.gov/feed.json",
            kind="auction",
        )
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0].dedupe_key, rows[1].dedupe_key)

    def test_ics_recurring_occurrences_with_same_uid_remain_distinct(self):
        ics = (
            "BEGIN:VCALENDAR\n"
            "BEGIN:VEVENT\nUID:series-1\nSUMMARY:Weekly workshop\n"
            "RECURRENCE-ID:20270110T150000Z\nDTSTART:20270110T150000Z\nEND:VEVENT\n"
            "BEGIN:VEVENT\nUID:series-1\nSUMMARY:Weekly workshop\n"
            "RECURRENCE-ID:20270117T150000Z\nDTSTART:20270117T150000Z\nEND:VEVENT\n"
            "END:VCALENDAR\n"
        )
        rows = parse_ics_calendar(
            ics, source_name="Organizer", source_url="https://example.org/series.ics"
        )
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0].opportunity_id, rows[1].opportunity_id)
        self.assertNotEqual(rows[0].dedupe_key, rows[1].dedupe_key)
        self.assertEqual(rows[0].source_record_id, rows[1].source_record_id)

    def test_json_provider_ids_are_namespaced_by_source_and_format(self):
        payload = {"items": [{"id": "shared-1", "title": "Workshop"}]}
        first = parse_json_opportunity_feed(
            payload,
            source_name="County A",
            source_url="https://a.example.gov/feed.json",
            kind="event",
        )
        second = parse_json_opportunity_feed(
            payload,
            source_name="County B",
            source_url="https://b.example.gov/feed.json",
            kind="event",
        )
        self.assertNotEqual(first[0].opportunity_id, second[0].opportunity_id)
        self.assertEqual(first[0].source_record_id, second[0].source_record_id)
        different_kind = parse_json_opportunity_feed(
            payload,
            source_name="County A",
            source_url="https://a.example.gov/feed.json",
            kind="auction",
        )
        self.assertNotEqual(first[0].opportunity_id, different_kind[0].opportunity_id)

    def test_same_named_fallback_records_with_different_dates_persist(self):
        payload = {
            "items": [
                {"title": "Workshop", "start": "2027-01-10T15:00:00Z"},
                {"title": "Workshop", "start": "2027-01-17T15:00:00Z"},
            ]
        }
        rows = parse_json_opportunity_feed(
            payload,
            source_name="Organizer",
            source_url="https://example.org/feed.json",
            kind="event",
        )
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0].opportunity_id, rows[1].opportunity_id)
        with tempfile.TemporaryDirectory() as tmp:
            db = OpportunityCatalog(Path(tmp) / "opportunities.sqlite3")
            for row in rows:
                db.upsert(row)
            self.assertEqual(db.count(), 2)

    def test_rejects_insecure_feed_provenance_even_when_item_url_is_https(self):
        payload = {
            "items": [
                {"id": "one", "title": "Truck", "url": "https://example.gov/item"}
            ]
        }
        ics = "BEGIN:VEVENT\nSUMMARY:Event\nDTSTART:20270110T150000Z\nURL:https://example.gov/event\nEND:VEVENT"
        for source_url in (
            "http://example.gov/feed",
            "https://@example.gov/feed",
            "https://[broken",
        ):
            with (
                self.subTest(source_url=source_url),
                self.assertRaisesRegex(ValueError, "feed source_url"),
            ):
                parse_json_opportunity_feed(
                    payload, source_name="County", source_url=source_url, kind="auction"
                )
            with (
                self.subTest(source_url=source_url),
                self.assertRaisesRegex(ValueError, "feed source_url"),
            ):
                parse_ics_calendar(ics, source_name="County", source_url=source_url)

    def test_rejects_unexpected_json_feed_shape(self):
        with self.assertRaises(TypeError):
            parse_json_opportunity_feed(
                {"results": []},
                source_name="x",
                source_url="https://example.org/feed",
                kind="event",
            )


if __name__ == "__main__":
    unittest.main()
