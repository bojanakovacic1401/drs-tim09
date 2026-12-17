async function api(path, token, method = 'GET', body) {
  const headers = { Authorization: `Bearer ${token}` };
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }
  const response = await fetch(`/api/${path}`, { method, headers, body, cache: 'no-store' });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(payload.message || payload.msg || 'Zahtev nije uspeo.');
    error.status = response.status;
    throw error;
  }
  return payload;
}

export const updateProfile = (token, data) => api('users/me', token, 'PUT', data);
export const uploadImage = (token, data) => api('users/me/image', token, 'POST', data);
export const deleteImage = token => api('users/me/image', token, 'DELETE');
export const myRequests = token => api('users/me/author-requests', token);
export const requestAuthor = token => api('users/me/author-requests', token, 'POST');
export const adminUsers = token => api('admin/users', token);
export const adminRequests = token => api('admin/author-requests', token);
export const deleteUser = (token, id) => api(`admin/users/${id}`, token, 'DELETE');
export const decideRequest = (token, id, data) => api(`admin/author-requests/${id}/decision`, token, 'POST', data);

export async function profileImage(token) {
  const response = await fetch('/api/users/me/image', {
    headers: { Authorization: `Bearer ${token}` }, cache: 'no-store'
  });
  if (response.status === 404) return null;
  if (!response.ok) {
    const error = new Error('Nije moguće učitati profilnu sliku.');
    error.status = response.status;
    throw error;
  }
  return await response.blob();
}
