const TOKEN_KEY = (matchId) => `cric_token_${matchId}`

export function storeToken(matchId, token) {
  localStorage.setItem(TOKEN_KEY(matchId), token)
}

export function getToken(matchId) {
  return localStorage.getItem(TOKEN_KEY(matchId))
}

export function clearToken(matchId) {
  localStorage.removeItem(TOKEN_KEY(matchId))
}
