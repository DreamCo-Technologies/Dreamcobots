"""Offline collaboration-route diagnostics; never authorize lane dispatch."""

from __future__ import annotations

from typing import Any

from .executor import FleetExecutor
from .routing import resolve_route


def shared_route_candidates() -> dict[int, dict[str, str]]:
    """Use explicit approved shared routes, not a name or blanket ID match."""
    lanes: dict[int, dict[str, str]] = {i: {} for i in range(46, 66)}
    executor = FleetExecutor(env={})
    for slug in sorted(executor.bots):
        manifest = executor.manifest(slug)
        route = resolve_route(manifest)
        lane = route.get("shared_teammate_masterbot_id")
        if route.get("shared_route_valid") is True and lane in lanes:
            lanes[lane][slug] = manifest["run_policy"]
    return lanes


def build_shared_diagnostics(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Project actual audited bot smoke results, without asserting role parity."""
    by_slug = {row["slug"]: row for row in rows}
    return [
        {
            "id": lane,
            "candidates": [
                {
                    "slug": slug,
                    "run_policy": policy,
                    "offline_smoke_passed": policy == "allowed"
                    and by_slug[slug]["state"] != "BLOCKED"
                    and all(
                        by_slug[slug]["pieces"][field]
                        for field in ("health_status", "smoke_test", "unit_test")
                    ),
                }
                for slug, policy in candidates.items()
            ],
            "independent_runtime_verified": False,
        }
        for lane, candidates in shared_route_candidates().items()
    ]


def validate_shared_diagnostics(rows: Any, unit_passed: bool) -> None:
    expected = shared_route_candidates()
    if not isinstance(rows, list) or len(rows) != len(expected):
        raise ValueError("shared collaboration coverage mismatch")
    seen: set[int] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("invalid shared collaboration row")
        lane = row.get("id")
        if (
            type(lane) is not int
            or lane not in expected
            or lane in seen
            or row.get("independent_runtime_verified") is not False
            or not isinstance(row.get("candidates"), list)
        ):
            raise ValueError("invalid shared collaboration identity or authority")
        seen.add(lane)
        observed: dict[str, str] = {}
        for candidate in row["candidates"]:
            if not isinstance(candidate, dict):
                raise TypeError("invalid shared collaboration candidate")
            slug = candidate.get("slug")
            policy = candidate.get("run_policy")
            passed = candidate.get("offline_smoke_passed")
            if (
                not isinstance(slug, str)
                or slug in observed
                or expected[lane].get(slug) != policy
                or type(passed) is not bool
                or (passed and (policy != "allowed" or not unit_passed))
            ):
                raise ValueError("invalid shared collaboration candidate evidence")
            observed[slug] = policy
        if observed != expected[lane]:
            raise ValueError("shared collaboration candidate set mismatch")
