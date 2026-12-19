import { useEffect, useState, useCallback } from 'react';
import { io } from 'socket.io-client';
import ReportsPanel from './ReportsPanel';
import { adminUsers, adminRequests, decideRequest, deleteUser } from '../services/userService';

const labels = {PENDING: 'Na čekanju', APPROVED: 'Odobren', REJECTED: 'Odbijen'};
const roles = {HIKER: 'Planinar', AUTHOR: 'Autor', ADMIN: 'Administrator'};

export default function AdminPanel({ token, onExpired }) {
  const [users, setUsers] = useState([]);
  const [requests, setRequests] = useState([]);
  const [reasons, setReasons] = useState({});
  const [connection, setConnection] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const refresh = useCallback(async () => {
    try {
      const [u, r] = await Promise.all([adminUsers(token), adminRequests(token)]);
      setUsers(u.items); setRequests(r.items);
    } catch (err) {
      if ([401, 422].includes(err.status)) onExpired();
      else setError(err.message);
    }
  }, [token, onExpired]);

  useEffect(() => {
    const socket = io({ auth: { token }, transports: ['websocket', 'polling'] });
    socket.on('connect', () => {setConnection(true); refresh();});
    socket.on('disconnect', () => setConnection(false));
    socket.on('connect_error', () => setConnection(false));
    socket.on('author_requests_changed', refresh);
    refresh();
    return () => { socket.disconnect(); };
  }, [token, refresh]);

  async function execute(action, message) {
    setBusy(true); setError(''); setNotice('');
    try { await action(); await refresh(); setNotice(message); }
    catch (err) {
      if ([401, 422].includes(err.status)) onExpired();
      else setError(err.message);
    } finally { setBusy(false); }
  }

  function decide(id, status) {
    const reason = (reasons[id] || '').trim();
    if (status === 'REJECTED' && !reason) {setError('Unesite razlog odbijanja.'); return;}
    execute(() => decideRequest(token, id, {status, reason}), 'Odluka je sačuvana. Mejl je dodat u red za slanje.');
  }

  return <div className="workspace">
    <h2>Administracija</h2>
    <p className={connection ? 'up' : 'down'}>{connection ? 'WebSocket povezan' : 'WebSocket nije povezan – koristite Osveži'}</p>
    <button className="secondary" disabled={busy} onClick={refresh}>Osveži</button>
    <h3>Zahtevi za autora ({requests.filter(r => r.status === 'PENDING').length} na čekanju)</h3>
    {requests.length === 0 && <p>Nema zahteva.</p>}
    {requests.map(item => <article className="request-card" key={item.id}>
      <strong>{item.user.first_name} {item.user.last_name}</strong><p>{item.user.email} · {labels[item.status]}</p>
      {item.reason && <p>Razlog: {item.reason}</p>}
      {item.status === 'PENDING' && <>
        <label>Razlog odbijanja<textarea maxLength={1000} value={reasons[item.id] || ''} onChange={e =>
          setReasons(prev => ({...prev, [item.id]: e.target.value}))}/></label>
        <div className="actions">
          <button disabled={busy} onClick={() => decide(item.id, 'APPROVED')}>Odobri</button>
          <button disabled={busy} className="danger" onClick={() => decide(item.id, 'REJECTED')}>Odbij</button>
        </div>
      </>}
    </article>)}
    <ReportsPanel token={token} onExpired={onExpired}/>
    <h3>Korisnici ({users.length})</h3>
    {users.map(user => <div className="status" key={user.id}>
      <div><strong>{user.first_name} {user.last_name}</strong><div>{user.email}</div><small>{roles[user.role]}</small></div>
      {user.role !== 'ADMIN' && <button className="danger compact" disabled={busy} onClick={() => {
        if (window.confirm(`Obrisati nalog ${user.email}?`))
          execute(() => deleteUser(token, user.id), 'Korisnik je obrisan.');
      }}>Obriši</button>}
    </div>)}
    {error && <p className="down" role="alert">{error}</p>}
    {notice && <p className="up" role="status">{notice}</p>}
  </div>;
}
