import React, { useState, useEffect } from 'react'
import { api } from '../services/api.js'
import { getToken } from '../services/storage.js'

export default function TossWidget({ matchId, autoRefresh = true }) {
  const [toss, setToss] = useState(null)
  const [calls, setCalls] = useState({ a: '', b: '' })
  const [flipped, setFlipped] = useState(false)
  const [coinResult, setCoinResult] = useState(null)
  const [winner, setWinner] = useState(null)
  const [decision, setDecision] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    loadToss()
    if (autoRefresh) {
      const timer = setInterval(loadToss, 3000)
      return () => clearInterval(timer)
    }
  }, [matchId])

  async function loadToss() {
    try {
      const data = await api.getMatch(matchId)
      if (data.toss) {
        setToss(data.toss)
        setCalls({ a: data.toss.team_a_call || '', b: data.toss.team_b_call || '' })
        setFlipped(!!data.toss.coin_result)
        setCoinResult(data.toss.coin_result || null)
        setWinner(data.toss.winner_team_id || null)
        setDecision(data.toss.toss_decision || '')
      }
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function submitCall(team, call) {
    setError(null)
    try {
      const res = await api.tossCall(matchId, { team_id: team, call })
      setCalls({ ...calls, [team]: call })
      if (res.both_captains_called) setFlipped(true)
    } catch (e) {
      setError(e.message)
    }
  }

  async function flipCoin() {
    setError(null)
    try {
      const res = await api.tossFlip(matchId)
      setCoinResult(res.coin_result)
      setWinner(res.winner_team_id)
      setFlipped(true)
    } catch (e) {
      setError(e.message)
    }
  }

  async function confirmDecision() {
    if (!decision || !winner) return
    setError(null)
    try {
      await api.tossDecision(matchId, { team_id: winner, decision })
      loadToss()
    } catch (e) {
      setError(e.message)
    }
  }

  if (loading) return <div className="muted">Loading toss…</div>
  if (!toss) return <div className="muted">No toss data yet</div>

  return (
    <div className="card">
      <h3>🪙 Toss</h3>
      {error && <div className="error-box">{error}</div>}

      {!flipped ? (
        <>
          <div className="fh">
            <div className="card" style={{ flex: 1, textAlign: 'center' }}>
              <h4>Team A</h4>
              <div className="chips" style={{ justifyContent: 'center', marginTop: '0.5rem' }}>
                <button className={`chip ${calls.a === 'heads' ? 'active' : ''}`} onClick={() => submitCall('a', 'heads')}>Heads</button>
                <button className={`chip ${calls.a === 'tails' ? 'active' : ''}`} onClick={() => submitCall('a', 'tails')}>Tails</button>
              </div>
              <p className="muted">{calls.a ? `Called: ${calls.a}` : 'Waiting…'}</p>
            </div>
            <div className="card" style={{ flex: 1, textAlign: 'center' }}>
              <h4>Team B</h4>
              <div className="chips" style={{ justifyContent: 'center', marginTop: '0.5rem' }}>
                <button className={`chip ${calls.b === 'heads' ? 'active' : ''}`} onClick={() => submitCall('b', 'heads')}>Heads</button>
                <button className={`chip ${calls.b === 'tails' ? 'active' : ''}`} onClick={() => submitCall('b', 'tails')}>Tails</button>
              </div>
              <p className="muted">{calls.b ? `Called: ${calls.b}` : 'Waiting…'}</p>
            </div>
          </div>

          <button className="btn" style={{ width: '100%', marginTop: '1rem' }} onClick={flipCoin} disabled={!calls.a || !calls.b}>
            Flip Coin
          </button>
        </>
      ) : (
        <>
          <div className="card" style={{ textAlign: 'center' }}>
            <div style={{ fontSize: '3rem' }}>{coinResult === 'heads' ? '🪙' : '🪙'}</div>
            <h2 style={{ textTransform: 'capitalize' }}>Result: {coinResult}</h2>
            <p className="muted">Winner: {winner === 'a' ? 'Team A' : 'Team B'}</p>
          </div>

          {!decision && winner && (
            <div className="card" style={{ marginTop: '1rem', textAlign: 'center' }}>
              <p>{winner === 'a' ? 'Team A' : 'Team B'} won the toss — choose:</p>
              <div className="chips" style={{ justifyContent: 'center', marginTop: '0.5rem' }}>
                <button className={`chip ${decision === 'bat' ? 'active' : ''}`} onClick={() => setDecision('bat')}>Bat First</button>
                <button className={`chip ${decision === 'field' ? 'active' : ''}`} onClick={() => setDecision('field')}>Bowl First</button>
              </div>
            </div>
          )}

          {decision && winner && (
            <div style={{ textAlign: 'center', marginTop: '1rem' }}>
              <button className="btn" onClick={confirmDecision} style={{ minWidth: '200px' }}>
                Confirm: {decision === 'bat' ? 'Bat' : 'Bowl'} First
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
