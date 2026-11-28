# Deployment

Target setup: **Vercel** (frontend) + **Render** (API, Celery worker, Redis/Key Value) + **Neon** (Postgres with
pgvector) + an **S3-compatible bucket** (Cloudflare R2, AWS S3) for resume files. Railway works the same way as Render
(two Docker services from `backend/Dockerfile` plus a Redis plugin).

```
Browser ──► Vercel (static SPA)  ──rewrite /api/* ──►  Render web: skillmate-api ──► Neon Postgres (pgvector)
                                                          │   ▲                    └► S3/R2 (resumes)
                                                          ▼   │
                                                   Render Key Value (Redis) ◄── Render worker: skillmate-worker
```

Vercel rewrites `/api/*` to the API, so the browser talks to a single origin and the `SameSite=Lax`
httpOnly refresh cookie works without third-party cookies. (If you serve the API on another site instead, set
`COOKIE_SAMESITE=none` and `COOKIE_SECURE=true`, and add the frontend origin to `CORS_ORIGINS`.)

## 1. Neon (Postgres)

1. Create a project and database. pgvector is available on Neon; the first migration runs
   `CREATE EXTENSION IF NOT EXISTS vector` itself.
2. Copy the **direct** (non-pooled) connection string and convert it for asyncpg:
   `postgresql+asyncpg://USER:PASSWORD@ep-xxx.region.aws.neon.tech/DBNAME?ssl=require`.
   PgBouncer's transaction pooling breaks asyncpg prepared statements, so use the direct host.

## 2. Storage

Render services do not share disks, and the worker must read uploaded files, so use object storage in
production: create a private bucket and an access key limited to that bucket. Set `STORAGE_BACKEND=s3`,
`S3_BUCKET`, `S3_ENDPOINT_URL` (R2/MinIO only), `S3_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`.
Objects are written with server-side encryption and are never made public.

## 3. Render (API + worker + Redis)

1. **New → Blueprint** and point it at this repository; `render.yaml` defines `skillmate-api` (web),
   `skillmate-worker` (background worker) and `skillmate-redis` (Key Value).
2. Fill the `sync: false` variables in the dashboard (table below). `JWT_SECRET` is generated.
3. The API container runs `alembic upgrade head` on start under a Postgres advisory lock, so several
   instances can boot at once safely. Seed once from the API service shell: `python -m app.cli seed`.
4. Health check path: `/health`. Readiness (DB + Redis): `/ready`.
5. Optional: copy each service's **Deploy Hook** URL into GitHub secrets `RENDER_DEPLOY_HOOK_BACKEND` /
   `RENDER_DEPLOY_HOOK_WORKER` to deploy from CI after tests pass on `main`.

## 4. Vercel (frontend)

1. Import the repo, set **Root Directory** = `frontend` (framework preset: Vite).
2. Edit `frontend/vercel.json` and replace `REPLACE-WITH-YOUR-BACKEND.onrender.com` with the API host.
3. Env var: `VITE_API_BASE_URL=/api/v1` (default).
4. Set `CORS_ORIGINS` on the API to your Vercel URL(s), e.g. `https://skillmate.vercel.app`.
5. Optional: a Vercel **Deploy Hook** URL in GitHub secret `VERCEL_DEPLOY_HOOK`.

## Environment variables

| Variable | Where | Required | Notes |
|---|---|---|---|
| `ENVIRONMENT` | api, worker | yes | `production` enables strict checks (JWT secret length, cookie flags) |
| `DATABASE_URL` | api, worker | yes | `postgresql+asyncpg://…?ssl=require` |
| `REDIS_URL` | api, worker | yes | Celery broker + rate-limit store |
| `JWT_SECRET` | api, worker | yes | ≥ 32 random chars (`python -c "import secrets;print(secrets.token_urlsafe(48))"`) |
| `CORS_ORIGINS` | api | yes | comma-separated origins |
| `COOKIE_SECURE` | api | yes (prod) | `true` behind HTTPS |
| `COOKIE_SAMESITE` | api | no | `lax` (default, same-origin via rewrites) / `strict` / `none` (cross-site; requires secure) |
| `COOKIE_DOMAIN` | api | no | leave empty unless sharing across subdomains |
| `BEHIND_HTTPS` | api | no | `true` adds HSTS |
| `FORWARDED_ALLOW_IPS` | api | no | `*` on Render/Railway so per-IP rate limits use the real client IP |
| `LLM_PROVIDER` | api, worker | yes | `mock` \| `gemini` \| `openai` |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | api, worker | if gemini | model default `gemini-2.0-flash` |
| `OPENAI_API_KEY` / `OPENAI_MODEL` / `OPENAI_BASE_URL` | api, worker | if openai | any OpenAI-compatible endpoint |
| `EMBEDDING_PROVIDER` | api, worker | no | `hash` (default) or `sentence-transformers` (build with `INSTALL_ML=true`) |
| `FREE_DAILY_LLM_CALLS` / `PRO_DAILY_LLM_CALLS` | api | no | defaults 20 / 200 |
| `STORAGE_BACKEND`, `S3_*`, `AWS_*` | api, worker | prod | see §2 |
| `MAX_UPLOAD_MB` | api | no | default 5 |
| `VIRUS_SCAN_COMMAND` | api | no | e.g. `clamdscan --no-summary -` (needs clamd reachable) |
| `SENTRY_DSN` | api, worker | no | Sentry is a no-op without it |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` | api | no | optional Google sign-in |
| `WORKER_CONCURRENCY` | worker | no | default 2 |

## Switching to real AI providers

Set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` (or `openai` + `OPENAI_API_KEY`) on **both** API and worker and
redeploy. Every call logs prompt version, model, tokens, latency and estimated cost in `usage_events`.

For semantic embeddings, build the image with `INSTALL_ML=true` (adds PyTorch, ~1 GB), set
`EMBEDDING_PROVIDER=sentence-transformers`, make sure the container can download
`sentence-transformers/all-MiniLM-L6-v2` from Hugging Face (or bake it into the image), then run
`python -m app.cli embed-jobs --all` so stored job vectors match the new model.

## Google OAuth (optional)

1. Google Cloud Console → Credentials → OAuth client (Web). Authorised redirect URI:
   `https://YOUR-FRONTEND/api/v1/auth/google/callback`.
2. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` on the API.
3. Send users to
   `https://accounts.google.com/o/oauth2/v2/auth?client_id=…&redirect_uri=…&response_type=code&scope=openid%20email%20profile`.
   The callback finds or creates the user (verified emails only), sets the refresh cookie and returns tokens.
   The backend hook is implemented; a "Continue with Google" button is not yet in the UI (see README roadmap).

## Building behind a TLS-intercepting proxy

Corporate proxies that re-sign TLS break `pip`/`npm` inside `docker build`. Pass your proxy CA as a BuildKit
secret (it is not stored in the image):

```bash
docker build --secret id=extra_ca,src=/path/to/proxy-ca.crt -f backend/Dockerfile -t skillmate-backend:local .
docker build --secret id=extra_ca,src=/path/to/proxy-ca.crt -t skillmate-frontend:local frontend
```

## Operations

- **Migrations:** automatic on API start (`python -m app.cli migrate`, advisory-locked). Manual: same command.
- **Worker shutdown:** SIGTERM triggers Celery's warm shutdown (finishes the current task). Tasks use
  `acks_late`, are idempotent, and retry with exponential backoff on provider/DB outages.
- **Backups:** Neon point-in-time restore; enable bucket versioning for resumes if required by policy.
- **Logs:** one JSON line per request with `request_id`, method, path, status, duration.
