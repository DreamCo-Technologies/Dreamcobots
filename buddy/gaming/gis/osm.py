"""Bounded read-only OpenStreetMap Overpass client with safe caching."""
from __future__ import annotations
import hashlib, json, os, time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
DEFAULT_ENDPOINT = "https://overpass-api.de/api/interpreter"
ATTRIBUTION = "© OpenStreetMap contributors"

def build_bbox_query(south: float, west: float, north: float, east: float, *, timeout: int = 20) -> str:
    values = (south, west, north, east)
    if any(not isinstance(v, (int, float)) for v in values):
        raise ValueError("bounding box coordinates must be numeric")
    if not (-90 <= south <= 90 and -90 <= north <= 90 and -180 <= west <= 180 and -180 <= east <= 180):
        raise ValueError("bounding box coordinates are outside geographic limits")
    if south > north or west >= east:
        raise ValueError("bounding box requires south <= north and west < east")
    if timeout < 1 or timeout > 60:
        raise ValueError("Overpass query timeout must be between 1 and 60 seconds")
    bbox = f"{south:.6f},{west:.6f},{north:.6f},{east:.6f}"
    return f'[out:json][timeout:{timeout}];(node({bbox});way({bbox});relation({bbox}););out center tags;'

class OverpassError(RuntimeError):
    """Overpass request or response contract failed."""

class OverpassClient:
    def __init__(self, *, endpoint: str = DEFAULT_ENDPOINT, user_agent: str | None = None, cache_dir: str | Path | None = None, timeout: int = 25, retries: int = 2) -> None:
        agent = user_agent or os.environ.get("GAMETITAN_OSM_USER_AGENT", "DreamCo-GameTitan/1.0 (GIS integration)")
        if not agent.strip() or "python-urllib" in agent.lower():
            raise ValueError("a descriptive application User-Agent is required")
        if not endpoint.startswith("https://"):
            raise ValueError("Overpass endpoint must use HTTPS")
        if timeout < 1 or timeout > 60 or retries < 0 or retries > 3:
            raise ValueError("timeout must be 1..60 seconds and retries 0..3")
        self.endpoint, self.user_agent = endpoint, agent
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self.timeout, self.retries = timeout, retries
    def fetch_bbox(self, south: float, west: float, north: float, east: float) -> dict[str, Any]:
        query = build_bbox_query(south, west, north, east, timeout=self.timeout)
        cache_path = self._cache_path(query)
        if cache_path and cache_path.is_file():
            return self._validate(json.loads(cache_path.read_text(encoding="utf-8")), cached=True)
        request = Request(self.endpoint, data=urlencode({"data": query}).encode("utf-8"), headers={"Content-Type":"application/x-www-form-urlencoded","Accept":"application/json","User-Agent":self.user_agent}, method="POST")
        for attempt in range(self.retries + 1):
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                result = self._validate(payload, cached=False)
                if cache_path:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    temporary = cache_path.with_suffix(".tmp")
                    temporary.write_text(json.dumps(result, sort_keys=True), encoding="utf-8")
                    temporary.replace(cache_path)
                return result
            except HTTPError as exc:
                if exc.code not in {429,502,503,504} or attempt >= self.retries:
                    raise OverpassError(f"Overpass HTTP {exc.code}") from exc
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                delay = min(float(retry_after),30.0) if retry_after and retry_after.isdigit() else min(2 ** attempt,8)
                time.sleep(delay)
            except (URLError, TimeoutError, json.JSONDecodeError) as exc:
                if attempt >= self.retries:
                    raise OverpassError("Overpass request failed") from exc
                time.sleep(min(2 ** attempt,8))
        raise OverpassError("Overpass retries exhausted")
    def _cache_path(self, query: str) -> Path | None:
        if self.cache_dir is None:
            return None
        key = hashlib.sha256((self.endpoint + "\n" + query).encode("utf-8")).hexdigest()
        return self.cache_dir / f"{key}.json"
    @staticmethod
    def _validate(payload: Any, *, cached: bool) -> dict[str, Any]:
        if not isinstance(payload,dict) or payload.get("version") is None or not isinstance(payload.get("elements"),list):
            raise OverpassError("Overpass returned an invalid JSON data contract")
        return {"schema":"dreamco.gametitan.osm_response.v1","source":"OpenStreetMap Overpass API","attribution":ATTRIBUTION,"version":payload["version"],"generator":payload.get("generator"),"elements":payload["elements"],"cached":cached}
