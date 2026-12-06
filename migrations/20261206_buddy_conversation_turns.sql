-- Durable text-chat turn lifecycle and request idempotency.
-- Owner identity is always derived from the verified OAuth session in application code.
CREATE TABLE IF NOT EXISTS conversation_turns (
  id SERIAL PRIMARY KEY,
  conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  owner_id TEXT NOT NULL,
  request_id TEXT NOT NULL CHECK (length(request_id) BETWEEN 1 AND 128),
  request_hash TEXT NOT NULL CHECK (request_hash ~ '^[a-f0-9]{64}$'),
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'streaming', 'completed', 'failed', 'cancelled')),
  user_message_id INTEGER,
  assistant_message_id INTEGER,
  error_code TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_at TIMESTAMPTZ,
  CONSTRAINT conversation_turns_owner_conversation_request_uidx
    UNIQUE (owner_id, conversation_id, request_id)
);

CREATE INDEX IF NOT EXISTS conversation_turns_owner_status_created_idx
  ON conversation_turns (owner_id, status, created_at DESC);

COMMENT ON TABLE conversation_turns IS
  'Durable state and idempotency ledger for user-initiated text chat turns. Does not store provider secrets or raw error details.';
COMMENT ON COLUMN conversation_turns.request_hash IS
  'SHA-256 of normalized request content and routing options; prevents reusing an idempotency key for a different request.';
