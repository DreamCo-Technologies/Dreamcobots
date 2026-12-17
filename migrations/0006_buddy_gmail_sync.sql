-- Durable, owner-isolated Gmail history cursors and Pub/Sub delivery leases.
-- No mailbox address, message body, subject, recipient, or attachment is stored.
CREATE TABLE IF NOT EXISTS buddy_gmail_sync_state (
  owner_id TEXT NOT NULL,
  mailbox_key CHAR(64) NOT NULL CHECK (mailbox_key ~ '^[a-f0-9]{64}$'),
  history_id TEXT,
  watch_expiration_ms BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (owner_id, mailbox_key),
  CHECK (history_id IS NULL OR history_id ~ '^[0-9]{1,32}$'),
  CHECK (watch_expiration_ms IS NULL OR watch_expiration_ms > 0)
);

CREATE TABLE IF NOT EXISTS buddy_gmail_sync_notifications (
  owner_id TEXT NOT NULL,
  mailbox_key CHAR(64) NOT NULL CHECK (mailbox_key ~ '^[a-f0-9]{64}$'),
  notification_id TEXT NOT NULL CHECK (length(notification_id) BETWEEN 1 AND 256),
  lease_token UUID,
  lease_expires_at TIMESTAMPTZ,
  processed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (owner_id, mailbox_key, notification_id)
);
CREATE INDEX IF NOT EXISTS buddy_gmail_sync_notifications_lease_idx
  ON buddy_gmail_sync_notifications (lease_expires_at)
  WHERE processed_at IS NULL;

ALTER TABLE buddy_gmail_sync_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE buddy_gmail_sync_state FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS buddy_gmail_sync_state_owner_isolation ON buddy_gmail_sync_state;
CREATE POLICY buddy_gmail_sync_state_owner_isolation ON buddy_gmail_sync_state
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));

ALTER TABLE buddy_gmail_sync_notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE buddy_gmail_sync_notifications FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS buddy_gmail_sync_notifications_owner_isolation ON buddy_gmail_sync_notifications;
CREATE POLICY buddy_gmail_sync_notifications_owner_isolation ON buddy_gmail_sync_notifications
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));
