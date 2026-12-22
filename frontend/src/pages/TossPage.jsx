import React, { useState, useEffect } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { api } from '../services/api.js'
import { getToken, storeToken } from '../services/storage.js'

export default function TossPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [match, setMatch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [calls, setCalls] = useState({ a: '', b: '' })
  const [flipped, setFlipped] = useState(false)
  const [coinResult, setCoinResult] = useState(null)
  const [winner, setWinner] = useState(null)
  const [decision, setDecision] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    loadMatch()
  }, [id])

  async function loadMatch() {
    setLoading(true)
    try {
      const data = await api.getMatch(id)
      setMatch(data)
      if (data.toss?.team_a_call) setCalls({ a: data.toss.team_a_call, b: data.toss.team_b_call || '' })
      if (data.toss?.coin_result) {
        setFlipped(true)
        setCoinResult(data.toss.coin_result)
        setWinner(data.toss.winner_team_id)
      }
      if (data.toss?.toss_decision) {
        setDecision(data.toss.toss_decision)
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
      const res = await api.tossCall(id, { team_id: team, call })
      setCalls({ ...calls, [team]: call })
      if (res.both_captains_called) setFlipped(true)
    } catch (e) {
      setError(e.message)
    }
  }

  async function flipCoin() {
    setError(null)
    try {
      const res = await api.tossFlip(id)
      setCoinResult(res.coin_result)
      setWinner(res.winner_team_id)
      setFlipped(true)
    } catch (e) {
      setError(e.message)
    }
  }

  async function confirmDecision() {
    if (!decision) return
    setError(null)
    setSubmitting(true)
    try {
      await api.tossDecision(id, { team_id: winner, decision })
      navigate(`/match/${id}`)
    } catch (e) {
      setError(e.message)
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>

  const teamAName = match?.team_a_name || 'Team A'
  const teamBName = match?.team_b_name || 'Team B'

  return (
    <div className="page">
      <div className="topbar">
        <h1>🪙 Toss</h1>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="card">
        <h2>{teamAName} vs {teamBName}</h2>

        {!flipped ? (
          <>
            <div className="fh">
              <div className="card" style={{ flex: 1, textAlign: 'center' }}>
                <h3>{teamAName}</h3>
                <div className="chips" style={{ justifyContent: 'center', marginTop: '0.5rem' }}>
                  <button className={`chip ${calls.a === 'heads' ? 'active' : ''}`} onClick={() => submitCall('a', 'heads')}>Heads</button>
                  <button className={`chip ${calls.a === 'tails' ? 'active' : ''}`} onClick={() => submitCall('a', 'tails')}>Tails</button>
                </div>
                <p className={calls.a ? 'muted' : 'muted'}>{calls.a ? `Called: ${calls.a}` : 'Waiting…'}</p>
              </div>
              <div className="card" style={{ flex: 1, textAlign: 'center' }}>
                <h3>{teamBName}</h3>
                <div className="chips" style={{ justifyContent: 'center', marginTop: '0.5rem' }}>
                  <button className={`chip ${calls.b === 'heads' ? 'active' : ''}`} onClick={() => submitCall('b', 'heads')}>Heads</button>
                  <button className={`chip ${calls.b === 'tails' ? 'active' : ''}`} onClick={() => submitCall('b', 'tails')}>Tails</button>
                </div>
                <p className={calls.b ? 'muted' : 'muted'}>{calls.b ? `Called: ${calls.b}` : 'Waiting…'}</p>
              </div>
            </div>

            <button
              className="btn"
              style={{ width: '100%', marginTop: '1rem' }}
              onClick={flipCoin}
              disabled={!calls.a || !calls.b}
            >
              Flip Coin
            </button>
          </>
        ) : (
          <>
            <div className="card" style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '4rem' }}>{coinResult === 'heads' ? '🪙' : '🪙'}</div>
              <h2 style={{ textTransform: 'capitalize' }}>Result: {coinResult}</h2>
              <p className="muted">Winner: {winner === 'a' ? teamAName : teamBName}</p>
            </div>

            {!decision && winner && (
              <div className="card" style={{ marginTop: '1rem', textAlign: 'center' }}>
                <p>{winner === 'a' ? teamAName : teamBName} won the toss — choose:</p>
                <div className="chips" style={{ justifyContent: 'center', marginTop: '0.5rem' }}>
                  <button className={`chip ${decision === 'bat' ? 'active' : ''}`} onClick={() => setDecision('bat')}>Bat First</button>
                  <button className={`chip ${decision === 'field' ? 'active' : ''}`} onClick={() => setDecision('field')}>Bowl First</button>
                </div>
              </div>
            )}

            {decision && winner && (
              <div style={{ textAlign: 'center', marginTop: '1rem' }}>
                <button className="btn" onClick={confirmDecision} disabled={submitting} style={{ minWidth: '200px' }}>
                  {submitting ? 'Confirming…' : `Confirm: ${decision === 'bat' ? 'Bat' : 'Bowl'} First`}
                </button>
              </div>
            )}
          </>
        )}
      </div>

      <div className="card">
        <Link to={`/match-setup/${id}`} className="btn-link">← Back to Setup</Link>
      </div>
    </div>
  )
}
