# Deployment and operations

The repository contains a local stack and configurations for a hosted portfolio demo. Start with a free plan at each provider. Stop if any plan selection introduces billing. Keep the backend and database in nearby regions. Verify service limits before provisioning.

## GitHub first

The public portfolio repository is [aashaysomkuwar/DevPilot-AI](https://github.com/aashaysomkuwar/DevPilot-AI). From a working Git checkout, authenticate GitHub CLI for the owner with `gh auth login --hostname github.com --web --scopes workflow`. Run `python scripts/publish.py` to check the target and local commit. Run `python scripts/publish.py --push` for a regular push to main followed by remote SHA verification.

## Services

1. Create an empty Neon or Supabase PostgreSQL project. Use its SSL-enabled direct database connection string as `DATABASE_URL`. The backend accepts `postgresql://` or `postgresql+psycopg://`. The migration executes `CREATE EXTENSION IF NOT EXISTS vector`. If the runtime role lacks extension privileges, have the owner enable vector during provisioning, then run migrations using a dedicated deployment role.
2. Create a private Upstash Redis database. Copy its TLS Redis connection string into `REDIS_URL`. Use the Redis protocol endpoint with `rediss://` and authenticated access. The REST token and HTTPS REST endpoint are different credentials. Use `ssl_cert_reqs=required` in the TLS URL when using Celery. Keep the broker isolated from untrusted producers.
3. Reserve a Vercel Vite project and obtain its stable production origin for `PUBLIC_URL`. Use the `frontend` directory as the deployable project. Do not publish a standalone frontend without the API rewrite.
4. In Render, create a Blueprint from the new repository and review [render.yaml](../render.yaml). Set the database, Redis and public URLs. The Blueprint requests a free web service, auto-generates a server secret and defaults to thread mode with hash embeddings. For Railway, create a Docker service from `backend` only if the available account plan permits free execution. Supply the same settings, a secure random key and the platform-provided port. Point the health check at `/api/health`.
5. Check the backend health route and `/api/docs`. Run `python scripts/configure_vercel.py` with the actual HTTPS Render or Railway origin as the sole argument. It creates `frontend/vercel.json` containing same-origin API rewrites. Inspect the file. Deploy from the frontend directory using `vercel link` to select the reserved project and `vercel deploy --prod`. Commit the generated rewrite file if using Vercel Git deployments. Keep server credentials out of the frontend.
6. Configure a production GitHub OAuth app with the final Vercel origin plus `/api/auth/callback`. Set `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` only in the backend environment. Select the narrowest GitHub scope needed. Without OAuth the production profile supports guest demos only.
7. Review the smoke checks below. The free web configuration can sleep and lose in-process jobs on restart. A dedicated Celery worker improves job isolation and durability. Verify cost before creating one. For that mode give both processes `TASK_MODE=celery` and identical database, Redis, model and secret settings. Start the worker with `celery -A app.worker:queue worker --pool=solo --loglevel=WARNING` from `backend`.

## CI and release controls

The checks workflow runs for pushes and pull requests. It uses disposable PostgreSQL and Redis services. Chromium exercises a real frontend and API with Celery. The manual deployment workflow is for an existing Render and Vercel setup. It checks the CI result on main and waits for Render to finish before deploying the UI.

Create a protected GitHub environment named `production`. Add the secrets `RENDER_API_KEY`, `RENDER_SERVICE_ID`, `VERCEL_TOKEN`, `VERCEL_ORG_ID` and `VERCEL_PROJECT_ID`. Set the variables `API_ORIGIN` and `PUBLIC_URL` to HTTPS origins without trailing slashes. The Vercel project for this workflow must use the deployed frontend folder as its root. Restrict deploy credentials to these projects. Disable duplicate automatic deployments if using the manual workflow.

## Smoke checks and recovery

- Check `/api/health` through the public frontend, confirm PostgreSQL and Redis, and open `/api/docs`.
- On an isolated guest session run `DEV_URL` pointing to the frontend with `python scripts/e2e.py`. This exercises the disposable demo, including reset. Allow extra time for a cold start.
- In a signed-in session, verify OAuth and import a small public repository and an authorized private fixture. Confirm repository access isolation with a second account. Inspect callback cookie security, verify source citations and observe streamed fragments.
- Check a rejected repair leaves no GitHub branch. Publish only a reviewed, explicitly approved fixture change to a repository you own. Confirm its head and PR base on GitHub. Review the project CI result.
- Monitor failed jobs, queue depth, provider quotas and cold-start memory. The WASI compiler and MiniLM can exceed a small host's memory even when guest memory is capped. Keep neural inference local where needed.
- To roll back, redeploy a previously verified application revision and compatible frontend. Back up PostgreSQL first. Review migration compatibility before any database rollback. Never use a destructive schema downgrade to fix a routine web deployment.

## Provider references

- [GitHub OAuth authorization](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps)
- [Neon pgvector](https://neon.com/docs/extensions/pgvector)
- [Upstash Redis and Celery](https://upstash.com/docs/redis/integrations/celery)
- [Render Blueprint configuration](https://render.com/docs/blueprint-spec) and [free service limitations](https://render.com/docs/free)
- [Vercel external rewrites](https://vercel.com/docs/routing/rewrites)
- [Wasmtime security model](https://docs.wasmtime.dev/security.html)
