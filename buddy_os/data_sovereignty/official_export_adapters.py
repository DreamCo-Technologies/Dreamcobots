"""User-directed provider export handoffs and scoped Spotify OAuth adapter.

Google Takeout and Meta Accounts Center are official user-driven export flows;
they are not misrepresented as unrestricted OAuth APIs. Spotify's API adapter
only returns categories covered by the granted OAuth scopes and reports partial
coverage explicitly. No browser scraping or credential collection is used.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from buddy_os.data_sovereignty.data_reclaimer import DataSource


@dataclass(frozen=True)
class OfficialExportPortalAdapter:
    source_id: str
    display_name: str
    export_url: str
    data_categories: tuple[str, ...]
    limitations: tuple[str, ...]

    def describe(self) -> DataSource:
        return DataSource(
            source_id=self.source_id,
            display_name=self.display_name,
            data_categories=self.data_categories,
            capabilities=("official_export_portal", "user_download_upload", "export_request"),
            limitations=self.limitations,
            export_url=self.export_url,
            connected=False,
        )

    def request_export(self, categories: tuple[str, ...]) -> dict:
        selected = tuple(sorted(set(categories)))
        if not selected or not set(selected).issubset(self.data_categories):
            raise ValueError("Requested categories are not supported by this export portal.")
        return {
            "source_id": self.source_id,
            "status": "USER_ACTION_REQUIRED",
            "export_url": self.export_url,
            "categories": list(selected),
            "submission": "The user must authenticate with the provider, request the export, download it, and explicitly upload it to Buddy.",
            "training_allowed": False,
        }


def google_takeout_adapter() -> OfficialExportPortalAdapter:
    return OfficialExportPortalAdapter(
        "google_takeout", "Google Takeout", "https://takeout.google.com/",
        ("drive_files", "gmail", "calendar", "contacts", "photos", "youtube"),
        ("Provider controls available products and archive formats.",
         "Buddy cannot submit the export or access the Google account without an authorized connector."),
    )


def meta_download_adapter() -> OfficialExportPortalAdapter:
    return OfficialExportPortalAdapter(
        "meta_download", "Meta Accounts Center export",
        "https://accountscenter.facebook.com/info_and_permissions/dyi/",
        ("facebook_profile", "facebook_posts", "facebook_photos", "facebook_messages",
         "instagram_profile", "instagram_posts", "instagram_photos"),
        ("Provider controls account eligibility, export scope, and archive availability.",
         "No private-message or media access is available until the user supplies an official export."),
    )


def spotify_privacy_export_adapter() -> OfficialExportPortalAdapter:
    return OfficialExportPortalAdapter(
        "spotify_privacy_export", "Spotify personal data export",
        "https://www.spotify.com/account/privacy/",
        ("spotify_profile", "spotify_playlists", "spotify_listening_history"),
        ("Full personal-data archives are requested through Spotify's official privacy flow.",
         "The Web API does not provide a complete copy of every personal-data category."),
    )


class SpotifyOAuthApiClient:
    """Narrow adapter for an already-authorized Spotify API client."""

    REQUIRED_SCOPES = {
        "spotify_profile": {"user-read-private"},
        "spotify_playlists": {"playlist-read-private", "playlist-read-collaborative"},
        "spotify_saved_tracks": {"user-library-read"},
        "spotify_recently_played": {"user-read-recently-played"},
    }

    def __init__(self, client_factory: Callable[[str], object]):
        if client_factory is None:
            raise RuntimeError("FAIL-CLOSED: Spotify OAuth API client factory is required.")
        self.client_factory = client_factory

    def describe(self) -> DataSource:
        return DataSource(
            source_id="spotify_oauth_api",
            display_name="Spotify Web API (scoped OAuth)",
            data_categories=tuple(self.REQUIRED_SCOPES),
            capabilities=("oauth_scoped_read", "export_request"),
            limitations=("Only explicitly granted scopes are available.",
                         "API pagination is partial until the provider client completes every page.",
                         "This is not a complete Spotify privacy archive."),
            connected=False,
        )

    def request_export(self, categories: tuple[str, ...]) -> dict:
        selected = tuple(sorted(set(categories)))
        if not selected or not set(selected).issubset(self.REQUIRED_SCOPES):
            raise ValueError("Unsupported Spotify OAuth export category.")
        scopes = sorted(set().union(*(self.REQUIRED_SCOPES[item] for item in selected)))
        return {"source_id": "spotify_oauth_api", "status": "OAUTH_SESSION_REQUIRED",
                "categories": list(selected), "required_scopes": scopes,
                "training_allowed": False}

    def fetch_authorized_archive(self, oauth_token: str, granted_scopes: set[str],
                                 categories: tuple[str, ...]) -> dict:
        if not oauth_token:
            raise PermissionError("Spotify OAuth access token is required.")
        selected = tuple(sorted(set(categories)))
        if not selected or not set(selected).issubset(self.REQUIRED_SCOPES):
            raise ValueError("Unsupported Spotify export category.")
        for category in selected:
            if not self.REQUIRED_SCOPES[category].intersection(granted_scopes):
                raise PermissionError(f"BLOCKED: OAuth scope for {category} was not granted.")
        client = self.client_factory(oauth_token)
        output = {"provider": "spotify", "categories": list(selected),
                  "coverage": "SCOPED_API_EXPORT_NOT_FULL_ACCOUNT_ARCHIVE",
                  "training_allowed": False}
        for category in selected:
            if category == "spotify_profile":
                output[category] = client.current_user()
            elif category == "spotify_playlists":
                output[category] = client.current_user_playlists(limit=50)
            elif category == "spotify_saved_tracks":
                output[category] = client.current_user_saved_tracks(limit=50)
            elif category == "spotify_recently_played":
                output[category] = client.current_user_recently_played(limit=50)
        output["pagination"] = "The API client must continue provider pagination to claim a complete category export."
        return output
