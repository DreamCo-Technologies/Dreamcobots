# Buddy Global Intelligence Hub

**Status:** implementation branch; authenticated host integration and exact-head CI are pending.  
**Source files:** `buddy/world/global_intelligence_hub.py`, `buddy/api/world_hub_router.py`, `tests/test_global_intelligence_hub.py`, `tests/test_world_hub_router.py`.

## Scope

The hub combines six related capabilities behind one service:

1. Global city/state/country resolution through OpenStreetMap Nominatim.
2. Country profile and currency/language metadata through REST Countries.
3. Living-standard indicators through World Bank Open Data, retaining each indicator's observation year.
4. Local public facility discovery through OpenStreetMap Overpass.
5. Funding, government assistance, cultural context, faith, demographic, neighborhood-history and prevention-oriented research entry points.
6. Budget-aware travel itinerary drafts and an opt-in, tenant-scoped family/friend safety circle.

## Source and evidence policy

- Nominatim, REST Countries, World Bank and Overpass results are external public data. Responses are cached in DreamCo SQLite with bounded TTLs.
- Provider requests use a process-local throttle (Nominatim and Overpass: at least one second between requests per process), at most two retries for retryable HTTP status codes, a 5 MiB response ceiling, and bounded request timeouts. Multi-worker deployments must share an external rate-limit policy before public endpoints are exposed at scale.
- Expired cache entries are pruned and the local cache is capped at 10,000 entries. Fully valid World Bank snapshots cache for 24 hours, partial snapshots for one hour, and all-invalid/unavailable snapshots are not cached as successful data.
- SQLite transaction handles are closed after every operation; failed transactions roll back. Cache JSON rejects non-finite values.
- Economic indicators are reported with their source and observation year. Missing or unavailable values remain null/unavailable; they are not estimated.
- U.S. funding links point to official government or recognized directory entry points. International search results are explicitly labeled discovery leads, not verified grants or lenders.
- Funding eligibility, investor availability, loan approval, and current program availability are never inferred.
- Facility results are OpenStreetMap records and may be incomplete or stale. Verify contact details before relying on them.
- Travel plans are budget-allocation drafts. They do not book flights, lodging, transport, or activities and do not claim live prices.
- Culture, religion, race/ethnicity, language and gang-history topics use source-discovery links. Buddy must not infer an individual's race, religion, language, gang affiliation or risk from appearance, name, address or neighborhood.
- Gang-history material is limited to historical, sociological and violence-prevention context. It must not become operational criminal guidance.

## Family Safety Circle privacy contract

- Precise member coordinates, city, battery/SOS state, and geofence center coordinates are persisted only in a versioned `enc:v1:` envelope supplied by the authenticated host's encryption/key-management provider.
- User-specific travel itineraries (origin, destination, dates, budget and coordinates) are persisted only as the same authenticated private-data envelope; travel-plan persistence fails closed if the provider is absent.
- The previous plaintext `trip_itineraries` table is dropped during migration rather than copied without an encryption key. Existing saved trips must be recreated after the host encryption provider is configured.
- The host private-data sealer/opener callbacks must implement authenticated encryption (AEAD), managed key rotation, and integrity verification for both location and itinerary payloads. The service rejects missing/malformed envelopes and fails closed when the provider is unavailable.
- The encryption provider must use host-managed keys, key identifiers/rotation, and tamper detection. The service cannot certify the security of a host-supplied callback; production deployment must bind it to the approved key-management service and verify ciphertext integrity in an integration test.
- The SQLite schema keeps legacy coordinate columns null/zero for new writes; geofence transition state is derived from the previously decrypted member location rather than persisted as plaintext.
- On migration from the earlier plaintext schema, legacy location values and old geofence coordinates are cleared rather than silently retained unencrypted. Existing geofences with cleared coordinates must be recreated after the host encryption provider is configured.
- Unit tests use a reversible test-only codec to verify storage boundaries. It is not production encryption and must never be configured in a deployed environment.
- Without host-provided encryption callbacks, circle creation/invitation and consent records may be tested, but location pings and geofence creation are disabled.

