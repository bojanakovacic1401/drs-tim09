import { useState } from 'react';

export const difficulties = { EASY: 'Laka', MEDIUM: 'Srednja', HARD: 'Zahtevna' };
export const trailFlags = {
  marked: 'Markirana staza', water_source: 'Izvor vode', mountain_hut: 'Planinarski dom',
  child_friendly: 'Pogodno za decu', pets_allowed: 'Dozvoljeni kućni ljubimci'
};
const textFields = [
  ['name', 'Naziv staze', 160], ['mountain_range', 'Planinski masiv', 100],
  ['trail_type', 'Tip staze (kružna, uspon, grebenska...)', 80],
  ['season', 'Preporučena sezona', 120], ['departure_time', 'Preporučeno doba dana', 80]
];
const numericFields = [
  ['length_km', 'Dužina (km)', 0.01, 10000, '0.01'],
  ['elevation_gain_m', 'Ukupan uspon (m)', 0, 100000, '1'],
  ['highest_point_m', 'Najviša tačka (m n.v.)', 0, 9000, '1'],
  ['latitude', 'Geografska širina vrha', -90, 90, 'any'],
  ['longitude', 'Geografska dužina vrha', -180, 180, 'any'],
  ['duration_minutes', 'Procenjeno trajanje (min)', 1, 525600, '1'],
  ['group_size', 'Preporučena veličina grupe', 1, 1000, '1']
];

export default function TrailForm({ initial, onSave, onCancel, busy }) {
  const [error, setError] = useState('');

  function submit(event) {
    event.preventDefault();
    setError('');
    const values = new FormData(event.currentTarget);
    const data = {};
    for (const [key] of textFields) data[key] = String(values.get(key)).trim();
    for (const [key] of numericFields) {
      if (values.get(key) === '' || !Number.isFinite(Number(values.get(key)))) {
        setError('Unesite sve brojeve.'); return;
      }
      data[key] = Number(values.get(key));
    }
    data.difficulty = values.get('difficulty');
    data.equipment = String(values.get('equipment')).trim();
    data.route_steps = String(values.get('route_steps')).split('\n').map(step => step.trim()).filter(Boolean);
    if (!data.route_steps.length || data.route_steps.length > 50 || data.route_steps.some(step => step.length > 1000)) {
      setError('Potrebno je od 1 do 50 deonica, svaka do 1000 znakova.'); return;
    }
    for (const key of Object.keys(trailFlags)) data[key] = values.has(key);
    const photo = values.get('image');
    if (photo?.size > 5 * 1024 * 1024) { setError('Slika mora biti do 5 MB.'); return; }
    if (!initial && !photo?.size) { setError('Slika staze je obavezna.'); return; }
    onSave(data, photo);
  }

  return <div className="trail-form">
    <h3>{initial ? 'Izmeni stazu' : 'Nova planinarska staza'}</h3>
    <form onSubmit={submit}>
      <div className="fields-grid">
        {textFields.map(([key, label, max]) => <label key={key}>{label}
          <input name={key} required maxLength={max} defaultValue={initial?.[key] ?? ''}/>
        </label>)}
        {numericFields.map(([key, label, min, max, step]) => <label key={key}>{label}
          <input type="number" name={key} required min={min} max={max} step={step} defaultValue={initial?.[key] ?? ''}/>
        </label>)}
        <label>Težina<select name="difficulty" defaultValue={initial?.difficulty || ''} required>
          <option disabled value="">Izaberi</option>
          {Object.entries(difficulties).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
      </div>
      <label>Potrebna oprema<textarea name="equipment" maxLength={3000} required defaultValue={initial?.equipment || ''}/></label>
      <label>Opis po deonicama (svaka u novom redu)<textarea rows={6} name="route_steps" required
        defaultValue={initial?.route_steps?.join('\n') || ''}/></label>
      <fieldset className="flag-list"><legend>Dodatne oznake</legend>
        {Object.entries(trailFlags).map(([key, label]) => <label className="flag" key={key}>
          <input type="checkbox" name={key} defaultChecked={initial?.[key] || false}/>{label}</label>)}
      </fieldset>
      <label>{initial ? 'Nova slika (opciono)' : 'Slika staze (obavezno)'}
        <input type="file" name="image" required={!initial} accept="image/png,image/jpeg,image/webp"/>
        <small>PNG, JPEG, WebP do 5 MB.</small>
      </label>
      {error && <p role="alert" className="down">{error}</p>}
      <div className="actions">
        <button type="submit" disabled={busy}>Sačuvaj stazu</button>
        <button type="button" className="secondary" onClick={onCancel} disabled={busy}>Odustani</button>
      </div>
    </form>
  </div>;
}
