# Buddy YouTube URL and RSS discovery

## Manual batch queue

Add one HTTPS YouTube URL per line to `videos/youtube_urls.txt`. Blank lines and lines beginning with `#` are ignored. Supported forms are watch, youtu.be, shorts, live and embed URLs. Duplicate video IDs are removed.

The workflow validates the URLs and writes evidence/youtube/manual_queue.json (planned — not in the repository yet). It does not download captions or media.

## Channel and playlist feed configuration

Edit `videos/youtube_feeds.json`:

```json
{
  "max_new_videos_per_feed": 3,
  "channels": [
    {
      "name": "freeCodeCamp.org",
      "channel_id": "UC8butISFwT-Wl7EV0hUK0BQ"
    }
  ],
  "playlists": []
}
```

Channel IDs are converted to the official YouTube Atom feed endpoint. Playlist entries may supply a `playlist_id` or a validated `feed_url` using the official `www.youtube.com/feeds/videos.xml` endpoint and `playlist_id` query. If YouTube does not serve a requested playlist feed, the failure is recorded in the evidence instead of silently claiming success.

The nightly workflow runs at 03:00 UTC. It also runs when the feed configuration or URL queue changes on `main`, and can be started manually. Discovery results are written to `evidence/youtube/rss_discovery.json`.

## Rights and mastery boundaries

- RSS feeds provide discovery metadata, not a license to copy or train on a creator's work.
- No captions, transcripts, or video files are downloaded by these scripts.
- Discovered URLs remain pending rights review and owner-approved transcript intake.
- A YouTube URL or caption being publicly accessible does not make it DreamCo-owned or training-authorized.
- The existing FastTrack pipeline remains a retrieval index and lightweight lexical router; it does not update neural weights.
- The workflow proposes generated evidence through a pull request and never pushes generated evidence directly to `main`.
- GitHub Actions usage, network availability, and storage costs are not guaranteed to be zero.

## Tests

Run:

```bash
python -m py_compile scripts/watch_youtube_urls.py scripts/poll_youtube_rss.py
python -m unittest tests.test_youtube_watchers -v
```

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/run_buddy_dataset_discovery.py](tools/run_buddy_dataset_discovery.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
