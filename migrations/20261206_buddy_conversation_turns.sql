-- Durable owner-scoped turn lifecycle and idempotency ledger for Buddy text chat.
-- The composite owner foreign key and RLS policy preserve the existing conversation boundary.
CREATE UNIQUE INDEX IF NOT EXISTS conversations_id_owner_uidx
  ON conversations (id, owner_id);

CREATE TABLE IF NOT EXISTS conversation_turns (
  id SERIAL PRIMARY KEY,
  conversation_id INTEGER NOT NULL,
  owner_id TEXT NOT NULL CHECK (owner_id ~ '^oauth_[a-f0-9]{48}$'),
  request_id TEXT NOT NULL CHECK (length(request_id) BETWEEN 1 AND 128),
  request_hash TEXT NOT NULL CHECK (request_hash ~ '^[a-f0-9]{64}$'),
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'streaming', 'completed', 'failed', 'cancelled')),
  user_message_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
  assistant_message_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
  error_code TEXT CHECK (error_code IS NULL OR error_code ~ '^[a-z0-9_]{1,64}$'),
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_at TIMESTAMP,
  CONSTRAINT conversation_turns_owner_conversation_request_uidx
    UNIQUE (owner_id, conversation_id, request_id),
  CONSTRAINT conversation_turns_owner_conversation_fk
    FOREIGN KEY (conversation_id, owner_id)
    REFERENCES conversations (id, owner_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS conversation_turns_owner_status_created_idx
  ON conversation_turns (owner_id, status, created_at DESC);

ALTER TABLE conversation_turns ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversation_turns FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS conversation_turns_owner_isolation ON conversation_turns;
CREATE POLICY conversation_turns_owner_isolation ON conversation_turns
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));

COMMENT ON TABLE conversation_turns IS
  'Durable state and idempotency ledger for owner-scoped text-chat turns. It stores bounded error codes, not raw provider errors or secrets.';
