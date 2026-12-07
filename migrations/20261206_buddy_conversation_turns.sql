-- Durable text-chat turn lifecycle and request idempotency.
-- Owner identity is always derived from the verified OAuth session in application code.
CREATE UNIQUE INDEX IF NOT EXISTS conversations_id_owner_uidx
  ON conversations (id, owner_id);

CREATE TABLE IF NOT EXISTS conversation_turns (
  id SERIAL PRIMARY KEY,
  conversation_id INTEGER NOT NULL,
  owner_id TEXT NOT NULL,
  request_id TEXT NOT NULL CHECK (length(request_id) BETWEEN 1 AND 128),
  request_hash TEXT NOT NULL CHECK (request_hash ~ '^[a-f0-9]{64}$'),
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'streaming', 'completed', 'failed', 'cancelled')),
  user_message_id INTEGER,
  assistant_message_id INTEGER,
  error_code TEXT,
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
  USING (owner_id = current_setting('app.owner_id', true))
  WITH CHECK (owner_id = current_setting('app.owner_id', true));

COMMENT ON TABLE conversation_turns IS
  'Durable state and idempotency ledger for user-initiated text chat turns. Does not store provider secrets or raw error details.';
COMMENT ON COLUMN conversation_turns.request_hash IS
  'SHA-256 of normalized request content and routing options; prevents reusing an idempotency key for a different request.';
