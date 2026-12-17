# Buddy Global Intelligence Hub

**Status:** code implementation under review; production readiness is false until authenticated host wiring, secret-manager keyring configuration, and exact-head CI are verified.  
**Source files:** `buddy/world/global_intelligence_hub.py`, `buddy/world/data_quality.py`, `buddy/world/private_data_crypto.py`, `buddy/api/world_hub_router.py`, `scripts/rotate_buddy_private_data_keys.py`, `tests/test_global_intelligence_hub.py`, `tests/test_buddy_world_data_quality.py`, `tests/test_world_hub_router.py`, `tests/test_world_private_data_crypto.py`.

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

- Precise member coordinates, city, battery/SOS state, and geofence center coordinates are persisted only in a versioned AES-256-GCM `enc:v1:` envelope using the host-managed keyring.
- User-specific travel itineraries (origin, destination, dates, budget and coordinates) are persisted only as the same authenticated private-data envelope; travel-plan persistence fails closed if the provider is absent.
- The previous plaintext `trip_itineraries` table is dropped during migration rather than copied without an encryption key. Existing saved trips must be recreated after the host encryption provider is configured.
- The built-in `AeadPrivateDataCodec` uses AES-256-GCM with authenticated metadata, versioned envelopes and key IDs. `BuddyGlobalIntelligenceHub.from_environment()` loads the host-managed keyring and binds the codec for both location and itinerary payloads. The service rejects missing/malformed envelopes and fails closed when the provider is unavailable.
- The host secret manager must inject `BUDDY_WORLD_PRIVATE_DATA_KEYS` (a JSON key-ID to base64-encoded 32-byte key map) and `BUDDY_WORLD_PRIVATE_DATA_ACTIVE_KEY_ID`. Never commit or log these values. The codec authenticates ciphertext and key ID with AES-GCM; unknown keys, tampering and malformed envelopes fail closed.
- The SQLite schema keeps legacy coordinate columns null/zero for new writes; geofence transition state is derived from the previously decrypted member location rather than persisted as plaintext.
- On migration from the earlier plaintext schema, legacy location values and old geofence coordinates are cleared rather than silently retained unencrypted. Existing geofences with cleared coordinates must be recreated after the host encryption provider is configured.
- Unit tests use AES-256-GCM with ephemeral test keys; no reversible test codec is used.
- Without the host keyring environment, circle creation/invitation and consent records may be tested, but location pings, geofence creation and itinerary persistence fail closed. `BuddyGlobalIntelligenceHub.from_environment()` is the production constructor for the managed keyring.
- Key rotation is implemented by `rotate_private_data_envelopes()` and `scripts/rotate_buddy_private_data_keys.py`. Deploy a keyring containing both old and new keys with the new key active, run the command, and verify `key_usage` shows no old key IDs before retiring them. Keep old keys until all encrypted backups have expired or been re-encrypted.

- Every record is keyed by tenant and circle; a circle has one authenticated owner.
- Family location and travel itinerary payloads are never written as plaintext SQLite columns; persistence requires a host-provided authenticated encryption envelope.
- The owner can invite a member, but cannot grant consent on that member's behalf.
- Only the invited authenticated member can grant or revoke their own location-sharing consent.
- Only a consented member can submit their own location pings.
- Coordinates are authenticated-client submissions, not independently device-attested GPS proofs. The current API does not provide anti-spoofing, continuous background collection, or emergency-grade location guarantees.
- Only the authenticated circle owner can view the circle snapshot or add geofences.
- Revocation clears the member's stored coordinates, city, battery and SOS state and removes their geofence transition state.
- Location envelopes expire after a configurable retention period (default 30 days; allowed configuration 1–365 days). Expired envelopes are purged on service initialization and before circle status is returned; stale points are not reused for geofence or SOS transition decisions.
- Geofence arrival/departure events are emitted only on state transitions, not on every ping.
- SOS and low-battery alerts are returned to the authenticated caller. Push/SMS delivery is not implemented by this service and must not be represented as live notification delivery.
- The API emits SOS activation/clear and low-battery/recovery transitions; those event objects are not sent to family members unless a separately verified delivery provider is connected.
- No background GPS collection is implemented. A trusted mobile client must obtain operating-system permissions and submit member-authorized pings.
- SOS and low-battery events are transition-triggered to avoid repeating the same alert on every location ping. Delivery is still not configured; an alert response is not a delivered notification.

