-- =============================================================================
-- Step 2: Row Level Security Policies
-- Run this SECOND in Supabase SQL Editor (after Step 1 tables are created)
-- =============================================================================

-- ==== profiles ====
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their profile" ON public.profiles
  FOR ALL USING (auth.uid() = id);

-- ==== ev_models ====
ALTER TABLE public.ev_models ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Models are publicly readable" ON public.ev_models
  FOR SELECT USING (true);

-- ==== user_vehicles ====
ALTER TABLE public.user_vehicles ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their vehicles" ON public.user_vehicles
  FOR ALL USING (auth.uid() = user_id);

-- ==== charging_stations ====
ALTER TABLE public.charging_stations ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Stations are publicly readable" ON public.charging_stations
  FOR SELECT USING (true);

-- ==== station_connectors ====
ALTER TABLE public.station_connectors ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Connectors are publicly readable" ON public.station_connectors
  FOR SELECT USING (true);

-- ==== station_prices ====
ALTER TABLE public.station_prices ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Prices are publicly readable" ON public.station_prices
  FOR SELECT USING (true);

-- ==== user_preferences ====
ALTER TABLE public.user_preferences ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their preferences" ON public.user_preferences
  FOR ALL USING (auth.uid() = user_id);

-- ==== trips ====
ALTER TABLE public.trips ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their trips" ON public.trips
  FOR ALL USING (auth.uid() = user_id);

-- ==== charging_plan_stops ====
ALTER TABLE public.charging_plan_stops ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their trip stops" ON public.charging_plan_stops
  FOR ALL USING (auth.uid() = user_id);

-- ==== recommendations ====
ALTER TABLE public.recommendations ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users own their recommendations" ON public.recommendations
  FOR ALL USING (auth.uid() = user_id);

-- Confirmation query
SELECT 'RLS Policies Applied' AS status;