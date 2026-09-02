# ZeonWay
A Electric vehicle planner

## Setup
1. Copy `.env.example` to `.env` and fill in your Mappls credentials.
2. Never commit `.env` to version control.

## Database Schema (Supabase)
All 10 tables are defined in `supabase_step1_tables.sql`, with Row Level Security policies in `supabase_step2_rls.sql`, query performance indexes in `supabase_step3_indexes.sql`, and role permissions in `supabase_step4_permissions.sql`.

## R&D Validation
See `/rnd/` for API validation scripts and `/rnd-responses/` for raw API response captures.

### Mappls API Validation Suite (Steps 1–6)
Authentication modes:
- **OAuth2 (Cloud App):** `MAPPLS_CLIENT_ID` + `MAPPLS_CLIENT_SECRET` → dynamic bearer token
- **Static Web App key:** `MAPPLS_ACCESS_TOKEN` or `MAPPLS_WEB_ACCESS_TOKEN` used directly

| Step | Description |
|------|-----------|
| **1** | Resolve Mappls access token |
| **3** | Geocode Chennai (OAuth2 bearer token) |
| **4** | Route Chennai → Bengaluru (static REST key in URL path, coordinates as lng,lat) |
| **5** | Nearby EV charging station POI (OAuth2 bearer token) |
| **6** | POI along route (multipart/form-data with encoded polyline) |

Outputs are saved to `rnd-responses/`.

## Local Development
```bash
# Install dependencies
pip install requests python-dotenv

# Run validation suite
python rnd/validate_mappls.py
```
