# ZeonWay hosting on a ₹0 budget

For the Vercel migration and the current deployment procedure, see [Vercel hosting](VERCEL.md). The Render instructions below are retained for the existing service and rollback.

One Render Free web service runs the tested Docker Hub image and serves the exported Next.js app and FastAPI at the same HTTPS origin. Use the assigned onrender.com address and the existing Supabase Free project.

## Spending controls

- Choose Free and skip billing details. Stop if a provider requires payment, overages or a paid upgrade. Verify that Mappls allows your public demo and that usage is capped without automatic charges. The planner can make several provider requests for one trip, including recalculation after a battery change.
- [Render Free limits](https://render.com/docs/free) include sleep after 15 minutes idle, cold starts, ephemeral disk and 750 free instance hours shared across the workspace each month. Without a payment method excess bandwidth can suspend services and build limits can block releases. Check the dashboard before enabling deployment.
- Use standard GitHub-hosted Linux runners. For a private repo, check [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) and block paid overages. Keep the repository private unless you have reviewed its entire history for credentials and redistribution rights.
- Free Supabase projects can pause after inactivity. [Review Supabase launch guidance](https://supabase.com/docs/guides/deployment/going-into-prod). Restarting the API clears login sessions. Sign in again after a restart.

## First deployment

1. Create a `zeonway` repository in Docker Hub. For a private repository, use the free private slot if available and give Render a separate read-only Docker Hub token. In GitHub Settings → Secrets and variables → Actions, add the `DOCKERHUB_USERNAME` repository variable and the `DOCKERHUB_TOKEN` repository secret with Docker Hub read and write access. Your Docker Desktop login is local to your computer. [Docker Hub access tokens](https://docs.docker.com/security/access-tokens/personal-access-tokens/)
2. Merge the pipeline into `main` or run **ZeonWay CI and release** manually on `main`. GitHub Actions pushes the tested image as `docker.io/<username>/zeonway:<commit-sha>`. Copy the full tagged reference from the run. Keep `ZEON_DEPLOY_ENABLED` unset until step 6.
3. In Supabase SQL Editor, apply [deploy/saved_trips.sql](../deploy/saved_trips.sql). It adds the RLS-protected saved routes table. The test SQL runs in disposable PostgreSQL during CI.
4. In Render, choose **New → Web Service → Existing Image** and enter the image reference from step 2. Select **Free**, set the health check path to `/ready`, and set `SUPABASE_URL` without a trailing slash, `SUPABASE_ANON_KEY`, `MAPPLS_CLIENT_ID`, `MAPPLS_CLIENT_SECRET` and `MAPPLS_REST_KEY` as runtime environment variables. Use the Supabase anon key and a dedicated Mappls server key. For a private Docker Hub repository, add the read-only registry credential. The app derives its origin from `RENDER_EXTERNAL_URL` and uses server-fetched Mappls still images by default. [Render image-backed services](https://render.com/docs/deploying-an-image)
5. In Supabase Authentication URL Configuration set Site URL to the exact HTTPS origin and allow its root with a trailing slash. Retain explicit loopback redirects only if required. Check /ready, /login and /signup. Sign in with a confirmed test account, check a live route, save and reopen it. Confirm email verification and password recovery from the same browser. [Supabase default email](https://supabase.com/docs/guides/auth/auth-smtp) only reaches authorized team addresses. For a ₹0 private demo use existing confirmed accounts. Keep public registration disabled at the provider until an authorized free email sender or suitable OAuth provider has been tested.
6. In GitHub Settings → Secrets and variables → Actions, add the `RENDER_DEPLOY_HOOK` repository secret from the Render service settings and the `RENDER_URL` repository variable containing the HTTPS onrender.com origin without a trailing slash. Set the `ZEON_DEPLOY_ENABLED` repository variable to `true`. Run **ZeonWay CI and release** on `main` to verify automated deployment. [Render deploy hooks](https://render.com/docs/deploy-hooks)

## Release and recovery

Pull requests and `main` builds run Python tests, verify ownership in disposable PostgreSQL, build the Docker image and run a Chromium smoke test with dummy credentials. Successful `main` builds publish the tested image once Docker Hub is configured. Only the current `main` commit can trigger deployment. Render pulls the published digest. The release verifies the source SHA reported by `/ready`, the login page headers and anonymous saved-trip rejection.

If checks fail, inspect GitHub and Render logs without sharing request URLs or credentials. Disable ZEON_DEPLOY_ENABLED, roll back to the last working Render deployment, revert the faulty commit and re-enable CD only after CI passes. A failed verification does not automatically roll back. Do not drop the saved routes table during rollback.

## Operational limits

- The bundled India snapshot is [backend_python/india.json](../backend_python/india.json). Adapted from [Open Charge Map Contributors](https://openchargemap.org) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and CC0 listings from Salzer Electronics Limited, ChargeX, EVee Buddy and FLASH HUB. Filtered for known compatible plugs, power and listed status. Source URLs are retained per record. Refresh using backend_python/ocm.py locally with OCM_API_KEY and review the resulting snapshot before replacing backend_python/india.json. Do not ship API responses or credentials. Check operator listing rights before redistribution. These are catalog listings, not real-time availability.
- Keep a single API worker. Rate limits use the direct peer because arbitrary forwarded headers are untrusted. Shared proxy addresses can throttle several users together. Verify limits behind the host before inviting users. Add persistent session management and trusted proxy configuration before scaling.
- Document location sharing, consent, saved-route retention and deletion. Review RLS on all existing Supabase tables, restrict Mappls credentials, test password recovery and provide a backup and recovery plan before broader public use.
