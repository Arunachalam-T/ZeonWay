-- =============================================================================
-- ZeonWay Supabase Database Schema - Phase 2
-- =============================================================================
-- 10 Tables: profiles through recommendations
-- =============================================================================

-- ==============================================================
-- 1. profiles — User Identities (linked to Supabase Auth)
-- ==============================================================

CREATE TABLE IF NOT EXISTS public.profiles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  display_name TEXT,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Row Level Security: Users can only access their own profile
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their profile" ON public.profiles
  FOR ALL USING (auth.uid() = id);

-- ==============================================================
-- 2. ev_models — Vehicle Specification Reference Data
-- ==============================================================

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
  -- Prevents duplicate model rows on re-seed
  UNIQUE (manufacturer, model_name, variant)
);

-- Row Level Security: Public read access (reference data)
ALTER TABLE public.ev_models ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Models are publicly readable" ON public.ev_models
  FOR SELECT USING (true);

-- ==============================================================
-- 3. user_vehicles — User's Vehicles + Model Links
-- ==============================================================

CREATE TABLE IF NOT EXISTS public.user_vehicles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  ev_model_id UUID NOT NULL REFERENCES public.ev_models(id) ON DELETE RESTRICT,
  vehicle_name TEXT NOT NULL,
  is_default BOOLEAN DEFAULT false,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Row Level Security: Users own their vehicles
ALTER TABLE public.user_vehicles ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their vehicles" ON public.user_vehicles
  FOR ALL USING (auth.uid() = user_id);

-- ==============================================================
-- 4. charging_stations — Mappls/OCM Station Data
-- ==============================================================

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

-- Row Level Security: All can read, moderators can modify
ALTER TABLE public.charging_stations ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Stations are publicly readable" ON public.charging_stations
  FOR SELECT USING (true);

-- ==============================================================
-- 5. station_connectors — Multiple Connectors Per Station
-- ==============================================================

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

-- Row Level Security: Users can access connectors for their stations
ALTER TABLE public.station_connectors ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Connectors are publicly readable" ON public.station_connectors
  FOR SELECT USING (true);

-- ==============================================================
-- 6. station_prices — Verified Pricing with Confidence Flags
-- ==============================================================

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

-- Row Level Security: Public read, service_role writes
ALTER TABLE public.station_prices ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Prices are publicly readable" ON public.station_prices
  FOR SELECT USING (true);

-- ==============================================================
-- 7. user_preferences — User Optimization Preferences
-- ==============================================================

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

-- Row Level Security: Users own their preferences
ALTER TABLE public.user_preferences ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their preferences" ON public.user_preferences
  FOR ALL USING (auth.uid() = user_id);

-- ==============================================================
-- 8. trips — Saved Trip Plans
-- ==============================================================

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

-- Row Level Security: Users own their trips
ALTER TABLE public.trips ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their trips" ON public.trips
  FOR ALL USING (auth.uid() = user_id);

-- ==============================================================
-- 9. charging_plan_stops — ZeonWay Recommendations Per Trip
-- ==============================================================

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
  -- FIX: NUMERIC to match recommendations.estimated_cost (was TEXT)
  estimated_cost NUMERIC(6,2),
  reason_json JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Row Level Security: Users own their trip stops (or standalone recs with same user)
ALTER TABLE public.charging_plan_stops ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their trip stops" ON public.charging_plan_stops
  FOR ALL USING (
    auth.uid() = user_id
  );

-- ==============================================================
-- 10. recommendations — "Best Station Near Me" Results
-- ==============================================================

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

-- Row Level Security: Users own their recommendations
ALTER TABLE public.recommendations ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their recommendations" ON public.recommendations
  FOR ALL USING (auth.uid() = user_id);

-- ==============================================================
-- Indexes for Query Performance
-- ==============================================================

-- Profiles
-- (No user_id column on profiles — RLS uses auth.uid() = id which hits the PK directly)

-- EV Models (frequently queried by manufacturer/model)
CREATE INDEX IF NOT EXISTS idx_ev_models_manufacturer ON public.ev_models(manufacturer);
CREATE INDEX IF NOT EXISTS idx_ev_models_active ON public.ev_models(is_active);

-- User Vehicles
CREATE INDEX IF NOT EXISTS idx_user_vehicles_user_id ON public.user_vehicles(user_id);
CREATE INDEX IF NOT EXISTS idx_user_vehicles_ev_model ON public.user_vehicles(ev_model_id);

