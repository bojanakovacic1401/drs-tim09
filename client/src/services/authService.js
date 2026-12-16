async function request(path, { method = 'GET', data, token } = {}) {
  const headers = {};
  if (data) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`/api/auth/${path}`, {
    method, headers, body: data ? JSON.stringify(data) : undefined,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(payload.message || payload.msg || 'Zahtev nije uspeo.');
    error.status = response.status;
    error.retryAfter = payload.retry_after;
    throw error;
  }
  return payload;
}
export const register = data => request('register', { method: 'POST', data });
export const login = data => request('login', { method: 'POST', data });
export const getMe = token => request('me', { token });
export const logout = token => request('logout', { method: 'POST', token });
