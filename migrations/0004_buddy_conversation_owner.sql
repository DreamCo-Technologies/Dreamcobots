-- Conversation ownership boundary.
-- Existing ownerless conversations are intentionally left with NULL owner_id:
-- assigning historic transcripts to an arbitrary account would disclose private data.
ALTER TABLE conversations
  ADD COLUMN IF NOT EXISTS owner_id TEXT;

CREATE INDEX IF NOT EXISTS conversations_owner_created_at_idx
  ON conversations (owner_id, created_at DESC);

COMMENT ON COLUMN conversations.owner_id IS
  'Verified OAuth owner identifier. NULL is reserved for legacy ownerless rows, which are not visible through owner-scoped APIs.';