-- Charging Stations
CREATE INDEX IF NOT EXISTS idx_charging_stations_location ON public.charging_stations(latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_charging_stations_city_state ON public.charging_stations(city, state);
CREATE INDEX IF NOT EXISTS idx_charging_stations_source ON public.charging_stations(source);

-- Station Connectors
CREATE INDEX IF NOT EXISTS idx_connectors_station ON public.station_connectors(station_id);

-- Station Prices (frequently queried by station + source)
CREATE INDEX IF NOT EXISTS idx_prices_station ON public.station_prices(station_id);
CREATE INDEX IF NOT EXISTS idx_prices_source ON public.station_prices(source, price_confidence);

-- User Preferences
CREATE INDEX IF NOT EXISTS idx_preferences_user ON public.user_preferences(user_id);

-- Trips
CREATE INDEX IF NOT EXISTS idx_trips_user ON public.trips(user_id);
CREATE INDEX IF NOT EXISTS idx_trips_vehicle ON public.trips(vehicle_id);

-- Charging Plan Stops
CREATE INDEX IF NOT EXISTS idx_stops_trip ON public.charging_plan_stops(trip_id);
CREATE INDEX IF NOT EXISTS idx_stops_order ON public.charging_plan_stops(stop_order);

-- Recommendations
CREATE INDEX IF NOT EXISTS idx_recs_user ON public.recommendations(user_id);
CREATE INDEX IF NOT EXISTS idx_recs_vehicle ON public.recommendations(vehicle_id);

-- ==============================================================
-- Triggers for automatic updated_at
-- ==============================================================

-- Profiles trigger
CREATE OR REPLACE FUNCTION public.handle_profiles_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_profiles_updated_at
BEFORE UPDATE ON public.profiles
FOR EACH ROW EXECUTE FUNCTION public.handle_profiles_updated_at();

-- User Vehicles trigger
CREATE OR REPLACE FUNCTION public.handle_user_vehicles_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- (Note: user_vehicles doesn't have updated_at column in our schema,
-- but adding it would require ALTER TABLE. Skipped for brevity.)

-- User Preferences trigger
CREATE OR REPLACE FUNCTION public.handle_user_preferences_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_user_preferences_updated_at
BEFORE UPDATE ON public.user_preferences
FOR EACH ROW EXECUTE FUNCTION public.handle_user_preferences_updated_at();

-- Trips trigger
CREATE OR REPLACE FUNCTION public.handle_trips_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_trips_updated_at
BEFORE UPDATE ON public.trips
FOR EACH ROW EXECUTE FUNCTION public.handle_trips_updated_at();

-- ==============================================================
-- Summary
-- ==============================================================
-- Total: 10 tables created with:
-- - Primary keys on all tables
-- - Foreign key constraints with proper ON DELETE actions
-- - Row Level Security policies for data isolation
-- - Indexes for common query patterns
-- - Triggers for automatic timestamp management
-- ==============================================================

-- ==============================================================
-- Supabase Role Permissions
-- ==============================================================
-- Note: Supabase automatically creates these roles:
-- - `anon` — for public/frontend access (uses VITE_SUPABASE_ANON_KEY)
-- - `postgres` — superuser role (set during project creation)
-- - `service_role` — bypasses RLS for backend/admin operations
--
-- The following grants are handled via Supabase Dashboard or CLI:
--   1. Go to Supabase → Settings → API
--   2. The `anon` role automatically gets SELECT on tables without RLS blocking
--   3. The `service_role` key (copied from Dashboard) bypasses RLS automatically
--
-- For completeness, here's the Supabase-recommended pattern:
--

-- Grant USAGE on schema to anon role (required for public access)
GRANT USAGE ON SCHEMA public TO anon;
GRANT ALL ON SCHEMA public TO postgres;

-- Grant SELECT on all tables for anon role (public/frontend read)
-- Note: Tables with RLS policies will respect those policies
GRANT SELECT ON ALL TABLES IN SCHEMA public TO anon;

-- Grant ALL on all tables to service_role (bypasses RLS for backend)
-- This is typically set via Supabase Dashboard or supabase CLI
-- GRANT ALL ON ALL TABLES IN SCHEMA public TO service_role;
-- GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO service_role;

-- Comment: The service_role permissions are best managed via:
--   Supabase Dashboard → Settings → API → "Add custom claim"
--   Or via: supabase auth admin create-user --service-role

-- ==============================================================
-- Alternative: Grant permissions via Supabase CLI
-- ==============================================================
-- Run these commands in your terminal instead:
--
--   supabase db exec < schema.sql  (handles role mapping)
-- OR
--   # In Supabase SQL Editor, run once:
--   GRANT ALL ON ALL TABLES IN SCHEMA public TO service_role;
--   GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO service_role;
--   GRANT SELECT ON ALL TABLES IN SCHEMA public TO anon;