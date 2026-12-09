-- Defense-in-depth tenant isolation for Buddy conversations.
-- Legacy owner_id NULL rows are retained but remain invisible to authenticated owners.
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS conversations_owner_isolation ON conversations;
CREATE POLICY conversations_owner_isolation ON conversations
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));

-- Message ownership is inherited from the parent conversation. The parent query
-- is itself protected by conversations_owner_isolation.
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS messages_conversation_owner_isolation ON messages;
CREATE POLICY messages_conversation_owner_isolation ON messages
  USING (
    EXISTS (
      SELECT 1
      FROM conversations AS c
      WHERE c.id = messages.conversation_id
        AND c.owner_id = NULLIF(current_setting('app.owner_id', true), '')
    )
  )
  WITH CHECK (
    EXISTS (
      SELECT 1
      FROM conversations AS c
      WHERE c.id = messages.conversation_id
        AND c.owner_id = NULLIF(current_setting('app.owner_id', true), '')
    )
  );

COMMENT ON POLICY conversations_owner_isolation ON conversations IS
  'Only the verified owner set transaction-locally in app.owner_id can read or write a conversation.';
COMMENT ON POLICY messages_conversation_owner_isolation ON messages IS
  'Message access is limited to messages whose parent conversation belongs to the verified app.owner_id.';
