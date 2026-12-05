CREATE TABLE IF NOT EXISTS command_center_records (
  id SERIAL PRIMARY KEY,
  owner_id TEXT NOT NULL,
  record_type TEXT NOT NULL,
  record_key TEXT NOT NULL,
  source TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'catalogued',
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT command_center_records_owner_type_key_uq UNIQUE (owner_id, record_type, record_key)
);
CREATE INDEX IF NOT EXISTS command_center_records_owner_updated_at_idx
  ON command_center_records (owner_id, updated_at DESC);
