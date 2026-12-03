-- Conversation ownership is mandatory. Historical ownerless rows are quarantined
-- instead of being assigned to an arbitrary signed-in account.
ALTER TABLE conversations
  ADD COLUMN IF NOT EXISTS owner_id TEXT;

UPDATE conversations
SET owner_id = 'legacy_quarantine'
WHERE owner_id IS NULL;

ALTER TABLE conversations
  ALTER COLUMN owner_id SET NOT NULL;

CREATE INDEX IF NOT EXISTS conversations_owner_created_idx
  ON conversations (owner_id, created_at DESC);
