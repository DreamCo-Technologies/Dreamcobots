-- Owner-scoped Gmail OAuth credentials and durable, idempotent Pub/Sub inbox.
CREATE TABLE IF NOT EXISTS gmail_oauth_states (
  state_sha256 TEXT PRIMARY KEY CHECK (state_sha256 ~ '^[a-f0-9]{64}$'),
  owner_id TEXT NOT NULL CHECK (owner_id ~ '^oauth_[a-f0-9]{48}
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS gmail_oauth_states_expiry_idx ON gmail_oauth_states (expires_at);

CREATE TABLE IF NOT EXISTS gmail_connections (
  owner_id TEXT PRIMARY KEY CHECK (owner_id ~ '^oauth_[a-f0-9]{48}$'),
  gmail_email TEXT NOT NULL UNIQUE,
  refresh_token_ciphertext TEXT NOT NULL,
  refresh_token_iv TEXT NOT NULL,
  refresh_token_tag TEXT NOT NULL,
  granted_scopes TEXT[] NOT NULL,
  content_consent BOOLEAN NOT NULL DEFAULT FALSE,
  draft_consent BOOLEAN NOT NULL DEFAULT FALSE,
  labels_consent BOOLEAN NOT NULL DEFAULT FALSE,
  history_id TEXT,
  watch_expiration TIMESTAMPTZ,
  watch_lease_expires_at TIMESTAMPTZ,
  status TEXT NOT NULL CHECK (status IN ('connected','reauth_required','revoked')),
  connected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE gmail_connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmail_connections FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS gmail_connections_owner_isolation ON gmail_connections;
CREATE POLICY gmail_connections_owner_isolation ON gmail_connections
  USING (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) IN ('gmail_pubsub_ingress','gmail_worker')
  )
  WITH CHECK (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) IN ('gmail_pubsub_ingress','gmail_worker')
  );

CREATE TABLE IF NOT EXISTS gmail_pubsub_events (
  id BIGSERIAL PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES gmail_connections(owner_id) ON DELETE CASCADE,
  message_id TEXT NOT NULL UNIQUE,
  gmail_email TEXT NOT NULL,
  history_id TEXT NOT NULL CHECK (history_id ~ '^\d{1,30}$'),
  publish_time TIMESTAMPTZ,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','leased','processed','failed')),
  attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  lease_expires_at TIMESTAMPTZ,
  last_error_code TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  processed_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS gmail_connections_watch_lease_idx ON gmail_connections (status, watch_lease_expires_at, watch_expiration);

CREATE INDEX IF NOT EXISTS gmail_pubsub_events_claim_idx
  ON gmail_pubsub_events (status, lease_expires_at, created_at);
CREATE INDEX IF NOT EXISTS gmail_pubsub_events_owner_idx
  ON gmail_pubsub_events (owner_id, created_at DESC);
ALTER TABLE gmail_pubsub_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmail_pubsub_events FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS gmail_pubsub_events_owner_isolation ON gmail_pubsub_events;
CREATE POLICY gmail_pubsub_events_owner_isolation ON gmail_pubsub_events
  USING (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) IN ('gmail_pubsub_ingress','gmail_worker')
  )
  WITH CHECK (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) IN ('gmail_pubsub_ingress','gmail_worker')
  );

COMMENT ON TABLE gmail_connections IS 'Owner-scoped Gmail OAuth refresh credentials; token bytes are AES-256-GCM encrypted and never returned to clients.';
COMMENT ON TABLE gmail_pubsub_events IS 'Idempotent, durable Gmail Pub/Sub notifications; message bodies are never stored.';
),
  content_consent BOOLEAN NOT NULL DEFAULT FALSE,
  draft_consent BOOLEAN NOT NULL DEFAULT FALSE,
  labels_consent BOOLEAN NOT NULL DEFAULT FALSE,
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS gmail_oauth_states_expiry_idx ON gmail_oauth_states (expires_at);

CREATE TABLE IF NOT EXISTS gmail_connections (
  owner_id TEXT PRIMARY KEY CHECK (owner_id ~ '^oauth_[a-f0-9]{48}$'),
  gmail_email TEXT NOT NULL UNIQUE,
  refresh_token_ciphertext TEXT NOT NULL,
  refresh_token_iv TEXT NOT NULL,
  refresh_token_tag TEXT NOT NULL,
  granted_scopes TEXT[] NOT NULL,
  history_id TEXT,
  watch_expiration TIMESTAMPTZ,
  status TEXT NOT NULL CHECK (status IN ('connected','reauth_required','revoked')),
  connected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE gmail_connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmail_connections FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS gmail_connections_owner_isolation ON gmail_connections;
CREATE POLICY gmail_connections_owner_isolation ON gmail_connections
  USING (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) IN ('gmail_pubsub_ingress','gmail_worker')
  )
  WITH CHECK (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) IN ('gmail_pubsub_ingress','gmail_worker')
  );

CREATE TABLE IF NOT EXISTS gmail_pubsub_events (
  id BIGSERIAL PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES gmail_connections(owner_id) ON DELETE CASCADE,
  message_id TEXT NOT NULL UNIQUE,
  gmail_email TEXT NOT NULL,
  history_id TEXT NOT NULL CHECK (history_id ~ '^\d{1,30}$'),
  publish_time TIMESTAMPTZ,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','leased','processed','failed')),
  attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  lease_expires_at TIMESTAMPTZ,
  last_error_code TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  processed_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS gmail_pubsub_events_claim_idx
  ON gmail_pubsub_events (status, lease_expires_at, created_at);
CREATE INDEX IF NOT EXISTS gmail_pubsub_events_owner_idx
  ON gmail_pubsub_events (owner_id, created_at DESC);
ALTER TABLE gmail_pubsub_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmail_pubsub_events FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS gmail_pubsub_events_owner_isolation ON gmail_pubsub_events;
CREATE POLICY gmail_pubsub_events_owner_isolation ON gmail_pubsub_events
  USING (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) IN ('gmail_pubsub_ingress','gmail_worker')
  )
  WITH CHECK (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) IN ('gmail_pubsub_ingress','gmail_worker')
  );

COMMENT ON TABLE gmail_connections IS 'Owner-scoped Gmail OAuth refresh credentials; token bytes are AES-256-GCM encrypted and never returned to clients.';
COMMENT ON TABLE gmail_pubsub_events IS 'Idempotent, durable Gmail Pub/Sub notifications; message bodies are never stored.';
