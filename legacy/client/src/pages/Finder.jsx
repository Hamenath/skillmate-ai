import { useState } from 'react';
import { api } from '../lib/api';

export default function Finder() {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function search(e) {
    e.preventDefault();
    setBusy(true); setError('');
    try { setResult(await api('/ai/match', { method: 'POST', body: { query } })); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return (
    <>
      <h2>Find talent</h2>
      <form className="card" onSubmit={search}>
        <label>Describe what you need</label>
        <textarea rows={3} value={query} onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g. A frontend developer who knows React, accessibility and Firebase" />
        <button disabled={busy || !query.trim()}>{busy ? 'Matching…' : 'Find matches'}</button>
        {error && <p className="error">{error}</p>}
      </form>

      {result?.extractedSkills?.length > 0 && (
        <div className="chips">{result.extractedSkills.map((s) => <span key={s} className="chip">{s}</span>)}</div>
      )}

      <div className="grid">
        {result?.matches?.map((m) => (
          <div className="card" key={m.id}>
            <h3 style={{ margin: '0 0 4px' }}>{m.profile.name}</h3>
            <p style={{ color: 'var(--muted)', margin: '0 0 8px' }}>{m.profile.headline}</p>
            <span className="score">{m.score}% match</span>
            <p>{m.reason}</p>
            <div className="chips">{m.profile.skills?.map((s) => <span key={s} className="chip">{s}</span>)}</div>
          </div>
        ))}
      </div>
      {result && result.matches.length === 0 && <p>No strong matches yet. Try broader terms.</p>}
    </>
  );
}
