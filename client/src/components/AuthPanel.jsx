import { useEffect, useState, useCallback } from 'react';
import { register, login, getMe, logout } from '../services/authService';
import ProfilePanel from './ProfilePanel';
import AdminPanel from './AdminPanel';
import TrailPanel from './TrailPanel';
import ActivityHub from './ActivityHub';

const profileFields = [
  ['first_name', 'Ime', 80], ['last_name', 'Prezime', 80],
  ['country', 'Država', 100], ['street', 'Ulica', 150],
  ['street_number', 'Broj', 20],
];
const tokenKey = 'hiking_access_token';

export default function AuthPanel() {
  const [externalTrail, setExternalTrail] = useState(null);
  const [page, setPage] = useState('trails');
  const [unread, setUnread] = useState(0);
  const [mode, setMode] = useState('login');
  const [token, setToken] = useState(() => sessionStorage.getItem(tokenKey));
  const [user, setUser] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const clearSession = useCallback(() => {
    sessionStorage.removeItem(tokenKey);
    setToken(null);
    setUser(null);
    setExternalTrail(null);
    setPage('trails');
    setUnread(0);
  }, []);

  useEffect(() => {
    if (!token) return;
    let active = true;
    getMe(token).then(result => { if (active) setUser(result.user); })
      .catch(err => {
        if (!active) return;
        if ([401, 422].includes(err.status)) clearSession();
        else setError('Provera sesije nije uspela. Osvežite stranicu i pokušajte ponovo.');
      });
    return () => { active = false; };
  }, [token]);

  async function refreshUser() {
    const result = await getMe(token);
    setUser(result.user);
  }

  function updateUser(updated, newToken) {
    setUser(updated);
    if (newToken) {
      sessionStorage.setItem(tokenKey, newToken);
      setToken(newToken);
    }
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true); setError(''); setNotice('');
    const data = Object.fromEntries(new FormData(event.currentTarget));
    try {
      if (mode === 'register') {
        await register(data);
        setMode('login');
        setNotice('Nalog je kreiran. Sada se prijavite.');
      } else {
        const result = await login(data);
        sessionStorage.setItem(tokenKey, result.access_token);
        setToken(result.access_token);
        setUser(result.user);
      }
    } catch (err) {
      setError(err.message + (err.retryAfter ? ` Pokušajte za ${Math.ceil(err.retryAfter / 60)} min.` : ''));
    } finally { setBusy(false); }
  }

  async function signOut() {
    setBusy(true); setError('');
    try {
      await logout(token);
      clearSession(); setNotice('Uspešno ste se odjavili.');
    } catch (err) {
      if (err.status === 401) clearSession();
      else setError(err.message);
    } finally { setBusy(false); }
  }

  function openTrail(id) {
    setExternalTrail({id});
    setPage('trails');
    window.scrollTo({top:0,behavior:'smooth'});
  }

  return <section className={user ? 'auth-shell' : 'auth-card'}>
    {user ? <>
      <div className="account-bar">
        <div className="account-summary"><div className="avatar placeholder" aria-hidden="true">{user.first_name[0]}{user.last_name[0]}</div>
          <div><h2>Zdravo, {user.first_name}</h2><p>{user.email} <span className="role-pill">{({HIKER:'Planinar',AUTHOR:'Autor',ADMIN:'Administrator'})[user.role]}</span></p></div>
        </div>
        <button className="secondary compact" disabled={busy} onClick={signOut}>Odjavi se</button>
      </div>
      <nav className="main-nav" aria-label="Glavna navigacija">
        {Object.entries({trails:'Staze', activity:'Aktivnosti', profile:'Moj profil', admin:'Administracija'})
          .filter(([key]) => key !== 'admin' || user.role === 'ADMIN').map(([key,label]) =>
            <button key={key} className={page===key ? 'active' : 'secondary'} aria-current={page===key ? 'page' : undefined}
              onClick={() => {setPage(key); if(key==='trails') setExternalTrail(null);}}>
              {label}{key==='activity' && unread>0 && <span className="count-pill">{unread}</span>}
            </button>)}
      </nav>
      {page==='trails' && <TrailPanel token={token} user={user} onExpired={clearSession} externalTrail={externalTrail}/>}
      <div hidden={page!=='activity'}><ActivityHub token={token} user={user} onExpired={clearSession} onOpenTrail={openTrail} onUnread={setUnread} active={page==='activity'}/></div>
      {page==='profile' && <ProfilePanel user={user} token={token} onUpdate={updateUser} onRefresh={refreshUser} onExpired={clearSession}/>}
      {user.role==='ADMIN' && page==='admin' && <AdminPanel token={token} onExpired={clearSession}/>}
    </> : token ? <>
      <p>Provera postojeće sesije...</p>
      <button disabled={busy} onClick={signOut}>Odjavi se</button>
    </> : <>
      <nav className="tabs">
        <button type="button" disabled={busy} className={mode === 'login' ? '' : 'secondary'} onClick={() => {setMode('login'); setError(''); setNotice('');}}>Prijava</button>
        <button type="button" disabled={busy} className={mode === 'register' ? '' : 'secondary'} onClick={() => {setMode('register'); setError(''); setNotice('');}}>Registracija</button>
      </nav>
      <h2>{mode === 'login' ? 'Prijavi se' : 'Kreiraj nalog'}</h2>
      <form key={mode} onSubmit={submit}>
        {mode === 'register' && <>
          {profileFields.map(([name, label, max]) => <label key={name}>{label}<input name={name} required maxLength={max}/></label>)}
          <label>Datum rođenja<input name="birth_date" type="date" required min="1900-01-01" max={new Date().toISOString().slice(0, 10)}/></label>
          <label>Pol<select name="gender" required defaultValue=""><option value="" disabled>Izaberi</option><option value="F">Ženski</option><option value="M">Muški</option><option value="OTHER">Drugo</option></select></label>
        </>}
        <label>Email<input type="email" name="email" required maxLength={254} autoComplete="email"/></label>
        <label>Lozinka<input type="password" name="password" required minLength={mode === 'register' ? 8 : undefined} maxLength={128} autoComplete={mode === 'register' ? 'new-password' : 'current-password'}/></label>
        <button disabled={busy} type="submit">{busy ? 'Obrada...' : mode === 'register' ? 'Registruj se' : 'Prijavi se'}</button>
      </form>
    </>}
    {error && <p className="down" role="alert">{error}</p>}
    {notice && <p className="up" role="status">{notice}</p>}
  </section>;
}
