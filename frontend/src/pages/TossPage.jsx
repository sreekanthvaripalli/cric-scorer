import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api } from '../services/api.js'
import { getToken, storeToken } from '../services/storage.js'

export default function TossPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [match, setMatch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [calls, setCalls] = useState({ a: '', b: '' })
  const [caller, setCaller] = useState('a') // which team's captain calls heads/tails
  const [flipped, setFlipped] = useState(false)
  const [spinning, setSpinning] = useState(false)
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
      if (data.toss?.team_a_call || data.toss?.team_b_call) {
        setCalls({
          a: data.toss.team_a_call || '',
          b: data.toss.team_b_call || '',
        })
      }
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
      setCalls((prev) => ({ ...prev, [team]: call }))
      if (res.both_captains_called) {
        // Auto-flip once both captains have called
        await doFlip()
      }
    } catch (e) {
      setError(e.message)
    }
  }

async function doFlip() {
    if (spinning) return
    setError(null)
    setSpinning(true)
    // Spin for a random 4–10 seconds before revealing the result
    const spinMs = 4000 + Math.floor(Math.random() * 6000) // 4000–9999ms
    try {
      // Spin first, then decide the result based on where the coin stops
      await new Promise((r) => setTimeout(r, spinMs))
      // The coin stops on heads or tails (random)
      const coinResult = Math.random() < 0.5 ? 'heads' : 'tails'
      // Tell the backend the result so the toss is recorded consistently
      const res = await api.tossFlip(id, { coin_result: coinResult })
      setCoinResult(res.coin_result)
      setWinner(res.winner_team_id)
      setFlipped(true)
    } catch (e) {
      setError(e.message)
    } finally {
      setSpinning(false)
    }
  }

  async function handleFlipClick() {
    await doFlip()
  }

  async function handleFlipAgain() {
    // Reset the flip state, then flip again
    setFlipped(false)
    setCoinResult(null)
    setWinner(null)
    setDecision('')
    await doFlip()
  }

  async function handleResetToss() {
    setError(null)
    try {
      await api.resetToss(id)
      // Reset local state back to the pre-flip selection view
      setFlipped(false)
      setCoinResult(null)
      setWinner(null)
      setDecision('')
      setCalls({ a: '', b: '' })
      setCaller('a')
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

  // Extract captain names from match data
  const getCaptainName = (teamCode) => {
    const px = match?.playing_xi?.[teamCode]?.find((x) => x.is_captain);
    if (!px) return null;
    const player = match?.players?.find((p) => p.id === px.player_id);
    return player?.name || null;
  };

  const teamACaptainName = getCaptainName('a');
  const teamBCaptainName = getCaptainName('b');

  return (
    <div className="page">
      <div className="topbar">
        <h1>🪙 Toss</h1>
        <button className="btn secondary" onClick={() => navigate(`/match-setup/${id}`)}>← Back</button>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="card">
        <h2>{teamAName} vs {teamBName}</h2>

        {spinning ? (
          <div className="card" style={{ textAlign: 'center' }}>
            <div className="coin-flip-wrapper">
<div className="coin-spinner">
              <div className="coin-face front">H</div>
              <div className="coin-face back">T</div>
            </div>
            </div>
            <p className="muted" style={{ marginTop: '0.5rem' }}>Flipping the coin…</p>
          </div>
        ) : flipped ? (
          <>
            <div className="card" style={{ textAlign: 'center' }}>
              <div className="coin" style={{ animation: 'none' }}>
                <div className={`coin-face front ${coinResult === 'tails' ? 'tails' : ''}`}>{coinResult === 'heads' ? 'H' : 'T'}</div>
                <div className="coin-face back">{coinResult === 'heads' ? 'T' : 'H'}</div>
              </div>
              <h2 style={{ textTransform: 'capitalize' }}>Result: {coinResult}</h2>
              <p className="muted">Winner: {winner === 'a' ? teamAName : teamBName}{winner === 'a' && teamACaptainName ? ` (Captain: ${teamACaptainName})` : winner === 'b' && teamBCaptainName ? ` (Captain: ${teamBCaptainName})` : ''}</p>
            </div>

            {!decision && winner && (
              <div className="card" style={{ marginTop: '1rem', textAlign: 'center' }}>
                <button
                  className="btn secondary"
                  style={{ marginBottom: '0.75rem' }}
                  onClick={handleFlipAgain}
                  disabled={spinning}
                >
                  Flip Again
                </button>
                <button
                  className="btn secondary"
                  onClick={handleResetToss}
                  disabled={spinning}
                >
                  Reset Toss
                </button>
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
        ) : (
          <>
            <div className="chips" style={{ justifyContent: 'center', marginBottom: '0.75rem' }}>
              <span className="muted" style={{ marginRight: '0.5rem' }}>Captain calling:</span>
              <button className={`chip ${caller === 'a' ? 'active' : ''}`} onClick={() => setCaller('a')}>{teamAName} Captain ({teamACaptainName || 'N/A'})</button>
              <button className={`chip ${caller === 'b' ? 'active' : ''}`} onClick={() => setCaller('b')}>{teamBName} Captain ({teamBCaptainName || 'N/A'})</button>
            </div>

            <div className="fh">
              <div className="card" style={{ flex: 1, textAlign: 'center' }}>
                <h3>{teamAName}</h3>
                <p className="muted">Captain: {teamACaptainName || 'Not set'}</p>
                {caller === 'a' ? (
                  <>
                    <p className="muted">Chooses heads or tails:</p>
                    <div className="chips" style={{ justifyContent: 'center', marginTop: '0.5rem' }}>
                      <button className={`chip ${calls.a === 'heads' ? 'active' : ''}`} onClick={() => submitCall('a', 'heads')}>Heads</button>
                      <button className={`chip ${calls.a === 'tails' ? 'active' : ''}`} onClick={() => submitCall('a', 'tails')}>Tails</button>
                    </div>
                    <p className={calls.a ? 'muted' : 'muted'}>{calls.a ? `Called: ${calls.a}` : 'Waiting…'}</p>
                  </>
                ) : (
                  <p className="muted">Witnessing the toss</p>
                )}
              </div>
              <div className="card" style={{ flex: 1, textAlign: 'center' }}>
                <h3>{teamBName}</h3>
                <p className="muted">Captain: {teamBCaptainName || 'Not set'}</p>
                {caller === 'b' ? (
                  <>
                    <p className="muted">Chooses heads or tails:</p>
                    <div className="chips" style={{ justifyContent: 'center', marginTop: '0.5rem' }}>
                      <button className={`chip ${calls.b === 'heads' ? 'active' : ''}`} onClick={() => submitCall('b', 'heads')}>Heads</button>
                      <button className={`chip ${calls.b === 'tails' ? 'active' : ''}`} onClick={() => submitCall('b', 'tails')}>Tails</button>
                    </div>
                    <p className={calls.b ? 'muted' : 'muted'}>{calls.b ? `Called: ${calls.b}` : 'Waiting…'}</p>
                  </>
                ) : (
                  <p className="muted">Witnessing the toss</p>
                )}
              </div>
            </div>

            <button
              className="btn"
              style={{ width: '100%', marginTop: '1rem' }}
              onClick={handleFlipClick}
              disabled={!calls[caller] && !calls.a && !calls.b}
            >
              Flip Coin
            </button>
          </>
        )}
      </div>
    </div>
  )
}