## API integration boundary

`create_world_hub_router` requires two injected dependencies:

- An authenticated-principal provider returning the application's `AuthenticatedPrincipal(tenant_id, user_id)`.
- A configured `BuddyGlobalIntelligenceHub` instance with the approved private-data AEAD provider.

The router has no anonymous singleton and accepts no owner or tenant identity in request bodies. The test suite mounts it with test-only principals and ephemeral AES-256-GCM test keys. The production application does not mount this router because no verified application-level principal dependency or production secret-manager keyring has been configured. Do not replace these integrations with a shared admin token or caller-supplied identity.

## API surface

| Method | Path | Authorization |
|---|---|---|
| GET | `/api/buddy/world/brief?location=...` | Authenticated principal |
| POST | `/api/buddy/world/travel/plan` | Authenticated principal; itinerary stored under principal |
| GET | `/api/buddy/world/travel/{trip_id}` | Authenticated owner; decrypts only the caller's saved itinerary |
| DELETE | `/api/buddy/world/travel/{trip_id}` | Authenticated owner; deletes only the caller's saved itinerary |
| POST | `/api/buddy/world/circle` | Creates circle owned by principal |
| POST | `/api/buddy/world/circle/{circle_id}/invites` | Circle owner |
| POST | `/api/buddy/world/circle/{circle_id}/members/{member_id}/consent` | Invited member only |
| DELETE | `/api/buddy/world/circle/{circle_id}/members/{member_id}/consent` | Invited member only |
| POST | `/api/buddy/world/circle/{circle_id}/geofences` | Circle owner |
| POST | `/api/buddy/world/circle/{circle_id}/members/{member_id}/location` | Invited, consented member only |
| GET | `/api/buddy/world/circle/{circle_id}` | Circle owner |

## Production gate status

| Control | Implementation/evidence state |
|---|---|
| Public provider response validation and caching | Implemented; focused offline tests added |
| Data lineage, freshness and missingness | Implemented; focused offline tests added |
| SQLite transaction lifecycle and bounded cache | Implemented; exact-head CI not yet verified |
| Family location and geofence encryption | AES-256-GCM codec, environment keyring and transactional rotation implemented; production keyring not configured/verified |
| Family location retention | Configurable expiry and purge implemented; backup retention is not verified |
| Travel itinerary encryption | AES-256-GCM private envelopes and owner-scoped read/delete implemented; production keyring not configured/verified |
| API authentication and tenant tests | Test router and tests implemented; production router remains unmounted |
| Push/SMS notification delivery | Not implemented; alerts are returned to the authenticated caller |
| Background GPS and mobile permission UX | Not implemented |
| Multi-worker provider rate limiting | Current limiter is process-local; shared deployment policy is not verified |
| Provider terms, attribution and operational approval | Not verified for production traffic |
| Full repository CI, CodeQL and production-closure evidence | Not verified on the latest branch head |

Migration drops the prior plaintext trip table and legacy geofence state and clears old plaintext coordinates. This protects the active database schema but does not automatically purge external database snapshots, filesystem copies, or backups; those must be handled under the host's approved retention and backup controls before deployment.

## Explicit non-claims

This branch does not claim: complete worldwide coverage; exhaustive or real-time local listings; verified international funding opportunities; funding eligibility; live travel prices or bookings; automatic GPS collection; push/SMS delivery; or production readiness. Those claims require separate evidence and integrations.
