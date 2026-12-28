-- Owner-isolated, durable Buddy model routing preferences.
CREATE TABLE IF NOT EXISTS buddy_model_preferences (
  owner_id TEXT PRIMARY KEY,
  preferences JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT buddy_model_preferences_owner_ck CHECK (owner_id ~ '^oauth_[a-f0-9]{48}$'),
  CONSTRAINT buddy_model_preferences_json_ck CHECK (jsonb_typeof(preferences) = 'object')
);
ALTER TABLE buddy_model_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE buddy_model_preferences FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS buddy_model_preferences_owner_isolation ON buddy_model_preferences;
CREATE POLICY buddy_model_preferences_owner_isolation ON buddy_model_preferences
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));
