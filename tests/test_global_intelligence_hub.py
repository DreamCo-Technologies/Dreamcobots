from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs
import sqlite3
from datetime import datetime, timezone

import pytest

from buddy.world.global_intelligence_hub import BuddyGlobalIntelligenceHub, GlobalHubError
from buddy.world.private_data_crypto import AeadPrivateDataCodec


@pytest.fixture
def hub(tmp_path: Path) -> BuddyGlobalIntelligenceHub:
    def fetcher(url: str, timeout: float = 12.0, data: bytes | None = None):
        if "nominatim.openstreetmap.org/search" in url:
            return [{
                "display_name": "Janesville, Rock County, Wisconsin, United States",
                "lat": "42.6828",
                "lon": "-89.0187",
                "address": {
                    "city": "Janesville", "state": "Wisconsin",
                    "country": "United States", "country_code": "us",
                },
            }]
        if "restcountries.com" in url:
            return [{
                "name": {"common": "United States", "official": "United States of America"},
                "region": "Americas", "subregion": "North America", "capital": ["Washington, D.C."],
                "population": 330000000, "languages": {"eng": "English"},
                "currencies": {"USD": {"name": "United States dollar", "symbol": "$"}},
                "timezones": ["UTC-12:00"],
            }]
        if "api.worldbank.org" in url:
            return [{"page": 1}, [{"value": 12345.0, "date": "2024"}]]
        if "overpass-api.de/api/interpreter" in url:
            return {"elements": [{
                "type": "way", "center": {"lat": 42.68, "lon": -89.01},
                "tags": {"name": "Public Library", "amenity": "library"},
            }]}
        raise AssertionError(f"Unexpected external URL: {url}")

    codec = AeadPrivateDataCodec(
        {"test-v1": b"0123456789abcdef0123456789abcdef"},
        "test-v1",
    )
    return BuddyGlobalIntelligenceHub(
        tmp_path / "world.sqlite3", json_fetcher=fetcher,
        private_data_sealer=codec.seal, private_data_opener=codec.open,
    )


def test_location_country_and_world_bank_urls_are_valid_and_cached(hub, monkeypatch):
    calls = []
    original = hub._fetch

    def capture(url, **kwargs):
        calls.append(url)
        return original(url, **kwargs)

    monkeypatch.setattr(hub, "_fetch", capture)
    first = hub.resolve_location("Janesville, WI")
    second = hub.resolve_location("Janesville, WI")
    assert first == second
    assert first["country_code"] == "US"
    assert "nominatim.openstreetmap.org/search?" in calls[0]

    profile = hub.get_country_profile("US")
    assert profile["languages"] == ["English"]
    assert "restcountries.com/v3.1/alpha/US" in calls[-1]

    stats = hub.get_living_standards("US")
    assert stats["indicators"]["gdp_per_capita_usd"]["value"] == 12345.0
    indicator = stats["indicators"]["gdp_per_capita_usd"]
    assert indicator["quality"]["source_url"].startswith("https://api.worldbank.org/")
    assert indicator["quality"]["source"] == "World Bank Open Data"
    assert indicator["quality"]["imputed"] is False
    assert stats["data_quality"]["total"] == 7
    assert stats["data_quality"]["valid"] == 7
    assert indicator["indicator_code"] == "NY.GDP.PCAP.CD"
    assert indicator["unit"] == "current US dollars per person"
    calls_after_first_world_bank_read = len(calls)
    assert hub.get_living_standards("US") == stats
    assert len(calls) == calls_after_first_world_bank_read
    assert all("api.worldbank.org/v2/country/US/indicator/" in url for url in calls if "worldbank" in url)


