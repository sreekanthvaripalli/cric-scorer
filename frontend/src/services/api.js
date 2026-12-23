const API_BASE = '/api'

function req(path, { method = 'GET', body, headers = {}, token = null } = {}) {
  const opts = {
    method,
    headers: { 'Content-Type': 'application/json', ...headers },
  }
  if (token) opts.headers['x-scoring-token'] = token
  if (body) opts.body = JSON.stringify(body)
  return fetch(`${API_BASE}${path}`, opts).then(async (res) => {
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `Request failed: ${res.status}`)
    return data
  })
}

export const api = {
  health: () => req('/health'),

  listMatches: () => req('/matches'),

  createMatch: (payload) => req('/matches', { method: 'POST', body: payload }),

  addPlayer: (matchId, payload) =>
    req(`/matches/${matchId}/players`, { method: 'POST', body: payload }),

  selectPlayingXI: (matchId, payload) =>
    req(`/matches/${matchId}/playing-xi`, { method: 'POST', body: payload }),

  getMatch: (matchId) => req(`/matches/${matchId}`),

  getMatchPublic: (matchId) => req(`/matches/${matchId}/public`),

  tossCall: (matchId, payload) =>
    req(`/matches/${matchId}/toss/call`, { method: 'POST', body: payload }),

  tossFlip: (matchId, payload) => req(`/matches/${matchId}/toss/flip`, { method: 'POST', body: payload }),

  resetToss: (matchId) => req(`/matches/${matchId}/toss/reset`, { method: 'POST' }),

  setStrike: (matchId, payload) =>
    req(`/matches/${matchId}/strike`, { method: 'POST', body: payload }),

  tossDecision: (matchId, payload) =>
    req(`/matches/${matchId}/toss/decision`, { method: 'POST', body: payload }),

  recordBall: (matchId, payload, token) =>
    req(`/matches/${matchId}/balls`, { method: 'POST', body: payload, token }),

  undoBall: (matchId, ballId, token) =>
    req(`/matches/${matchId}/balls/${ballId}/undo`, { method: 'POST', token }),

  getScorecard: (matchId) => req(`/matches/${matchId}/scorecard`),
  endInnings: (matchId, token) => req(`/matches/${matchId}/innings/end`, { method: 'POST', token }),

  getChecksum: (matchId) => req(`/matches/${matchId}/checksum`),

  exportJson: (matchId) => req(`/matches/${matchId}/export/json`),

  exportCsv: (matchId) => req(`/matches/${matchId}/export/csv`),

  exportPdf: (matchId) => fetch(`${API_BASE}/matches/${matchId}/export/pdf`),

  confirmScores: (matchId, token) =>
    req(`/matches/${matchId}/confirm`, { method: 'POST', token }),

  lockMatch: (matchId, token) =>
    req(`/matches/${matchId}/lock`, { method: 'POST', token }),

  unlockMatch: (matchId, token) =>
    req(`/matches/${matchId}/unlock`, { method: 'POST', token }),

  setManualResult: (matchId, payload, token) =>
    req(`/matches/${matchId}/result`, { method: 'POST', body: payload, token }),

  awardMVP: (matchId, payload, token) =>
    req(`/matches/${matchId}/mvp/award`, { method: 'POST', body: payload, token }),

  getMVP: (matchId) => req(`/matches/${matchId}/mvp`),

  requestScoring: (matchId, payload) =>
    req(`/matches/${matchId}/request-scoring`, { method: 'POST', body: payload }),

  listScoringRequests: (matchId, token) =>
    req(`/matches/${matchId}/scoring-requests`, { headers: { 'x-scoring-token': token } }),

  approveScoringRequest: (matchId, requestId, token) =>
    req(`/matches/${matchId}/scoring-requests/${requestId}/approve`, { method: 'POST', token }),

  rejectScoringRequest: (matchId, requestId, token) =>
    req(`/matches/${matchId}/scoring-requests/${requestId}/reject`, { method: 'POST', token }),

  revokeScoringRights: (matchId, payload, token) =>
    req(`/matches/${matchId}/scoring-rights/revoke`, { method: 'POST', body: payload, token }),

  transferOwnership: (matchId, payload, token) =>
    req(`/matches/${matchId}/transfer-ownership`, { method: 'POST', body: payload, token }),

  importJson: (payload) => req('/import/json', { method: 'POST', body: payload }),
}
