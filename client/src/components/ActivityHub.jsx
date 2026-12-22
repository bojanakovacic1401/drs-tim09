import { useCallback, useEffect, useState } from 'react';
import { io } from 'socket.io-client';
import { journal, notifications, readNotification, readAll, saveCompletion, deleteCompletion } from '../services/activityService';
import { useResource, useAction, CompletionForm, CompletionCard, Pager } from './ActivityCommon';
import AuthorDirectory from './AuthorProfile';

function Journal({ token, onExpired, onOpenTrail }) {
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState(null);
  const load = useCallback(() => journal(token, offset), [token, offset]);
  const { data, error, loading, reload } = useResource(load, onExpired);
  const action = useAction(onExpired);
  async function save(fields, image) {
    await action.run(() => saveCompletion(token, editing.trail_id, editing.id, fields, image), () => {
      setEditing(null); reload();
    });
  }
  function remove(item) {
    if (window.confirm('Obrisati ovaj zapis prelaska?'))
      action.run(() => deleteCompletion(token, item.id), () => { setEditing(null); setOffset(0); reload(); });
  }
  return <div className="subsection">
    <h3>Moj dnevnik prelazaka</h3>
    {editing && <><h4>Izmena · {editing.trail.name}</h4>
      <CompletionForm key={editing.id} initial={editing} busy={action.busy} onSave={save} onCancel={() => setEditing(null)}/></>}
    {loading ? <p>Učitavanje…</p> : data && <>
      {!data.items.length && <p>Nema zapisa.</p>}
      {data.items.map(item => <CompletionCard key={item.id} item={item} token={token}>
        <div className="actions">
          <button className="secondary compact" onClick={() => onOpenTrail(item.trail_id)}>Otvori stazu</button>
          <button className="secondary compact" disabled={action.busy} onClick={() => setEditing(item)}>Izmeni</button>
          <button className="danger compact" disabled={action.busy} onClick={() => remove(item)}>Obriši</button>
        </div>
      </CompletionCard>)}
      <Pager offset={offset} setOffset={setOffset} more={data.has_more}/>
    </>}
    {(error || action.error) && <p className="down" role="alert">{error || action.error}</p>}
  </div>;
}

function Notifications({ token, onExpired, onOpenTrail, onUnread, active = true }) {
  const [offset, setOffset] = useState(0);
  const [connected, setConnected] = useState(false);
  const load = useCallback(() => notifications(token, offset), [token, offset]);
  const { data, error, loading, reload } = useResource(load, onExpired);
  const action = useAction(onExpired);
  useEffect(() => { if (data) onUnread(data.unread); }, [data, onUnread]);
  useEffect(() => {
    const socket = io({ auth: { token }, transports: ['websocket', 'polling'] });
    socket.on('connect', () => { setConnected(true); reload(); });
    socket.on('disconnect', () => setConnected(false));
    socket.on('connect_error', () => setConnected(false));
    socket.on('notifications_changed', () => { setOffset(0); reload(); });
    return () => socket.disconnect();
  }, [token, reload]);
  function mark(id) {
    action.run(() => id ? readNotification(token, id) : readAll(token), reload);
  }
  return <div className="subsection">
    <h3>Obaveštenja · {data?.unread ?? '…'} nepročitanih</h3>
    <small className={connected ? 'up' : 'down'}>{connected ? 'WebSocket povezan' : 'Veza nije uspostavljena'}</small>
    <div className="actions">
      <button className="secondary compact" onClick={reload}>Osveži</button>
      <button className="secondary compact" disabled={action.busy || !data?.unread} onClick={() => mark(null)}>Označi sve kao pročitano</button>
    </div>
    {loading ? <p>Učitavanje…</p> : data && <>
      {!data.items.length && <p>Nema obaveštenja.</p>}
      {data.items.map(item => <article key={item.id} className="request-card">
        <strong>{item.title}</strong> · {item.read_at ? 'Pročitano' : 'Novo'}
        <p>{item.body}</p><small>{item.created_at.slice(0, 16).replace('T', ' ')}</small>
        <div className="actions">
          {item.trail_id && <button className="secondary compact" onClick={() => onOpenTrail(item.trail_id)}>Otvori stazu</button>}
          {!item.read_at && <button className="secondary compact" disabled={action.busy} onClick={() => mark(item.id)}>Pročitano</button>}
        </div>
      </article>)}
      <Pager offset={offset} setOffset={setOffset} more={data.has_more}/>
    </>}
    {(error || action.error) && <p className="down" role="alert">{error || action.error}</p>}
  </div>;
}

export default function ActivityHub({ token, user, onExpired, onOpenTrail, onUnread, active = true }) {
  const [tab, setTab] = useState('notifications');
  const [unread, setUnread] = useState(0);
  useEffect(() => { onUnread?.(unread); }, [unread, onUnread]);
  return <div className="workspace">
    <h2>Aktivnosti i autori</h2>
    <nav className="tabs">
      {Object.entries({notifications:'Obaveštenja', journal:'Moj dnevnik', authors:'Top autori'})
        .filter(([key]) => key !== 'journal' || user.role !== 'ADMIN').map(([key, label]) =>
          <button key={key} className={tab === key ? '' : 'secondary'} onClick={() => setTab(key)}>{label}{key === 'notifications' && unread > 0 ? ` (${unread})` : ''}</button>)}
    </nav>
    <div hidden={tab !== 'notifications'}><Notifications token={token} onExpired={onExpired} onOpenTrail={onOpenTrail} onUnread={setUnread}/></div>
    {active && tab === 'journal' && <Journal token={token} onExpired={onExpired} onOpenTrail={onOpenTrail}/>}
    {active && tab === 'authors' && <AuthorDirectory token={token} onExpired={onExpired} onOpenTrail={onOpenTrail}/>}
  </div>;
}