def test_facility_discovery_supports_overpass_ways_and_cache(hub, monkeypatch):
    calls = []
    original = hub._fetch

    def capture(url, **kwargs):
        calls.append((url, kwargs))
        return original(url, **kwargs)

    monkeypatch.setattr(hub, "_fetch", capture)
    first = hub.find_local_facilities(42.6828, -89.0187)
    second = hub.find_local_facilities(42.6828, -89.0187)
    assert first == second
    assert first["facilities"][0]["name"] == "Public Library"
    assert first["facilities"][0]["lat"] == 42.68
    assert calls[0][0] == "https://overpass-api.de/api/interpreter"
    assert "out center tags" in parse_qs(calls[0][1]["data"].decode("ascii"))["data"][0]


def test_funding_and_cultural_brief_are_careful_about_unverified_claims(hub):
    us = hub.find_funding_resources("Janesville", "Wisconsin", "US")
    assert us["funding_verified"] is False
    assert any(item["name"] == "SBA Lender Match" for item in us["categories"]["small_business_finance"])

    international = hub.find_funding_resources("Nairobi", "", "KE")
    assert international["categories"]["official_discovery"][0]["kind"] == "discovery_search_not_verified"

    brief = hub.get_cultural_brief("Janesville", "Wisconsin", "US", ["English", "Spanish"])
    assert "Do not infer an individual's race" in brief["guardrails"][0]
    assert "gang_history_and_violence_prevention" in brief["research_topics"]


def test_travel_plan_validates_dates_and_persists_by_authenticated_owner(hub):
    result = hub.build_travel_plan("tenant-a", "user-a", "Janesville, WI", "Madison, WI",
                                   "2026-12-20", "2026-12-22", 500.0)
    assert result["itinerary"]["budget_allocation_estimate"]["lodging_usd"] == 200.0
    assert result["itinerary"]["booking_status"] == "not_booked"
    assert result["itinerary"]["live_prices_checked"] is False
    assert hub.get_travel_plan("tenant-a", "user-a", result["trip_id"]) == result

    second = hub.build_travel_plan(
        "tenant-a", "user-a", "Janesville, WI", "Madison, WI",
        "2026-12-20", "2026-12-23", 750.0,
    )
    assert second["trip_id"] != result["trip_id"]
    assert hub.get_travel_plan("tenant-a", "user-a", result["trip_id"])["itinerary"]["budget_usd"] == 500.0
    assert hub.get_travel_plan("tenant-a", "user-a", second["trip_id"])["itinerary"]["budget_usd"] == 750.0

    with pytest.raises(KeyError):
        hub.get_travel_plan("tenant-a", "another-user", result["trip_id"])
    with sqlite3.connect(hub.db_path) as db:
        saved = db.execute(
            "SELECT plan_envelope FROM trip_itineraries_secure WHERE tenant_id=? AND user_id=? AND trip_id=?",
            ("tenant-a", "user-a", result["trip_id"]),
        ).fetchone()
        legacy_table = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='trip_itineraries'"
        ).fetchone()
    assert saved[0].startswith("enc:v2:")
    assert "Madison" not in saved[0]
    assert legacy_table is None
    with pytest.raises(GlobalHubError):
        hub.build_travel_plan("tenant-a", "user-a", "Janesville, WI", "Madison, WI",
                              "2026-12-22", "2026-12-20", 500.0)


