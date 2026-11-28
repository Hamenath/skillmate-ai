# SkillMate AI

**An AI career coach for students and freshers.** Upload a PDF resume, pick a target role (ML Engineer, Backend
Developer, Data Analyst, …) and SkillMate AI will:

1. parse the resume and extract skills, projects, education and experience;
2. score it 0–100 with a transparent rubric and concrete fixes;
3. run a skill-gap analysis (matched / weak / missing skills, readiness %);
4. generate a week-by-week roadmap with free resources and a mini-project per stage;
5. track progress with checkboxes, streaks and readiness over time;
6. run a text mock interview with rubric scoring, follow-up questions and a final report;
7. rank jobs by resume↔job embedding similarity, boosted for your cities and experience level.

It runs fully offline with a deterministic **mock AI provider** (no API keys needed), and switches to Gemini or
OpenAI with one environment variable.

| Dashboard | Skill gaps | Roadmap |
|---|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Gap analysis](docs/screenshots/gaps.png) | ![Roadmap](docs/screenshots/roadmap.png) |
| **Resume score** | **Mock interview** | **Job matches** |
| ![Resume](docs/screenshots/resume.png) | ![Interview](docs/screenshots/interview.png) | ![Jobs](docs/screenshots/jobs.png) |

Dark mode: [screenshot](docs/screenshots/dashboard-dark.png) · 360 px mobile: [screenshot](docs/screenshots/mobile-landing.png).
Screenshots were taken with the mock provider.

## Quick start

Requires Docker with Compose v2.

```bash
git clone https://github.com/hamenath/skillmate-ai.git
```

```bash
cd skillmate-ai
```

```bash
docker compose up --build -d
```

Then open **http://localhost:8080** (app) and **http://localhost:8000/docs** (API docs). The API applies
migrations and loads the seed data on start (`SEED_ON_START=true` in compose). Stop with `docker compose down`.

> No `.env` is required for local use; to change settings copy `.env.example` to `.env` and edit it
> (Compose substitutes the values). Building behind a TLS-intercepting proxy? Set `EXTRA_CA_FILE=/path/to/ca.crt`.

### Make targets

| Command | What it does |
|---|---|
| `make up` / `make down` | start / stop the production-like stack |
| `make dev` | hot reload: uvicorn `--reload`, auto-restarting Celery worker, Vite dev server on :8080 |
| `make migrate` | `alembic upgrade head` (advisory-locked) |
| `make seed` | load 382 skills, 14 roles, 230 interview questions, 56 sample jobs (idempotent) |
| `make lint` | ruff + ruff format + mypy (backend), eslint + tsc (frontend) |
| `make test` | pytest with `--cov-fail-under=70` + Vitest |
| `make test-e2e` | Playwright smoke test against the running stack |
| `make audit` | `pip-audit` + `npm audit` |
| `make build` | build Docker images |

### Running without Docker

```bash
cd backend && uv sync && uv run python -m app.cli migrate && uv run python -m app.cli seed
```

```bash
cd backend && uv run uvicorn app.main:app --reload
```

```bash
cd backend && uv run celery -A app.workers.celery_app worker -l info
```

```bash
cd frontend && npm ci && npm run dev
```

The backend reads `backend/.env`; set at least `DATABASE_URL` (Postgres 16 with pgvector) and `REDIS_URL`.
For a quick look without Redis/Celery, set `CELERY_TASK_ALWAYS_EAGER=true` to run jobs in-process.

## Environment variables

Full list with defaults in [`.env.example`](.env.example); production notes in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
The important ones:

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `mock` | `mock` \| `gemini` \| `openai` |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` | – | keys for real providers |
| `EMBEDDING_PROVIDER` | `hash` | `hash` or `sentence-transformers` (needs `INSTALL_ML=true` build) |
| `DATABASE_URL` | local Postgres | `postgresql+asyncpg://…` |
| `REDIS_URL` | `redis://localhost:6379/0` | Celery broker + rate limits |
| `JWT_SECRET` | dev placeholder | **must** be ≥ 32 random chars in production |
| `CORS_ORIGINS` | localhost:5173, :8080 | comma-separated |
| `COOKIE_SECURE` / `COOKIE_SAMESITE` | `false` / `lax` | refresh-cookie flags |
| `FREE_DAILY_LLM_CALLS` / `PRO_DAILY_LLM_CALLS` | 20 / 200 | per-user daily AI quota |
| `STORAGE_BACKEND` | `local` | `local` or `s3` (S3/R2/MinIO) |
| `SENTRY_DSN` | – | error reporting (no-op when empty) |

