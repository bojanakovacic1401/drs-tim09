import { useEffect, useState } from 'react';
import { listTrails, popularTrails, getTrail, saveTrail, deleteTrail, rateTrail, removeRating, changeFavorite } from '../services/trailService';
import TrailForm, { difficulties, trailFlags } from './TrailForm';
import TrailPhoto from './TrailPhoto';
import TrailComments from './TrailComments';
import TrailActivity from './TrailActivity';
import TrailWeather from './TrailWeather';
import { AuthorProfile } from './AuthorProfile';

const labels = {all:'Sve staze', mine:'Moje staze', favorites:'Omiljene', popular:'Najpopularnije'};
const ratingLabel = trail => trail.rating_count ? `${trail.average_rating.toFixed(1)} / 5 (${trail.rating_count})` : 'Još nema ocena';

function TrailCard({ trail, token, onOpen }) {
  return <button className="trail-card" onClick={() => onOpen(trail.id)}>
    <TrailPhoto token={token} path={`/${trail.id}/image`} version={trail.updated_at} alt={trail.name}/>
    <div className="trail-card-content">
      <span className="small muted">{trail.mountain_range} · {trail.trail_type}</span>
      <h3>{trail.name}</h3>
      <div className="metrics"><span>{trail.length_km} km</span><span>+{trail.elevation_gain_m} m</span><span>{difficulties[trail.difficulty]}</span></div>
      <div className="small">★ {ratingLabel(trail)} · ♡ {trail.favorite_count}</div>
    </div>
  </button>;
}

function TrailDetails({ detail, token, user, busy, onBack, onEdit, onDelete, action, onChange, onExpired, onOpenTrail }) {
  const owner = detail.author_id === user.id && user.role === 'AUTHOR';
  const participant = ['AUTHOR','HIKER'].includes(user.role);
  const [showAuthor, setShowAuthor] = useState(false);
  const [score, setScore] = useState(detail.my_rating || 5);
  useEffect(() => { setScore(detail.my_rating || 5); }, [detail.id, detail.my_rating]);
  return <div>
    <button className="secondary compact" onClick={onBack} disabled={busy}>← Nazad na staze</button>
    <h2>{detail.name}</h2>
    <p className="muted">{detail.mountain_range} · {detail.trail_type} · Autor: {detail.author.first_name} {detail.author.last_name}</p>
    <button className="secondary compact" onClick={() => setShowAuthor(v => !v)}>{showAuthor ? 'Zatvori profil autora' : 'Profil autora'}</button>
    {showAuthor && <AuthorProfile token={token} id={detail.author_id} onExpired={onExpired} onOpenTrail={onOpenTrail} onBack={() => setShowAuthor(false)}/>}
    <TrailPhoto token={token} path={`/${detail.id}/image`} version={detail.updated_at} alt={detail.name} className="detail-photo"/>
    <div className="stats-grid">
      {[
        ['Dužina', `${detail.length_km} km`], ['Ukupan uspon', `${detail.elevation_gain_m} m`],
        ['Najviša tačka', `${detail.highest_point_m} m`], ['Trajanje', `${Math.floor(detail.duration_minutes/60)} h ${detail.duration_minutes%60} min`],
        ['Težina', difficulties[detail.difficulty]], ['Veličina grupe', detail.group_size]
      ].map(([label,value]) => <div key={label}><small>{label}</small><strong>{value}</strong></div>)}
    </div>
    <p><b>Koordinate vrha:</b> {detail.latitude}, {detail.longitude}</p>
    <p><b>Sezona:</b> {detail.season} · <b>Polazak:</b> {detail.departure_time}</p>
    <div className="chips">{Object.entries(trailFlags).filter(([key]) => detail[key]).map(([key,label]) => <span key={key}>{label}</span>)}</div>
    <h3>Potrebna oprema</h3><p className="prewrap">{detail.equipment}</p>
    <h3>Opis rute</h3><ol>{detail.route_steps.map((step,i) => <li className="route-step" key={i}>{step}</li>)}</ol>
    <div className="subsection">
      <h3>Ocene i omiljene</h3><p>★ {ratingLabel(detail)} · ♡ {detail.favorite_count} omiljenih</p>
      {participant && !owner && <form className="rating-form" onSubmit={e => {e.preventDefault(); action(() => rateTrail(token, detail.id, score));}}>
        <label>Moja ocena<select value={score} onChange={e => setScore(Number(e.target.value))}>
          {[1,2,3,4,5].map(n => <option key={n} value={n}>{n}</option>)}
        </select></label>
        <button disabled={busy} type="submit">{detail.my_rating ? 'Izmeni ocenu' : 'Oceni stazu'}</button>
        {detail.my_rating && <button disabled={busy} className="secondary" type="button" onClick={() => action(() => removeRating(token, detail.id))}>Ukloni ocenu</button>}
      </form>}
      {participant && <button disabled={busy} className="secondary" onClick={() => action(() => changeFavorite(token, detail.id, !detail.is_favorite))}>
        {detail.is_favorite ? '♥ Ukloni iz omiljenih' : '♡ Dodaj u omiljene'}
      </button>}
    </div>
    {owner && <div className="actions">
      <button disabled={busy} onClick={onEdit}>Izmeni stazu</button>
      <button disabled={busy} className="danger" onClick={onDelete}>Obriši stazu</button>
    </div>}
    <TrailWeather token={token} trail={detail} onExpired={onExpired}/>
    <TrailActivity key={detail.id} token={token} user={user} trail={detail} onExpired={onExpired}/>
    <TrailComments key={detail.id} token={token} trail={detail} user={user} onChange={onChange} onExpired={onExpired}/>
  </div>;
}