def test_circle_requires_member_consent_and_tracks_geofence_transitions(hub):
    circle = hub.create_circle("tenant-a", "owner-a", "Family")
    circle_id = circle["circle_id"]
    invite = hub.invite_member("tenant-a", "owner-a", circle_id, "member-user", "Jordan", "Family")
    member_id = invite["member_id"]

    with pytest.raises(PermissionError):
        hub.update_member_location("tenant-a", "member-user", circle_id, member_id, 42.68, -89.01)
    with pytest.raises(PermissionError):
        hub.grant_member_consent("tenant-a", "attacker", circle_id, member_id)

    hub.grant_member_consent("tenant-a", "member-user", circle_id, member_id)
    hub.add_geofence("tenant-a", "owner-a", circle_id, "Home Base", 42.6828, -89.0187, 3.0)

    first = hub.update_member_location("tenant-a", "member-user", circle_id, member_id,
                                       42.6830, -89.0190, "Janesville", 12, True)
    kinds = {alert["type"] for alert in first["alerts"]}
    assert {"SOS_EMERGENCY", "LOW_BATTERY", "GEOFENCE_ARRIVAL"} <= kinds

    second = hub.update_member_location("tenant-a", "member-user", circle_id, member_id,
                                        42.6830, -89.0190, "Janesville", 50, False)
    assert "GEOFENCE_ARRIVAL" not in {alert["type"] for alert in second["alerts"]}
    assert "SOS_EMERGENCY" not in {alert["type"] for alert in second["alerts"]}
    assert "LOW_BATTERY" not in {alert["type"] for alert in second["alerts"]}
    assert "SOS_CLEARED" in {alert["type"] for alert in second["alerts"]}
    assert "BATTERY_RECOVERED" in {alert["type"] for alert in second["alerts"]}

    departed = hub.update_member_location("tenant-a", "member-user", circle_id, member_id,
                                          43.5, -89.5, "Away", 50, False)
    assert "GEOFENCE_DEPARTURE" in {alert["type"] for alert in departed["alerts"]}

    status = hub.get_circle_status("tenant-a", "owner-a", circle_id)
    assert status["member_count"] == 1
    assert status["members"][0]["last_city"] == "Away"


def test_circle_owner_and_tenant_boundaries_and_consent_revocation_clear_location(hub):
    circle = hub.create_circle("tenant-a", "owner-a", "Family")
    cid = circle["circle_id"]
    invite = hub.invite_member("tenant-a", "owner-a", cid, "member-user", "Member")
    mid = invite["member_id"]
    hub.grant_member_consent("tenant-a", "member-user", cid, mid)
    hub.update_member_location("tenant-a", "member-user", cid, mid, 42.0, -89.0)

    with pytest.raises(PermissionError):
        hub.get_circle_status("tenant-b", "owner-a", cid)
    with pytest.raises(PermissionError):
        hub.get_circle_status("tenant-a", "attacker", cid)

    revoked = hub.revoke_member_consent("tenant-a", "member-user", cid, mid)
    assert revoked["location_cleared"] is True
    with sqlite3.connect(hub.db_path) as db:
        stored = db.execute(
            "SELECT location_envelope FROM circle_members WHERE tenant_id=? AND circle_id=? AND member_id=?",
            ("tenant-a", cid, mid),
        ).fetchone()
    assert stored[0] is None
    assert hub.get_circle_status("tenant-a", "owner-a", cid)["member_count"] == 0
    with pytest.raises(PermissionError):
        hub.update_member_location("tenant-a", "member-user", cid, mid, 42.0, -89.0)


def test_family_location_and_geofence_coordinates_are_not_stored_in_plaintext(hub):
    circle = hub.create_circle("tenant-a", "owner-a", "Family")
    cid = circle["circle_id"]
    invite = hub.invite_member("tenant-a", "owner-a", cid, "member-user", "Member")
    mid = invite["member_id"]
    hub.grant_member_consent("tenant-a", "member-user", cid, mid)
    hub.add_geofence("tenant-a", "owner-a", cid, "Home", 42.6828, -89.0187, 1.0)
    hub.update_member_location("tenant-a", "member-user", cid, mid, 42.6830, -89.0190, "Janesville", 12, True)

    with sqlite3.connect(hub.db_path) as db:
        member = db.execute(
            "SELECT last_lat,last_lon,last_city,battery_pct,sos_active,updated_at,location_envelope "
            "FROM circle_members WHERE tenant_id=? AND circle_id=? AND member_id=?",
            ("tenant-a", cid, mid),
        ).fetchone()
        fence = db.execute(
            "SELECT center_lat,center_lon,center_envelope FROM circle_geofences "
            "WHERE tenant_id=? AND circle_id=?",
            ("tenant-a", cid),
        ).fetchone()

    assert member[:6] == (None, None, None, None, 0, None)
    assert member[6].startswith("enc:v2:")
    assert "Janesville" not in member[6]
    assert fence[:2] == (0.0, 0.0)
    assert fence[2].startswith("enc:v2:")

    snapshot = hub.get_circle_status("tenant-a", "owner-a", cid)
    assert snapshot["members"][0]["last_city"] == "Janesville"
    assert snapshot["geofences"][0]["center_lat"] == pytest.approx(42.6828)


