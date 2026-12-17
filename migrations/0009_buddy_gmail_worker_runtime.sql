-- Extend the canonical Gmail sync ledger for a supervised worker.
-- Existing OAuth, mailbox identity, sync cursors, and processing idempotency remain canonical.
ALTER TABLE buddy_gmail_sync_notifications
  ADD COLUMN IF NOT EXISTS attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  ADD COLUMN IF NOT EXISTS failed_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS last_error_code TEXT;

ALTER TABLE buddy_gmail_sync_state
  ADD COLUMN IF NOT EXISTS watch_lease_token UUID,
  ADD COLUMN IF NOT EXISTS watch_lease_expires_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS buddy_gmail_sync_state_watch_lease_idx
  ON buddy_gmail_sync_state (watch_lease_expires_at, watch_expiration_ms);

CREATE INDEX IF NOT EXISTS buddy_gmail_sync_notifications_retry_idx
  ON buddy_gmail_sync_notifications (created_at, lease_expires_at)
  WHERE processed_at IS NULL AND failed_at IS NULL;

-- Only the server-side worker service may claim cross-owner queue/watch work.
DROP POLICY IF EXISTS buddy_gmail_sync_state_owner_isolation ON buddy_gmail_sync_state;
CREATE POLICY buddy_gmail_sync_state_owner_isolation ON buddy_gmail_sync_state
  USING (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) = 'gmail_worker'
  )
  WITH CHECK (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) = 'gmail_worker'
  );

DROP POLICY IF EXISTS buddy_gmail_sync_notifications_owner_isolation ON buddy_gmail_sync_notifications;
CREATE POLICY buddy_gmail_sync_notifications_owner_isolation ON buddy_gmail_sync_notifications
  USING (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) = 'gmail_worker'
  )
  WITH CHECK (
    owner_id = NULLIF(current_setting('app.owner_id', true), '')
    OR current_setting('app.gmail_service_role', true) = 'gmail_worker'
  );

-- User-visible derived triage data is encrypted independently from OAuth credentials.
-- Raw message bodies, attachments, and full headers are never stored.
CREATE TABLE IF NOT EXISTS buddy_gmail_triage_results (
  id BIGSERIAL PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES buddy_gmail_connections(owner_id) ON DELETE CASCADE,
  mailbox_key CHAR(64) NOT NULL CHECK (mailbox_key ~ '^[a-f0-9]{64}
  latest_message_id TEXT NOT NULL CHECK (length(latest_message_id) BETWEEN 1 AND 256),
  intent TEXT NOT NULL CHECK (intent IN ('Action-Required','Scheduling','Invoices-Receipts','Leads','Waiting-On','Newsletter','Personal','Spam-Risk','Needs-Review')),
  payload_ciphertext TEXT NOT NULL,
  payload_iv TEXT NOT NULL,
  payload_tag TEXT NOT NULL,
  confidence DOUBLE PRECISION NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
  audit_sha256 CHAR(64) NOT NULL CHECK (audit_sha256 ~ '^[a-f0-9]{64}$'),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (owner_id, mailbox_key, thread_id, latest_message_id)
);

CREATE INDEX IF NOT EXISTS buddy_gmail_triage_results_owner_created_idx
  ON buddy_gmail_triage_results (owner_id, mailbox_key, created_at DESC);

ALTER TABLE buddy_gmail_triage_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE buddy_gmail_triage_results FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS buddy_gmail_triage_results_owner_isolation ON buddy_gmail_triage_results;
CREATE POLICY buddy_gmail_triage_results_owner_isolation ON buddy_gmail_triage_results
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));

COMMENT ON TABLE buddy_gmail_triage_results IS 'Owner-scoped AES-256-GCM encrypted Gmail summaries/action items; raw messages and attachments are never stored.';
),
  thread_id TEXT NOT NULL CHECK (length(thread_id) BETWEEN 1 AND 256),
  latest_message_id TEXT NOT NULL CHECK (length(latest_message_id) BETWEEN 1 AND 256),
  intent TEXT NOT NULL CHECK (intent IN ('Action-Required','Scheduling','Invoices-Receipts','Leads','Waiting-On','Newsletter','Personal','Spam-Risk','Needs-Review')),
  payload_ciphertext TEXT NOT NULL,
  payload_iv TEXT NOT NULL,
  payload_tag TEXT NOT NULL,
  confidence DOUBLE PRECISION NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
  audit_sha256 CHAR(64) NOT NULL CHECK (audit_sha256 ~ '^[a-f0-9]{64}$'),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (owner_id, mailbox_key, thread_id, latest_message_id),
  FOREIGN KEY (owner_id, mailbox_key)
    REFERENCES buddy_gmail_connections(owner_id, mailbox_key) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS buddy_gmail_triage_results_owner_created_idx
  ON buddy_gmail_triage_results (owner_id, mailbox_key, created_at DESC);

ALTER TABLE buddy_gmail_triage_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE buddy_gmail_triage_results FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS buddy_gmail_triage_results_owner_isolation ON buddy_gmail_triage_results;
CREATE POLICY buddy_gmail_triage_results_owner_isolation ON buddy_gmail_triage_results
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));

COMMENT ON TABLE buddy_gmail_triage_results IS 'Owner-scoped AES-256-GCM encrypted Gmail summaries/action items; raw messages and attachments are never stored.';
