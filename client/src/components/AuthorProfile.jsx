import { useCallback, useState } from 'react';
import { authorProfile, topAuthors } from '../services/activityService';
import { useResource, ProtectedImage, Pager } from './ActivityCommon';

export function AuthorProfile({ token, id, onExpired, onOpenTrail, onBack }) {
  const [offset, setOffset] = useState(0);
  const load = useCallback(() => authorProfile(token, id, offset), [token, id, offset]);
  const { data, error, loading } = useResource(load, onExpired);
  return <div className="subsection">
    <button className="secondary compact" onClick={onBack}>← Nazad</button>
    {loading && <p>Učitavanje autora…</p>}
    {error && <p className="down" role="alert">{error}</p>}
    {!loading && data && <>
      <h3>{data.author.first_name} {data.author.last_name}</h3>
      {data.author.has_image && <ProtectedImage token={token} path={`/authors/${id}/image`} alt="Slika autora"/>}
      <p>Član od {data.author.joined_at.slice(0, 10)}</p>
      <p>Staze: {data.author.trail_count} · Prosečna ocena: {data.author.rating_count
        ? data.author.average_rating.toFixed(2) : 'bez ocena'} ({data.author.rating_count})</p>
      <p>Najviši zabeleženi vrh: {data.author.highest_summit_m == null ? 'nema zapisa' : `${data.author.highest_summit_m} m`}</p>
      <h4>Staze autora</h4>
      {!data.items.length && <p>Autor još nema staza.</p>}
      {data.items.map(trail => <p key={trail.id}><button className="secondary compact" onClick={() => onOpenTrail(trail.id)}>{trail.name}</button></p>)}
      <Pager offset={offset} setOffset={setOffset} more={data.has_more}/>
    </>}
  </div>;
}

export default function AuthorDirectory({ token, onExpired, onOpenTrail }) {
  const [selected, setSelected] = useState(null);
  const load = useCallback(() => topAuthors(token), [token]);
  const { data, error, loading } = useResource(load, onExpired);
  if (selected) return <AuthorProfile key={selected} token={token} id={selected} onExpired={onExpired}
    onOpenTrail={onOpenTrail} onBack={() => setSelected(null)}/>;
  return <div className="subsection">
    <h3>Top 5 autora</h3>
    {loading && <p>Učitavanje…</p>}
    {error && <p className="down" role="alert">{error}</p>}
    {!loading && data && !data.items.length && <p>Nema autora.</p>}
    {!loading && data?.items.map((author, i) => <p key={author.id}>
      {i + 1}. <button className="secondary compact" onClick={() => setSelected(author.id)}>{author.first_name} {author.last_name}</button>
      {' '}· {author.rating_count ? author.average_rating.toFixed(2) : 'bez ocena'} · {author.trail_count} staza
    </p>)}
  </div>;
}
