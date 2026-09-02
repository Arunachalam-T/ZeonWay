-- =============================================================================
-- Step 3: Create Indexes for Query Performance
-- Run this THIRD in Supabase SQL Editor (after Steps 1 & 2 are created)
-- =============================================================================

-- Profiles: No user_id column — uses id as primary key with RLS via auth.uid() = id
-- (Index on id is covered by primary key; skipping user_id index)
-- NOTE: Removed idx_profiles_user_id since profiles table has no user_id column.
-- RLS on profiles uses: auth.uid() = id (not user_id)

-- EV Models indexes
CREATE INDEX IF NOT EXISTS idx_ev_models_manufacturer ON public.ev_models(manufacturer);
CREATE INDEX IF NOT EXISTS idx_ev_models_active ON public.ev_models(is_active);

-- User Vehicles indexes
CREATE INDEX IF NOT EXISTS idx_user_vehicles_user_id ON public.user_vehicles(user_id);
CREATE INDEX IF NOT EXISTS idx_user_vehicles_ev_model ON public.user_vehicles(ev_model_id);

-- Charging Stations indexes
CREATE INDEX IF NOT EXISTS idx_charging_stations_location ON public.charging_stations(latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_charging_stations_city_state ON public.charging_stations(city, state);
CREATE INDEX IF NOT EXISTS idx_charging_stations_source ON public.charging_stations(source);

-- Station Connectors indexes
CREATE INDEX IF NOT EXISTS idx_connectors_station ON public.station_connectors(station_id);

-- Station Prices indexes
CREATE INDEX IF NOT EXISTS idx_prices_station ON public.station_prices(station_id);
CREATE INDEX IF NOT EXISTS idx_prices_source ON public.station_prices(source, price_confidence);

-- User Preferences indexes
CREATE INDEX IF NOT EXISTS idx_preferences_user ON public.user_preferences(user_id);

-- Trips indexes
CREATE INDEX IF NOT EXISTS idx_trips_user ON public.trips(user_id);
CREATE INDEX IF NOT EXISTS idx_trips_vehicle ON public.trips(vehicle_id);

-- Charging Plan Stops indexes
CREATE INDEX IF NOT EXISTS idx_stops_trip ON public.charging_plan_stops(trip_id);
CREATE INDEX IF NOT EXISTS idx_stops_order ON public.charging_plan_stops(stop_order);

-- Recommendations indexes
CREATE INDEX IF NOT EXISTS idx_recs_user ON public.recommendations(user_id);
CREATE INDEX IF NOT EXISTS idx_recs_vehicle ON public.recommendations(vehicle_id);

-- Confirmation query
SELECT 'Indexes Created' AS status;