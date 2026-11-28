# SkillMate AI — Build checklist

Status legend: [ ] todo · [x] done · [!] blocked (see note)

## Phase A — Scaffold
- [ ] Repo layout, .gitignore, .env.example, Makefile
- [ ] FastAPI skeleton, pydantic-settings config, JSON logging, request IDs, error shape
- [ ] /health, /ready
- [ ] docker-compose (postgres+pgvector, redis, backend, worker, frontend)

## Phase B — Data
- [ ] SQLAlchemy models (all tables)
- [ ] Alembic initial migration (pgvector extension)
- [ ] data/skills.json (300+), roles.json (12+), questions (15+/role), sample_jobs.json (50+)
- [ ] `make seed` idempotent

## Phase C — Auth
- [ ] register/login/refresh/logout/me, bcrypt, JWT, rotated hashed refresh tokens, reuse detection
- [ ] Auth rate limit
- [ ] Tests

## Phase D — Profile, roles, resumes
- [ ] Profile + roles API
- [ ] StorageService (local + S3)
- [ ] Resume upload (magic bytes, 5 MB), background_jobs, job status endpoint
- [ ] Celery app + parse task
- [ ] LLMClient + mock/gemini/openai providers, prompt files, usage_events
- [ ] Resume parser with validation retries, scoring rubric

## Phase E — Gaps
- [ ] Skill normalizer (alias → embedding ≥ 0.82 → flagged unknown)
- [ ] Gap engine (≥95% coverage)
- [ ] Gap API + snapshots

## Phase F — Roadmap & progress
- [ ] Roadmap generator + validator + template cache
- [ ] Roadmap API, roadmap item toggle
- [ ] Progress summary, streaks

## Phase G — Interview
- [ ] Question bank, follow-ups, rubric scoring, final report

## Phase H — Jobs
- [ ] EmbeddingService, pgvector matching + re-rank, importer CLI

## Phase I — Frontend
- [ ] All pages, async status hook, tests, Playwright smoke

## Phase J — Hardening
- [ ] Security headers, LLM quota, account deletion, data export

## Phase K — Ship
- [ ] CI, Dockerfiles, DEPLOYMENT/API/PRIVACY docs, README, final QA

## Status notes
