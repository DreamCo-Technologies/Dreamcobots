-- Repair owner-scoped uniqueness guarantees on databases that predate the
-- corresponding constraints. The base migrations use CREATE TABLE IF NOT EXISTS,
-- which does not retrofit constraints onto an already-existing legacy table.
--
-- Fail closed if legacy data contains duplicates; do not silently delete or merge
-- customer records during a schema migration.

DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM lead_engine_records
    GROUP BY owner_id, lead_id
    HAVING COUNT(*) > 1
  ) THEN
    RAISE EXCEPTION
      'Cannot enforce lead_engine_records owner/lead uniqueness: duplicate (owner_id, lead_id) rows exist';
  END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS lead_engine_records_owner_lead_uq_idx
  ON lead_engine_records (owner_id, lead_id);

DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM command_center_records
    GROUP BY owner_id, record_type, record_key
    HAVING COUNT(*) > 1
  ) THEN
    RAISE EXCEPTION
      'Cannot enforce command_center_records owner/type/key uniqueness: duplicate rows exist';
  END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS command_center_records_owner_type_key_uq_idx
  ON command_center_records (owner_id, record_type, record_key);
