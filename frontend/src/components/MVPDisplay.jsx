import React, { useState, useEffect } from 'react'
import { api } from '../services/api.js'
import { getToken } from '../services/storage.js'

export default function MVPDisplay({ matchId, autoRefresh = true }) {
  const [mvp, setMVP] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    loadMVP()
    if (autoRefresh) {
      const timer = setInterval(loadMVP, 10000)
      return () => clearInterval(timer)
    }
  }, [matchId])

  async function loadMVP() {
    try {
      const data = await api.getMVP(matchId)
      setMVP(data.mvp || null)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  if (loading) return <div className="muted">Loading MVP…</div>
  if (error) return <div className="error-box">{error}</div>
  if (!mvp) return <div className="muted">MVP not awarded yet.</div>

  return (
    <div className="card">
      <h3>🏆 MVP</h3>
      <div style={{ display: 'flex', gap: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
        <div>
          <strong>{mvp.name || `Player ${mvp.player_id}`}</strong>
          <div className="muted">{mvp.points} pts</div>
          {mvp.reason_summary && <div className="muted" style={{ fontSize: '0.8rem' }}>{mvp.reason_summary}</div>}
        </div>
      </div>
    </div>
  )
}
