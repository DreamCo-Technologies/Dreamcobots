"""Governed global place, public-resource, travel and family-circle services.

External data is public and source-attributed. Family location data is tenant-scoped,
requires member-side consent, and is never exposed through unauthenticated routes.
"""
from __future__ import annotations

import hashlib
from contextlib import contextmanager
import json
import math
import os
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

from buddy.world.data_quality import assess_observation, summarize_observation_quality

DEFAULT_DB = Path(os.getenv("BUDDY_WORLD_DB", "data/world/buddy_global_hub.sqlite3"))
USER_AGENT = "DreamCo-Buddy-GlobalHub/1.0 (+https://dreamco.ai)"
WB_INDICATOR_UNITS = {
    "gdp_per_capita_usd": "current US dollars per person",
    "gni_per_capita_ppp_usd": "current international dollars per person (PPP)",
    "inflation_annual_pct": "annual percent",
    "unemployment_pct": "percent of labor force",
    "life_expectancy_years": "years",
    "poverty_headcount_pct": "percent of population",
    "internet_users_pct": "percent of population",
}
WB_INDICATORS = {
    "gdp_per_capita_usd": "NY.GDP.PCAP.CD",
    "gni_per_capita_ppp_usd": "NY.GNP.PCAP.PP.CD",
    "inflation_annual_pct": "FP.CPI.TOTL.ZG",
    "unemployment_pct": "SL.UEM.TOTL.ZS",
    "life_expectancy_years": "SP.DYN.LE00.IN",
    "poverty_headcount_pct": "SI.POV.NAHC",
    "internet_users_pct": "IT.NET.USER.ZS",
}
US_RESOURCES = {
    "government_grants": [
        {"name": "Grants.gov", "url": "https://www.grants.gov/", "kind": "official_directory"},
        {"name": "USA.gov benefits", "url": "https://www.usa.gov/benefits", "kind": "official_directory"},
    ],
    "small_business_finance": [
        {"name": "SBA funding programs", "url": "https://www.sba.gov/funding-programs", "kind": "official_directory"},
        {"name": "SBA Lender Match", "url": "https://www.sba.gov/funding-programs/loans/lender-match", "kind": "official_directory"},
        {"name": "SCORE mentoring", "url": "https://www.score.org/", "kind": "official_directory"},
    ],
    "investors_and_equity": [
        {"name": "SEC investment adviser public disclosure", "url": "https://adviserinfo.sec.gov/", "kind": "official_registry"},
        {"name": "SBA Small Business Development Centers", "url": "https://www.sba.gov/local-assistance/resource-partners/small-business-development-centers-sbdc", "kind": "official_directory"},
    ],
}

class GlobalHubError(ValueError):
    """Invalid or unavailable global-hub operation."""

def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _valid_text(value: str, name: str, maximum: int = 200) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise GlobalHubError(f"{name} must contain 1 to {maximum} characters.")
    return value.strip()

def _coordinates(lat: float, lon: float) -> tuple[float, float]:
    if isinstance(lat, bool) or isinstance(lon, bool):
        raise GlobalHubError("Coordinates must be numeric.")
    lat, lon = float(lat), float(lon)
    if not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise GlobalHubError("Coordinates are outside valid latitude/longitude ranges.")
    return lat, lon

def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1, lon1 = _coordinates(lat1, lon1)
    lat2, lon2 = _coordinates(lat2, lon2)
    radius = 3958.7613
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * radius * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))

_RATE_LIMIT_LOCK = threading.Lock()
_LAST_PROVIDER_REQUEST: dict[str, float] = {}
_PROVIDER_MIN_INTERVAL_SECONDS = {
    "nominatim.openstreetmap.org": 1.0,
    "overpass-api.de": 1.0,
    "api.worldbank.org": 0.1,
    "restcountries.com": 0.1,
}
MAX_PROVIDER_RESPONSE_BYTES = 5 * 1024 * 1024


