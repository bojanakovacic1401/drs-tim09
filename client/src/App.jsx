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
      <p className="eyebrow">DRS 2026/2027 · Etapa 8</p>
      <h1>Planinarske staze i usponi</h1>
      <p>Pronađi svoju sledeću planinarsku stazu.</p>
      <AuthPanel />
      <section>
        <h2>Status sistema</h2>
        <div className="status"><span>Client</span><strong className="up">Dostupan</strong></div>
        {Object.entries({ engine: 'Engine', database: 'PostgreSQL', redis: 'Redis' }).map(([key, name]) => {
          const state = health?.components?.[key];
          return <div className="status" key={key}><span>{name}</span><strong className={state || ''}>{state === 'up' ? 'Dostupan' : state === 'down' ? 'Nedostupan' : 'Nepoznato'}</strong></div>;
        })}
        {error && <p role="alert">{error}</p>}
        <button disabled={loading} onClick={refresh}>{loading ? 'Provera...' : 'Proveri ponovo'}</button>
      </section>
    </main>
  );
}
