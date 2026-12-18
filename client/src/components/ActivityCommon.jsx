import { useCallback, useEffect, useState } from 'react';
import { protectedImage } from '../services/activityService';

export const weatherLabels = { SUNNY: 'Sunčano', CLOUDY: 'Oblačno', RAIN: 'Kiša', SNOW: 'Sneg', FOG: 'Magla' };
export const durationLabel = minutes => `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
export function today() {
  const date = new Date();
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export function useResource(load, onExpired) {
  const [version, setVersion] = useState(0);
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const reload = useCallback(() => setVersion(v => v + 1), []);
  useEffect(() => {
    let active = true;
    setLoading(true); setError('');
    load().then(result => { if (active) setData(result); })
      .catch(err => {
        if (!active) return;
        if ([401, 422].includes(err.status)) onExpired();
        else setError(err.message);
      }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [load, version, onExpired]);
  return { data, error, loading, reload };
}

export function useAction(onExpired) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function run(operation, after) {
    setBusy(true); setError('');
    try { await operation(); after?.(); return true; }
    catch (err) {
      if ([401, 422].includes(err.status)) onExpired();
      else setError(err.message);
      return false;
    } finally { setBusy(false); }
  }
  return { busy, error, run };
}

export function ProtectedImage({ token, path, version, alt }) {
  const [src, setSrc] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let url;
    setSrc(null); setFailed(false);
    protectedImage(token, path, controller.signal).then(blob => {
      if (controller.signal.aborted) return;
      url = URL.createObjectURL(blob); setSrc(url);
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => { controller.abort(); if (url) URL.revokeObjectURL(url); };
  }, [token, path, version]);
  return src ? <img className="activity-photo" src={src} alt={alt} loading="lazy"/> :
    <small>{failed ? 'Slika nije dostupna.' : 'Učitavanje slike…'}</small>;
}

export function CompletionForm({ initial, busy, onSave, onCancel }) {
  const [file, setFile] = useState(null);
  const [remove, setRemove] = useState(false);
  function submit(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onSave({ completed_on: form.get('date'), duration_minutes: Number(form.get('hours')) * 60 + Number(form.get('minutes')),
      distance_km: Number(form.get('distance')), weather: form.get('weather'), remove_image: remove && !file }, file);
  }
  return <form onSubmit={submit}>
    <label>Datum prelaska<input name="date" type="date" min="1900-01-01" max={today()} defaultValue={initial?.completed_on || today()} required/></label>
    <div className="filter-grid">
      <label>Sati<input name="hours" type="number" min="0" max="8760" defaultValue={Math.floor((initial?.duration_minutes || 60) / 60)} required/></label>
      <label>Minuti<input name="minutes" type="number" min="0" max="59" defaultValue={(initial?.duration_minutes || 60) % 60} required/></label>
    </div>
    <label>Pređena udaljenost (km)<input name="distance" type="number" min="0.01" max="10000" step="0.01" defaultValue={initial?.distance_km || ''} required/></label>
    <label>Vreme<select name="weather" defaultValue={initial?.weather || 'SUNNY'}>
      {Object.entries(weatherLabels).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
    </select></label>
    <label>Fotografija (opciono, do 5 MB)<input type="file" accept="image/png,image/jpeg,image/webp"
      onChange={e => setFile(e.target.files[0] || null)}/></label>
    {initial?.has_image && <label><input type="checkbox" checked={remove} onChange={e => setRemove(e.target.checked)}/> Ukloni postojeću sliku</label>}
    <div className="actions"><button type="submit" disabled={busy}>Sačuvaj prelazak</button>
      <button type="button" className="secondary" disabled={busy} onClick={onCancel}>Otkaži</button></div>
  </form>;
}

export function CompletionCard({ item, token, children }) {
  return <article className="request-card">
    <strong>{item.trail.name}</strong> · {item.user.first_name} {item.user.last_name}
    <p>{item.completed_on} · {durationLabel(item.duration_minutes)} · {item.distance_km} km · {weatherLabels[item.weather]}</p>
    {item.has_image && <details><summary>Fotografija</summary>
      <ProtectedImage token={token} path={`/completions/${item.id}/image`} version={item.updated_at} alt="Fotografija sa prelaska"/>
    </details>}
    {children}
  </article>;
}

export function Pager({ offset, setOffset, more }) {
  return <div className="actions">
    {offset > 0 && <button className="secondary compact" onClick={() => setOffset(v => Math.max(0, v - 20))}>Prethodna</button>}
    {more && <button className="secondary compact" onClick={() => setOffset(v => v + 20)}>Sledeća</button>}
  </div>;
}
