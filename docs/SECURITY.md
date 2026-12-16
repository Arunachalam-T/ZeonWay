# ZeonWay security specification

## Scope and trust boundaries

Live and mappls modes require an account for the FastAPI vehicle, station, map image, place search and trip planning routes. The Next.js sign-in screen is a convenience gate. FastAPI enforces access through the protected router and require_session in backend_python/auth.py. Health, API schemas, documentation and public account endpoints are reachable without a planner session. Session inspection returns 401 without a valid session. Offline mode is an unauthenticated local demo with synthetic data and no authentication provider calls. Never expose it as a deployed service.

Supabase is the identity provider. Its existing public catalog policies still allow direct anonymous reads outside this application. The app uses the signed-in user's access token for hosted saved routes. It stores no passwords and needs no service-role key.

## Authentication contract

|Method and path|Input|Result|
|---|---|---|
|POST /api/v1/auth/signup|email and password, 12–128 characters|200 with instructions to confirm by email. No app session|
|POST /api/v1/auth/login|email and password|200 with email and expiresIn plus the session cookie, or 401|
|GET /api/v1/auth/session|cookie|200 with email, display name and remaining seconds, or 401|
|POST /api/v1/auth/logout|cookie|200, local session removed and cookie cleared|

The browser calls FastAPI with credentials included. Send JSON and X-ZeonWay set to 1 on POST from the exact approved frontend origin. Unexpected fields fail validation. Bad requests receive 400, rejected origins or missing write headers receive 403 and request limits return 429. The API never retries credential submissions. Authenticate only over HTTPS outside loopback.

1. The server forwards credentials over HTTPS to the configured Supabase Auth endpoint. Registration requests a confirmation redirect to the approved web origin. Allow the exact frontend URL in the Supabase dashboard and set Site URL to the intended frontend. Locally use http://127.0.0.1:3001. Confirm the email then sign in. Confirmation alone does not create a ZeonWay session.
2. A successful password grant supplies the identity directly. No client-supplied user ID or decoded JWT is trusted. The server retains the access token in process memory for profile edits and discards the refresh token. A random 32-byte opaque session ID identifies the session.
3. The cookie is host-only, HttpOnly, SameSite Strict, path /. With an HTTPS FRONTEND_URL it is Secure and uses the __Host- prefix. The development cookie is for loopback HTTP only. Ports on one hostname share cookies. Use trusted, same-site hosts. The browser stores no credentials or session tokens in localStorage. A sign-out timestamp synchronizes tabs.
4. Session lifetime is the shorter of the provider expiry or one hour. There is no sliding refresh. Sign-out removes this local session. It does not sign out other devices or immediately detect upstream suspension or revocation. Sessions are process-local, capped at 2,048, and lost on restart. Expired IDs are rejected on use. Use one worker for this configuration.

## Recovery, profiles and Google

