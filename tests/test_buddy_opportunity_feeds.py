import unittest

from buddy.opportunities.feeds import (
    parse_ics_calendar,
    parse_json_opportunity_feed,
)

class OpportunityFeedTests(unittest.TestCase):
    def test_parses_utc_ics_events_and_folded_lines(self):
        ics=("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:expo-1\r\nSUMMARY:Wisconsin Tech\r\n"
             "DESCRIPTION:Networking event\r\nLOCATION:Green Bay, WI\r\n"
             "DTSTART:20270110T150000Z\r\nDTEND:20270110T180000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
        rows=parse_ics_calendar(ics,source_name="Organizer",source_url="https://example.org/events.ics",state_code="WI")
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0].opportunity_id,"expo-1")
        self.assertEqual(rows[0].location,"Green Bay, WI")
    def test_rejects_floating_ics_datetime_instead_of_guessing_timezone(self):
        ics="BEGIN:VEVENT\nSUMMARY:Local event\nDTSTART:20270110T090000\nEND:VEVENT"
        with self.assertRaises(ValueError):
            parse_ics_calendar(ics,source_name="Organizer",source_url="https://example.org/events.ics")
    def test_maps_authorized_json_feed_and_keeps_provenance(self):
        payload={"items":[{"id":"auction-7","title":"County plow truck","url":"https://example.gov/item/7","location":"Madison, WI","state_code":"WI","price_cents":100000}]}
        rows=parse_json_opportunity_feed(payload,source_name="County",source_url="https://example.gov/feed.json",kind="auction")
        self.assertEqual(rows[0].opportunity_id,"auction-7")
        self.assertEqual(rows[0].metadata["feed_url"],"https://example.gov/feed.json")
    def test_multiple_items_without_individual_urls_remain_distinct(self):
        payload={"items":[{"id":"one","title":"Truck"},{"id":"two","title":"Tractor"}]}
        rows=parse_json_opportunity_feed(payload,source_name="County",source_url="https://example.gov/feed.json",kind="auction")
        self.assertEqual(len(rows),2)
        self.assertNotEqual(rows[0].dedupe_key,rows[1].dedupe_key)
    def test_rejects_unexpected_json_feed_shape(self):
        with self.assertRaises(TypeError):
            parse_json_opportunity_feed({"results":[]},source_name="x",source_url="https://example.org/feed",kind="event")

if __name__=="__main__": unittest.main()
