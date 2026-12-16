# Migration audit

The original backend is retained in backend/src. main.ts sets api/v1, credentialed CORS and a strict ValidationPipe. app.module.ts loads ../.env. Each row below maps the named folder's *.controller.ts and *.service.ts to backend_python/main.py. In the original backend all six were public, with no guard, cookie, user JWT or ownership parameter. No login, saving, profile or history handler was present. Public clients cannot access private tables through this API.

|Verb and path under /api/v1|Input|Output and successful status|Python replacement|Evidence|
|---|---|---|---|---|
|GET /vehicles|active=true optional|ordered EV rows 200|vehicles|mock active filter|
|GET /vehicles/grouped|none|manufacturer → active rows 200|grouped|mock and demo|
|GET /vehicles/{id}|UUID|one EV 200|vehicle|mock and demo missing 404|
|GET /stations/nearby|lat,lng,radius km default 10|radius matches ordered by Haversine distanceKm, nested prices and connectors 200|nearby|mock|
|GET /stations/search|lat,lng,radius metres default 5000|Mappls JSON object 200|search|mock OAuth reuse|
|POST /trips/plan|trips/dto/plan-trip.dto.ts, example in README|stops and warnings 201, plus estimates and status|plan|mock and demo|

Originally validation returned 400, missing trip EV 404, unhandled SDK or Axios failures generally 500. Python maps bad inputs to 400, unknown UUID to 404, oversized or chunked requests to 413, upstream throttling to 429, upstream errors to 502/504 and missing configuration to 503. Error detail uses detail instead of Nest's message. Stricter coordinate and mode validation, positive bounded radii and optional distance including zero are intentional changes. Estimated cost stays null. Legacy balanced/cost requests get a time-only warning. No measured parity against a running Nest instance.

## Findings and cutover

- Both Node projects have npm v3-format lockfiles. backend uses Nest 12 and Vitest. No tracked specs were present. Baseline npm test failed on a missing Rolldown native binding. Nest startup refreshes a real OAuth token so it was excluded. The in-place frontend build gave no usable baseline artifact. OneDrive also timed out copying the lockfile.
- frontend/src/app/page.tsx combines Map.tsx and TripPlanner.tsx. The Next 16 React 19 client previously fetched only grouped vehicles. Text fields lacked coordinate resolution and the button lacked a handler. The layout loaded a public SDK and remote fonts. New builds use local font fallbacks, an explicit SDK switch and the same API port. Restart after changing public variables.
- supabase/supabase.service.ts used a service-role key. Python uses anonymous PostgREST reads only. supabase_schema.sql and supabase_step1_tables.sql through supabase_step4_permissions.sql define ten tables, public catalog policies, auth.uid() ownership policies and indexes including station location. seed_ev_models.sql supplies vehicle specs, no charger inventory. No SQL was executed. Do not load both schema variants or grant extra permissions for the demo.
- mappls/mappls.service.ts uses client credentials. rnd/validate_mappls.py records separate REST routing credentials. The probe, stage2, stage3, e2e and OCM scripts explore geocoding, road matrices, POIs and missing metadata. Captures are ignored. Do not run the probes as tests. Mappls search, SDK, road geometry and a still image were subsequently verified. After the project resumed, the public Supabase catalog returned 73 active EVs across 17 manufacturers and zero visible stations or connectors.
- Offline nearby returns an empty catalog. Synthetic stations are generated per itinerary. Offline provider search returns 503. Switching to live never substitutes demo data.

## Verification and OneDrive workaround

Python 3.13.7 and Node 24.14.0 were used locally. python -m pytest -q passed 24 cases with a Starlette TestClient deprecation warning. The installed working-tree frontend failed npm run build with Windows read error -4094. A fresh npm ci and npm run build passed in a temporary copy with the same three edited TSX files verified by hash. The original Tailwind 3 @theme warning was resolved by removing the unused directive. python backend_python/browser_smoke.py passed against that production build and loopback Uvicorn. Chromium rendered two synthetic stops over 348.7 estimated km, 389 minutes and 15% final charge, then exercised infeasible, direct and invalid-coordinate cases. CI has not run remotely.

If OneDrive stalls, the following PowerShell commands reproduce the clean frontend setup from the root. They take tracked dependencies and config from HEAD and include the current UI edits. Keep future uncommitted changes in other files in mind. The API runs separately as shown in README.

    $d = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ("zeon-" + [guid]::NewGuid()))
    git archive HEAD:frontend -o "$d/ui.zip"
    Expand-Archive "$d/ui.zip" -DestinationPath $d
    Copy-Item frontend/src/app/*.tsx,frontend/src/app/globals.css "$d/src/app"
    Copy-Item frontend/src/app/login,frontend/src/app/signup "$d/src/app" -Recurse -Force
    Copy-Item frontend/src/components/*.tsx,frontend/src/components/client.ts "$d/src/components"
    Copy-Item frontend/public/ghats.svg "$d/public"
    Copy-Item frontend/next.config.ts "$d"
    $env:NEXT_PUBLIC_MAPPLS_WEB_ACCESS_TOKEN = python -c "from dotenv import dotenv_values; print(dotenv_values('frontend/.env.local').get('NEXT_PUBLIC_MAPPLS_WEB_ACCESS_TOKEN',''))"
    Set-Location $d
    npm.cmd ci
    npm.cmd run build
    npm.cmd run start -- -H 127.0.0.1 -p 3001

## Interactive map update

GET /api/v1/places takes q (3-120 characters), returns a public list of name, address and pin objects. GET /api/v1/map takes lat, lng and zoom (4-18) and returns a 960 by 800 PNG fallback. Both are 200 on success, 400 on invalid input, 503 in offline mode and use the provider error codes above. POST /api/v1/trips/plan accepts either Mappls pins or coordinates per endpoint. Its new routePath is a list of [latitude, longitude] pairs. All three have mocked tests. Set ZEON_TEST_EMAIL and ZEON_TEST_PASSWORD for a dedicated confirmed test account in the process environment. Use python backend_python/map_smoke.py with both servers in mappls mode and a public SDK key to exercise live data. It consumes quota. The legacy Mappls SDK has emitted a nonfatal ReferenceError during Chromium initialization.

## Account migration

All planner endpoints in live and mappls modes now require the local ZeonWay session cookie. See [the security specification](SECURITY.md) for signup, login, session and logout contracts. Rolling back to Nest restores public access. Use the frontend from the matching revision.

## Rollback

Stop the two servers with Ctrl+C. In PowerShell or a POSIX shell from the repository root, use a separate directory to preserve edits. Replace BASE with the pre-migration commit (HEAD while the migration is uncommitted).

    git worktree add --detach ../zeon-original BASE
    cd ../zeon-original/backend
    npm ci
    npm run start:dev

Supply the original root .env securely in that worktree before starting. This restores the old service-role access and live OAuth startup. In another terminal use the original frontend in that worktree with npm ci then npm run dev -- -p 3001. Both halves must roll back together because the new client checks /health. The original planner only returned a placeholder. No database rollback is needed.
