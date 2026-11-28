import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import { useAuth } from '../AuthContext';

const empty = { name: '', headline: '', location: '', bio: '', contact: '', skills: [] };

export default function Profile() {
  const { user } = useAuth();
  const [form, setForm] = useState(empty);
  const [skillsText, setSkillsText] = useState('');
  const [status, setStatus] = useState('');
  const [extracting, setExtracting] = useState(false);

  useEffect(() => {
    api('/profiles/me').then((p) => {
      if (p) { setForm({ ...empty, ...p }); setSkillsText((p.skills || []).join(', ')); }
      else setForm((f) => ({ ...f, name: user.displayName || '' }));
    }).catch((e) => setStatus(e.message));
  }, [user]);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function extract() {
    setExtracting(true); setStatus('');
    try {
      const { skills } = await api('/ai/extract-skills', { method: 'POST', body: { text: form.bio } });
      setSkillsText(skills.join(', '));
    } catch (e) { setStatus(e.message); }
    finally { setExtracting(false); }
  }

  async function save(e) {
    e.preventDefault(); setStatus('');
    const skills = skillsText.split(',').map((s) => s.trim()).filter(Boolean);
    try { await api('/profiles/me', { method: 'PUT', body: { ...form, skills } }); setStatus('Saved ✓'); }
    catch (err) { setStatus(err.message); }
  }

  return (
    <form className="card" onSubmit={save}>
      <h2>Your profile</h2>
      <label>Name</label><input value={form.name} onChange={set('name')} required />
      <label>Headline</label><input value={form.headline} onChange={set('headline')} placeholder="Full-stack developer" />
      <label>Location</label><input value={form.location} onChange={set('location')} />
      <label>Bio / experience</label>
      <textarea rows={5} value={form.bio} onChange={set('bio')} />
      <button type="button" onClick={extract} disabled={!form.bio.trim() || extracting}>
        {extracting ? 'Extracting…' : 'Auto-detect skills from bio'}
      </button>
      <label>Skills (comma separated)</label>
      <input value={skillsText} onChange={(e) => setSkillsText(e.target.value)} />
      <label>Contact (optional)</label><input value={form.contact} onChange={set('contact')} />
      <button type="submit">Save profile</button>
      {status && <p>{status}</p>}
    </form>
  );
}
