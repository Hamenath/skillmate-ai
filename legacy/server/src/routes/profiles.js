import { Router } from 'express';
import { db } from '../firebase.js';
import { requireAuth } from '../middleware/auth.js';

const router = Router();
const col = db.collection('profiles');
const norm = (s) => s.trim().toLowerCase();

router.get('/me', requireAuth, async (req, res) => {
  const doc = await col.doc(req.user.uid).get();
  res.json(doc.exists ? { id: doc.id, ...doc.data() } : null);
});

router.put('/me', requireAuth, async (req, res) => {
  const { name, headline = '', bio = '', location = '', skills = [], contact = '' } = req.body;
  if (!name) return res.status(400).json({ error: 'Name is required' });
  const clean = [...new Set(skills.map((s) => String(s).trim()).filter(Boolean))].slice(0, 30);
  const data = {
    name, headline, bio, location, contact,
    skills: clean,
    skillsLower: clean.map(norm),
    updatedAt: new Date().toISOString(),
  };
  await col.doc(req.user.uid).set(data, { merge: true });
  res.json({ id: req.user.uid, ...data });
});

// Keyword search: ?skill=react
router.get('/', requireAuth, async (req, res) => {
  const skill = req.query.skill ? norm(String(req.query.skill)) : null;
  let q = col.limit(50);
  if (skill) q = col.where('skillsLower', 'array-contains', skill).limit(50);
  const snap = await q.get();
  res.json(snap.docs.map((d) => ({ id: d.id, ...d.data() })));
});

router.get('/:id', requireAuth, async (req, res) => {
  const doc = await col.doc(req.params.id).get();
  if (!doc.exists) return res.status(404).json({ error: 'Not found' });
  res.json({ id: doc.id, ...doc.data() });
});

export default router;
