-- Per-thread-revision idempotency and ambiguous-outcome quarantine for Gmail triage.
-- Stores identifiers and an outcome digest only; never message content or addresses.
CREATE TABLE IF NOT EXISTS buddy_gmail_processed_threads (
  owner_id TEXT NOT NULL,
  mailbox_key CHAR(64) NOT NULL CHECK (mailbox_key ~ '^[a-f0-9]{64}$'),
  thread_id TEXT NOT NULL CHECK (length(thread_id) BETWEEN 1 AND 256),
  latest_message_id TEXT NOT NULL CHECK (length(latest_message_id) BETWEEN 1 AND 256),
  status TEXT NOT NULL CHECK (status IN ('processing','completed','unknown')),
  outcome_sha256 CHAR(64) CHECK (outcome_sha256 IS NULL OR outcome_sha256 ~ '^[a-f0-9]{64}$'),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (owner_id, mailbox_key, thread_id, latest_message_id),
  CHECK ((status = 'completed' AND outcome_sha256 IS NOT NULL)
      OR (status IN ('processing','unknown')))
);
CREATE INDEX IF NOT EXISTS buddy_gmail_processed_threads_owner_updated_idx
  ON buddy_gmail_processed_threads (owner_id, updated_at DESC);

ALTER TABLE buddy_gmail_processed_threads ENABLE ROW LEVEL SECURITY;
ALTER TABLE buddy_gmail_processed_threads FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS buddy_gmail_processed_threads_owner_isolation ON buddy_gmail_processed_threads;
CREATE POLICY buddy_gmail_processed_threads_owner_isolation ON buddy_gmail_processed_threads
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));
