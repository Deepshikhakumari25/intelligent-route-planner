const BASE = '/api'

async function req(path, options = {}) {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(body.detail || `Request failed (${res.status})`)
  }
  return body
}

export const api = {
  health: () => req('/health'),
  graphInfo: () => req('/graph/info'),
  graphEdges: () => req('/graph/edges'),
  route: (payload) => req('/route', { method: 'POST', body: JSON.stringify(payload) }),
  alternatives: (payload) =>
    req('/alternatives', { method: 'POST', body: JSON.stringify(payload) }),
  recalculate: (payload) =>
    req('/route/recalculate', { method: 'POST', body: JSON.stringify(payload) }),
  trafficUpdate: (edge_id, factor) =>
    req('/traffic/update', { method: 'POST', body: JSON.stringify({ edge_id, factor }) }),
  congestion: (payload) =>
    req('/traffic/congestion', { method: 'POST', body: JSON.stringify(payload) }),
  trafficRecover: (edge_id) =>
    req('/traffic/recover', {
      method: 'POST',
      body: JSON.stringify(edge_id ? { edge_id } : {}),
    }),
  closeRoad: (edge_id) =>
    req('/roads/close', { method: 'POST', body: JSON.stringify({ edge_id }) }),
  openRoad: (edge_id) =>
    req('/roads/open', { method: 'POST', body: JSON.stringify({ edge_id }) }),
}
