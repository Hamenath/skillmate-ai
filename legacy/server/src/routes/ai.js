import { Router } from 'express';
import { db } from '../firebase.js';
import { requireAuth } from '../middleware/auth.js';
import { matchProfiles, recommendSkills, extractSkills } from '../services/ai.js';

const router = Router();

router.post('/match', requireAuth, async (req, res, next) => {
  try {
    const { query } = req.body;
    if (!query?.trim()) return res.status(400).json({ error: 'Query is required' });
    const snap = await db.collection('profiles').limit(200).get();
    const profiles = snap.docs.map((d) => ({ id: d.id, ...d.data() }))
      .filter((p) => p.id !== req.user.uid);
    const byId = Object.fromEntries(profiles.map((p) => [p.id, p]));
    const result = await matchProfiles(query, profiles);
    res.json({
      extractedSkills: result.extractedSkills || [],
      matches: (result.matches || []).filter((m) => byId[m.id])
        .map((m) => ({ ...m, profile: byId[m.id] })),
    });
  } catch (e) { next(e); }
});

router.post('/recommend', requireAuth, async (req, res, next) => {
  try {
    const { goal, skills } = req.body;
    if (!goal?.trim()) return res.status(400).json({ error: 'Goal is required' });
    res.json(await recommendSkills(skills || [], goal));
  } catch (e) { next(e); }
});

router.post('/extract-skills', requireAuth, async (req, res, next) => {
  try {
    if (!req.body.text?.trim()) return res.status(400).json({ error: 'Text is required' });
    res.json(await extractSkills(req.body.text));
  } catch (e) { next(e); }
});

export default router;
