# ZeonWay

[Vercel hosting and CI/CD setup](docs/VERCEL.md) covers the Vercel migration, Supabase shared sessions and release controls. The [Render hosting guide](docs/HOSTING.md) documents the existing service and rollback.

Estimate where and how long to charge an EV on a single corridor. A Next.js 16 / React 19 TypeScript client calls a Python FastAPI backend. The offline demo needs no keys. All road and charging estimates require independent verification before travel.

## Sign in and security

Live and mappls modes use Supabase email authentication. Configure SUPABASE_URL and SUPABASE_ANON_KEY in the root or backend_python .env. In the Supabase Auth URL configuration, allow http://127.0.0.1:3001 and set the appropriate frontend Site URL. Open [Create account](http://127.0.0.1:3001/signup), confirm the email, then [sign in](http://127.0.0.1:3001/login). Use the upper-right account menu to sign out. The credential-free offline demo skips sign-in.

See [security controls, API contract and deployment checklist](docs/SECURITY.md). To test account screens locally with mocked responses, run python backend_python/account_smoke.py from the root with live-mode servers and Chromium installed.

## Interactive Mappls planner

Use ZEONWAY_MODE=mappls in backend_python/.env to combine real Mappls directions with a synthetic EV and synthetic chargers. Without configuration a fresh checkout starts offline. The live mode uses the existing Supabase catalog instead. Map and search requests use provider quota.

1. Configure MAPPLS_REST_KEY, MAPPLS_CLIENT_ID and MAPPLS_CLIENT_SECRET in backend_python/.env. In mappls or live mode the original root .env also works, including the legacy MAPPLS_ACCESS_TOKEN alias for routing.
2. Set NEXT_PUBLIC_MAPPLS_WEB_ACCESS_TOKEN in frontend/.env.local to a domain-restricted **public web SDK key**. Rebuild the frontend. If WebGL or the SDK is unavailable, the planner uses Mappls still imagery with drag, zoom and point selection.
3. Start both servers below. Open http://127.0.0.1:3001. Type at least three characters and select a suggestion in each field, or use Set start and Set destination to drop pins. After setting the start the next click sets the destination. The arrow button swaps them.
4. Choose an EV, charge and reserve. Select Optimize Route. The blue line follows the Mappls driving route. Numbered markers correspond to the charging list. Mappls mode simulates stops along the road. Live mode requests Mappls directions via chosen charging stops and recalculates energy from the returned legs.

```mermaid
flowchart LR
  UI[Next.js planner] --> API[FastAPI]
  API --> Demo[Synthetic fixtures]
  API --> DB[Supabase public catalog]
  API --> Maps[Mappls routing and discovery]
  API --> Solver[Continuous charging solver]
  UI -. optional .-> SDK[Mappls browser SDK]
```

## Open Charge Map stations