def test_expired_family_location_is_purged_on_read(hub):
    hub.location_retention_days = 1
    circle = hub.create_circle("tenant-a", "owner-a", "Family")
    cid = circle["circle_id"]
    invite = hub.invite_member("tenant-a", "owner-a", cid, "member-user", "Member")
    mid = invite["member_id"]
    hub.grant_member_consent("tenant-a", "member-user", cid, mid)
    hub.update_member_location("tenant-a", "member-user", cid, mid, 42.0, -89.0, "Janesville")

    with sqlite3.connect(hub.db_path) as db:
        expiry = db.execute(
            "SELECT location_expires_at FROM circle_members WHERE tenant_id=? AND circle_id=? AND member_id=?",
            ("tenant-a", cid, mid),
        ).fetchone()[0]
        assert datetime.fromisoformat(expiry) > datetime.now(timezone.utc)
        db.execute(
            "UPDATE circle_members SET location_expires_at=? WHERE tenant_id=? AND circle_id=? AND member_id=?",
            ("2000-01-01T00:00:00+00:00", "tenant-a", cid, mid),
        )

    status = hub.get_circle_status("tenant-a", "owner-a", cid)
    assert status["members"][0]["last_lat"] is None
    assert status["members"][0]["last_city"] is None
    with sqlite3.connect(hub.db_path) as db:
        cleared = db.execute(
            "SELECT location_envelope,location_expires_at FROM circle_members WHERE tenant_id=? AND circle_id=? AND member_id=?",
            ("tenant-a", cid, mid),
        ).fetchone()
    assert cleared == (None, None)


def test_private_travel_plan_persistence_fails_closed_without_encryption(tmp_path):
    def fetcher(url, **kwargs):
        if "nominatim.openstreetmap.org/search" in url:
            return [{
                "display_name": "Madison, Wisconsin, United States",
                "lat": "43.0731",
                "lon": "-89.4012",
                "address": {"city": "Madison", "state": "Wisconsin", "country_code": "us"},
            }]
        raise AssertionError(f"Unexpected external URL: {url}")

    hub = BuddyGlobalIntelligenceHub(
        tmp_path / "unencrypted-trip.sqlite3",
        json_fetcher=fetcher,
    )
    with pytest.raises(GlobalHubError, match="Private-data encryption is not configured"):
        hub.build_travel_plan(
            "tenant-a", "user-a", "Janesville, WI", "Madison, WI",
            "2026-12-20", "2026-12-22", 500.0,
        )


