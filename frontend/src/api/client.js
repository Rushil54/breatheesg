const BASE_URL = '/api';

function getToken() {
  return localStorage.getItem('authToken');
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = {
    ...(options.headers || {}),
    ...(token ? { Authorization: `Token ${token}` } : {}),
  };
  if (!(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }
  const res = await fetch(`${BASE_URL}${path}`, { ...options, headers });
  if (res.status === 204) return null;
  const data = await res.json();
  if (!res.ok) throw { status: res.status, data };
  return data;
}

export const api = {
  login: (credentials) =>
    request('/auth/login/', { method: 'POST', body: JSON.stringify(credentials) }),
  logout: () =>
    request('/auth/logout/', { method: 'POST' }),
  me: () =>
    request('/auth/me/'),

  // Uploads
  uploadFile: (file, sourceType) => {
    const form = new FormData();
    form.append('file', file);
    form.append('source_type', sourceType);
    return request('/uploads/', { method: 'POST', body: form });
  },
  getUploads: () => request('/uploads/list/'),
  getUpload: (id) => request(`/uploads/${id}/`),

  // Records
  getRecords: (params = {}) => {
    const q = new URLSearchParams(params).toString();
    return request(`/records/${q ? '?' + q : ''}`);
  },
  getRecord: (id) => request(`/records/${id}/`),
  approveRecord: (id) => request(`/records/${id}/approve/`, { method: 'POST' }),
  flagRecord: (id, reason) =>
    request(`/records/${id}/flag/`, { method: 'POST', body: JSON.stringify({ reason }) }),
  lockRecord: (id) => request(`/records/${id}/lock/`, { method: 'POST' }),
  bulkApprove: (ids) =>
    request('/records/bulk_approve/', { method: 'POST', body: JSON.stringify({ ids }) }),

  // Dashboard
  getDashboard: () => request('/dashboard/'),

  // Audit
  getAudit: () => request('/audit/'),
};
