-- Owner-scoped, privacy-minimized real-estate buy-box records.
-- No natural-person contact fields are stored in this table.
CREATE TABLE IF NOT EXISTS public.real_estate_buyer_buyboxes (
  id BIGSERIAL PRIMARY KEY,
  owner_id TEXT NOT NULL,
  buyer_id TEXT NOT NULL,
  states JSONB NOT NULL,
  zip_prefixes JSONB NOT NULL DEFAULT '[]'::jsonb,
  property_types JSONB NOT NULL,
  min_purchase_price DOUBLE PRECISION NOT NULL,
  max_purchase_price DOUBLE PRECISION NOT NULL,
  max_repair_budget DOUBLE PRECISION NOT NULL,
  max_ltv_ratio DOUBLE PRECISION NOT NULL,
  cash_proof_reviewed BOOLEAN NOT NULL DEFAULT FALSE,
  proof_reference TEXT NOT NULL,
  proof_verified_at TIMESTAMPTZ NOT NULL,
  proof_expires_at TIMESTAMPTZ NOT NULL,
  terms_reviewed BOOLEAN NOT NULL DEFAULT FALSE,
  consent_to_deal_summaries BOOLEAN NOT NULL DEFAULT FALSE,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT real_estate_buyer_buyboxes_owner_buyer_uq UNIQUE (owner_id, buyer_id),
  CONSTRAINT real_estate_buyer_buyboxes_price_range CHECK (
    min_purchase_price >= 0 AND max_purchase_price >= min_purchase_price
  ),
  CONSTRAINT real_estate_buyer_buyboxes_repair_nonnegative CHECK (max_repair_budget >= 0),
  CONSTRAINT real_estate_buyer_buyboxes_ltv_range CHECK (max_ltv_ratio >= 0 AND max_ltv_ratio <= 1),
  CONSTRAINT real_estate_buyer_buyboxes_proof_window CHECK (proof_expires_at > proof_verified_at),
  CONSTRAINT real_estate_buyer_buyboxes_states_array CHECK (jsonb_typeof(states) = 'array'),
  CONSTRAINT real_estate_buyer_buyboxes_zip_array CHECK (jsonb_typeof(zip_prefixes) = 'array'),
  CONSTRAINT real_estate_buyer_buyboxes_types_array CHECK (jsonb_typeof(property_types) = 'array')
);

-- Drizzle may create the table before this SQL migration runs. Add the
-- integrity constraints separately so both fresh and pre-provisioned schemas
-- receive the same checks.
DO $migration$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'public.real_estate_buyer_buyboxes'::regclass AND conname = 'real_estate_buyer_buyboxes_price_range') THEN
    ALTER TABLE public.real_estate_buyer_buyboxes ADD CONSTRAINT real_estate_buyer_buyboxes_price_range
      CHECK (min_purchase_price >= 0 AND max_purchase_price >= min_purchase_price);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'public.real_estate_buyer_buyboxes'::regclass AND conname = 'real_estate_buyer_buyboxes_repair_nonnegative') THEN
    ALTER TABLE public.real_estate_buyer_buyboxes ADD CONSTRAINT real_estate_buyer_buyboxes_repair_nonnegative
      CHECK (max_repair_budget >= 0);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'public.real_estate_buyer_buyboxes'::regclass AND conname = 'real_estate_buyer_buyboxes_ltv_range') THEN
    ALTER TABLE public.real_estate_buyer_buyboxes ADD CONSTRAINT real_estate_buyer_buyboxes_ltv_range
      CHECK (max_ltv_ratio >= 0 AND max_ltv_ratio <= 1);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'public.real_estate_buyer_buyboxes'::regclass AND conname = 'real_estate_buyer_buyboxes_proof_window') THEN
    ALTER TABLE public.real_estate_buyer_buyboxes ADD CONSTRAINT real_estate_buyer_buyboxes_proof_window
      CHECK (proof_expires_at > proof_verified_at);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'public.real_estate_buyer_buyboxes'::regclass AND conname = 'real_estate_buyer_buyboxes_states_array') THEN
    ALTER TABLE public.real_estate_buyer_buyboxes ADD CONSTRAINT real_estate_buyer_buyboxes_states_array
      CHECK (jsonb_typeof(states) = 'array');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'public.real_estate_buyer_buyboxes'::regclass AND conname = 'real_estate_buyer_buyboxes_zip_array') THEN
    ALTER TABLE public.real_estate_buyer_buyboxes ADD CONSTRAINT real_estate_buyer_buyboxes_zip_array
      CHECK (jsonb_typeof(zip_prefixes) = 'array');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'public.real_estate_buyer_buyboxes'::regclass AND conname = 'real_estate_buyer_buyboxes_types_array') THEN
    ALTER TABLE public.real_estate_buyer_buyboxes ADD CONSTRAINT real_estate_buyer_buyboxes_types_array
      CHECK (jsonb_typeof(property_types) = 'array');
  END IF;
END
$migration$;

CREATE INDEX IF NOT EXISTS real_estate_buyer_buyboxes_owner_active_idx
  ON public.real_estate_buyer_buyboxes (owner_id, active);

ALTER TABLE public.real_estate_buyer_buyboxes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.real_estate_buyer_buyboxes FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS real_estate_buyer_buyboxes_owner_isolation
  ON public.real_estate_buyer_buyboxes;
CREATE POLICY real_estate_buyer_buyboxes_owner_isolation
  ON public.real_estate_buyer_buyboxes
  USING (owner_id = current_setting('app.owner_id', true))
  WITH CHECK (owner_id = current_setting('app.owner_id', true));
