import pytest

from buddy_os.data_sovereignty.official_export_adapters import (
    google_takeout_adapter, meta_download_adapter, spotify_privacy_export_adapter,
    SpotifyOAuthApiClient,
)
from buddy_os.data_sovereignty.data_reclaimer import DataSourceRegistry


def test_official_export_portals_are_user_action_handoffs_only():
    registry = DataSourceRegistry()
    registry.register(google_takeout_adapter())
    registry.register(meta_download_adapter())
    registry.register(spotify_privacy_export_adapter())
    registry.register(SpotifyOAuthApiClient(lambda token: object()))
    sources = {item.source_id: item for item in registry.discover()}
    assert sources["google_takeout"].export_url == "https://takeout.google.com/"
    assert sources["meta_download"].capabilities == ("official_export_portal", "user_download_upload", "export_request")
    assert sources["spotify_oauth_api"].capabilities == ("oauth_scoped_read", "export_request")
    request = registry.request_export("spotify_privacy_export", ["spotify_listening_history"])
    assert request["status"] == "USER_ACTION_REQUIRED"
    assert request["training_allowed"] is False


def test_spotify_oauth_adapter_requires_granted_scopes_and_reports_partial_coverage():
    class Client:
        def current_user(self):
            return {"id": "user-1"}
        def current_user_playlists(self, limit):
            return {"items": [], "limit": limit}
        def current_user_saved_tracks(self, limit):
            return {"items": [], "limit": limit}
        def current_user_recently_played(self, limit):
            return {"items": [], "limit": limit}

    adapter = SpotifyOAuthApiClient(lambda token: Client())
    with pytest.raises(PermissionError):
        adapter.fetch_authorized_archive("token", set(), ("spotify_saved_tracks",))
    result = adapter.fetch_authorized_archive(
        "token", {"user-read-private", "user-library-read"},
        ("spotify_profile", "spotify_saved_tracks"),
    )
    assert result["coverage"] == "SCOPED_API_EXPORT_NOT_FULL_ACCOUNT_ARCHIVE"
    assert result["training_allowed"] is False
    assert result["spotify_profile"]["id"] == "user-1"
