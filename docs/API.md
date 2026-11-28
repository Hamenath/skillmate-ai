# SkillMate AI — API

- **Interactive docs (Swagger UI):** http://localhost:8000/docs · **ReDoc:** http://localhost:8000/redoc
- **OpenAPI JSON:** http://localhost:8000/api/v1/openapi.json
- Base path: `/api/v1`. Through the frontend (nginx / Vite) the same API is served same-origin at
  `http://localhost:8080/api/v1`.

## Conventions

| Topic | Rule |
|---|---|
| Auth | `Authorization: Bearer <access_token>` on every route except `/auth/*`, `/health`, `/ready`. Access tokens live 15 min. |
| Refresh | `POST /auth/refresh` reads the `sm_refresh` httpOnly cookie (browsers) or `{"refresh_token": "..."}` (other clients). Tokens rotate on every use; reusing an old one revokes all sessions (401 `refresh_token_reused`). |
| Ownership | Other users' resources return **404**, never 403. |
| Errors | Always `{"error": {"code": "...", "message": "...", "details": ...}}`. |
| Async work | Slow operations return **202** with `{"job_id", "status", "resource_type", "resource_id"}`. Poll `GET /jobs/status/{job_id}` until `status` is `done` or `failed` (`error` holds a readable reason). |
| Pagination | `?limit=` (1–100, default 20) and `?offset=`; responses are `{"items", "total", "limit", "offset"}`. |
| Rate limits | Auth routes: 5/min/IP (refresh: 20/min) → 429 `rate_limited` with `Retry-After`. AI routes: daily quota by plan (free 20, pro 200 LLM calls) → 429 `quota_exceeded`. |
| Request IDs | Send `X-Request-ID` to correlate logs; every response echoes one. |

## Endpoints

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register` | `{name, email, password}` → 201 tokens + cookie |
| POST | `/auth/login` | `{email, password}` |
| POST | `/auth/refresh` | cookie or body; rotates |
| POST | `/auth/logout` | revokes the refresh token, clears cookie → 204 |
| GET | `/auth/me` | current user |
| GET | `/auth/google/callback?code=` | optional Google OAuth (see DEPLOYMENT.md) |
| GET/PUT | `/profile` | education, experience level, target role, cities; also returns AI usage today |
| GET | `/roles`, `/roles/{slug}` | role catalogue; detail has weighted skills, resources, prerequisites, projects |
| POST | `/resumes` | multipart `file` (PDF by magic bytes, ≤ 5 MB) → 202 job |
| GET | `/resumes`, `/resumes/{id}` | list (paginated) / detail with `parsed_json`, `score`, `feedback_json.rubric/fixes/skills` |
| DELETE | `/resumes/{id}` | deletes row and file → 204 |
| POST | `/gaps/analyze` | `{role_slug}` → 202 job (deterministic, no LLM) |
| GET | `/gaps/latest?role_slug=`, `/gaps/history` | snapshot / readiness history |
| POST | `/roadmaps` | `{role_slug, weeks (1–24), hours_per_week (1–60)}` → 202 job |
| GET | `/roadmaps/latest` | weeks → items (+ mini-project item per week), completion |
| PATCH | `/roadmap-items/{id}` | `{completed: bool}`; logs activity, returns completion + streak |
| GET | `/progress/summary` | readiness trend, streak, completion %, next items, last interview |
| POST | `/interviews` | `{role_slug}` → 201 interview with first question |
| POST | `/interviews/{id}/answer` | `{answer}` → 202 job (scores answer, adds next question or final report) |
| GET | `/interviews`, `/interviews/{id}`, `/interviews/{id}/report` | report is 409 until completed |
| GET | `/jobs/matches?city=` | ranked matches with `similarity`, `score`, `fit_percent`, boosts, matched/missing skills |
| GET | `/jobs/{id}` | job detail |
| GET | `/jobs/status/{job_id}` | async job status |
| GET | `/users/me/export` | all my data as a JSON download |
| DELETE | `/users/me` | hard-deletes the account, all rows and all files → 204 |
| GET | `/health`, `/ready` | liveness; readiness checks DB + Redis |

## Examples

```bash
API=http://localhost:8000/api/v1
TOKEN=$(curl -s -X POST $API/auth/register -H 'content-type: application/json' \
  -d '{"name":"Asha","email":"asha@example.com","password":"Str0ng-pass"}' | jq -r .access_token)

curl -s -X PUT $API/profile -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"education":"B.Tech CSE","experience_level":"fresher","target_role_slug":"ml-engineer","preferred_cities":["Bangalore","Remote"]}'

JOB=$(curl -s -X POST $API/resumes -H "Authorization: Bearer $TOKEN" \
  -F 'file=@backend/tests/fixtures/sample_resume.pdf;type=application/pdf' | jq -r .job_id)
curl -s $API/jobs/status/$JOB -H "Authorization: Bearer $TOKEN"
# {"job_id":"…","kind":"resume_parse","status":"done","resource_type":"resume","resource_id":"…","error":null,…}

curl -s -X POST $API/gaps/analyze -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' -d '{"role_slug":"ml-engineer"}'
curl -s $API/gaps/latest -H "Authorization: Bearer $TOKEN" | jq '{readiness, missing: [.missing[].name]}'
```

Error example (non-PDF upload):

```json
HTTP/1.1 415 Unsupported Media Type
{"error": {"code": "invalid_pdf", "message": "The file content is not a valid PDF", "details": null}}
```

Quota example:

```json
HTTP/1.1 429 Too Many Requests
Retry-After: 36226
{"error": {"code": "quota_exceeded", "message": "Daily AI quota reached (20 calls/day on the free plan). Try again tomorrow.",
           "details": {"limit": 20, "used": 19, "reset_in_seconds": 36226}}}
```
