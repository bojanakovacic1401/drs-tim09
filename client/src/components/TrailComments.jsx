import { useEffect, useState } from 'react';
import { listComments, saveComment, deleteComment } from '../services/trailService';
import TrailPhoto from './TrailPhoto';

export default function TrailComments({ token, trail, user, onChange, onExpired }) {
  const [items, setItems] = useState([]);
  const [more, setMore] = useState(false);
  const [offset, setOffset] = useState(0);
  const [edit, setEdit] = useState(null);
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const participant = ['HIKER', 'AUTHOR'].includes(user.role);

  function report(err) {
    if ([401, 422].includes(err.status)) onExpired();
    else setError(err.message);
  }

  useEffect(() => {
    let active = true;
    setLoading(true);
    listComments(token, trail.id, offset).then(result => {
      if (active) { setItems(result.items); setMore(result.has_more); setLoading(false); }
    }).catch(err => { if (active) { report(err); setLoading(false); } });
    return () => { active = false; };
  }, [token, trail.id, offset, revision]);

  function refresh() {
    setOffset(0); setRevision(value => value + 1); onChange();
  }

  async function submit(event) {
    event.preventDefault();
    const form = event.currentTarget, values = new FormData(form), image = values.get('image');
    if (image?.size > 5 * 1024 * 1024) { setError('Slika mora biti do 5 MB.'); return; }
    if (image?.size && values.has('remove_image')) { setError('Ne možete menjati i uklanjati sliku istovremeno.'); return; }
    setBusy(true); setError('');
    try {
      await saveComment(token, trail.id, edit?.id, {
        title: String(values.get('title')).trim(), text: String(values.get('text')).trim(),
        remove_image: values.has('remove_image')
      }, image);
      setEdit(null); form.reset(); refresh();
    } catch (err) { report(err); }
    finally { setBusy(false); }
  }

  async function remove(item) {
    if (!window.confirm('Obrisati ovaj komentar?')) return;
    setBusy(true); setError('');
    try { await deleteComment(token, trail.id, item.id); if (edit?.id === item.id) setEdit(null); refresh(); }
    catch (err) { report(err); } finally { setBusy(false); }
  }

  return <div className="subsection">
    <h3>Komentari ({trail.comment_count})</h3>
    {participant && <form key={edit?.id || 'new'} onSubmit={submit}>
      <label>{edit ? 'Izmena komentara' : 'Naslov komentara'}<input name="title" required maxLength={160} defaultValue={edit?.title || ''}/></label>
      <label>Tekst<textarea required name="text" maxLength={4000} defaultValue={edit?.text || ''}/></label>
      <label>Slika sa staze (opciono)<input name="image" type="file" accept="image/jpeg,image/png,image/webp"/></label>
      {edit?.has_image && <label className="flag"><input type="checkbox" name="remove_image"/>Ukloni postojeću sliku</label>}
      <div className="actions">
        <button disabled={busy}>{edit ? 'Sačuvaj komentar' : 'Objavi komentar'}</button>
        {edit && <button type="button" disabled={busy} className="secondary" onClick={() => setEdit(null)}>Odustani</button>}
      </div>
    </form>}
    {error && <p role="alert" className="down">{error}</p>}
    {loading ? <p>Učitavanje komentara…</p> : <>
      {!items.length && <p>Još nema komentara.</p>}
      {items.map(item => <article className="comment-card" key={item.id}>
        <div className="small muted">{item.author.first_name} {item.author.last_name} · {new Date(item.created_at).toLocaleDateString('sr-Latn-RS')}</div>
        <h4>{item.title}</h4><p className="prewrap">{item.text}</p>
        {item.has_image && <TrailPhoto token={token} path={`/${trail.id}/comments/${item.id}/image`} alt="Slika uz komentar" version={item.updated_at} className="comment-photo"/>}
        {item.user_id === user.id && <div className="actions">
          <button className="secondary compact" disabled={busy} onClick={() => setEdit(item)}>Izmeni</button>
          <button className="danger compact" disabled={busy} onClick={() => remove(item)}>Obriši</button>
        </div>}
      </article>)}
      <div className="actions">
        {offset > 0 && <button className="secondary compact" onClick={() => setOffset(Math.max(0, offset - 20))}>Prethodna</button>}
        {more && <button className="secondary compact" onClick={() => setOffset(offset + 20)}>Sledeća</button>}
      </div>
    </>}
  </div>;
}