For live mode set OCM_API_KEY in the root .env or backend_python/.env, run python backend_python/ocm.py from the repository root, then restart Uvicorn. The CLI makes one bounded [OCM request](https://www.openchargemap.org/develop/api) and writes an ignored local backend_python/ocm_catalog.json. The API reads it on startup alongside public Supabase rows. No database writes or automated refresh. Use the CLI sparingly. GET /api/v1/stations/nearby also includes nearby OCM stations. GET /health reports the loaded catalog country, date and count.

The 16 December 2026 national snapshot uses countrycode=IN without a city or radius. Of 2,025 openly licensed listings, 1,416 stations passed the location, access, status, supported connector and power checks. 743 allow public access without a listed membership requirement and 673 require membership. The planner tries unrestricted public sites first. Check access before travelling. This snapshot covers India unevenly and does not guarantee a charger on every highway. A capped or empty response leaves the previous snapshot in place.

Adapted from [Open Charge Map](https://openchargemap.org), Open Charge Map Contributors [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and Salzer Electronics Limited, ChargeX, EVee Buddy and FLASH HUB [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Live availability, road access and prices are unverified.

The live planner also reads backend_python/operator_stations.json independently of the OCM refresh. This supplements the Guntur highway gap with the [Statiq Aavas Hotels & Resort listing](https://www.statiq.in/Statiq-Aavas-Hotels-%26-Resort-Station-ev-charging-station-id-10027) in Ongole. The health count covers OCM only. Operator listings need manual rechecks and do not guarantee availability.

Try Chennai to Bengaluru with Tata Tiago EV Long Range, 80% initial and 15% reserve. The tested route used three listed stations. Results depend on the current route and snapshot.

## Local demo

Use Python 3.11+ and Node 24 with npm. Run from a fully downloaded checkout. On Windows use npm.cmd if PowerShell blocks npm.ps1. Start in the repository root.

PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
cd backend_python
python -m pip install -r requirements.txt
python -m pytest -q
python -m uvicorn main:app --host 127.0.0.1 --port 3000 --no-access-log --no-proxy-headers
```

POSIX shell

```sh
python3 -m venv .venv
. .venv/bin/activate
cd backend_python
python -m pip install -r requirements.txt
python -m pytest -q
python -m uvicorn main:app --host 127.0.0.1 --port 3000 --no-access-log --no-proxy-headers
```

Second terminal from the root in either shell

```sh
cd frontend
npm ci
npm run build
npm run start -- -H 127.0.0.1 -p 3001
```

For a credential-free demo set ZEONWAY_MODE=offline and restart the API. Open http://127.0.0.1:3001 and check the offline label. Keep the Demo EV, Chennai, Bengaluru and 80% / 15%, then choose Optimize Route. Set initial to 10% to see an infeasible result. Restore 80% and use destination 13.1,80.26 for a direct trip. Offline distance is 1.2 times great-circle distance at an assumed 60 km/h. Synthetic DC sites are 90 km apart.

From backend_python with the virtual environment active, run python benchmark.py to regenerate [measurements](docs/BENCHMARKS.md). Optional browser check with both servers running uses python -m pip install playwright, python -m playwright install chromium, then python browser_smoke.py. The pre-existing frontend has no npm test script.

## HTTP example

GET /health reports mode. GET /api/v1/vehicles/grouped supplies IDs. Use http://127.0.0.1:3000/docs to POST this offline body to /api/v1/trips/plan.

```json
{
  "evModelId": "00000000-0000-4000-8000-000000000001",
  "initialSocPct": 80, "reserveSocPct": 15,
  "originLat": 13.08, "originLng": 80.27,
  "destinationLat": 12.97, "destinationLng": 77.59,
  "optimizationMode": "speed"
}
```

201 returns stops, warnings, routePath as latitude/longitude pairs and status (ok, infeasible or search_limit). Successful plans include distanceKm, drivingMinutes, chargingMinutes, totalMinutes and destinationSocPct. Optional distanceKm overrides routing for legacy callers. In mappls and live modes, GET /api/v1/places?q=Chennai returns suggestions. Replace either coordinate pair with originPin or destinationPin from the selected suggestion. Pins require road routing.

## Live integration

Set ZEONWAY_MODE=live, SUPABASE_URL, SUPABASE_ANON_KEY (public catalog reads only) and the Mappls settings above. FRONTEND_URL adds one browser origin. Restart the API. Use an existing Supabase database with the supplied schema, RLS, indexes and seed_ev_models.sql. Charging requires separate station and connector inventory. No schema changes are needed.

NEXT_PUBLIC_API_URL defaults to http://127.0.0.1:3000. Rebuild after changes. Never publish private credentials or commit raw rnd-responses. The rnd scripts make real provider requests and are outside the test suite.

## Scope

The optimizer minimizes constant-power charging time on a fixed drive by looking ahead for faster chargers while protecting reserve. It checks the plan again in kWh. Global route search, traffic-aware stop timing and cost optimization are future work. Saved trip inputs are supported. Mappls was checked with live search, road geometry and tiles. Live Supabase verification found 73 active EVs across 17 manufacturers and no publicly readable charging stations or connectors.

Read [architecture and assumptions](docs/ARCHITECTURE.md), [migration and rollback](docs/MIGRATION.md) and [interview questions and resume evidence](docs/INTERVIEW_NOTES.md).

## Account features

In live mode, select **Save trip** after a successful route, then **Saved trips** to restore or remove it. Optimize again to refresh directions. Saved inputs are scoped to the signed-in account. Local development uses SQLite and the hosted build uses Supabase. Use the account menu to edit your display name. For password recovery open **Forgot password?** and follow the link in the same browser. Google sign-in requires provider setup. See [security and configuration](docs/SECURITY.md).

The production frontend build and 29 Python tests passed locally. The Chromium test in backend_python/account_smoke.py uses simulated accounts and routes for recovery, profile edits, save, restore, removal and logout. Live Google, reset email delivery and profile writes remain unverified.

## Finding chargers

Open **Nearby chargers** in live mode and choose **Near start** or **Near destination**. Drop a pin or enter coordinates to search directly. For an autocomplete place, optimize first to resolve its coordinates. Up to eight listings within 25 km appear with gold C markers. Selecting an EV filters by connector type. Check power, access, and availability with the operator. Distances in this list are straight-line estimates. Numbered green markers are planned charging stops. Select **Show on map** for a closer view and **Overview** to return.

The planner starts fetching the SDK during password sign-in. If the vector map is still loading after 2.2 seconds, it requests a Mappls still image. This uses additional provider quota on slower connections. Pan, zoom or pick a point to keep using that preview. Choose **Open vector map** when available. The vector initialization deadline is 15 seconds.

## Interactive visuals

The signed-out home and login screens share a procedural electric SUV and an animated highway. Move the pointer over the scene to change the camera or use Pause drive. Narrow screens, reduced-motion preferences and browsers without WebGL use the original static landscape. The battery meter uses CSS perspective and shows the reserve line. Animated charging markers identify planned stops and do not indicate live charger availability.

With both local services running in live mode, run python backend_python/visual_smoke.py from the repository root. This uses Chromium with software WebGL and mocked account, vehicle and route responses. The test writes screenshots under .venv.
