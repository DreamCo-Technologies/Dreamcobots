-- Durable owner-scoped chat turns and idempotency.
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'conversations_id_owner_id_uq'
  ) THEN
    ALTER TABLE conversations
      ADD CONSTRAINT conversations_id_owner_id_uq UNIQUE (id, owner_id);
  END IF;
END $$;

CREATE TABLE IF NOT EXISTS conversation_turns (
  id SERIAL PRIMARY KEY,
  conversation_id INTEGER NOT NULL,
  owner_id TEXT NOT NULL,
  idempotency_key TEXT NOT NULL CHECK (length(idempotency_key) BETWEEN 16 AND 128),
  request_hash TEXT NOT NULL CHECK (length(request_hash) = 64),
  status TEXT NOT NULL DEFAULT 'processing'
    CHECK (status IN ('processing','completed','failed','cancelled')),
  attempt_count INTEGER NOT NULL DEFAULT 1 CHECK (attempt_count > 0),
  user_message_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
  assistant_message_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
  error_code TEXT,
  lease_expires_at TIMESTAMP,
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
  completed_at TIMESTAMP,
  CONSTRAINT conversation_turns_owner_conversation_key_uq
    UNIQUE (owner_id, conversation_id, idempotency_key),
  CONSTRAINT conversation_turns_owner_conversation_fk
    FOREIGN KEY (conversation_id, owner_id)
    REFERENCES conversations (id, owner_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS conversation_turns_owner_conversation_created_idx
  ON conversation_turns (owner_id, conversation_id, created_at DESC);
CREATE INDEX IF NOT EXISTS conversation_turns_status_lease_idx
  ON conversation_turns (status, lease_expires_at);
CREATE UNIQUE INDEX IF NOT EXISTS conversation_turns_one_processing_per_conversation_uq
  ON conversation_turns (owner_id, conversation_id) WHERE status = 'processing';

COMMENT ON TABLE conversation_turns IS
  'Durable idempotency and lifecycle record for a logical Buddy chat submission.';
COMMENT ON COLUMN conversation_turns.request_hash IS
  'SHA-256 of normalized content, bot slug, and mode; prevents key reuse with different input.';
COMMENT ON COLUMN conversation_turns.lease_expires_at IS
  'Processing lease; expired processing turns may be reclaimed without inserting another user message.';

-- Same defense-in-depth tenant isolation as conversations and messages.
ALTER TABLE conversation_turns ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversation_turns FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS conversation_turns_owner_isolation ON conversation_turns;
CREATE POLICY conversation_turns_owner_isolation ON conversation_turns
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));