- Every record is keyed by tenant and circle; a circle has one authenticated owner.
- Family location and travel itinerary payloads are never written as plaintext SQLite columns; persistence requires a host-provided authenticated encryption envelope.
- The owner can invite a member, but cannot grant consent on that member's behalf.
- Only the invited authenticated member can grant or revoke their own location-sharing consent.
- Only a consented member can submit their own location pings.
- Only the authenticated circle owner can view the circle snapshot or add geofences.
- Revocation clears the member's stored coordinates, city, battery and SOS state and removes their geofence transition state.
- Location envelopes expire after a configurable retention period (default 30 days; allowed configuration 1–365 days). Expired envelopes are purged on service initialization and before circle status is returned; stale points are not reused for geofence or SOS transition decisions.
- Geofence arrival/departure events are emitted only on state transitions, not on every ping.
- SOS and low-battery alerts are returned to the authenticated caller. Push/SMS delivery is not implemented by this service and must not be represented as live notification delivery.
- No background GPS collection is implemented. A trusted mobile client must obtain operating-system permissions and submit member-authorized pings.
- SOS and low-battery events are transition-triggered to avoid repeating the same alert on every location ping. Delivery is still not configured; an alert response is not a delivered notification.

## API integration

`create_world_hub_router` deliberately requires two host dependencies:

- `principal_dependency`: the application's real authenticated-principal provider, returning `AuthenticatedPrincipal(tenant_id, user_id)`.
- `hub_dependency`: a configured `BuddyGlobalIntelligenceHub` instance.

The router has no anonymous singleton and accepts no owner or tenant identity in request bodies. The host must mount the returned router only after supplying its real authentication dependency. Do not substitute a shared admin token or a caller-supplied user ID for member identity.

Example host wiring (adapt the dependency imports to the actual authenticated application):

```python
from buddy.api.world_hub_router import create_world_hub_router
from buddy.world.global_intelligence_hub import BuddyGlobalIntelligenceHub

world_hub = BuddyGlobalIntelligenceHub()

app.include_router(
    create_world_hub_router(
        principal_dependency=real_authenticated_principal_dependency,
        hub_dependency=lambda: world_hub,
    )
)
```

## API surface

| Method | Path | Authorization |
|---|---|---|
| GET | `/api/buddy/world/brief?location=...` | Authenticated principal |
| POST | `/api/buddy/world/travel/plan` | Authenticated principal; itinerary stored under principal |
| POST | `/api/buddy/world/circle` | Creates circle owned by principal |
| POST | `/api/buddy/world/circle/{circle_id}/invites` | Circle owner |
| POST | `/api/buddy/world/circle/{circle_id}/members/{member_id}/consent` | Invited member only |
| DELETE | `/api/buddy/world/circle/{circle_id}/members/{member_id}/consent` | Invited member only |
| POST | `/api/buddy/world/circle/{circle_id}/geofences` | Circle owner |
| POST | `/api/buddy/world/circle/{circle_id}/members/{member_id}/location` | Invited, consented member only |
| GET | `/api/buddy/world/circle/{circle_id}` | Circle owner |

## Required next verification

1. Run `pytest -q tests/test_global_intelligence_hub.py` on the exact PR head.
2. Run the repository's pinned Python formatter, lint, type and security checks on changed files.
3. Add the router to the actual authenticated host after identifying its principal dependency; add host integration tests for tenant isolation and 401/403 behavior.
4. Add mobile permission UX and an authenticated notification-delivery adapter before advertising real-time Life360-style alerts.
5. Add source-specific freshness/attribution UI and verify external API usage policies before enabling scheduled harvests.
6. Run the full repository matrix, Code Trust, CodeQL, documentation catalog and production-closure gates on the exact final SHA.

## Explicit non-claims

This branch does not claim: complete worldwide coverage; exhaustive or real-time local listings; verified international funding opportunities; funding eligibility; live travel prices or bookings; automatic GPS collection; push/SMS delivery; or production readiness. Those claims require separate evidence and integrations.