def test_private_data_key_rotation_reencrypts_locations_fences_and_trips(hub):
    circle = hub.create_circle("tenant-a", "owner-a", "Family")
    cid = circle["circle_id"]
    invite = hub.invite_member("tenant-a", "owner-a", cid, "member-user", "Member")
    mid = invite["member_id"]
    hub.grant_member_consent("tenant-a", "member-user", cid, mid)
    hub.add_geofence("tenant-a", "owner-a", cid, "Home", 42.6828, -89.0187, 1.0)
    hub.update_member_location("tenant-a", "member-user", cid, mid, 42.6830, -89.0190, "Janesville")
    trip = hub.build_travel_plan(
        "tenant-a", "owner-a", "Janesville, WI", "Madison, WI",
        "2026-12-20", "2026-12-22", 500.0,
    )

    rotated_codec = AeadPrivateDataCodec(
        {
            "test-v1": b"0123456789abcdef0123456789abcdef",
            "test-v2": b"abcdef0123456789abcdef0123456789",
        },
        "test-v2",
    )
    rotated_hub = BuddyGlobalIntelligenceHub(
        hub.db_path,
        json_fetcher=hub._fetch,
        private_data_sealer=rotated_codec.seal,
        private_data_opener=rotated_codec.open,
    )
    counts = rotated_hub.rotate_private_data_envelopes()
    assert counts == {"locations": 1, "geofences": 1, "itineraries": 1, "expired_locations": 0}

    with sqlite3.connect(hub.db_path) as db:
        location_envelope = db.execute(
            "SELECT location_envelope FROM circle_members WHERE tenant_id=? AND circle_id=? AND member_id=?",
            ("tenant-a", cid, mid),
        ).fetchone()[0]
        fence_envelope = db.execute(
            "SELECT center_envelope FROM circle_geofences WHERE tenant_id=? AND circle_id=?",
            ("tenant-a", cid),
        ).fetchone()[0]
        trip_envelope = db.execute(
            "SELECT plan_envelope FROM trip_itineraries_secure WHERE tenant_id=? AND user_id=? AND trip_id=?",
            ("tenant-a", "owner-a", trip["trip_id"]),
        ).fetchone()[0]
    assert location_envelope.startswith("enc:v2:test-v2:")
    assert fence_envelope.startswith("enc:v2:test-v2:")
    assert trip_envelope.startswith("enc:v2:test-v2:")
    assert rotated_hub.get_circle_status("tenant-a", "owner-a", cid)["members"][0]["last_city"] == "Janesville"
    assert rotated_hub.get_travel_plan("tenant-a", "owner-a", trip["trip_id"]) == trip
    assert rotated_hub.private_data_key_usage() == {
        "locations": {"test-v2": 1},
        "geofences": {"test-v2": 1},
        "itineraries": {"test-v2": 1},
    }


def test_encrypted_location_without_expiry_gets_safe_migration_ttl(hub):
    circle = hub.create_circle("tenant-a", "owner-a", "Family")
    cid = circle["circle_id"]
    invite = hub.invite_member("tenant-a", "owner-a", cid, "member-user", "Member")
    mid = invite["member_id"]
    hub.grant_member_consent("tenant-a", "member-user", cid, mid)
    hub.update_member_location("tenant-a", "member-user", cid, mid, 42.6830, -89.0190, "Janesville")
    with sqlite3.connect(hub.db_path) as db:
        db.execute(
            "UPDATE circle_members SET location_expires_at=NULL WHERE tenant_id=? AND circle_id=? AND member_id=?",
            ("tenant-a", cid, mid),
        )

    migrated = BuddyGlobalIntelligenceHub(
        hub.db_path,
        json_fetcher=hub._fetch,
        private_data_sealer=hub._private_data_sealer,
        private_data_opener=hub._private_data_opener,
        location_retention_days=7,
    )
    with sqlite3.connect(hub.db_path) as db:
        expiry = db.execute(
            "SELECT location_expires_at FROM circle_members WHERE tenant_id=? AND circle_id=? AND member_id=?",
            ("tenant-a", cid, mid),
        ).fetchone()[0]
    assert datetime.fromisoformat(expiry) > datetime.now(timezone.utc)
    assert migrated.get_circle_status("tenant-a", "owner-a", cid)["members"][0]["last_city"] == "Janesville"