## Architecture

```mermaid
flowchart LR
  SPA[React SPA] -->|/api via nginx or Vercel rewrite| API[FastAPI]
  API --> PG[(Postgres + pgvector)]
  API -->|enqueue| R[(Redis)] --> W[Celery worker]
  W --> PG
  API & W --> LLM{{LLMClient: mock / Gemini / OpenAI}}
  API & W --> S[(StorageService: disk / S3)]
```

- **Backend** (`backend/`): FastAPI + Pydantic v2 + async SQLAlchemy 2.0 + Alembic. Routers → services → AI layer.
  Slow work (resume parsing, gap analysis, roadmap generation, interview scoring) runs in Celery; each job is a
  row in `background_jobs` polled via `GET /api/v1/jobs/status/{id}`.
- **AI layer** (`backend/app/ai/`): one `LLMClient` with versioned prompt files, schema validation and
  retry-with-feedback; a pure-Python gap engine; a prerequisite-aware roadmap generator; an interviewer; an
  `EmbeddingService` used for skill normalisation and pgvector job matching. Every LLM call is logged to
  `usage_events` (prompt version, model, tokens, latency, cost).
- **Frontend** (`frontend/`): React 18 + Vite + TypeScript, Tailwind + shadcn/ui, TanStack Query, Zustand,
  React Router, Recharts, Zod. Access token in memory only; refresh via httpOnly cookie.
- **Data** (`data/`): skills taxonomy with aliases, roles with weighted skills / prerequisites / curated
  resources / mini-projects, per-role question banks, and **clearly labelled synthetic sample jobs**.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · API: [docs/API.md](docs/API.md) ·
Product: [docs/PRD.md](docs/PRD.md) · Privacy: [docs/PRIVACY.md](docs/PRIVACY.md) ·
Decisions made during the build: [docs/DECISIONS.md](docs/DECISIONS.md).

## Testing

```bash
make test
```

- **Backend:** 160 pytest tests (unit, API, AI, worker) on SQLite through the real Alembic migrations, mock LLM,
  Celery in eager mode. Coverage ≈ 94% (CI gate 70%); gap engine 100% (CI gate 95%). The same suite also runs on
  Postgres + pgvector: `TEST_DATABASE_URL=postgresql+asyncpg://…/skillmate_test uv run pytest`.
- **Frontend:** Vitest + Testing Library for the gap-chart logic, form validation and the async-status hook.
- **E2E:** Playwright smoke test (register → onboarding → upload → analyse → roadmap → interview → jobs, plus a
  non-PDF rejection and a 360 px layout check): `make up && make test-e2e`.
- **CI** (`.github/workflows/ci.yml`): lint → tests (SQLite and Postgres) → audits → build images + Playwright
  against `docker compose` → optional deploy via hooks when secrets are configured.

## About the AI providers

- With `LLM_PROVIDER=mock` (the default, used in all tests and screenshots) nothing leaves the server. The mock is
  deterministic but input-driven: it really parses resume sections, extracts skills with the taxonomy, scores
  interview answers by key-point coverage, and so on. The UI shows a **Demo AI** badge while it is active.
- The Gemini and OpenAI providers are implemented against their REST APIs and covered by request/response tests,
  but they were **not exercised against the live services** while building this (no API keys were available).
- Embeddings default to a deterministic hash embedding; the sentence-transformers model could not be downloaded
  in the build environment (Hugging Face was blocked). See [docs/DECISIONS.md](docs/DECISIONS.md) #6.

## Roadmap

1. **Voice mock interviews** (speech-to-text + spoken questions; reuse the rubric scorer).
2. **Payments with Razorpay** for the Pro plan (the `subscriptions` table and per-plan quotas already exist).
3. **B2B college dashboard** for placement cells: cohort readiness, skill heatmaps, exports.
4. **Live job ingestion** from partner feeds / ATS APIs, plus saved jobs and application tracking.
5. **Self-assessed skills and skill-review UI** for flagged custom skills, and a "Continue with Google" button
   (the OAuth backend hook is already implemented).

## Project layout

```
backend/   FastAPI app (app/), Alembic migrations, tests/, Dockerfile
frontend/  React app (src/), unit + e2e tests, Dockerfile (nginx), vercel.json
data/      skills.json, roles.json, questions/, sample_jobs.json
docs/      PRD, ARCHITECTURE, API, DEPLOYMENT, PRIVACY, DECISIONS, screenshots
scripts/   datagen/ — generator for the seed data files
legacy/    earlier Express/Firebase prototype (kept for reference; not used)
```
