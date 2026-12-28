ALTER TABLE command_center_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE command_center_records FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS command_center_records_owner_isolation ON command_center_records;
CREATE POLICY command_center_records_owner_isolation ON command_center_records
  USING (owner_id = current_setting('app.owner_id', true))
  WITH CHECK (owner_id = current_setting('app.owner_id', true));
