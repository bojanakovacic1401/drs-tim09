import { useCallback, useEffect, useState } from 'react';
import { getStatistics, getReports, getWeatherStatus, generateReport, downloadReport } from '../services/platformService';
import { useResource, useAction, Pager } from './ActivityCommon';

const states = { PENDING: 'Čeka obradu', PROCESSING: 'Generisanje', DONE: 'Spreman', FAILED: 'Neuspešno' };
const breakerStates = { CLOSED: 'Dostupan za pozive', OPEN: 'Pozivi privremeno pauzirani', HALF_OPEN: 'Probno povezivanje' };

export default function ReportsPanel({ token, onExpired }) {
  const [offset, setOffset] = useState(0);
  const load = useCallback(() => Promise.all([getStatistics(token), getReports(token, offset), getWeatherStatus(token)]), [token, offset]);
  const { data, error, loading, reload } = useResource(load, onExpired);
  const action = useAction(onExpired);
  const jobs = data?.[1].items || [];
  const pending = jobs.some(job => ['PENDING', 'PROCESSING'].includes(job.status));
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(reload, 2500);
    return () => clearInterval(timer);
  }, [pending, reload]);
  return <div className="subsection" role="region" aria-label="Statistika i izveštaji">
    <h3>Statistika i PDF izveštaji</h3>
    {loading && <p>Osvežavanje podataka…</p>}
    {data && <>
      <div className="stats-grid">
        {Object.entries({ users: 'Korisnici', hikers: 'Planinari', authors: 'Autori', trails: 'Staze', completions: 'Prelasci' }).map(([key, label]) =>
          <div key={key}><small>{label}</small><strong>{data[0].item.counts[key]}</strong></div>)}
      </div>
      <p>Najposećeniji masiv · {data[0].item.most_visited_range
        ? `${data[0].item.most_visited_range.name} (${data[0].item.most_visited_range.completions} prelazaka)` : 'Nema zabeleženih prelazaka'}</p>
      <div className="actions">
        <button disabled={action.busy || pending} onClick={() => action.run(() => generateReport(token), () => { setOffset(0); reload(); })}>
          {pending ? 'Izveštaj se obrađuje…' : 'Generiši PDF izveštaj'}</button>
        <button className="secondary" disabled={loading} onClick={reload}>Osveži podatke</button>
      </div>
      {!jobs.length && <p>Još nema izveštaja.</p>}
      {jobs.map(job => <article className="request-card" key={job.id}>
        <strong>{states[job.status]}</strong> · {new Date(job.created_at).toLocaleString('sr-Latn-RS')}
        {job.error && <p className="down">{job.error}</p>}
        {job.status === 'DONE' && <p><button className="secondary compact" disabled={action.busy}
          onClick={() => action.run(() => downloadReport(token, job.id))}>Preuzmi PDF</button></p>}
      </article>)}
      <Pager offset={offset} setOffset={setOffset} more={data[1].has_more}/>
      <details><summary>Provera prognoze i upozorenja</summary>
        <p>Vremenski servis · {breakerStates[data[2].breaker.state]}</p>
        <p>Poslednja završena provera · {data[2].last_check
          ? new Date(data[2].last_check.finished_at).toLocaleString('sr-Latn-RS') : 'Još nije zabeležena'}</p>
        {data[2].last_check && <p>Proverenih staza {data[2].last_check.checked_trails} · Novih upozorenja {data[2].last_check.sent_events}
          {' '}· Preskočenih provera {data[2].last_check.unavailable_peaks} · Grešaka {data[2].last_check.errors}</p>}
        <p>Prag vetra i udara {data[2].settings.WEATHER_WIND_KMH} km/h · Padavine {data[2].settings.WEATHER_RAIN_HOURLY_MM} mm/h ili
          {' '}{data[2].settings.WEATHER_RAIN_24H_MM} mm/24 h.</p>
      </details>
    </>}
    {(error || action.error) && <p className="down" role="alert">{error || action.error}</p>}
  </div>;
}
