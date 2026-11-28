# SkillMate AI — Product Requirements

## Problem

Students and freshers in India apply to hundreds of roles with resumes that do not show
what recruiters screen for, and they do not know which skills separate them from a
target role. Generic advice ("learn DSA", "build projects") is not tied to their resume,
their target role, or the hours they actually have. Mock interviews with humans are scarce
and expensive.

## Users

| Persona | Description | Primary need |
|---|---|---|
| Final-year student | B.Tech / BCA / MCA, 0 years experience, 1–2 internships | "Am I ready for an ML Engineer role? What should I learn first?" |
| Fresher job-seeker | Graduated, 0–1 year experience, applying actively | Better resume score, interview practice, relevant job leads |
| Junior switcher | 1–3 years, moving e.g. QA → Backend | Gap list and a realistic plan that fits 6–10 hrs/week |

Secondary (post-v1): college placement cells (B2B dashboard).

## Goals (v1)

1. Turn a PDF resume into structured data (skills, projects, education, experience) in < 60 s.
2. Score the resume 0–100 with a transparent rubric and concrete fixes.
3. Compute a deterministic, explainable readiness % for a target role (matched / weak / missing).
4. Generate a week-by-week roadmap that covers **every** missing skill, uses free resources,
   and has one mini-project per stage.
5. Track progress (checkboxes, streaks, readiness over time) to drive weekly retention.
6. Text mock interview with rubric scoring (correctness, depth, clarity) and a final report.
7. Rank jobs by resume–job embedding similarity with city/experience boosts.
8. Run fully without API keys (mock LLM) so the product is demoable and testable offline.

## Non-goals (v1)

- Voice / video interviews.
- Billing and payments (the `subscriptions` table exists, no checkout).
- Scraping live job boards (sample dataset + CSV/JSON importer only).
- Recruiter-facing features, applicant tracking.
- Training or fine-tuning models on user data (explicitly forbidden — see PRIVACY.md).
- Mobile apps (responsive web down to 360 px instead).

## Key user flow

Register → Onboarding (education, target role, cities) → Upload resume → see score + fixes →
Run gap analysis → Generate roadmap → tick topics weekly → mock interview → view job matches.

## Success metrics

| Metric | Target (90 days after launch) |
|---|---|
| Activation: % of sign-ups that complete resume upload + gap analysis | ≥ 60% |
| Week-4 retention (≥1 roadmap item completed in week 4) | ≥ 25% |
| Median readiness gain after 4 weeks of roadmap activity | +15 points |
| Mock interviews completed per active user / month | ≥ 2 |
| Resume parse success rate | ≥ 97% |
| p95 resume parse latency | < 30 s |
| LLM cost per monthly active user | < $0.10 (free plan) |

## Guardrails

- Users can delete their account and all files at any time; export their data as JSON.
- Resume text is treated as untrusted input to the LLM (prompt-injection defence).
- Free plan: 20 LLM calls/day; Pro: 200/day.

## Release scope

See `TODO.md` for phase breakdown and `docs/ARCHITECTURE.md` for design.