export default function TrailPanel({ token, user, onExpired, externalTrail }) {
  const [scope,setScope] = useState('all');
  const [search,setSearch] = useState('');
  const [difficulty,setDifficulty] = useState('');
  const [query,setQuery] = useState({q:'', difficulty:''});
  const [offset,setOffset] = useState(0);
  const [items,setItems] = useState([]);
  const [more,setMore] = useState(false);
  const [mode,setMode] = useState('list');
  const [detail,setDetail] = useState(null);
  const [revision,setRevision] = useState(0);
  const [loading,setLoading] = useState(true);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [notice,setNotice] = useState('');

  function report(err) {
    if ([401,422].includes(err.status)) onExpired();
    else setError(err.message);
  }

  useEffect(() => {
    if (mode !== 'list') return;
    let active = true; setLoading(true);
    const request = scope === 'popular' ? popularTrails(token) : listTrails(token, {...query, scope, offset, limit:20});
    request.then(data => { if (active) {setItems(data.items);setMore(!!data.has_more);setLoading(false);} })
      .catch(err => { if (active) {report(err); setLoading(false);} });
    return () => { active = false; };
  }, [token, scope, query, offset, mode, revision]);

  async function open(id) {
    setBusy(true); setError(''); setNotice('');
    try { const response = await getTrail(token,id); setDetail(response.item); setMode('detail'); }
    catch(err) { report(err); } finally { setBusy(false); }
  }

  useEffect(() => { if (externalTrail) open(externalTrail.id); }, [externalTrail]);

  function goList() {
    setMode('list');setDetail(null);setError('');setNotice('');setRevision(v=>v+1);
  }

  function switchScope(next) {
    setScope(next);setOffset(0);setMode('list');setError('');setNotice('');
  }

  async function save(data, photo) {
    setBusy(true);setError('');setNotice('');
    try {
      const result = await saveTrail(token, mode === 'edit' ? detail.id : null, data, photo);
      setDetail(result.item);setMode('detail');setNotice('Staza je sačuvana.');
    } catch(err) { report(err); } finally {setBusy(false);}
  }

  async function mutate(operation) {
    setBusy(true);setError('');setNotice('');
    try {const result = await operation();setDetail(result.item);}
    catch(err) {report(err);} finally {setBusy(false);}
  }

  async function remove() {
    if (!window.confirm('Obrisati stazu i sve njene ocene, komentare i omiljene zapise?')) return;
    setBusy(true);setError('');
    try {await deleteTrail(token,detail.id);goList();setNotice('Staza je obrisana.');}
    catch(err) {report(err);} finally {setBusy(false);}
  }

  async function reloadDetail() {
    try {const response = await getTrail(token, detail.id);setDetail(response.item);}
    catch(err) {report(err);}
  }

  return <div id="trails" className="workspace trail-workspace">
    <div className="trail-header"><h2>Planinarske staze</h2>
      {user.role === 'AUTHOR' && mode === 'list' && <button className="compact" onClick={() => {setError('');setNotice('');setMode('new');}}>+ Nova staza</button>}
    </div>
    {error && <p className="down" role="alert">{error}</p>}
    {notice && <p className="up" role="status">{notice}</p>}
    {mode === 'list' && <>
      <nav className="tabs trail-tabs">
        {Object.entries(labels).filter(([key]) => key !== 'mine' || user.role === 'AUTHOR').filter(([key]) => key !== 'favorites' || user.role !== 'ADMIN').map(([key,label]) =>
          <button key={key} className={scope === key ? '' : 'secondary'} disabled={busy} onClick={() => switchScope(key)}>{label}</button>)}
      </nav>
      {scope !== 'popular' && <form className="filter-grid" onSubmit={event => {event.preventDefault();setOffset(0);setQuery({q:search.trim(),difficulty});}}>
        <label>Pretraga<input value={search} onChange={e => setSearch(e.target.value)} placeholder="Naziv ili planinski masiv" maxLength={160}/></label>
        <label>Težina<select value={difficulty} onChange={e => setDifficulty(e.target.value)}>
          <option value="">Sve</option>{Object.entries(difficulties).map(([k,v]) => <option key={k} value={k}>{v}</option>)}
        </select></label>
        <button type="submit" className="compact">Pretraži</button>
      </form>}
      {loading ? <p>Učitavanje staza…</p> : <>
        {!items.length && <p>Nema staza za prikaz.</p>}
        <div className="trail-list">{items.map(trail => <TrailCard token={token} trail={trail} key={trail.id} onOpen={open}/>)}</div>
        <div className="actions">{offset>0&&<button className="secondary" onClick={()=>setOffset(v=>Math.max(0,v-20))}>Prethodna</button>}{more&&<button className="secondary" onClick={()=>setOffset(v=>v+20)}>Sledeća</button>}</div>
      </>}
    </>}
    {['new','edit'].includes(mode) && <TrailForm key={mode + (detail?.id || '')} initial={mode==='edit'?detail:null} busy={busy} onSave={save} onCancel={() => mode === 'edit' ? setMode('detail') : goList()}/>}
    {mode === 'detail' && detail && <TrailDetails key={detail.id} detail={detail} user={user} token={token} busy={busy} onBack={goList}
      onOpenTrail={open} onEdit={()=>setMode('edit')} onDelete={remove} action={mutate} onChange={reloadDetail} onExpired={onExpired}/>}
  </div>;
}
