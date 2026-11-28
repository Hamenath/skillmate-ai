# SkillMate AI – Skill Finder Platform

Find collaborators by the skills they actually have, and get an AI-generated
skill-gap analysis and learning roadmap for any goal.

**Stack:** React (Vite) · Node.js / Express · Firebase Auth + Firestore · Anthropic Claude API

## Features
- Google sign-in via Firebase Auth
- Skill profiles stored in Firestore, with skill-based search (`array-contains`)
- **AI skill matching:** describe what you need in plain language; Claude extracts
  skills and ranks profiles with explanations
- **AI skill extraction:** auto-detect skills from a bio
- **Learning path:** skill-gap analysis and a step-by-step roadmap toward a goal

## Architecture
```
client/   React SPA (Vite) – Firebase Auth on the client, calls the API with ID tokens
server/   Express API – verifies Firebase ID tokens, reads/writes Firestore,
          calls Claude (AI features). API key never reaches the browser.
firestore.rules  Security rules: users may only write their own profile.
```

## Getting started
1. Create a Firebase project; enable **Google** sign-in and **Firestore**.
2. Copy `firestore.rules` into the Firestore Rules console (or deploy with the Firebase CLI).
3. Download a service account key → save as `server/serviceAccountKey.json`.
4. `cp server/.env.example server/.env` and set `ANTHROPIC_API_KEY`.
5. `cp client/.env.example client/.env` and fill in the Firebase web config.
6. Install and run:
   ```bash
   npm install
   npm run dev --workspace server     # API on :5000
   npm run dev --workspace client     # app on :5173
   ```

## API
| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/profiles/me` | ✓ | Get own profile |
| PUT | `/api/profiles/me` | ✓ | Create/update own profile |
| GET | `/api/profiles?skill=` | ✓ | Search profiles by skill |
| POST | `/api/ai/match` | ✓ | Match profiles to a natural-language need |
| POST | `/api/ai/extract-skills` | ✓ | Extract skills from text |
| POST | `/api/ai/recommend` | ✓ | Skill gaps + roadmap for a goal |

## Roadmap
- Vector embeddings for semantic matching at scale
- Endorsements and verified skills
- Messaging between matched users
