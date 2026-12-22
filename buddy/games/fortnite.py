"""Fortnite public island-metrics adapter.

Epic's public Data API exposes aggregate island engagement metrics, not private
per-player match telemetry. This validates metrics received from a documented
source; it deliberately does not guess an endpoint or scrape player accounts.
"""

import math
import re
from typing import Any

_ISLAND_CODE = re.compile(r"^\d{4}-\d{4}-\d{4}$")
_ALLOWED_FIELDS = frozenset({"island_code", "period", "metrics"})


class FortniteIslandMetricsAdapter:
    game_id = "fortnite"
    display_name = "Fortnite"
    capabilities = frozenset(
        {
            "creative_island_aggregate_metrics",
            "session_notes",
            "manual_performance_tracking",
        }
    )
    _numeric_fields = frozenset(
        {
            "minutes_played",
            "minutes_per_player",
            "plays",
            "favorites",
            "recommends",
            "peak_ccu",
            "unique_players",
            "retention_d1",
            "retention_d7",
        }
    )
    _periods = frozenset({"10m", "1h", "24h", "7d"})

    def validate_observation(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise TypeError("Fortnite metrics payload must be an object")
        unknown_top_level = set(payload) - _ALLOWED_FIELDS
        if unknown_top_level:
            raise ValueError(
                f"unsupported Fortnite observation fields: {sorted(map(str, unknown_top_level))}"
            )
        island_code = payload.get("island_code")
        if island_code is not None and (
            not isinstance(island_code, str) or not _ISLAND_CODE.fullmatch(island_code)
        ):
            raise ValueError("island_code must use the 0000-0000-0000 format")
        metrics = payload.get("metrics")
        if not isinstance(metrics, dict):
            raise TypeError("metrics must be an object")
        if any(not isinstance(name, str) for name in metrics):
            raise ValueError("metric names must be strings")
        unknown = set(metrics) - self._numeric_fields
        if unknown:
            raise ValueError(f"unsupported Fortnite metric fields: {sorted(unknown)}")
        clean: dict[str, int | float] = {}
        for name, value in metrics.items():
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError(f"{name} must be a non-negative number")
            clean[name] = value
        period = payload.get("period")
        if period is not None and (
            not isinstance(period, str) or period not in self._periods
        ):
            raise ValueError("period must be one of 10m, 1h, 24h, or 7d")
        return {
            "game_id": self.game_id,
            "data_scope": "aggregate_island_metrics",
            "island_code": island_code,
            "period": period,
            "metrics": clean,
        }
