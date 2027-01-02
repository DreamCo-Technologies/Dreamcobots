# GameTitan studio stack

GameTitan is DreamCo's games and simulations division. This package provides shared, engine-neutral spatial and GIS foundations; engine-specific adapters remain at the runtime boundary.

## Implemented here

- `gametitan_studio_core`: offline-first, engine-neutral scene/project contract with strict geometry validation, deterministic JSON export, and project integrity hash.
- `website/gametitan-studio.html` / `website/gametitan-studio.js`: local CAD-style isometric scene editor with primitive objects, transform/dimension editing, local draft persistence, and JSON import/export. This is an editor scaffold, not a full CAD kernel or production runtime.
- `spatial.quadtree`: bounded 2D point index with deterministic splitting, inclusive bounds, sorted query results, update/remove, and no third-party dependency.
- `gis.osm`: read-only Overpass client with bounded queries, HTTPS, descriptive User-Agent, transient-error backoff, successful-response cache, response validation, and required attribution.
- `ecs/ARCHITECTURE.md`: ECS storage/scheduling investigation and adoption recommendation.

## Integration boundaries

- Keep `dreamco_platform/games/harness.py` as the build/playtest planning and authorized sandbox adapter boundary.
- Reuse `framework/game-engine/` design IR and world-streaming contracts; do not create a parallel game runtime.
- Use the quadtree for broad-phase candidates (nearby actors, triggers, projectiles, map features, streaming interest), not narrow-phase physics or geodesic distance.
- GIS requests are read-only. Attribute OSM data, cache successful responses, keep requests bounded, and move sustained production traffic to a self-hosted extract or a provider whose terms support the workload.
- Never bypass anti-cheat, platform rules, user consent, or asset rights.

## Evidence boundaries

Unit tests verify deterministic contracts. The scheduled/manual live GIS job checks public Overpass availability and a real response at that time; it cannot guarantee provider uptime. Model training, independent holdouts, Stripe configuration, and payment processing remain governed by their own evidence. A registry row or green unit test is not a trained model or a live payment.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/gametitan-studio-page.test.mjs](tests/gametitan-studio-page.test.mjs)
- [tests/test_gametitan_studio_core.py](tests/test_gametitan_studio_core.py)
