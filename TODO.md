# SkillMate AI — Build checklist

Status legend: [ ] todo · [x] done · [!] blocked (see note)

## Phase A — Scaffold
- [x] Repo layout, .gitignore, .env.example, Makefile
- [x] FastAPI skeleton, pydantic-settings config, JSON logging, request IDs, error shape
- [x] /health, /ready
- [x] docker-compose (postgres+pgvector, redis, backend, worker, frontend)

## Phase B — Data
- [x] SQLAlchemy models (all tables)
- [x] Alembic initial migration (pgvector extension)
- [x] data/skills.json (300+), roles.json (12+), questions (15+/role), sample_jobs.json (50+)
- [x] `make seed` idempotent

## Phase C — Auth
- [x] register/login/refresh/logout/me, bcrypt, JWT, rotated hashed refresh tokens, reuse detection
- [x] Auth rate limit
- [x] Tests

## Phase D — Profile, roles, resumes
- [x] Profile + roles API
- [x] StorageService (local + S3)
- [x] Resume upload (magic bytes, 5 MB), background_jobs, job status endpoint
- [x] Celery app + parse task
- [x] LLMClient + mock/gemini/openai providers, prompt files, usage_events
- [x] Resume parser with validation retries, scoring rubric

## Phase E — Gaps
- [x] Skill normalizer (alias → embedding ≥ 0.82 → flagged unknown)
- [x] Gap engine (≥95% coverage)
- [x] Gap API + snapshots

## Phase F — Roadmap & progress
- [x] Roadmap generator + validator + template cache
- [x] Roadmap API, roadmap item toggle
- [x] Progress summary, streaks

## Phase G — Interview
- [x] Question bank, follow-ups, rubric scoring, final report

## Phase H — Jobs
- [x] EmbeddingService, pgvector matching + re-rank, importer CLI

## Phase I — Frontend
- [x] All pages, async status hook, tests, Playwright smoke

## Phase J — Hardening
- [x] Security headers, LLM quota, account deletion, data export

## Phase K — Ship
- [x] CI, Dockerfiles, DEPLOYMENT/API/PRIVACY docs, README, final QA

## Status notes

- **A** Scaffold, config, JSON logging, request IDs, health/ready, Docker + compose. Backend image builds and all
  five compose services report healthy.
- **B** 18 tables via one Alembic migration (verified on Postgres + pgvector and SQLite; `alembic check` clean).
  Seed: 382 skills, 14 roles, 230 questions, 56 sample jobs; second `make seed` creates nothing.
- **C** Auth with rotation + reuse detection, sliding-window rate limit. Tests green.
- **D** Resume pipeline end-to-end with the mock provider; Gemini/OpenAI providers tested with mocked HTTP only.
- **E** Gap engine 100% covered. Spec threshold 0.67 interpreted as 2/3 (DECISIONS #17).
- **F** Roadmaps always cover every missing skill (validated + unit-tested), template cache, streaks.
- **G** 5-question interviews (bank / follow-up alternating), rubric scores, report with 3-item study plan.
- **H** pgvector cosine top-50 + re-rank; numpy fallback on SQLite. Importer CLI for CSV/JSON.
- **I** All pages, dark mode, 360 px layout, Vitest (24 tests), Playwright smoke passes against compose.
- **J** Origin check on cookie endpoints, COOKIE_SAMESITE, prod JWT secret length, SQL params hidden from logs,
  `pip-audit` clean, `npm audit` clean after upgrading react-router (v7), zod (v4) and postcss.
- **K** CI workflow, Render blueprint, Vercel rewrite template, docs, README with screenshots.

Backend was built phase by phase but the phase commits were made once each phase's tests passed, so
intermediate commits (A–H) are not individually runnable; `main`/branch HEAD is.

Known gaps (not blockers): Gemini/OpenAI never called live (no keys in the build environment);
sentence-transformers not exercised (Hugging Face blocked); GitHub Actions workflow not yet run on GitHub.
