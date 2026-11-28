# Decisions made on the owner's behalf

Each entry: decision · why · how to reverse.

1. **Existing prototype moved to `legacy/`, not deleted.** The directory was not empty: it held an
   Express + Firebase + Anthropic prototype for a different product shape (peer skill matching).
   Moving it keeps history and code available without mixing stacks. Reverse: `git rm -r legacy/`.
2. **Python 3.11, dependencies pinned with `uv.lock`.** Spec says 3.11+; 3.11 is the most widely
   supported by ML wheels. `uv` gives a reproducible lock file and fast CI.
3. **Extra table `background_jobs`.** The spec requires a generic job-status endpoint scoped to the
   user. Celery's result backend does not know job ownership and is lost when Redis is flushed, so
   job state lives in Postgres. Celery is still the executor.
4. **Extra table `roadmap_templates`.** Implements the "cache roadmap templates per (role, weeks,
   hours) bucket" requirement durably (key also includes a hash of the gap skill set so a cached plan
   always covers the user's missing skills).
5. **Custom (unknown) skills** are stored as rows in `skills` with `category = "custom"` and
   `is_custom = true`, and `user_skills.needs_review = true`. This keeps `user_skills.skill_id` a
   real FK as specified.
6. **Embeddings default to the hash fallback in docker-compose** (`EMBEDDING_PROVIDER=hash`).
   sentence-transformers pulls ~1 GB of PyTorch and downloads the model from HuggingFace, which was
   blocked in the build environment. It is an optional dependency group (`uv sync --extra ml`) and a
   Docker build arg (`INSTALL_ML=true`); set `EMBEDDING_PROVIDER=sentence-transformers` to use it.
   Both produce 384-d vectors, so the `vector(384)` column is unchanged. Re-run `make embed-jobs`
   after switching.
7. **LLM provider defaults to `mock`.** No API keys were available. The mock is deterministic,
   derived from the input text (it really extracts skills from the resume via the taxonomy) — it does
   not return the same canned resume for every input. The UI shows a "demo AI" badge when mock is active.
8. **Refresh token transport:** httpOnly cookie `sm_refresh`, `SameSite=Lax`, `Path=/api/v1/auth`,
   `Secure` when `COOKIE_SECURE=true`. The access token is returned in the JSON body and kept in memory.
   `POST /auth/refresh` also accepts `{"refresh_token": ...}` in the body for non-browser clients.
   Reuse of a rotated token revokes all of that user's refresh tokens.
9. **Rate limiting** is implemented in-house (fixed window) with Redis storage and an in-memory
   fallback, instead of adding slowapi, so limits work identically in tests and production and the
   429 uses the standard error shape.
10. **LLM quota counts actual LLM calls** (`usage_events` of kind `llm_call` per UTC day). LLM-triggering
    routes (resume upload, roadmap, interview start/answer) check `used + expected_calls <= limit` before
    enqueueing and return 429 `quota_exceeded`. Gap analysis is LLM-free and not limited.
11. **Curated resources** in `roles.json` point at official documentation and well-known free courses.
    Where no specific page is curated, the resource is a search link (`search: <query>`), never an
    invented URL.
12. **shadcn/ui components are vendored by hand** into `frontend/src/components/ui` (the shadcn CLI
    copies the same Radix-based source; running it needs interactive input).
13. **Interview length:** 5 questions per session (3 from the bank + LLM follow-ups interleaved);
    configurable with `INTERVIEW_QUESTIONS`.
14. **Job importer** is a CLI (`python -m app.cli import-jobs file.{csv,json}`) rather than an HTTP
    endpoint, since there is no admin role in v1.
15. **Time zone:** streaks and quotas use UTC dates in v1.
16. **E2E tests** run against a live stack (local processes or docker compose), not SQLite.
17. **Gap thresholds:** the spec's "matched ≥ 0.67" is read as "≥ 2/3": coverage is compared after
    rounding to 2 decimals, so level 2 (2/3 = 0.6667) is *matched* and level 1 (0.33) is *weak*. Read
    literally, only level 3 could ever match, which defeats the purpose of a 0–3 scale.
18. **Frontend dependency upgrades for security:** `npm audit` flagged react-router 6 (open-redirect
    advisories fixed only in 7.18+), zod < 4.6.6 and postcss. Upgraded to react-router-dom 7.18.5, zod 4.6.7
    (+ @hookform/resolvers 7 / react-hook-form 7.92) and postcss 8.5.33. The stack spec named the libraries,
    not versions, so this stays within it.
19. **CSRF defence in depth:** `/auth/refresh` and `/auth/logout` reject browser requests whose `Origin` is
    neither the API's own origin nor in `CORS_ORIGINS`. Combined with `SameSite=Lax` and the refresh endpoint
    only returning tokens in the body, cross-site requests cannot use the cookie.
20. **Same-origin API in every deployment:** nginx (compose) and Vercel rewrites proxy `/api/*`, so the refresh
    cookie is first-party. `COOKIE_SAMESITE=none` + `COOKIE_SECURE=true` is supported for split-origin setups.
21. **Optional Postgres test run:** the default suite uses SQLite (spec). Setting `TEST_DATABASE_URL` runs the
    same suite on Postgres + pgvector; CI does both so the pgvector `<=>` query path is tested.
22. **Seed on start in compose** (`SEED_ON_START=true`) so the README quick start is three commands; it is off by
    default elsewhere (production runs `python -m app.cli seed` once). Seeding is idempotent.
23. **Docker builds accept an optional CA** via a BuildKit secret (`EXTRA_CA_FILE`), a no-op otherwise. Needed to
    build behind TLS-intercepting proxies (including the environment this was built in).
24. **Production storage is S3-compatible** in the Render blueprint because the API and worker run on separate
    machines without a shared disk; the image always includes the `s3` extra (boto3).
25. **SQL bound parameters are hidden from error messages outside development** (`hide_parameters=True`), so
    resume content can never leak into logs through a database error.