- POST /api/v1/auth/recover accepts an email. Allow the exact frontend root including its trailing slash under Supabase Authentication URL Configuration. For local testing use `http://127.0.0.1:3001/`. Open the latest email in the same browser profile and hostname. Keep the default Supabase confirmation link template. GET /api/v1/auth/flow identifies the pending flow. POST /api/v1/auth/reset exchanges the code and updates the password (12 to 128 characters), then clears that user's sessions in this API process. Request a fresh link if the code was consumed.
- Both recovery and Google use [PKCE](https://supabase.com/docs/guides/auth/sessions/pkce-flow) with one pending verifier cookie per browser for up to an hour. Starting another flow replaces the previous verifier. Redact callback query strings from web server logs.
- GET /api/v1/auth/providers caches provider status for five minutes. For [Google sign-in](https://supabase.com/docs/guides/auth/social-login/auth-google), register a web OAuth client in Google Cloud. Add the callback from Supabase Google provider settings (`https://<project-ref>.supabase.co/auth/v1/callback`) as an authorized redirect URI. Configure the client ID and secret in Supabase, enable Google and allow the frontend root as above. Keep the secret out of the browser. Reload after the cache expires. POST /api/v1/auth/google returns the authorization URL and POST /api/v1/auth/google/finish exchanges the returned code.
- POST /api/v1/auth/profile requires a session and updates display_name in Supabase user metadata. Display names are for presentation only.

## Saved trip privacy

GET /api/v1/saved-trips lists the signed-in user's entries. POST saves the locations, vehicle ID, charge and reserve. POST /api/v1/saved-trips/{id}/remove deletes one matching entry. The server derives ownership from the Supabase project and authenticated user ID. Each account can save 100 distinct input sets. Recalculate to obtain current routing estimates.

In local development, SQLite stores location names and pins or coordinates in plaintext at `%LOCALAPPDATA%/ZeonWay/trips.sqlite3` on Windows or `~/.local/share/ZeonWay/trips.sqlite3` by default elsewhere. Entries survive restart on that host and remain until removed. Restrict file access and protect backups. Account deletion at Supabase does not purge local data. Before public deployment define retention and account deletion procedures. Use shared storage with tested ownership policies for multiple hosts.

Hosted mode uses public.zeon_saved_routes under the authenticated user's Supabase JWT. RLS enforces ownership and slot constraints bound each user to 100 saved routes. The owner defaults to auth.uid() and clients lack column privileges to supply another owner. A foreign key removes hosted bookmarks when the account is deleted. Cloud errors never fall back to local storage. See [hosting setup](HOSTING.md). The public API schema and health checks must never contain secrets.

## Abuse and browser controls

- Login and signup share eight attempts per client IP per minute. The planner has sixty requests per session per minute. Fixed windows are process-local with bounded storage. They do not prevent distributed abuse or protect the public SDK key.
- Explicit CORS origins and the custom write header support CSRF protection. Keep the API and frontend on the same site. Configure FRONTEND_URL as an exact HTTPS origin without a path in production. When running directly use --no-proxy-headers to avoid trusting forwarded addresses.
- The API uses an 8 KiB request-length check and rejects transfer-encoded requests. Enforce body limits at the production proxy too. Normal API responses use no-store and nosniff. Request logging records random request IDs, status and latency. Disable Uvicorn access logs and redact request URLs, headers, bodies and provider tokens in external logs.
- The frontend denies framing, disables object embedding, limits the document base and form submission to self, sets nosniff, limits referrer disclosure and disables camera, microphone and payment APIs. This is a partial CSP. It does not enforce a script allowlist. Mappls loads third-party JavaScript on the authenticated planner, which can access page content. Restrict the web SDK token to approved browser origins. Provision separate private server and public web keys before deployment.
- Search text, route endpoints and charger waypoints may be sent to Mappls. Inform users before public launch. The OCM snapshot is independent of personal itineraries.

## Verification and production checklist

Run python -m pytest -q in backend_python. Tests mock Supabase sign-up and password login, check cookie attributes, logout replay, expired sessions, CSRF rejection, throttling and unauthenticated planner access. With local live-mode servers and Playwright available, run python backend_python/account_smoke.py from the repository root. It intercepts account responses and tests the UI without sending account emails. It requires the ignored .venv directory for the local screenshot.

Before a public launch, verify email delivery and confirmation redirects with an authorized test account, configure SMTP and provider abuse controls, verify live password recovery and evaluate MFA. Enforce HTTPS and HSTS at the hosting edge. Review CORS, cookie scope, direct Supabase policies and third-party key restrictions. Add shared session storage and rate limits before scaling, set up monitoring and test revocation. Test a stricter script CSP against Mappls. No penetration test, compliance certification or public deployment has been performed.

References include [Supabase password authentication](https://supabase.com/docs/guides/auth/passwords), [Supabase sessions](https://supabase.com/docs/guides/auth/sessions) and [OWASP CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
