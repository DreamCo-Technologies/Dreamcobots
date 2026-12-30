import json
import tempfile
import unittest
from pathlib import Path

from scripts import poll_youtube_rss, watch_youtube_urls


class YouTubeWatcherTests(unittest.TestCase):
    def test_manual_queue_validates_and_deduplicates_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "youtube_urls.txt"
            path.write_text(
                "# comment\nhttps://www.youtube.com/watch?v=rfscVS0vtbw\n"
                "https://youtu.be/rfscVS0vtbw\nhttp://youtube.com/watch?v=rfscVS0vtbw\n",
                encoding="utf-8",
            )
            result = watch_youtube_urls.build_queue(path)
            self.assertEqual(result["unique_video_count"], 1)
            self.assertEqual(result["rejected_count"], 1)
            self.assertFalse(result["records"][0]["caption_downloaded"])
            self.assertFalse(result["records"][0]["training_authorized"])

    def test_manual_queue_rejects_non_youtube_and_bad_video_ids(self):
        self.assertIsNone(watch_youtube_urls.video_id_from_url("https://example.com/watch?v=rfscVS0vtbw"))
        self.assertIsNone(watch_youtube_urls.video_id_from_url("https://youtube.com/watch?v=short"))

    def test_feed_url_is_limited_to_official_feed_endpoint(self):
        self.assertIsNone(poll_youtube_rss.feed_url_for({"feed_url": "https://evil.example/feeds/videos.xml?channel_id=UC123"}, "channel"))
        self.assertIsNone(poll_youtube_rss.feed_url_for({"channel_id": "bad"}, "channel"))

    def test_rss_discovery_deduplicates_and_never_claims_training(self):
        rows = [
            {"video_id": "rfscVS0vtbw", "title": "Python", "url": "https://www.youtube.com/watch?v=rfscVS0vtbw", "published_at": None},
            {"video_id": "rfscVS0vtbw", "title": "Python duplicate", "url": "https://www.youtube.com/watch?v=rfscVS0vtbw", "published_at": None},
        ]
        config = {"max_new_videos_per_feed": 3, "channels": [{"name": "test", "channel_id": "UC8butISFwT-Wl7EV0hUK0BQ"}], "playlists": []}
        result = poll_youtube_rss.build_discovery(config, fetcher=lambda url, limit: rows[:limit])
        self.assertEqual(result["video_count"], 1)
        self.assertFalse(result["videos"][0]["caption_downloaded"])
        self.assertFalse(result["videos"][0]["training_authorized"])

    def test_feed_errors_are_reported_without_failing_other_feeds(self):
        config = {"max_new_videos_per_feed": 2, "channels": [{"name": "bad", "channel_id": "UC8butISFwT-Wl7EV0hUK0BQ"}], "playlists": []}
        result = poll_youtube_rss.build_discovery(config, fetcher=lambda *_: (_ for _ in ()).throw(TimeoutError("timeout")))
        self.assertEqual(result["error_count"], 1)
        self.assertEqual(result["video_count"], 0)


if __name__ == "__main__":
    unittest.main()