def _respect_provider_rate_limit(url: str) -> None:
    host = urllib.parse.urlsplit(url).hostname or ""
    interval = _PROVIDER_MIN_INTERVAL_SECONDS.get(host, 0.0)
    if interval <= 0:
        return
    with _RATE_LIMIT_LOCK:
        now = time.monotonic()
        wait = interval - (now - _LAST_PROVIDER_REQUEST.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        _LAST_PROVIDER_REQUEST[host] = time.monotonic()


def _http_json(url: str, timeout: float = 12.0, data: bytes | None = None) -> Any:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = urllib.request.Request(url, data=data, headers=headers)
    for attempt in range(3):
        _respect_provider_rate_limit(url)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
                if len(raw) > MAX_PROVIDER_RESPONSE_BYTES:
                    raise GlobalHubError("Public data provider response exceeded the 5 MiB limit.")
                return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            try:
                delay = float(retry_after) if retry_after is not None else 0.5 * (2 ** attempt)
            except ValueError:
                delay = 0.5 * (2 ** attempt)
            time.sleep(min(5.0, max(0.0, delay)))
    raise OSError("Public data provider request failed after bounded retries.")

class BuddyGlobalIntelligenceHub:
    """Public-data intelligence plus tenant-scoped, consent-gated family circles."""

    def __init__(
        self,
        db_path: str | Path = DEFAULT_DB,
        *,
        json_fetcher: Callable[..., Any] = _http_json,
        private_data_sealer: Callable[[dict[str, Any], Mapping[str, str]], str] | None = None,
        private_data_opener: Callable[[str, Mapping[str, str]], dict[str, Any]] | None = None,
        location_retention_days: int = 30,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.db_path.parent, 0o700)
        except OSError:
            pass
        self._fetch = json_fetcher
        if (
            isinstance(location_retention_days, bool)
            or not isinstance(location_retention_days, int)
            or not 1 <= location_retention_days <= 365
        ):
            raise GlobalHubError("location_retention_days must be an integer from 1 to 365.")
        self._private_data_sealer = private_data_sealer
        self._private_data_opener = private_data_opener
        self.location_retention_days = location_retention_days
        self._init_db()
        if self.db_path.exists():
            try:
                os.chmod(self.db_path, 0o600)
            except OSError:
                pass

    @classmethod
    def from_environment(
        cls,
        db_path: str | Path = DEFAULT_DB,
        *,
        json_fetcher: Callable[..., Any] = _http_json,
        location_retention_days: int = 30,
    ) -> "BuddyGlobalIntelligenceHub":
        """Build a hub using the host-managed AES-256-GCM keyring from environment."""
        from buddy.world.private_data_crypto import AeadPrivateDataCodec

        codec = AeadPrivateDataCodec.from_environment()
        return cls(
            db_path,
            json_fetcher=json_fetcher,
            private_data_sealer=codec.seal,
            private_data_opener=codec.open,
            location_retention_days=location_retention_days,
        )

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(str(self.db_path), timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=15000")
        db.execute("PRAGMA secure_delete=ON")
        return db

    @contextmanager
    def _db(self):
        """Commit or roll back one transaction and always close the SQLite handle."""
        db = self._connect()
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _init_db(self) -> None:
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS intel_cache(
                    cache_key TEXT PRIMARY KEY, payload_json TEXT NOT NULL, expires_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS trip_itineraries_secure(
                    tenant_id TEXT NOT NULL, user_id TEXT NOT NULL, trip_id TEXT NOT NULL,
                    plan_envelope TEXT NOT NULL, created_at TEXT NOT NULL,
                    PRIMARY KEY(tenant_id, user_id, trip_id)
                );
                CREATE TABLE IF NOT EXISTS family_circles(
                    tenant_id TEXT NOT NULL, circle_id TEXT NOT NULL, owner_user_id TEXT NOT NULL,
                    label TEXT NOT NULL, created_at TEXT NOT NULL,
                    PRIMARY KEY(tenant_id, circle_id)
                );
                CREATE TABLE IF NOT EXISTS circle_members(
                    tenant_id TEXT NOT NULL, circle_id TEXT NOT NULL, member_id TEXT NOT NULL,
                    member_user_id TEXT NOT NULL, display_name TEXT NOT NULL,
                    relation_label TEXT NOT NULL, consent_granted INTEGER NOT NULL DEFAULT 0,
                    consent_updated_at TEXT, last_lat REAL, last_lon REAL, last_city TEXT,
                    battery_pct INTEGER, sos_active INTEGER NOT NULL DEFAULT 0, updated_at TEXT,
                    location_envelope TEXT, location_expires_at TEXT,
                    PRIMARY KEY(tenant_id, circle_id, member_id),
                    FOREIGN KEY(tenant_id, circle_id) REFERENCES family_circles(tenant_id, circle_id)
                    ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS circle_geofences(
                    tenant_id TEXT NOT NULL, circle_id TEXT NOT NULL, fence_id TEXT NOT NULL,
                    label TEXT NOT NULL, center_lat REAL NOT NULL, center_lon REAL NOT NULL,
                    radius_miles REAL NOT NULL, center_envelope TEXT,
                    PRIMARY KEY(tenant_id, circle_id, fence_id),
                    FOREIGN KEY(tenant_id, circle_id) REFERENCES family_circles(tenant_id, circle_id)
                    ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS circle_audit(
                    audit_id INTEGER PRIMARY KEY AUTOINCREMENT, tenant_id TEXT NOT NULL,
                    circle_id TEXT NOT NULL, actor_user_id TEXT NOT NULL, member_id TEXT,
                    event_type TEXT NOT NULL, created_at TEXT NOT NULL
                );
            """)
            member_columns = {row["name"] for row in db.execute("PRAGMA table_info(circle_members)")}
            if "location_envelope" not in member_columns:
                db.execute("ALTER TABLE circle_members ADD COLUMN location_envelope TEXT")
            if "location_expires_at" not in member_columns:
                db.execute("ALTER TABLE circle_members ADD COLUMN location_expires_at TEXT")
            fence_columns = {row["name"] for row in db.execute("PRAGMA table_info(circle_geofences)")}
            if "center_envelope" not in fence_columns:
                db.execute("ALTER TABLE circle_geofences ADD COLUMN center_envelope TEXT")

            # Legacy plaintext location records are deliberately purged on migration.
            # New records are written only as host-sealed authenticated envelopes.
            db.execute("""UPDATE circle_members SET last_lat=NULL,last_lon=NULL,last_city=NULL,
                battery_pct=NULL,sos_active=0,updated_at=NULL,location_expires_at=NULL
                WHERE location_envelope IS NULL""")
            db.execute(
                "UPDATE circle_members SET location_envelope=NULL,location_expires_at=NULL "
                "WHERE location_expires_at IS NOT NULL AND location_expires_at <= ?",
                (_utc_now(),),
            )
            migrated_expiry = (
                datetime.now(timezone.utc) + timedelta(days=self.location_retention_days)
            ).isoformat()
            db.execute(
                "UPDATE circle_members SET location_expires_at=? "
                "WHERE location_envelope IS NOT NULL AND location_expires_at IS NULL",
                (migrated_expiry,),
            )
            db.execute("""UPDATE circle_geofences SET center_lat=0.0,center_lon=0.0
                WHERE center_envelope IS NULL""")
            db.execute("DROP TABLE IF EXISTS circle_geofence_state")
            # Previous trip rows stored destinations, dates and coordinates as plaintext.
            # They are purged rather than copied into the secure envelope table without a key.
            db.execute("DROP TABLE IF EXISTS trip_itineraries")

    def _seal_private_data(self, payload: dict[str, Any], context: Mapping[str, str]) -> str:
        if not isinstance(payload, dict):
            raise GlobalHubError("Private payload must be an object.")
        if not callable(self._private_data_sealer) or not callable(self._private_data_opener):
            raise GlobalHubError("Private-data encryption is not configured; private persistence is disabled.")
        try:
            envelope = self._private_data_sealer(payload, context)
        except Exception as exc:
            raise GlobalHubError("Private-data encryption failed; no private data was stored.") from exc
        if not isinstance(envelope, str) or not envelope.startswith("enc:v2:") or len(envelope) > 16_384:
            raise GlobalHubError("Private-data sealer must return a bounded enc:v2 authenticated envelope.")
        return envelope

    def _open_private_data(self, envelope: str | None, context: Mapping[str, str]) -> dict[str, Any] | None:
        if envelope is None:
            return None
        if not isinstance(envelope, str) or not envelope.startswith("enc:v2:"):
            raise GlobalHubError("Stored private-data envelope is missing or malformed.")
        if not callable(self._private_data_opener):
            raise GlobalHubError("Stored private data cannot be opened by the configured key provider.")
        try:
            payload = self._private_data_opener(envelope, context)
        except Exception as exc:
            raise GlobalHubError("Stored private-data authentication/decryption failed.") from exc
        if not isinstance(payload, dict):
            raise GlobalHubError("Decrypted private data has an invalid payload.")
        return payload

    def _seal_location(self, payload: dict[str, Any], context: Mapping[str, str]) -> str:
        if "lat" not in payload or "lon" not in payload:
            raise GlobalHubError("Location payload must contain coordinates.")
        _coordinates(payload["lat"], payload["lon"])
        return self._seal_private_data(payload, context)

    def _open_location(self, envelope: str | None, context: Mapping[str, str]) -> dict[str, Any] | None:
        payload = self._open_private_data(envelope, context)
        if payload is None:
            return None
        if "lat" not in payload or "lon" not in payload:
            raise GlobalHubError("Decrypted family location has an invalid payload.")
        lat, lon = _coordinates(payload["lat"], payload["lon"])
        normalized = dict(payload)
        normalized["lat"], normalized["lon"] = lat, lon
        if "city" in normalized and not isinstance(normalized["city"], str):
            raise GlobalHubError("Decrypted family location city is invalid.")
        if "battery_pct" in normalized:
            battery = normalized["battery_pct"]
            if battery is not None and (
                isinstance(battery, bool) or not isinstance(battery, int) or not 0 <= battery <= 100
            ):
                raise GlobalHubError("Decrypted family location battery value is invalid.")
        if "sos_active" in normalized and type(normalized["sos_active"]) is not bool:
            raise GlobalHubError("Decrypted family location SOS value is invalid.")
        return normalized

    def _cache_get(self, key: str) -> Any | None:
        with self._db() as db:
            row = db.execute(
                "SELECT payload_json,expires_at FROM intel_cache WHERE cache_key=?",
                (key,),
            ).fetchone()
        if row and row["expires_at"] > _utc_now():
            try:
                return json.loads(row["payload_json"])
            except (TypeError, ValueError):
                with self._db() as db:
                    db.execute("DELETE FROM intel_cache WHERE cache_key=?", (key,))
        return None

    def _cache_put(self, key: str, value: Any, ttl_hours: int) -> None:
        from datetime import timedelta
        now = _utc_now()
        expiry = (datetime.now(timezone.utc) + timedelta(hours=ttl_hours)).isoformat()
        with self._db() as db:
            db.execute("DELETE FROM intel_cache WHERE expires_at <= ?", (now,))
            db.execute("""DELETE FROM intel_cache WHERE cache_key IN (
                SELECT cache_key FROM intel_cache ORDER BY expires_at DESC LIMIT -1 OFFSET 9999
            )""")
            db.execute("INSERT OR REPLACE INTO intel_cache VALUES(?,?,?)",
                       (key, json.dumps(value, ensure_ascii=False, allow_nan=False), expiry))

    def resolve_location(self, query: str) -> dict[str, Any]:
        query = _valid_text(query, "location", 300)
        key = "geo:" + hashlib.sha256(query.casefold().encode()).hexdigest()
        cached = self._cache_get(key)
        if cached is not None:
            return cached
        params = urllib.parse.urlencode({"q": query, "format": "jsonv2", "addressdetails": 1, "limit": 1})
        rows = self._fetch(f"https://nominatim.openstreetmap.org/search?{params}")
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
            result = {"found": False, "query": query, "source": "OpenStreetMap Nominatim"}
            self._cache_put(key, result, 1)
            return result
        item = rows[0]
        address = item.get("address") or {}
        if not isinstance(address, dict):
            address = {}
        try:
            lat, lon = _coordinates(item.get("lat"), item.get("lon"))
        except (TypeError, ValueError, GlobalHubError):
            result = {"found": False, "query": query, "source": "OpenStreetMap Nominatim"}
            self._cache_put(key, result, 1)
            return result
        result = {
            "found": True, "query": query, "display_name": str(item.get("display_name", query))[:500],
            "city": str(address.get("city") or address.get("town") or address.get("village") or address.get("county", ""))[:200],
            "state": str(address.get("state", ""))[:200], "country": str(address.get("country", ""))[:200],
            "country_code": str(address.get("country_code", "")).upper()[:2],
            "lat": lat, "lon": lon,
            "source": "OpenStreetMap Nominatim",
        }
        self._cache_put(key, result, 168)
        return result

    def get_country_profile(self, country_code: str) -> dict[str, Any]:
        code = _valid_text(country_code, "country_code", 2).upper()
        if not re.fullmatch(r"[A-Z]{2}", code):
            raise GlobalHubError("country_code must be a two-letter ISO code.")
        key = f"country:{code}"
        cached = self._cache_get(key)
        if cached is not None:
            return cached
        rows = self._fetch(f"https://restcountries.com/v3.1/alpha/{urllib.parse.quote(code)}")
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
            raise GlobalHubError("Country profile was not found or provider returned an invalid response.")
        item = rows[0]
        currencies = item.get("currencies") or {}
        if not isinstance(currencies, dict):
            currencies = {}
        languages = item.get("languages") or {}
        if not isinstance(languages, dict):
            languages = {}
        capitals = item.get("capital") or []
        if not isinstance(capitals, list):
            capitals = []
        result = {
            "country_code": code, "name": (item.get("name") or {}).get("common", code),
            "official_name": (item.get("name") or {}).get("official", code),
            "region": item.get("region", ""), "subregion": item.get("subregion", ""),
            "capital": str(capitals[0]) if capitals else "", "population": item.get("population"),
            "languages": [str(value) for value in languages.values()],
            "currencies": currencies, "timezones": item.get("timezones") or [],
            "source": "REST Countries",
        }
        self._cache_put(key, result, 72)
        return result

    def get_living_standards(self, country_code: str) -> dict[str, Any]:
        code = _valid_text(country_code, "country_code", 2).upper()
        if not re.fullmatch(r"[A-Z]{2}", code):
            raise GlobalHubError("country_code must be a two-letter ISO code.")
        cache_key = f"worldbank:{code}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        values: dict[str, Any] = {}
        for label, indicator in WB_INDICATORS.items():
            url = (f"https://api.worldbank.org/v2/country/{code}/indicator/{indicator}"
                   "?format=json&mrv=1&per_page=1")
            try:
                payload = self._fetch(url)
                rows = (
                    payload[1]
                    if isinstance(payload, list) and len(payload) > 1 and isinstance(payload[1], list)
                    else []
                )
                entry = rows[0] if rows and isinstance(rows[0], dict) else {}
                value, year = entry.get("value"), entry.get("date")
                quality = assess_observation(
                    value, year, source="World Bank Open Data", source_url=url
                )
                values[label] = {
                    "indicator_code": indicator,
                    "value": float(value) if quality["value_status"] == "valid" else None,
                    "unit": WB_INDICATOR_UNITS[label],
                    "year": str(year) if quality["year_status"] == "valid" else None,
                    "source": "World Bank Open Data",
                    "quality": quality,
                }
            except (OSError, ValueError, KeyError, TypeError):
                quality = assess_observation(
                    None, None, source="World Bank Open Data", source_url=url
                )
                quality["availability"] = "temporarily_unavailable"
                values[label] = {
                    "indicator_code": indicator,
                    "value": None,
                    "unit": WB_INDICATOR_UNITS[label],
                    "year": None,
                    "source": "World Bank Open Data",
                    "quality": quality,
                    "status": "temporarily_unavailable",
                }

        result = {
            "country_code": code,
            "indicators": values,
            "data_quality": summarize_observation_quality(values),
            "note": "Latest available observations; indicator years may differ. Missing values are not imputed.",
        }
        if result["data_quality"]["valid"] == len(WB_INDICATORS):
            self._cache_put(cache_key, result, 24)
        elif result["data_quality"]["valid"] > 0:
            self._cache_put(cache_key, result, 1)
        return result

    def find_local_facilities(self, lat: float, lon: float, radius_meters: int = 8000) -> dict[str, Any]:
        lat, lon = _coordinates(lat, lon)
        if isinstance(radius_meters, bool) or not isinstance(radius_meters, int) or not 100 <= radius_meters <= 50000:
            raise GlobalHubError("radius_meters must be an integer from 100 to 50000.")
        key = f"osm:{lat:.4f}:{lon:.4f}:{radius_meters}"
        cached = self._cache_get(key)
        if cached is not None:
            return cached
        query = f'''[out:json][timeout:20];(
          node["amenity"~"library|hospital|clinic|social_facility|community_centre|bank|police"](around:{radius_meters},{lat},{lon});
          way["amenity"~"library|hospital|clinic|social_facility|community_centre|bank|police"](around:{radius_meters},{lat},{lon});
        );out center tags 60;'''
        try:
            payload = self._fetch(
                "https://overpass-api.de/api/interpreter",
                timeout=25.0,
                data=urllib.parse.urlencode({"data": query}).encode("utf-8"),
            )
            if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
                return {"status": "temporarily_unavailable", "facilities": [], "source": "OpenStreetMap Overpass"}
            elements = payload["elements"]
        except (OSError, ValueError, TypeError, GlobalHubError):
            return {"status": "temporarily_unavailable", "facilities": [], "source": "OpenStreetMap Overpass"}
        facilities = []
        for element in elements:
            if not isinstance(element, dict):
                continue
            tags = element.get("tags") or {}
            if not isinstance(tags, dict):
                continue
            name = tags.get("name")
            if not name:
                continue
            center = element.get("center") or element
            if not isinstance(center, dict):
                continue
            try:
                facility_lat, facility_lon = _coordinates(center.get("lat"), center.get("lon"))
            except (TypeError, ValueError, GlobalHubError):
                continue
            facilities.append({
                "name": str(name)[:200], "category": str(tags.get("amenity", "facility"))[:80],
                "address": " ".join(
                    str(tags.get(key, "")) for key in ("addr:housenumber", "addr:street", "addr:city")
                    if tags.get(key)
                ),
                "phone": str(tags.get("phone", ""))[:80], "website": str(tags.get("website", ""))[:500],
                "lat": facility_lat, "lon": facility_lon,
                "source": "OpenStreetMap",
            })
        result = {"status": "ok", "count": len(facilities), "facilities": facilities[:50],
                  "source": "OpenStreetMap Overpass"}
        self._cache_put(key, result, 72)
        return result

    def find_funding_resources(self, city: str, state: str, country_code: str) -> dict[str, Any]:
        code = _valid_text(country_code, "country_code", 2).upper()
        location = ", ".join(part.strip() for part in (city, state, code) if part and part.strip())
        if code == "US":
            return {"location": location, "categories": US_RESOURCES,
                    "eligibility_determined": False, "funding_verified": False,
                    "note": "Directories are starting points; confirm current availability and eligibility with each provider."}
        query = urllib.parse.quote_plus(f"{location} official government grants business loans investor directory")
        return {"location": location, "categories": {
            "official_discovery": [{"name": "Search official national and municipal funding portals",
                                    "url": f"https://www.google.com/search?q={query}",
                                    "kind": "discovery_search_not_verified"}]},
            "eligibility_determined": False, "funding_verified": False,
            "note": "Search results are discovery leads, not verified government programs or funding offers."}

    def get_cultural_brief(self, city: str, state: str, country_code: str,
                           languages: list[str] | None = None) -> dict[str, Any]:
        place = ", ".join(x for x in (city.strip(), state.strip(), country_code.upper()) if x)
        q = urllib.parse.quote_plus(place)
        return {
            "location": place, "languages": list(languages or []),
            "research_topics": {
                "culture_and_etiquette": f"https://www.google.com/search?q={q}+local+culture+etiquette",
                "religion_and_faith_communities": f"https://www.google.com/search?q={q}+religion+faith+communities+census",
                "race_ethnicity_and_demographics": f"https://www.google.com/search?q={q}+official+census+race+ethnicity+demographics",
                "neighborhood_history_and_urban_sociology": f"https://www.google.com/search?q={q}+neighborhood+history+urban+sociology",
                "gang_history_and_violence_prevention": f"https://www.google.com/search?q={q}+historical+gang+research+violence+prevention",
            },
            "guardrails": [
                "Do not infer an individual's race, religion, language, gang affiliation, or risk from a name, appearance, address, or neighborhood.",
                "Treat race and religion as self-described or aggregate census/research topics, never as individual predictions.",
                "Gang-related material is historical, sociological, and prevention-oriented; do not provide operational criminal guidance.",
                "Search links are discovery leads, not verified source findings.",
            ],
        }

    def build_travel_plan(self, tenant_id: str, user_id: str, origin: str, destination: str,
                          start_date: str, end_date: str, budget_usd: float) -> dict[str, Any]:
        tenant_id, user_id = _valid_text(tenant_id, "tenant_id", 128), _valid_text(user_id, "user_id", 128)
        origin, destination = _valid_text(origin, "origin", 300), _valid_text(destination, "destination", 300)
        try:
            start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
        except (TypeError, ValueError) as exc:
            raise GlobalHubError("Travel dates must use YYYY-MM-DD.") from exc
        if end < start:
            raise GlobalHubError("Travel end date cannot precede start date.")
        if isinstance(budget_usd, bool) or not math.isfinite(float(budget_usd)) or float(budget_usd) <= 0:
            raise GlobalHubError("budget_usd must be a positive finite number.")
        budget = round(float(budget_usd), 2)
        geo = self.resolve_location(destination)
        country = geo.get("country_code") or ""
        plan = {
            "origin": origin, "destination": geo.get("display_name", destination),
            "coordinates": {"lat": geo.get("lat"), "lon": geo.get("lon")},
            "dates": {"start": start.isoformat(), "end": end.isoformat()},
            "nights": max(0, (end - start).days), "budget_usd": budget,
            "budget_allocation_estimate": {
                "lodging_usd": round(budget * .40, 2), "transport_usd": round(budget * .30, 2),
                "food_and_activities_usd": round(budget * .20, 2), "contingency_usd": round(budget * .10, 2)},
            "destination_country_code": country,
            "checklist": ["Verify entry/visa requirements with official government sources.",
                          "Compare current transport and accommodation prices; estimates are not bookings.",
                          "Check local emergency numbers, health guidance, and travel advisories.",
                          "Share itinerary only with people who have explicitly opted into the safety circle."],
            "booking_status": "not_booked", "live_prices_checked": False,
        }
        # Every itinerary gets a distinct opaque identifier. A deterministic
        # destination/date key silently overwrote a prior plan when the same
        # owner planned the same destination with different dates or budgets.
        trip_id = "trip-" + uuid.uuid4().hex[:24]
        itinerary_context = {"record_type": "itinerary", "tenant_id": tenant_id,
                             "user_id": user_id, "trip_id": trip_id}
        plan_envelope = self._seal_private_data(plan, itinerary_context)
        with self._db() as db:
            db.execute("""INSERT INTO trip_itineraries_secure
                (tenant_id,user_id,trip_id,plan_envelope,created_at) VALUES(?,?,?,?,?)""",
                (tenant_id, user_id, trip_id, plan_envelope, _utc_now()))
        return {"trip_id": trip_id, "itinerary": plan}

    def private_data_key_usage(self) -> dict[str, dict[str, int]]:
        """Count retained private envelopes by key ID without decrypting payloads."""
        usage: dict[str, dict[str, int]] = {
            "locations": {}, "geofences": {}, "itineraries": {},
        }

        def record(group: str, envelope: str | None) -> None:
            if envelope is None:
                return
            parts = envelope.split(":", 3)
            key_id = parts[2] if len(parts) == 4 and parts[:2] == ["enc", "v2"] else "invalid"
            usage[group][key_id] = usage[group].get(key_id, 0) + 1

        with self._db() as db:
            for row in db.execute("SELECT location_envelope FROM circle_members WHERE location_envelope IS NOT NULL"):
                record("locations", row["location_envelope"])
            for row in db.execute("SELECT center_envelope FROM circle_geofences WHERE center_envelope IS NOT NULL"):
                record("geofences", row["center_envelope"])
            for row in db.execute("SELECT plan_envelope FROM trip_itineraries_secure"):
                record("itineraries", row["plan_envelope"])
        return usage

    def rotate_private_data_envelopes(self) -> dict[str, int]:
        """Re-encrypt all retained private envelopes with the active host key.

        The configured opener must retain old key IDs and the sealer must use
        the new active key. All updates are one SQLite transaction; any
        authentication/decryption failure rolls the entire rotation back.
        """
        counts = {"locations": 0, "geofences": 0, "itineraries": 0, "expired_locations": 0}
        now = _utc_now()
        with self._db() as db:
            expired = db.execute(
                "SELECT tenant_id,circle_id,member_id FROM circle_members "
                "WHERE location_expires_at IS NOT NULL AND location_expires_at <= ?",
                (now,),
            ).fetchall()
            for row in expired:
                db.execute(
                    "UPDATE circle_members SET location_envelope=NULL,location_expires_at=NULL "
                    "WHERE tenant_id=? AND circle_id=? AND member_id=?",
                    (row["tenant_id"], row["circle_id"], row["member_id"]),
                )
                counts["expired_locations"] += 1

            locations = db.execute(
                "SELECT tenant_id,circle_id,member_id,location_envelope FROM circle_members "
                "WHERE location_envelope IS NOT NULL"
            ).fetchall()
            for row in locations:
                context = {"record_type": "location", "tenant_id": row["tenant_id"],
                           "circle_id": row["circle_id"], "member_id": row["member_id"]}
                payload = self._open_location(row["location_envelope"], context)
                if payload is None:
                    continue
                envelope = self._seal_location(payload, context)
                db.execute(
                    "UPDATE circle_members SET location_envelope=? "
                    "WHERE tenant_id=? AND circle_id=? AND member_id=?",
                    (envelope, row["tenant_id"], row["circle_id"], row["member_id"]),
                )
                counts["locations"] += 1

            fences = db.execute(
                "SELECT tenant_id,circle_id,fence_id,center_envelope FROM circle_geofences "
                "WHERE center_envelope IS NOT NULL"
            ).fetchall()
            for row in fences:
                context = {"record_type": "geofence", "tenant_id": row["tenant_id"],
                           "circle_id": row["circle_id"], "fence_id": row["fence_id"]}
                payload = self._open_location(row["center_envelope"], context)
                if payload is None:
                    continue
                envelope = self._seal_location(payload, context)
                db.execute(
                    "UPDATE circle_geofences SET center_envelope=? "
                    "WHERE tenant_id=? AND circle_id=? AND fence_id=?",
                    (envelope, row["tenant_id"], row["circle_id"], row["fence_id"]),
                )
                counts["geofences"] += 1

            trips = db.execute(
                "SELECT tenant_id,user_id,trip_id,plan_envelope FROM trip_itineraries_secure"
            ).fetchall()
            for row in trips:
                context = {"record_type": "itinerary", "tenant_id": row["tenant_id"],
                           "user_id": row["user_id"], "trip_id": row["trip_id"]}
                payload = self._open_private_data(row["plan_envelope"], context)
                if payload is None:
                    continue
                envelope = self._seal_private_data(payload, context)
                db.execute(
                    "UPDATE trip_itineraries_secure SET plan_envelope=? "
                    "WHERE tenant_id=? AND user_id=? AND trip_id=?",
                    (envelope, row["tenant_id"], row["user_id"], row["trip_id"]),
                )
                counts["itineraries"] += 1
        return counts

    def get_travel_plan(self, tenant_id: str, user_id: str, trip_id: str) -> dict[str, Any]:
        tenant_id = _valid_text(tenant_id, "tenant_id", 128)
        user_id = _valid_text(user_id, "user_id", 128)
        trip_id = _valid_text(trip_id, "trip_id", 64)
        with self._db() as db:
            row = db.execute(
                """SELECT plan_envelope FROM trip_itineraries_secure
                WHERE tenant_id=? AND user_id=? AND trip_id=?""",
                (tenant_id, user_id, trip_id),
            ).fetchone()
        if not row:
            raise KeyError("Travel plan was not found for the authenticated user.")
        itinerary_context = {"record_type": "itinerary", "tenant_id": tenant_id,
                             "user_id": user_id, "trip_id": trip_id}
        plan = self._open_private_data(row["plan_envelope"], itinerary_context)
        if not isinstance(plan, dict):
            raise GlobalHubError("Stored travel plan is unavailable or invalid.")
        return {"trip_id": trip_id, "itinerary": plan}

    def delete_travel_plan(self, tenant_id: str, user_id: str, trip_id: str) -> dict[str, Any]:
        tenant_id = _valid_text(tenant_id, "tenant_id", 128)
        user_id = _valid_text(user_id, "user_id", 128)
        trip_id = _valid_text(trip_id, "trip_id", 64)
        with self._db() as db:
            result = db.execute(
                "DELETE FROM trip_itineraries_secure WHERE tenant_id=? AND user_id=? AND trip_id=?",
                (tenant_id, user_id, trip_id),
            )
            if result.rowcount != 1:
                raise KeyError("Travel plan was not found for the authenticated user.")
        return {"trip_id": trip_id, "status": "deleted"}

    def create_circle(self, tenant_id: str, owner_user_id: str, label: str) -> dict[str, Any]:
        tenant_id, owner_user_id = _valid_text(tenant_id, "tenant_id", 128), _valid_text(owner_user_id, "owner_user_id", 128)
        label = _valid_text(label, "label", 100)
        circle_id = "circle-" + uuid.uuid4().hex
        with self._db() as db:
            db.execute("INSERT INTO family_circles VALUES(?,?,?,?,?)",
                       (tenant_id, circle_id, owner_user_id, label, _utc_now()))
        return {"circle_id": circle_id, "label": label, "status": "created"}

    def invite_member(self, tenant_id: str, owner_user_id: str, circle_id: str,
                      member_user_id: str, display_name: str, relation_label: str = "Family/Friend") -> dict[str, Any]:
        member_user_id = _valid_text(member_user_id, "member_user_id", 128)
        display_name = _valid_text(display_name, "display_name", 100)
        relation_label = _valid_text(relation_label, "relation_label", 64)
        member_id = "member-" + hashlib.sha256(f"{tenant_id}:{circle_id}:{member_user_id}".encode()).hexdigest()[:20]
        with self._db() as db:
            circle = db.execute("SELECT owner_user_id FROM family_circles WHERE tenant_id=? AND circle_id=?",
                                (tenant_id, circle_id)).fetchone()
            if not circle or circle["owner_user_id"] != owner_user_id:
                raise PermissionError("Only the authenticated circle owner may invite members.")
            db.execute("""INSERT OR REPLACE INTO circle_members
                (tenant_id,circle_id,member_id,member_user_id,display_name,relation_label,consent_granted)
                VALUES(?,?,?,?,?,?,0)""",
                (tenant_id, circle_id, member_id, member_user_id, display_name, relation_label))
            db.execute("INSERT INTO circle_audit(tenant_id,circle_id,actor_user_id,member_id,event_type,created_at) VALUES(?,?,?,?,?,?)",
                       (tenant_id, circle_id, owner_user_id, member_id, "member_invited", _utc_now()))
        return {"member_id": member_id, "status": "invited", "consent_granted": False}

    def grant_member_consent(self, tenant_id: str, member_user_id: str,
                             circle_id: str, member_id: str) -> dict[str, Any]:
        now = _utc_now()
        with self._db() as db:
            cur = db.execute("""UPDATE circle_members SET consent_granted=1,consent_updated_at=?
                WHERE tenant_id=? AND circle_id=? AND member_id=? AND member_user_id=?""",
                (now, tenant_id, circle_id, member_id, member_user_id))
            if cur.rowcount != 1:
                raise PermissionError("Only the invited member can grant their own location-sharing consent.")
            db.execute("INSERT INTO circle_audit(tenant_id,circle_id,actor_user_id,member_id,event_type,created_at) VALUES(?,?,?,?,?,?)",
                       (tenant_id, circle_id, member_user_id, member_id, "consent_granted", now))
        return {"status": "consent_granted", "member_id": member_id, "consent_granted": True}

    def revoke_member_consent(self, tenant_id: str, member_user_id: str,
                              circle_id: str, member_id: str) -> dict[str, Any]:
        now = _utc_now()
        with self._db() as db:
            cur = db.execute("""UPDATE circle_members SET consent_granted=0,consent_updated_at=?,
                last_lat=NULL,last_lon=NULL,last_city=NULL,battery_pct=NULL,sos_active=0,
                updated_at=NULL,location_envelope=NULL,location_expires_at=NULL
                WHERE tenant_id=? AND circle_id=? AND member_id=? AND member_user_id=?""",
                (now, tenant_id, circle_id, member_id, member_user_id))
            if cur.rowcount != 1:
                raise PermissionError("Only the invited member can revoke their own location-sharing consent.")
            db.execute("INSERT INTO circle_audit(tenant_id,circle_id,actor_user_id,member_id,event_type,created_at) VALUES(?,?,?,?,?,?)",
                       (tenant_id, circle_id, member_user_id, member_id, "consent_revoked_and_location_cleared", now))
        return {"status": "consent_revoked", "member_id": member_id, "location_cleared": True}

    def add_geofence(self, tenant_id: str, owner_user_id: str, circle_id: str, label: str,
                     lat: float, lon: float, radius_miles: float = 2.0) -> dict[str, Any]:
        lat, lon = _coordinates(lat, lon)
        if isinstance(radius_miles, bool) or not math.isfinite(float(radius_miles)) or not 0.05 <= float(radius_miles) <= 100:
            raise GlobalHubError("radius_miles must be between 0.05 and 100.")
        label = _valid_text(label, "label", 100)
        fence_id = "fence-" + hashlib.sha256(f"{tenant_id}:{circle_id}:{label}".encode()).hexdigest()[:16]
        with self._db() as db:
            row = db.execute("SELECT owner_user_id FROM family_circles WHERE tenant_id=? AND circle_id=?",
                             (tenant_id, circle_id)).fetchone()
            if not row or row["owner_user_id"] != owner_user_id:
                raise PermissionError("Only the authenticated circle owner may create geofences.")
            center_context = {"record_type": "geofence", "tenant_id": tenant_id,
                              "circle_id": circle_id, "fence_id": fence_id}
            center_envelope = self._seal_location({"lat": lat, "lon": lon}, center_context)
            db.execute("""INSERT OR REPLACE INTO circle_geofences
                (tenant_id,circle_id,fence_id,label,center_lat,center_lon,radius_miles,center_envelope)
                VALUES(?,?,?,?,0.0,0.0,?,?)""",
                (tenant_id, circle_id, fence_id, label, float(radius_miles), center_envelope))
        return {"fence_id": fence_id, "label": label, "radius_miles": float(radius_miles)}

    def update_member_location(self, tenant_id: str, member_user_id: str, circle_id: str,
                               member_id: str, lat: float, lon: float, city: str = "",
                               battery_pct: int | None = None, sos_active: bool = False) -> dict[str, Any]:
        lat, lon = _coordinates(lat, lon)
        if battery_pct is not None and (isinstance(battery_pct, bool) or not isinstance(battery_pct, int) or not 0 <= battery_pct <= 100):
            raise GlobalHubError("battery_pct must be an integer from 0 to 100.")
        if type(sos_active) is not bool:
            raise GlobalHubError("sos_active must be boolean.")
        if not isinstance(city, str):
            raise GlobalHubError("city must be text.")
        city = city.strip()[:120]
        now = _utc_now()
        with self._db() as db:
            member = db.execute("""SELECT display_name,location_envelope,location_expires_at FROM circle_members
                WHERE tenant_id=? AND circle_id=? AND member_id=? AND member_user_id=? AND consent_granted=1""",
                (tenant_id, circle_id, member_id, member_user_id)).fetchone()
            if not member:
                raise PermissionError("An active member-side consent grant is required to share location.")
            location_context = {"record_type": "location", "tenant_id": tenant_id,
                                "circle_id": circle_id, "member_id": member_id}
            previous_expiry = member["location_expires_at"]
            if previous_expiry is not None and previous_expiry <= now:
                previous_location = None
                db.execute(
                    "UPDATE circle_members SET location_envelope=NULL,location_expires_at=NULL "
                    "WHERE tenant_id=? AND circle_id=? AND member_id=?",
                    (tenant_id, circle_id, member_id),
                )
            else:
                previous_location = self._open_location(member["location_envelope"], location_context)
            current_location = {
                "lat": lat, "lon": lon, "city": city, "battery_pct": battery_pct,
                "sos_active": sos_active, "updated_at": now,
            }
            location_envelope = self._seal_location(current_location, location_context)
            location_expires_at = (
                datetime.now(timezone.utc) + timedelta(days=self.location_retention_days)
            ).isoformat()
            db.execute("""UPDATE circle_members SET last_lat=NULL,last_lon=NULL,last_city=NULL,
                battery_pct=NULL,sos_active=0,updated_at=NULL,location_envelope=?,location_expires_at=?
                WHERE tenant_id=? AND circle_id=? AND member_id=?""",
                (location_envelope, location_expires_at, tenant_id, circle_id, member_id))
            alerts = []
            previous_sos = bool(previous_location.get("sos_active", False)) if previous_location else False
            previous_battery = previous_location.get("battery_pct") if previous_location else None
            if sos_active and not previous_sos:
                alerts.append({"type": "SOS_EMERGENCY", "member": member["display_name"],
                               "message": "A circle member has activated SOS. Contact local emergency services if needed."})
            elif previous_sos and not sos_active:
                alerts.append({"type": "SOS_CLEARED", "member": member["display_name"]})
            if battery_pct is not None and battery_pct <= 15 and (
                previous_battery is None or previous_battery > 15
            ):
                alerts.append({"type": "LOW_BATTERY", "member": member["display_name"], "battery_pct": battery_pct})
            elif battery_pct is not None and battery_pct > 15 and (
                previous_battery is not None and previous_battery <= 15
            ):
                alerts.append({"type": "BATTERY_RECOVERED", "member": member["display_name"], "battery_pct": battery_pct})
            fences = db.execute("""SELECT fence_id,label,radius_miles,center_envelope
                FROM circle_geofences WHERE tenant_id=? AND circle_id=?""",
                (tenant_id, circle_id)).fetchall()
            inside_labels = []
            for fence in fences:
                center_context = {"record_type": "geofence", "tenant_id": tenant_id,
                                  "circle_id": circle_id, "fence_id": fence["fence_id"]}
                center = self._open_location(fence["center_envelope"], center_context)
                if center is None:
                    raise GlobalHubError("Geofence coordinates are unavailable; configure encrypted storage again.")
                distance = haversine_miles(lat, lon, center["lat"], center["lon"])
                inside = distance <= fence["radius_miles"]
                if inside:
                    inside_labels.append(fence["label"])
                previous_inside = None
                if previous_location is not None:
                    previous_inside = haversine_miles(
                        previous_location["lat"], previous_location["lon"],
                        center["lat"], center["lon"],
                    ) <= fence["radius_miles"]
                if inside and previous_inside is not True:
                    alerts.append({"type": "GEOFENCE_ARRIVAL", "zone": fence["label"],
                                   "distance_miles": round(distance, 2)})
                elif previous_inside is True and not inside:
                    alerts.append({"type": "GEOFENCE_DEPARTURE", "zone": fence["label"],
                                   "distance_miles": round(distance, 2)})
            db.execute("INSERT INTO circle_audit(tenant_id,circle_id,actor_user_id,member_id,event_type,created_at) VALUES(?,?,?,?,?,?)",
                       (tenant_id, circle_id, member_user_id, member_id, "location_updated", now))
        return {"status": "updated", "member": member["display_name"], "city": city,
                "inside_geofences": inside_labels,
                "alerts": alerts, "updated_at": now,
                "notification_delivery": "not_configured; alerts are returned to the authenticated caller"}

    def get_circle_status(self, tenant_id: str, owner_user_id: str, circle_id: str) -> dict[str, Any]:
        with self._db() as db:
            circle = db.execute("SELECT * FROM family_circles WHERE tenant_id=? AND circle_id=? AND owner_user_id=?",
                                (tenant_id, circle_id, owner_user_id)).fetchone()
            if not circle:
                raise PermissionError("Circle not found or not owned by the authenticated user.")
            db.execute(
                "UPDATE circle_members SET location_envelope=NULL,location_expires_at=NULL "
                "WHERE tenant_id=? AND circle_id=? AND location_expires_at IS NOT NULL AND location_expires_at <= ?",
                (tenant_id, circle_id, _utc_now()),
            )
            members = db.execute("""SELECT member_id,display_name,relation_label,location_envelope
                FROM circle_members WHERE tenant_id=? AND circle_id=? AND consent_granted=1""",
                (tenant_id, circle_id)).fetchall()
            fences = db.execute("""SELECT fence_id,label,radius_miles,center_envelope
                FROM circle_geofences WHERE tenant_id=? AND circle_id=?""",
                (tenant_id, circle_id)).fetchall()
        member_results = []
        for row in members:
            location_context = {"record_type": "location", "tenant_id": tenant_id,
                                "circle_id": circle_id, "member_id": row["member_id"]}
            location = self._open_location(row["location_envelope"], location_context)
            member_results.append({
                "member_id": row["member_id"], "display_name": row["display_name"],
                "relation_label": row["relation_label"],
                "last_lat": location.get("lat") if location else None,
                "last_lon": location.get("lon") if location else None,
                "last_city": location.get("city") if location else None,
                "battery_pct": location.get("battery_pct") if location else None,
                "sos_active": location.get("sos_active", False) if location else False,
                "updated_at": location.get("updated_at") if location else None,
            })
        fence_results = []
        for row in fences:
            center_context = {"record_type": "geofence", "tenant_id": tenant_id,
                              "circle_id": circle_id, "fence_id": row["fence_id"]}
            center = self._open_location(row["center_envelope"], center_context)
            if center is None:
                raise GlobalHubError("Stored geofence coordinates are unavailable; recreate this geofence.")
            fence_results.append({
                "fence_id": row["fence_id"], "label": row["label"],
                "center_lat": center.get("lat") if center else None,
                "center_lon": center.get("lon") if center else None,
                "radius_miles": row["radius_miles"],
            })
        return {"circle_id": circle_id, "label": circle["label"], "member_count": len(members),
                "members": member_results, "geofences": fence_results}
