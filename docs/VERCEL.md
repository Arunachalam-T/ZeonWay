# ZeonWay on Vercel

Vercel Services deploys the Next.js frontend and FastAPI backend together under one HTTPS origin. Vercel Services is in beta and available on Hobby for personal, noncommercial projects. Use Hobby, the assigned vercel.app domain, and the existing Supabase Free project. Review usage limits and Mappls account permissions before inviting users.

## 1. Prepare Supabase

Apply [saved_trips.sql](../deploy/saved_trips.sql) if it has not already been applied. Apply [serverless_sessions.sql](../deploy/serverless_sessions.sql) in the same project. The second migration creates a private schema and the `zeonway_runtime` role, with access to session and rate-limit tables. It does not require a Supabase service-role API key.

Set a unique strong password for the dedicated database role in SQL Editor using your own generated value:

```sql
alter role zeonway_runtime login password '<generated-password>';
```

Copy the Transaction pooler connection string from Supabase **Connect**. Substitute `zeonway_runtime.<project-ref>` for the username and the URL-encoded new role password for its password. Use TLS (`sslmode=require` or `verify-full` with the appropriate certificate). Save the resulting string as `ZEON_SESSION_DB_URL` in Vercel only. Generate an independent Fernet key for `ZEON_SESSION_KEY` with `python -c "import secrets; print(secrets.token_urlsafe(32) + '=')"` in your private terminal and preserve it across deployments.

The app encrypts stored provider access tokens with this key and stores only a hash of the browser session ID. Logout, password-reset revocation and the rate limit work across function instances. Old sessions expire within one hour. Rotating the encryption key invalidates existing ZeonWay sessions.

## 2. Configure Vercel

Install the Vercel CLI (`npm install -g vercel@69.6.0`), sign in to your Hobby account and run `vercel link` from the repository root to create or link the `zeonway` project. Keep the root directory at the repository root so [vercel.json](../vercel.json) discovers both services. Use the Production environment for the following settings. Leave Preview credentials unset until a separate test environment is available.

- `SUPABASE_URL` and `SUPABASE_ANON_KEY`
- `MAPPLS_CLIENT_ID`, `MAPPLS_CLIENT_SECRET` and `MAPPLS_REST_KEY`
- `ZEON_SESSION_DB_URL` and `ZEON_SESSION_KEY`
- `FRONTEND_URL` set to the assigned production HTTPS origin without a trailing slash, or use Vercel's automatically exposed `VERCEL_PROJECT_PRODUCTION_URL`
- Optional `NEXT_PUBLIC_MAPPLS_WEB_ACCESS_TOKEN` as a separate, domain-restricted public SDK key

Set the Supabase Authentication **Site URL** and allowed redirect URL to the Vercel production origin and its `/` root respectively. Keep the existing Render redirect temporarily while testing the migration. Confirm public email sending is configured through Supabase custom SMTP, or use a verified team account for the initial smoke test. For Google sign-in, configure the OAuth web client and Supabase callback as described in [SECURITY.md](SECURITY.md).

## 3. Enable deployment through CI

The repository's Vercel Git integration is disabled in `vercel.json` so changes are deployed by the verified GitHub Actions workflow. Add the following in GitHub Actions secrets:

- `VERCEL_SECRET` from Vercel account tokens (`VERCEL_TOKEN` is also supported)
- `VERCEL_ORG_ID` and `VERCEL_PROJECT_ID` from the linked `.vercel/project.json`

Set the repository variable `ZEON_VERCEL_URL` to the HTTPS production origin without a trailing slash. Set `ZEON_VERCEL_DEPLOY_ENABLED` to `true` when these credentials and the database migration are ready. Run **ZeonWay CI and release** on `main` or merge the reviewed migration PR. The Python and PostgreSQL tests and Docker browser smoke tests must pass before Vercel receives the tested source. The release then verifies `/ready`, the deployed revision, the login page security headers, and rejection of anonymous saved-trip access.

## 4. Verify the switch

Test registration, email confirmation, password recovery in the original browser, login and logout, EV search, a live route, and saved trips using your own authorized test account. Check a saved trip can be retrieved after a new deployment. Verify Mappls key restrictions for the Vercel domain and monitor provider usage. Once these checks pass, switch links to the Vercel URL. Remove the Render service only after the migration is accepted and the rollback window is no longer needed.

References: [Vercel Services](https://vercel.com/docs/services), [external CI/CD](https://vercel.com/docs/git/external-pipelines), [Hobby limits](https://vercel.com/docs/plans/hobby), [Supabase database connections](https://supabase.com/docs/guides/database/connecting-to-postgres), [Supabase SMTP](https://supabase.com/docs/guides/auth/auth-smtp).
