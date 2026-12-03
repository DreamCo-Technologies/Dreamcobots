-- Buddy private conversation isolation.
-- Legacy conversations are retained but deliberately assigned to an inaccessible
-- sentinel owner: there is no safe way to infer their rightful OAuth account.
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS owner_id TEXT;
UPDATE conversations SET owner_id = 'legacy_unowned' WHERE owner_id IS NULL;
ALTER TABLE conversations ALTER COLUMN owner_id SET NOT NULL;

CREATE INDEX IF NOT EXISTS conversations_owner_created_idx
  ON conversations (owner_id, created_at DESC);

-- A conversation is visible only inside a transaction whose verified OAuth
-- owner was placed in the transaction-local app.owner_id setting.
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS conversations_owner_isolation ON conversations;
CREATE POLICY conversations_owner_isolation ON conversations
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));

-- Messages inherit ownership from their parent conversation. The parent lookup
-- is itself subject to conversations_owner_isolation.
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS messages_conversation_owner_isolation ON messages;
CREATE POLICY messages_conversation_owner_isolation ON messages
  USING (
    EXISTS (
      SELECT 1 FROM conversations AS c
      WHERE c.id = messages.conversation_id
        AND c.owner_id = NULLIF(current_setting('app.owner_id', true), '')
    )
  )
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM conversations AS c
      WHERE c.id = messages.conversation_id
        AND c.owner_id = NULLIF(current_setting('app.owner_id', true), '')
    )
  );
