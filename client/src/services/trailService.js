async function request(path, token, method = 'GET', body) {
  const headers = { Authorization: `Bearer ${token}` };
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }
  const response = await fetch(`/api/trails${path}`, { method, headers, body, cache: 'no-store' });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.message || data.msg || 'Zahtev nije uspeo.');
    error.status = response.status;
    throw error;
  }
  return data;
}

function multipart(data, image) {
  const body = new FormData();
  body.set('data', JSON.stringify(data));
  if (image?.size) body.set('image', image);
  return body;
}

export const listTrails = (token, params) => request(`?${new URLSearchParams(params)}`, token);
export const popularTrails = token => request('/popular', token);
export const getTrail = (token, id) => request(`/${id}`, token);
export const saveTrail = (token, id, data, image) => request(id ? `/${id}` : '', token, id ? 'PUT' : 'POST', multipart(data, image));
export const deleteTrail = (token, id) => request(`/${id}`, token, 'DELETE');
export const rateTrail = (token, id, score) => request(`/${id}/rating`, token, 'PUT', { score });
export const removeRating = (token, id) => request(`/${id}/rating`, token, 'DELETE');
export const changeFavorite = (token, id, enabled) => request(`/${id}/favorite`, token, enabled ? 'PUT' : 'DELETE');
export const listComments = (token, id, offset = 0) => request(`/${id}/comments?offset=${offset}&limit=20`, token);
export const saveComment = (token, trailId, commentId, data, image) => request(
  `/${trailId}/comments${commentId ? '/' + commentId : ''}`, token, commentId ? 'PUT' : 'POST', multipart(data, image));
export const deleteComment = (token, trailId, commentId) => request(`/${trailId}/comments/${commentId}`, token, 'DELETE');

export async function fetchTrailImage(token, path, signal) {
  const response = await fetch(`/api/trails${path}`, { headers: { Authorization: `Bearer ${token}` }, cache: 'no-store', signal });
  if (!response.ok) throw new Error('Slika nije dostupna.');
  return response.blob();
}
