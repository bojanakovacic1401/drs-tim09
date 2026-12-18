async function request(token, path, method = 'GET', body) {
  const headers = { Authorization: `Bearer ${token}` };
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }
  const response = await fetch(`/api${path}`, { method, headers, body, cache: 'no-store' });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.message || data.msg || 'Zahtev nije uspeo.');
    error.status = response.status;
    throw error;
  }
  return data;
}

const page = offset => `?limit=20&offset=${offset}`;
export const trailActivity = (token, id, offset) => Promise.all([
  request(token, `/trails/${id}/completions${page(offset)}`),
  request(token, `/trails/${id}/record`),
  request(token, `/trails/${id}/following`),
]);
export const saveCompletion = (token, trailId, id, data, image) => {
  const body = new FormData();
  body.set('data', JSON.stringify(data));
  if (image?.size) body.set('image', image);
  return request(token, id ? `/completions/${id}` : `/trails/${trailId}/completions`, id ? 'PUT' : 'POST', body);
};
export const deleteCompletion = (token, id) => request(token, `/completions/${id}`, 'DELETE');
export const followTrail = (token, id, enabled) => request(token, `/trails/${id}/follow`, enabled ? 'PUT' : 'DELETE');
export const journal = (token, offset) => request(token, `/users/me/completions${page(offset)}`);
export const notifications = (token, offset) => request(token, `/notifications${page(offset)}`);
export const readNotification = (token, id) => request(token, `/notifications/${id}/read`, 'PATCH');
export const readAll = token => request(token, '/notifications/read-all', 'POST');
export const topAuthors = token => request(token, '/authors/top');
export const authorProfile = (token, id, offset) => request(token, `/authors/${id}${page(offset)}`);

export async function protectedImage(token, path, signal) {
  const response = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${token}` }, cache: 'no-store', signal });
  if (!response.ok) throw new Error('Slika nije dostupna.');
  return response.blob();
}
