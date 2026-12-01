CREATE TABLE IF NOT EXISTS sales_action_packets (
  id UUID PRIMARY KEY,
  merchant_id TEXT NOT NULL,
  action_type TEXT NOT NULL CHECK (action_type IN ('create_quote','generate_payment_link','create_invoice','record_sale','refund_request')),
  provider TEXT NOT NULL CHECK (provider IN ('stripe','square')),
  customer JSONB NOT NULL,
  line_items JSONB NOT NULL,
  currency CHAR(3) NOT NULL,
  subtotal_minor BIGINT NOT NULL CHECK (subtotal_minor >= 0),
  tax_amount_minor BIGINT NOT NULL CHECK (tax_amount_minor >= 0),
  total_amount_minor BIGINT NOT NULL CHECK (total_amount_minor >= 0),
  processor_fee_amount_minor BIGINT,
  processor_fee_basis TEXT,
  approval_digest CHAR(64) NOT NULL,
  approval_status TEXT NOT NULL DEFAULT 'pending_owner_approval',
  payment_status TEXT NOT NULL DEFAULT 'not_created',
  provider_reference TEXT,
  payment_url TEXT,
  packet JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS sales_action_packets_merchant_created_idx
  ON sales_action_packets (merchant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS sales_action_packets_status_idx
  ON sales_action_packets (approval_status, payment_status);

CREATE TABLE IF NOT EXISTS sales_action_events (
  id BIGSERIAL PRIMARY KEY,
  packet_id UUID NOT NULL REFERENCES sales_action_packets(id),
  provider TEXT NOT NULL,
  provider_event_id TEXT NOT NULL UNIQUE,
  event_type TEXT NOT NULL,
  event_status TEXT NOT NULL,
  amount_minor BIGINT,
  currency CHAR(3),
  livemode BOOLEAN NOT NULL DEFAULT FALSE,
  evidence JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS sales_action_events_packet_created_idx
  ON sales_action_events (packet_id, created_at DESC);
