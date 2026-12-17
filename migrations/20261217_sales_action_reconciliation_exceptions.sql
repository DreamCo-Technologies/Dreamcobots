CREATE TABLE IF NOT EXISTS sales_action_reconciliation_exceptions (
  id BIGSERIAL PRIMARY KEY,
  provider TEXT NOT NULL,
  provider_event_id TEXT NOT NULL UNIQUE,
  event_type TEXT NOT NULL,
  packet_id UUID REFERENCES sales_action_packets(id),
  opportunity_id TEXT,
  livemode BOOLEAN NOT NULL DEFAULT FALSE,
  reason TEXT NOT NULL,
  evidence JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  resolved_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS sales_action_reconciliation_exceptions_unresolved_idx
  ON sales_action_reconciliation_exceptions (livemode, created_at DESC)
  WHERE resolved_at IS NULL;
