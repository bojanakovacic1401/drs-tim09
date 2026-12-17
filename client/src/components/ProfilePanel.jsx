import { useEffect, useState } from 'react';
import { updateProfile, uploadImage, deleteImage, profileImage, myRequests, requestAuthor } from '../services/userService';

const fields = [
  ['first_name', 'Ime', 80], ['last_name', 'Prezime', 80],
  ['country', 'Država', 100], ['street', 'Ulica', 150], ['street_number', 'Broj', 20]
];
const statusLabels = { PENDING: 'Na čekanju', APPROVED: 'Odobren', REJECTED: 'Odbijen' };

export default function ProfilePanel({ user, token, onUpdate, onRefresh, onExpired }) {
  const [editing, setEditing] = useState(false);
  const [requests, setRequests] = useState([]);
  const [imageUrl, setImageUrl] = useState(null);
  const [imageRevision, setImageRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  function report(err) {
    if ([401, 422].includes(err.status)) onExpired();
    else setError(err.message);
  }

  useEffect(() => {
    let active = true, url;
    profileImage(token).then(blob => {
      if (active) {
        url = blob ? URL.createObjectURL(blob) : null;
        setImageUrl(url);
      }
    }).catch(err => { if (active) report(err); });
    return () => { active = false; if (url) URL.revokeObjectURL(url); };
  }, [token, imageRevision]);

  async function loadRequests() {
    const response = await myRequests(token);
    setRequests(response.items);
  }

  useEffect(() => {
    let active = true;
    myRequests(token).then(response => { if (active) setRequests(response.items); })
      .catch(err => { if (active) report(err); });
    return () => { active = false; };
  }, [token]);

  async function run(action) {
    setBusy(true); setError(''); setNotice('');
    try { await action(); }
    catch (err) { report(err); }
    finally { setBusy(false); }
  }

  function save(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    run(async () => {
      const response = await updateProfile(token, data);
      onUpdate(response.user, response.access_token);
      setEditing(false); setNotice('Profil je sačuvan.');
    });
  }

  function upload(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const file = data.get('image');
    if (!file?.size || file.size > 5 * 1024 * 1024) {
      setError('Izaberite sliku do 5 MB.');
      return;
    }
    run(async () => {
      await uploadImage(token, data);
      form.reset(); setImageRevision(value => value + 1);
      setNotice('Slika je sačuvana.');
    });
  }

  return <div className="workspace">
    <div className="profile-heading">
      {imageUrl ? <img className="avatar" src={imageUrl} alt="Profilna slika"/> :
        <div className="avatar placeholder" aria-hidden="true">{user.first_name[0]}{user.last_name[0]}</div>}
      <div><h3>{user.first_name} {user.last_name}</h3><p>{user.email}</p></div>
    </div>
    <details>
      <summary>Profilna slika</summary>
      <form onSubmit={upload}>
        <label>Nova slika (PNG, JPEG, WebP, do 5 MB)
          <input type="file" name="image" accept="image/png,image/jpeg,image/webp" required/>
        </label>
        <button disabled={busy}>Sačuvaj sliku</button>
      </form>
      {imageUrl && <button disabled={busy} className="secondary" onClick={() => run(async () => {
        await deleteImage(token); setImageRevision(value => value + 1); setNotice('Slika je uklonjena.');
      })}>Ukloni sliku</button>}
    </details>
    <button disabled={busy} className="secondary" onClick={() => setEditing(value => !value)}>
      {editing ? 'Zatvori izmenu' : 'Izmeni profil'}
    </button>
    {editing && <form onSubmit={save} className="profile-form">
      {fields.map(([key, label, length]) => <label key={key}>{label}
        <input required name={key} maxLength={length} defaultValue={user[key]}/>
      </label>)}
      <label>Email<input required type="email" name="email" maxLength={254} defaultValue={user.email}/></label>
      <label>Datum rođenja<input required type="date" name="birth_date" min="1900-01-01"
        max={new Date().toISOString().slice(0,10)} defaultValue={user.birth_date}/></label>
      <label>Pol<select name="gender" defaultValue={user.gender}><option value="F">Ženski</option><option value="M">Muški</option><option value="OTHER">Drugo</option></select></label>
      <label>Trenutna lozinka (za promenu emaila ili lozinke)<input name="current_password" type="password" maxLength={128} autoComplete="current-password"/></label>
      <label>Nova lozinka (opciono)<input name="password" type="password" minLength={8} maxLength={128} autoComplete="new-password"/></label>
      <button disabled={busy}>Sačuvaj izmene</button>
    </form>}
    {user.role !== 'ADMIN' && <div className="subsection">
      <h3>Uloga autora</h3>
      <p>{user.role === 'AUTHOR' ? 'Verifikovani ste kao autor.' : 'Pošaljite zahtev administratoru za pravo objavljivanja staza.'}</p>
      {user.role === 'HIKER' && <button disabled={busy || requests.some(r => r.status === 'PENDING')}
        onClick={() => run(async () => { await requestAuthor(token); await loadRequests(); setNotice('Zahtev je poslat.'); })}>Pošalji zahtev</button>}
      <button className="secondary" disabled={busy} onClick={() => run(async () => {
        await onRefresh(); await loadRequests();
      })}>Osveži status</button>
      {requests.map(item => <div className="status" key={item.id}>
        <span>#{item.id} · {new Date(item.created_at).toLocaleDateString('sr-Latn-RS')}</span>
        <div><strong>{statusLabels[item.status]}</strong>{item.reason && <p>{item.reason}</p>}</div>
      </div>)}
    </div>}
    {error && <p className="down" role="alert">{error}</p>}
    {notice && <p className="up" role="status">{notice}</p>}
  </div>;
}
