-- Separate, owner-authorized Gmail productivity connection.
-- The raw mailbox address and OAuth refresh token are never stored in plaintext.
CREATE TABLE IF NOT EXISTS buddy_gmail_connections (
  owner_id TEXT PRIMARY KEY,
  mailbox_key CHAR(64) NOT NULL UNIQUE CHECK (mailbox_key ~ '^[a-f0-9]{64}$'),
  refresh_token_ciphertext TEXT NOT NULL,
  refresh_token_iv TEXT NOT NULL,
  refresh_token_tag TEXT NOT NULL,
  scopes TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  connected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  revoked_at TIMESTAMPTZ,
  CHECK (length(refresh_token_ciphertext) > 0),
  CHECK (length(refresh_token_iv) > 0),
  CHECK (length(refresh_token_tag) > 0)
);

ALTER TABLE buddy_gmail_connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE buddy_gmail_connections FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS buddy_gmail_connections_owner_isolation ON buddy_gmail_connections;
CREATE POLICY buddy_gmail_connections_owner_isolation ON buddy_gmail_connections
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));
