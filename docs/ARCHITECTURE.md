# SkillMate AI — Architecture

## Overview

```mermaid
flowchart LR
  subgraph Browser
    SPA[React 18 SPA<br/>Vite · TanStack Query · Zustand]
  end
  subgraph API["FastAPI (uvicorn)"]
    MW[Middleware<br/>request-id · JSON logs · security headers · CORS · rate limit]
    R[Routers /api/v1]
    S[Services<br/>business logic]
    AI[AI layer<br/>LLMClient · prompts · gap engine · embeddings]
  end
  subgraph Worker["Celery worker"]
    T[Tasks<br/>parse_resume · analyze_gaps · generate_roadmap · score_answer]
  end
  PG[(PostgreSQL 16<br/>+ pgvector)]
  RD[(Redis<br/>broker · rate limits)]
  FS[(StorageService<br/>local disk / S3)]
  LLM{{LLM provider<br/>gemini · openai · mock}}

  SPA -- "JWT (memory) + refresh cookie" --> MW --> R --> S
  S --> PG
  S -- enqueue --> RD --> T
  T --> S
  S --> AI
  AI --> LLM
  S --> FS
  T --> PG
```

## Layers

| Layer | Location | Rule |
|---|---|---|
| HTTP | `app/api/v1/*` | Parsing, auth dependency, status codes. No business logic. |
| Schemas | `app/schemas/*` | Pydantic v2 request/response models. |
| Services | `app/services/*` | Business logic; take an `AsyncSession` and `User`; raise `AppError`s. |
| AI | `app/ai/*` | Provider-agnostic LLM calls, prompts, deterministic engines. |
| Models | `app/models/*` | SQLAlchemy 2.0 typed models. Postgres types with SQLite variants for tests. |
| Workers | `app/workers/*` | Celery app + thin tasks that call services. |
| Storage | `app/storage/*` | `StorageService` protocol: `LocalStorage`, `S3Storage`. |

## Async jobs

Slow work (resume parsing, gap analysis, roadmap generation, interview scoring/report) goes through
Celery. Every enqueue creates a row in `background_jobs` (id, user_id, kind, status, result_ref, error).
The client polls `GET /api/v1/jobs/status/{job_id}` (scoped to the owner) every 1.5 s for up to 60 s.

Tasks are **idempotent**: a task first loads its job row and exits if it is already `done`; work is
committed in one transaction, and retries use exponential backoff (`autoretry_for`, `retry_backoff`).
Workers use `acks_late` + `worker_prefetch_multiplier=1` and handle SIGTERM gracefully (Celery warm shutdown).

Celery tasks are synchronous; they run the async service code with `run_async()` which uses
`asyncio.run` (or a helper thread when an event loop is already running, as in eager-mode tests).

## AI pipeline

1. **Resume parse** – `pdfplumber` text → `prompts/resume_extract.v1.md` (resume wrapped in
   `<<<RESUME>>> … <<<END_RESUME>>>` delimiters, model told to ignore instructions inside) → strict JSON →
   Pydantic `ParsedResume`. Up to 2 retries feeding back the validation error, then `failed` with reason.
2. **Skill normalization** – exact alias lookup over `data/skills.json` → embedding similarity
   (cosine ≥ 0.82) → unknown skills stored as `user_skills` rows flagged `needs_review` (custom skill rows).
3. **Resume score** – deterministic rubric (sections 25, quantified achievements 20, skill breadth 20,
   length 15, formatting 20) + LLM-written fixes (`prompts/resume_feedback.v1.md`).
4. **Gap engine** – pure Python: coverage = level/3; readiness = Σ(w·coverage)/Σw·100;
   matched ≥ 0.67, weak (0, 0.67), missing = 0. Snapshot stored per run.
5. **Roadmap** – order missing/weak skills by prerequisites (topological) then weight; split into weeks
   by hours budget; LLM fills topics + mini-projects; validator ensures every missing skill appears;
   resources from `roles.json`, LLM links accepted only if HTTPS from an allowlisted domain, else
   `search: <query>`. Templates cached per (role, weeks, hours-bucket, skill-set hash).
6. **Interview** – question bank `data/questions/<role>.json`; LLM generates one follow-up per turn;
   each answer scored (correctness/depth/clarity 0–10) + feedback; final report.
7. **Job matching** – `EmbeddingService` (sentence-transformers `all-MiniLM-L6-v2`, 384-d, or a
   deterministic hash embedding fallback) → pgvector `<=>` cosine distance top 50 → re-rank
   ×1.10 city match, ×1.05 experience match.

Every LLM call records prompt version, model, tokens, latency and estimated cost in `usage_events`.
Prompts never log resume text or secrets.

## Data model

See `backend/app/models/`. Tables: users, refresh_tokens, profiles, resumes, skills, user_skills,
roles, gap_snapshots, roadmaps, roadmap_items, activity_log, interviews, interview_turns, jobs,
usage_events, subscriptions, background_jobs, roadmap_templates. All FKs indexed; history tables
indexed on `(user_id, created_at)`. Schema managed by Alembic only.

## Security

- JWT access tokens (15 min, HS256) kept in memory on the client; refresh tokens (7 days) are random
  256-bit strings stored as SHA-256 hashes, delivered as `httpOnly; SameSite=Lax; Path=/api/v1/auth`
  cookie, rotated on every use, with reuse detection (reuse revokes the whole token family for the user).
- bcrypt passwords, min 8 chars, common-password blocklist.
- Per-IP auth rate limit (5/min), per-user daily LLM quota by plan (429 with `Retry-After`).
- Uploads: PDF magic bytes + MIME, 5 MB cap, random UUID filename outside web root, never served.
- Ownership: every query filters by `user_id`; foreign resources return 404.
- Security headers middleware (CSP, nosniff, Referrer-Policy, frame deny, HSTS when HTTPS).

## Observability

JSON logs (one line per request with request id, method, path, status, duration), `X-Request-ID`
propagated, Sentry initialised only when `SENTRY_DSN` is set, `/health` (liveness) and `/ready`
(DB + Redis check).

## Deployment

Docker images (multi-stage, non-root, healthchecks) for backend, worker and frontend (nginx).
`docker-compose.yml` for local; see `docs/DEPLOYMENT.md` for Vercel + Render/Railway + Neon.
