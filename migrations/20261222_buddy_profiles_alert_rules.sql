-- Runtime schema parity for the Buddy platform-profile and alert-rule stores.
-- These are shared platform configuration tables, not user-owned conversation data.
CREATE TABLE IF NOT EXISTS bot_profiles (
  id SERIAL PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL,
  system_prompt TEXT NOT NULL,
  traits JSONB NOT NULL DEFAULT '{}'::jsonb,
  is_default BOOLEAN NOT NULL DEFAULT FALSE,
  division TEXT NOT NULL DEFAULT 'CommandCore',
  category TEXT NOT NULL DEFAULT 'general',
  tier TEXT NOT NULL DEFAULT 'free',
  description TEXT NOT NULL DEFAULT '',
  capabilities JSONB NOT NULL DEFAULT '[]'::jsonb,
  revenue_model TEXT NOT NULL DEFAULT '',
  target_users TEXT NOT NULL DEFAULT '',
  bot_status TEXT NOT NULL DEFAULT 'active',
  price_range TEXT NOT NULL DEFAULT '',
  autonomy_level TEXT NOT NULL DEFAULT 'guided',
  operational_mode TEXT NOT NULL DEFAULT 'sandbox'
);

CREATE INDEX IF NOT EXISTS bot_profiles_division_status_idx
  ON bot_profiles (division, bot_status);

CREATE TABLE IF NOT EXISTS alert_rules (
  id SERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  "trigger" TEXT NOT NULL,
  "action" TEXT NOT NULL,
  threshold INTEGER NOT NULL DEFAULT 5,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS alert_rules_enabled_idx
  ON alert_rules (enabled);
