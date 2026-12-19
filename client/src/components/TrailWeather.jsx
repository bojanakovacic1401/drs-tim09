import { useCallback } from 'react';
import { getWeather } from '../services/platformService';
import { useResource } from './ActivityCommon';

export function weatherLabel(code) {
  if (code === 0) return 'Vedro';
  if ([1, 2, 3].includes(code)) return 'Oblačno';
  if ([45, 48].includes(code)) return 'Magla';
  if ([51, 53, 55, 56, 57].includes(code)) return 'Rosulja';
  if ([61, 63, 65, 66, 67, 80, 81, 82].includes(code)) return 'Kiša';
  if ([71, 73, 75, 77, 85, 86].includes(code)) return 'Sneg';
  if ([95, 96, 97, 99].includes(code)) return 'Grmljavina';
  return `Vremenski kod ${code}`;
}
const value = number => Number(number).toLocaleString('sr-Latn-RS', { maximumFractionDigits: 1 });

export default function TrailWeather({ token, trail, onExpired }) {
  const load = useCallback(() => getWeather(token, trail.id), [token, trail.id, trail.latitude, trail.longitude]);
  const { data, error, loading, reload } = useResource(load, onExpired);
  const forecast = data?.item;
  return <div className="subsection weather-panel" aria-busy={loading}>
    <div className="trail-header"><h3>Uslovi na vrhu</h3>
      <button className="secondary compact" disabled={loading} onClick={reload}>Osveži prognozu</button></div>
    {loading && <p>Učitavanje prognoze…</p>}
    {error && <p className="down" role="alert">{error}</p>}
    {!loading && !error && forecast && <>
      {forecast.stale && <p className="weather-warning" role="status">Prikazana je rezervna prognoza. Podaci možda nisu aktuelni.</p>}
      <p className="small muted">Podaci od {new Date(forecast.fetched_at).toLocaleString('sr-Latn-RS')}
        {' '}· {forecast.source === 'backup' ? 'Rezervni podaci' : forecast.source === 'cache' ? 'Sačuvana prognoza' : 'Osvežena prognoza'}</p>
      <p>{weatherLabel(forecast.current.weather_code)}</p>
      <div className="stats-grid">
        {[
          ['Temperatura', `${value(forecast.current.temperature_c)} °C`],
          ['Vetar', `${value(forecast.current.wind_kmh)} km/h`],
          ['Udari vetra', `${value(forecast.current.gusts_kmh)} km/h`],
          ['Padavine', `${value(forecast.current.precipitation_mm)} mm`],
          ['Vidljivost', `${value(forecast.current.visibility_m / 1000)} km`],
        ].map(([label, text]) => <div key={label}><small>{label}</small><strong>{text}</strong></div>)}
      </div>
      <h4>Dnevna prognoza</h4>
      <div className="forecast-days">{forecast.daily.map(day => <article key={day.date}>
        <strong>{day.date.split('-').reverse().join('.')}</strong><p>{weatherLabel(day.weather_code)}</p>
        <p>{value(day.temperature_min_c)} do {value(day.temperature_max_c)} °C</p>
        <small>Vetar {value(day.wind_kmh)} km/h · {value(day.precipitation_mm)} mm</small>
      </article>)}</div>
      {!!forecast.risks?.length && <div className="weather-warning">
        <strong>Najavljeno za naredna 24 sata</strong>
        <ul>{forecast.risks.map(event => <li key={`${event.kind}-${event.date}`}>{event.description} · {event.date}</li>)}</ul>
      </div>}
      <p className="small muted">Izvor <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a> · Dani prognoze su u UTC.
        Prognoza opisuje okolinu koordinata vrha i može se razlikovati od uslova na samoj stazi.</p>
    </>}
  </div>;
}
