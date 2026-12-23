import { useEffect, useState } from 'react';
import { getHealth } from './services/healthService';
import AuthPanel from './components/AuthPanel';

export default function App() {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function refresh() {
    setLoading(true);
    setError('');
    try {
      setHealth(await getHealth());
    } catch {
      setHealth(null);
      setError('Engine trenutno nije dostupan. Proveri kontejnere.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { refresh(); }, []);

  return (
    <main>
      <header className="site-header">
        <div className="brand-mark" aria-hidden="true"><svg viewBox="0 0 60 48" fill="none"><path d="M4 41 23 8 42 41M26 41 40 17 56 41" stroke="currentColor" strokeWidth="4" strokeLinejoin="round"/><path d="m16 20 7 6 7-6" stroke="currentColor" strokeWidth="3"/></svg></div>
        <div><p className="eyebrow">ISTRAŽI · ZABELEŽI · PODELI</p>
          <h1>Planinarske staze i usponi</h1>
          <p className="header-copy">Pronađi novu rutu i sačuvaj priče sa svojih uspona.</p></div>
      </header>
      <AuthPanel />
      <details className="system-status">
        <summary>Status sistema</summary>
        <div className="status"><span>Client</span><strong className="up">Dostupan</strong></div>
        {Object.entries({ engine: 'Engine', database: 'PostgreSQL', redis: 'Redis' }).map(([key, name]) => {
          const state = health?.components?.[key];
          return <div className="status" key={key}><span>{name}</span><strong className={state || ''}>{state === 'up' ? 'Dostupan' : state === 'down' ? 'Nedostupan' : 'Nepoznato'}</strong></div>;
        })}
        {error && <p role="alert">{error}</p>}
        <button disabled={loading} onClick={refresh}>{loading ? 'Provera...' : 'Proveri ponovo'}</button>
      </details>
      <footer className="site-footer">DRS 2026/2027 · Planinarske staze · Etapa 95%</footer>
    </main>
  );
}
