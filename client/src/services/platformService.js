async function request(token, path, method = 'GET') {
  const response = await fetch(`/api${path}`, { method, headers: { Authorization: `Bearer ${token}` }, cache: 'no-store' });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.message || data.msg || 'Zahtev nije uspeo.');
    error.status = response.status;
    error.retryAfter = data.retry_after;
    throw error;
  }
  return data;
}
export const getWeather = (token, trailId) => request(token, `/trails/${trailId}/weather`);
export const getStatistics = token => request(token, '/admin/statistics');
export const getWeatherStatus = token => request(token, '/admin/weather/status');
export const getReports = (token, offset = 0) => request(token, `/admin/reports?limit=20&offset=${offset}`);
export const generateReport = token => request(token, '/admin/reports', 'POST');

export async function downloadReport(token, id) {
  const response = await fetch(`/api/admin/reports/${id}/download`, { headers: { Authorization: `Bearer ${token}` }, cache: 'no-store' });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const error = new Error(data.message || data.msg || 'Preuzimanje nije uspelo.');
    error.status = response.status;
    throw error;
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = `izvestaj-${id}.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