def test_private_data_rotation_rolls_back_if_old_key_is_missing(hub):
    circle = hub.create_circle("tenant-a", "owner-a", "Family")
    cid = circle["circle_id"]
    invite = hub.invite_member("tenant-a", "owner-a", cid, "member-user", "Member")
    mid = invite["member_id"]
    hub.grant_member_consent("tenant-a", "member-user", cid, mid)
    hub.update_member_location("tenant-a", "member-user", cid, mid, 42.6830, -89.0190, "Janesville")
    new_only = AeadPrivateDataCodec(
        {"test-v2": b"abcdef0123456789abcdef0123456789"},
        "test-v2",
    )
    rotated_hub = BuddyGlobalIntelligenceHub(
        hub.db_path,
        private_data_sealer=new_only.seal,
        private_data_opener=new_only.open,
    )
    with pytest.raises(GlobalHubError, match="authentication/decryption failed"):
        rotated_hub.rotate_private_data_envelopes()
    with sqlite3.connect(hub.db_path) as db:
        envelope = db.execute(
            "SELECT location_envelope FROM circle_members WHERE tenant_id=? AND circle_id=? AND member_id=?",
            ("tenant-a", cid, mid),
        ).fetchone()[0]
    assert envelope.startswith("enc:v2:test-v1:")


def test_location_sharing_fails_closed_without_host_encryption(tmp_path):
    hub = BuddyGlobalIntelligenceHub(tmp_path / "unencrypted.sqlite3")
    circle = hub.create_circle("tenant-a", "owner-a", "Family")
    invite = hub.invite_member("tenant-a", "owner-a", circle["circle_id"], "member-user", "Member")
    hub.grant_member_consent("tenant-a", "member-user", circle["circle_id"], invite["member_id"])
    with pytest.raises(GlobalHubError, match="encryption is not configured"):
        hub.update_member_location(
            "tenant-a", "member-user", circle["circle_id"], invite["member_id"], 42.0, -89.0
        )


def test_malformed_provider_payloads_fail_closed_without_cached_success(hub, monkeypatch):
    calls = []
    monkeypatch.setattr(hub, "_fetch", lambda url, **kwargs: calls.append(url) or {"unexpected": True})
    first = hub.get_living_standards("US")
    second = hub.get_living_standards("US")
    assert first["data_quality"]["valid"] == 0
    assert first["data_quality"]["incomplete"] == 7
    assert second["data_quality"]["valid"] == 0
    assert len(calls) == 14

    facilities = hub.find_local_facilities(42.6828, -89.0187)
    assert facilities["status"] == "temporarily_unavailable"
    assert facilities["facilities"] == []


def test_corrupt_cache_entry_is_evicted(hub):
    hub._cache_put("corrupt-entry", {"ok": True}, 1)
    with sqlite3.connect(hub.db_path) as db:
        db.execute(
            "UPDATE intel_cache SET payload_json=? WHERE cache_key=?",
            ("{not-json", "corrupt-entry"),
        )
    assert hub._cache_get("corrupt-entry") is None
    with sqlite3.connect(hub.db_path) as db:
        row = db.execute(
            "SELECT cache_key FROM intel_cache WHERE cache_key=?",
            ("corrupt-entry",),
        ).fetchone()
    assert row is None


def test_legacy_plaintext_trip_table_is_purged_on_migration(tmp_path):
    db_path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(db_path) as db:
        db.execute("""CREATE TABLE trip_itineraries(
            tenant_id TEXT,user_id TEXT,trip_id TEXT,destination TEXT,start_date TEXT,
            end_date TEXT,budget_usd REAL,plan_json TEXT,created_at TEXT
        )""")
        db.execute(
            "INSERT INTO trip_itineraries VALUES(?,?,?,?,?,?,?,?,?)",
            ("tenant-a", "user-a", "trip-old", "Janesville", "2026-12-01",
             "2026-12-02", 100.0, '{"coordinates":{"lat":42.68}}', "2026-12-01T00:00:00+00:00"),
        )
    BuddyGlobalIntelligenceHub(db_path)
    with sqlite3.connect(db_path) as db:
        old_table = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='trip_itineraries'"
        ).fetchone()
        secure_table = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='trip_itineraries_secure'"
        ).fetchone()
    assert old_table is None
    assert secure_table is not None


def test_coordinate_and_radius_validation(hub):
    with pytest.raises(GlobalHubError):
        hub.find_local_facilities(91, 0)
    with pytest.raises(GlobalHubError):
        hub.find_local_facilities(0, 0, 10)
