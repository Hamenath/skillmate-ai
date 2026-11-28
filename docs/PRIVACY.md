# Privacy

SkillMate AI processes resumes, which contain personal data (name, contact details, education, work history).
This document describes what we store, why, for how long, and how users stay in control.

## What we store

| Data | Where | Purpose |
|---|---|---|
| Name, email, bcrypt password hash, plan | `users` | account and login |
| Hashed refresh tokens (SHA-256), expiry, revocation time | `refresh_tokens` | session management; raw tokens are never stored |
| Education, experience level, target role, preferred cities | `profiles` | tailoring analyses and job matches |
| Uploaded resume PDF | object storage / private disk, random UUID name | re-parsing; never served publicly |
| Parsed resume JSON, score, feedback | `resumes` | resume page and skill extraction |
| Skills and levels | `user_skills` | gap analysis |
| Gap snapshots, roadmaps, roadmap progress, daily activity | `gap_snapshots`, `roadmaps`, `roadmap_items`, `activity_log` | progress tracking and streaks |
| Interview questions, answers, scores, report | `interviews`, `interview_turns` | interview practice |
| Usage events: prompt version, model, token counts, latency, cost | `usage_events` | quotas and cost control — **no prompt or resume text** |
| Background job status | `background_jobs` | async progress |

We do **not** store raw LLM responses as trusted data (all model output is schema-validated before use), and
application logs never contain resume text, passwords, tokens or API keys (log fields with those names are
redacted, and request bodies are not logged).

## Third parties

- **LLM provider** (only if configured: Google Gemini or OpenAI). Resume text, answers and derived data are sent
  to the provider to perform the user's request. With the default `mock` provider nothing leaves the server.
  Use provider settings / enterprise agreements that disable training on API data.
- **Hosting:** database (Neon), object storage (S3/R2), compute (Render/Railway, Vercel).
- **Sentry** (optional): error reports with `send_default_pii=False`.

## No training on user data

SkillMate AI never uses user data to train or fine-tune models, and never sells or shares it for advertising.

## Retention

| Data | Retention |
|---|---|
| Account and everything linked to it | until the user deletes the account |
| Resume files | until the resume or the account is deleted |
| Refresh tokens | 7 days (expired rows can be purged at any time) |
| Usage events | while the account exists (needed for quotas); deleted with the account |
| Backups (Neon PITR) | per provider window (typically ≤ 7 days on free plans), then gone |

## User rights and controls

- **Export:** Settings → *Export my data* (`GET /api/v1/users/me/export`) downloads all stored data as JSON.
- **Delete a resume:** Resume page → delete (`DELETE /api/v1/resumes/{id}`) removes the row and the file.
- **Delete account:** Settings → *Delete account* (`DELETE /api/v1/users/me`) immediately and permanently
  deletes the user, every owned row (profile, skills, snapshots, roadmaps, interviews, activity, usage events,
  background jobs, refresh tokens) and all uploaded files. This is covered by an automated test.

## Security measures

bcrypt password hashing; short-lived JWTs held in memory; rotated, hashed refresh tokens in httpOnly cookies with
reuse detection; per-IP auth rate limits; strict ownership checks (other users' data returns 404); PDF validation by
magic bytes with a size cap; optional malware scan hook; files stored under random names outside the web root;
TLS in transit (HTTPS + HSTS) and provider encryption at rest; security headers (CSP, nosniff, frame-deny,
referrer policy); prompt-injection defences (untrusted text delimited and neutralised, outputs schema-validated,
scores computed deterministically).

## Sample data

Job listings shipped with the app (`data/sample_jobs.json`) are synthetic and labelled as sample data; companies
named "(Sample)" are fictional. The fixture resumes in `backend/tests/fixtures` describe fictional people.
