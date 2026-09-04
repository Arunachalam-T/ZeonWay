-- =============================================================================
-- Step 1: Create All 10 Tables (without RLS policies yet)
-- Run this FIRST in Supabase SQL Editor
-- =============================================================================

-- 1. profiles
CREATE TABLE IF NOT EXISTS public.profiles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  display_name TEXT,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- 2. ev_models
CREATE TABLE IF NOT EXISTS public.ev_models (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  manufacturer TEXT NOT NULL,
  model_name TEXT NOT NULL,
  variant TEXT,
  battery_capacity_kwh NUMERIC(5,2) NOT NULL,
  usable_battery_capacity_kwh NUMERIC(5,2) NOT NULL,
  real_world_range_km INTEGER NOT NULL,
  connector_type TEXT NOT NULL,
  max_dc_charging_power_kw NUMERIC(4,1) NOT NULL,
  max_ac_charging_power_kw NUMERIC(4,1) NOT NULL,
  is_active BOOLEAN DEFAULT true,
  source TEXT NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT now(),
  -- FIX: prevent duplicate model entries on re-seed
  UNIQUE (manufacturer, model_name, variant)
);

-- 3. user_vehicles
CREATE TABLE IF NOT EXISTS public.user_vehicles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  ev_model_id UUID NOT NULL REFERENCES public.ev_models(id) ON DELETE RESTRICT,
  vehicle_name TEXT NOT NULL,
  is_default BOOLEAN DEFAULT false,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- 4. charging_stations
CREATE TABLE IF NOT EXISTS public.charging_stations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  mappls_eloc TEXT,
  name TEXT NOT NULL,
  operator_name TEXT,
  latitude NUMERIC(9,6) NOT NULL,
  longitude NUMERIC(9,6) NOT NULL,
  address TEXT,
  city TEXT,
  state TEXT,
  source TEXT NOT NULL,
  source_station_id TEXT,
  status TEXT DEFAULT 'unknown',
  last_verified_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- 5. station_connectors
CREATE TABLE IF NOT EXISTS public.station_connectors (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  station_id UUID NOT NULL REFERENCES public.charging_stations(id) ON DELETE CASCADE,
  connector_type TEXT NOT NULL,
  charging_type TEXT NOT NULL,
  power_kw NUMERIC(5,1) NOT NULL,
  connector_count INTEGER NOT NULL,
  available_count INTEGER,
  last_verified_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- 6. station_prices
CREATE TABLE IF NOT EXISTS public.station_prices (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  station_id UUID NOT NULL REFERENCES public.charging_stations(id) ON DELETE CASCADE,
  price_per_kwh NUMERIC(6,2) NOT NULL,
  currency TEXT NOT NULL DEFAULT 'INR',
  pricing_type TEXT NOT NULL,
  source TEXT NOT NULL,
  valid_from TIMESTAMPTZ NOT NULL,
  valid_until TIMESTAMPTZ,
  last_verified_at TIMESTAMPTZ,
  price_confidence TEXT
);

-- 7. user_preferences
CREATE TABLE IF NOT EXISTS public.user_preferences (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  default_optimization_mode TEXT NOT NULL DEFAULT 'balanced',
  minimum_reserve_soc NUMERIC(3,1) NOT NULL DEFAULT 15,
  preferred_connector_type TEXT,
  preferred_charging_type TEXT,
  maximum_detour_km NUMERIC(4,1) NOT NULL DEFAULT 5,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- 8. trips
CREATE TABLE IF NOT EXISTS public.trips (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  vehicle_id UUID NOT NULL REFERENCES public.user_vehicles(id) ON DELETE RESTRICT,
  origin_latitude NUMERIC(9,6) NOT NULL,
  origin_longitude NUMERIC(9,6) NOT NULL,
  destination_latitude NUMERIC(9,6) NOT NULL,
  destination_longitude NUMERIC(9,6) NOT NULL,
  initial_soc NUMERIC(3,1) NOT NULL,
  optimization_mode TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- 9. charging_plan_stops
CREATE TABLE IF NOT EXISTS public.charging_plan_stops (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  trip_id UUID REFERENCES public.trips(id) ON DELETE SET NULL,
  station_id UUID NOT NULL REFERENCES public.charging_stations(id) ON DELETE RESTRICT,
  stop_order INTEGER NOT NULL,
  arrival_soc NUMERIC(3,1) NOT NULL,
  target_soc NUMERIC(3,1) NOT NULL,
  energy_to_charge_kwh NUMERIC(5,2) NOT NULL,
  estimated_charging_time_minutes NUMERIC(5,1) NOT NULL,
  -- FIX: match recommendations.estimated_cost type (NUMERIC not TEXT)
  estimated_cost NUMERIC(6,2),
  reason_json JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- 10. recommendations
CREATE TABLE IF NOT EXISTS public.recommendations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  vehicle_id UUID NOT NULL REFERENCES public.user_vehicles(id) ON DELETE RESTRICT,
  station_id UUID NOT NULL REFERENCES public.charging_stations(id) ON DELETE RESTRICT,
  current_soc NUMERIC(3,1) NOT NULL,
  arrival_soc NUMERIC(3,1) NOT NULL,
  target_soc NUMERIC(3,1) NOT NULL,
  estimated_energy_kwh NUMERIC(5,2) NOT NULL,
  estimated_charging_time_minutes NUMERIC(5,1) NOT NULL,
  estimated_cost NUMERIC(6,2),
  optimization_mode TEXT NOT NULL,
  reason_json JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Verify all tables created
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;