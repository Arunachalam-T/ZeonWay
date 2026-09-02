-- =============================================================================
-- Step 4: Supabase Role Permissions
-- Run this FOURTH in Supabase SQL Editor (after Steps 1, 2, & 3)
-- =============================================================================

-- Grant USAGE on schema to anon role (required for public access)
GRANT USAGE ON SCHEMA public TO anon;
GRANT ALL ON SCHEMA public TO postgres;

-- Grant SELECT on all tables for anon role (public/frontend read)
-- Note: Tables with RLS policies will respect those policies
GRANT SELECT ON ALL TABLES IN SCHEMA public TO anon;

-- Grant ALL on all tables to service_role (bypasses RLS for backend)
-- This is typically set via Supabase Dashboard or supabase CLI
-- (Done via dashboard for simplicity, but here's the SQL alternative):
GRANT ALL ON ALL TABLES IN SCHEMA public TO service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO service_role;

-- Confirmation query
SELECT 'Permissions Granted' AS status;