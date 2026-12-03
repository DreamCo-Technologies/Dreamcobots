# Buddy Conversation Tenant Isolation

## Scope

Buddy's conversation list, detail, text/voice message creation, streaming, and deletion APIs are private to the authenticated Google or Apple OAuth subject. The API derives an opaque owner key from the verified, unexpired, signed OAuth session. It never accepts an owner identifier from request JSON or query parameters.

## Enforcement layers

1. **HTTP identity:** conversation handlers require `getAuthenticatedOAuthIdentity` through the existing `leadEngineIdentity` guard.
2. **CSRF boundary:** conversation create, delete, text-message, text-streaming, and voice POST requests require a same-origin `Origin` header.
3. **Rate limiting:** conversation handlers use the existing authenticated API rate limiter.
4. **Application queries:** every conversation storage method and the optional chat adapter takes an owner ID and sets transaction-local `app.owner_id` before querying.
5. **Database boundary:** PostgreSQL RLS is enabled and forced on both `conversations` and `messages`. Message access is authorized through its parent conversation.
6. **Cache behavior:** private conversation responses are marked `no-store`; SSE is private and non-cacheable.

## Legacy records

The migration retains pre-existing conversations and messages, but assigns conversations with no known owner to the reserved `legacy_unowned` owner. Those rows are not visible to any OAuth user. They are not deleted and are not silently assigned to the first person who signs in. Any recovery or export must use a separately reviewed, verified ownership process.

## Deployment prerequisites

- Run the SQL migration before serving the updated application. The repository's `prestart` hook invokes `npm run db:migrate`.
- The storage transaction checks the effective PostgreSQL role on every private conversation operation and fails closed if it is a superuser or has `BYPASSRLS`; PostgreSQL bypass roles evade row-level security even when policies are enabled.
- Verify `AUTH_SESSION_SECRET`, Google/Apple OAuth credentials, redirect origins, HTTPS, and cookie behavior in the deployed environment.
- Run cross-owner integration tests against the actual PostgreSQL role used by the application. Static policy tests do not prove database-role enforcement.
- Verify a second account cannot list, read, append to, stream from, or delete the first account's conversation.
- Verify an unauthenticated request receives 401 and cross-origin mutation receives 403.

## Evidence boundary

The accompanying Node tests validate the source-level contract and migration declarations. They do not claim that a production database migration has run, that a live database role is RLS-safe, or that a deployed endpoint has passed a cross-account penetration test. Those remain release gates.
