import Anthropic from '@anthropic-ai/sdk';

const client = new Anthropic(); // reads ANTHROPIC_API_KEY
const MODEL = process.env.ANTHROPIC_MODEL || 'claude-sonnet-5-5';

async function askJSON(system, user, maxTokens = 2048) {
  const msg = await client.messages.create({
    model: MODEL,
    max_tokens: maxTokens,
    system: `${system}\nRespond with valid JSON only, no prose or code fences.`,
    messages: [{ role: 'user', content: user }],
  });
  const text = msg.content.filter((b) => b.type === 'text').map((b) => b.text).join('');
  const json = text.slice(text.indexOf('{'), text.lastIndexOf('}') + 1);
  return JSON.parse(json);
}

/** Rank candidate profiles against a natural-language need. */
export function matchProfiles(query, profiles) {
  const compact = profiles.map((p) => ({
    id: p.id, name: p.name, headline: p.headline, skills: p.skills, location: p.location,
  }));
  return askJSON(
    'You are SkillMate AI, a skill-matching engine. Given a request and candidate profiles, pick the best matches.',
    `Request: "${query}"\n\nCandidates:\n${JSON.stringify(compact)}\n\n` +
      'Return {"extractedSkills": string[], "matches": [{"id": string, "score": 0-100, "reason": string}]} ' +
      'with at most 10 matches sorted by score desc. Only include candidates with score >= 40.',
  );
}

/** Suggest skills to learn and a short roadmap toward a goal. */
export function recommendSkills(currentSkills, goal) {
  return askJSON(
    'You are SkillMate AI, a career and learning advisor.',
    `Current skills: ${JSON.stringify(currentSkills)}\nGoal: "${goal}"\n\n` +
      'Return {"gaps": [{"skill": string, "priority": "high"|"medium"|"low", "why": string}], ' +
      '"roadmap": [{"step": string, "resources": string[]}], "summary": string}. Max 6 gaps, 5 steps.',
  );
}

/** Extract a clean skill list from free-text bio/resume. */
export function extractSkills(text) {
  return askJSON(
    'You extract professional skills from text.',
    `Text:\n${text.slice(0, 8000)}\n\nReturn {"skills": string[]} with concise, canonical skill names (max 25).`,
    1024,
  );
}
