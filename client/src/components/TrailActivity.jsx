import { useCallback, useState } from 'react';
import { trailActivity, saveCompletion, followTrail } from '../services/activityService';
import { useResource, useAction, CompletionForm, CompletionCard, Pager, durationLabel } from './ActivityCommon';

export default function TrailActivity({ token, user, trail, onExpired }) {
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState(false);
  const load = useCallback(() => trailActivity(token, trail.id, offset), [token, trail.id, offset]);
  const { data, error, loading, reload } = useResource(load, onExpired);
  const action = useAction(onExpired);
  const participant = ['HIKER', 'AUTHOR'].includes(user.role);
  async function save(fields, image) {
    await action.run(() => saveCompletion(token, trail.id, null, fields, image), () => {
      setEditing(false); setOffset(0); reload();
    });
  }
  return <div className="subsection">
    <h3>Prelasci staze</h3>
    {loading ? <p>Učitavanje…</p> : data && <>
      <p><b>Najbrži prelazak</b> · {data[1].item
        ? `${durationLabel(data[1].item.duration_minutes)} · ${data[1].item.user.first_name} ${data[1].item.user.last_name}`
        : 'Još nema rekorda'}</p>
      {participant && <div className="actions">
        <button disabled={action.busy} className="secondary" onClick={() => action.run(
          () => followTrail(token, trail.id, !data[2].following), reload)}>
          {data[2].following ? 'Prestani da pratiš' : 'Prati stazu'}</button>
        {!editing && <button disabled={action.busy} onClick={() => setEditing(true)}>Zabeleži prelazak</button>}
      </div>}
      {editing && <CompletionForm busy={action.busy} onSave={save} onCancel={() => setEditing(false)}/>}
      {!data[0].items.length && <p>Još nema zabeleženih prelazaka.</p>}
      {data[0].items.map(item => <CompletionCard key={item.id} token={token} item={item}/>)}
      <Pager offset={offset} setOffset={setOffset} more={data[0].has_more}/>
    </>}
    {(error || action.error) && <p className="down" role="alert">{error || action.error}</p>}
  </div>;
}
