import { useEffect, useState } from 'react';
import { fetchTrailImage } from '../services/trailService';

export default function TrailPhoto({ token, path, alt, version, className = 'trail-photo' }) {
  const [src, setSrc] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let url;
    setSrc(null); setFailed(false);
    fetchTrailImage(token, path, controller.signal).then(blob => {
      if (controller.signal.aborted) return;
      url = URL.createObjectURL(blob);
      setSrc(url);
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => { controller.abort(); if (url) URL.revokeObjectURL(url); };
  }, [token, path, version]);
  return src ? <img src={src} className={className} alt={alt} loading="lazy" /> :
    <div className={`${className} photo-placeholder`}>{failed ? 'Slika nije dostupna' : 'Učitavanje slike…'}</div>;
}
