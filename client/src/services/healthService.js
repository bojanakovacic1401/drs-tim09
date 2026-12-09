export async function getHealth() {
  const response = await fetch('/api/health', { cache: 'no-store' });
  if (response.status !== 200 && response.status !== 503) {
    throw new Error('Engine nije dostupan.');
  }
  const data = await response.json();
  if (!data.components) throw new Error('Neočekivan odgovor Engine-a.');
  return data;
}
