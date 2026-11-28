import { useState } from 'react';
import { api } from '../lib/api';

export default function Learn() {
  const [goal, setGoal] = useState('');
  const [skills, setSkills] = useState('');
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function submit(e) {
    e.preventDefault();
    setBusy(true); setError('');
    try {
      setPlan(await api('/ai/recommend', {
        method: 'POST',
        body: { goal, skills: skills.split(',').map((s) => s.trim()).filter(Boolean) },
      }));
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return (
    <>
      <h2>Skill gap & learning path</h2>
      <form className="card" onSubmit={submit}>
        <label>Your current skills</label>
        <input value={skills} onChange={(e) => setSkills(e.target.value)} placeholder="JavaScript, HTML, CSS" />
        <label>Your goal</label>
        <textarea rows={2} value={goal} onChange={(e) => setGoal(e.target.value)}
          placeholder="Become a machine learning engineer in 6 months" />
        <button disabled={busy || !goal.trim()}>{busy ? 'Thinking…' : 'Build my plan'}</button>
        {error && <p className="error">{error}</p>}
      </form>

      {plan && (
        <>
          <div className="card"><p>{plan.summary}</p></div>
          <div className="grid">
            {plan.gaps?.map((g) => (
              <div className="card" key={g.skill}>
                <strong>{g.skill}</strong> <span className="chip">{g.priority}</span>
                <p style={{ color: 'var(--muted)' }}>{g.why}</p>
              </div>
            ))}
          </div>
          <div className="card">
            <h3>Roadmap</h3>
            <ol>
              {plan.roadmap?.map((r, i) => (
                <li key={i}>{r.step}{r.resources?.length > 0 && <span style={{ color: 'var(--muted)' }}> — {r.resources.join(', ')}</span>}</li>
              ))}
            </ol>
          </div>
        </>
      )}
    </>
  );
}
