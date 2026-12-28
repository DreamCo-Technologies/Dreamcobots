-- PostgreSQL foreign keys require a UNIQUE constraint (or primary key) on
-- the referenced columns. A standalone unique index left by an older schema
-- push is not represented as a named table constraint in the catalog.
--
-- Preserve all rows and fail closed on duplicate owner/lead pairs. If the
-- legacy table lacks the required constraint, add it before the activity FK
-- is applied by Drizzle or by the migration runner.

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

  IF NOT EXISTS (
    SELECT 1
    FROM pg_constraint
    WHERE conrelid = 'public.lead_engine_records'::regclass
      AND contype = 'u'
      AND conname IN (
        'lead_engine_records_owner_lead_uq',
        'lead_engine_records_owner_lead_uq_constraint'
      )
  ) THEN
    ALTER TABLE public.lead_engine_records
      ADD CONSTRAINT lead_engine_records_owner_lead_uq_constraint
      UNIQUE (owner_id, lead_id);
  END IF;
END
$$;
