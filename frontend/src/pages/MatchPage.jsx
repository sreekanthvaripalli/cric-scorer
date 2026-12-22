import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api } from '../services/api.js'
import { getToken } from '../services/storage.js'
import Keypad from '../components/Keypad.jsx'
import WicketModal from '../components/WicketModal.jsx'
import BowlerPicker from '../components/BowlerPicker.jsx'
import { openMatchSocket } from '../services/ws.js'
import { enqueueBall } from '../services/offlineQueue.js'

export default function MatchPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [match, setMatch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [offline, setOffline] = useState(false)
  const [showWicketModal, setShowWicketModal] = useState(false)
  const [showBowlerPicker, setShowBowlerPicker] = useState(false)
  const [showUndoConfirm, setShowUndoConfirm] = useState(false)
  const [manualBowlerId, setManualBowlerId] = useState(null)
  const [deliberateShortRun, setDeliberateShortRun] = useState(false)

  useEffect(() => {
    loadMatch()
    const timer = setInterval(() => loadMatch(), 5000)
    // WebSocket for live updates (falls back to polling if WS unavailable)
    const socket = openMatchSocket(id, (newMatch) => {
      setMatch(newMatch)
    })
    return () => {
      clearInterval(timer)
      socket.close()
    }
  }, [id])

  async function loadMatch() {
    setLoading(true)
    try {
      const data = await api.getMatch(id)
      setMatch(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const players = match?.players || []
  const playerName = (pid) => players.find((p) => p.id === pid)?.name || `Player ${pid}`
  const ballsPerOver = match?.balls_per_over || 6

  const getCurrentState = () => {
    if (!match) return null
    const inningsList = match.innings || []
    const current = inningsList.find((i) => i.status === 'in_progress') || inningsList[inningsList.length - 1] || null
    if (!current) return null

    const balls = current.balls || []
    const sorted = [...balls].sort((a, b) => a.over_number - b.over_number || a.ball_number - b.ball_number)
    const lastOverNum = sorted.length ? Math.max(...sorted.map((b) => b.over_number)) : 0
    const validInLastOver = ballsPerOver > 0
      ? sorted.filter((b) => b.over_number === lastOverNum && b.is_valid_ball).length
      : 0
    let overNumber, ballNumber
    if (!sorted.length) {
      overNumber = 1
      ballNumber = 1
    } else if (validInLastOver >= ballsPerOver) {
      overNumber = lastOverNum + 1
      ballNumber = 1
    } else {
      overNumber = lastOverNum
      ballNumber = sorted.filter((b) => b.over_number === lastOverNum).length + 1
    }

    const lastBall = sorted[sorted.length - 1]
    const bowler = lastBall ? players.find((p) => p.id === lastBall.bowler_id) : null
    const battingTeamCode = current.batting_team_id
    const bowlingTeamCode = current.bowling_team_id

    return {
      current,
      balls: sorted,
      lastBall,
      overNumber,
      ballNumber,
      ballsPerOver,
      strikerId: current.current_striker_id,
      nonStrikerId: current.current_non_striker_id,
      bowler,
      battingTeamCode,
      bowlingTeamCode,
      battingName: match.team_a_name === current.batting_team_id ? match.team_a_name : match.team_b_name,
      bowlingName: match.team_a_name === current.bowling_team_id ? match.team_a_name : match.team_b_name,
    }
  }

  const state = getCurrentState()

  function resolveBowlerId() {
    if (manualBowlerId) return manualBowlerId
    return state?.bowler ? state.bowler.id : null
  }

  async function recordBall(payload) {
    const token = getToken(id)
    setError(null)
    try {
      const res = await api.recordBall(id, payload, token)
      setManualBowlerId(null)
      if (res.innings_completed || res.match_status === 'completed') {
        await loadMatch()
        return
      }
      await loadMatch()
    } catch (e) {
      // Offline: queue the ball for later sync
        if (typeof navigator !== 'undefined' && navigator.onLine === false) {
        try {
          await enqueueBall(id, payload, token)
          setOffline(true)
          setError('Offline: ball queued and will sync when online')
          return
        } catch (qe) {
          setError('Offline: failed to queue ball')
          return
        }
      }
      setError(e.message)
    }
  }

  async function undoLast() {
    if (!state?.lastBall) return
    setError(null)
    const token = getToken(id)
    try {
      await api.undoBall(id, state.lastBall.id, token)
      await loadMatch()
    } catch (e) {
      setError(e.message)
    } finally {
      setShowUndoConfirm(false)
    }
  }

  function handleRuns(runs) {
    const boundaryType = runs === 4 ? 4 : runs === 6 ? 6 : null
    const isDeliberate = deliberateShortRun
    recordBall({
      innings_id: state.current.innings_number,
      over_number: state.overNumber,
      ball_number: state.ballNumber,
      striker_id: state.strikerId,
      non_striker_id: state.nonStrikerId,
      bowler_id: resolveBowlerId(),
      runs_batter: runs,
      runs_extras: 0,
      extra_type: null,
      is_valid_ball: true,
      boundary_type: boundaryType,
      deliberate_short_run: isDeliberate,
    })
    if (isDeliberate) setDeliberateShortRun(false)
  }

  function handleExtras(type) {
    const isValid = type !== 'nb' && type !== 'wd'
    const defaultExtras = type === 'nb' || type === 'wd' ? 1 : 0
    recordBall({
      innings_id: state.current.innings_number,
      over_number: state.overNumber,
      ball_number: state.ballNumber,
      striker_id: state.strikerId,
      non_striker_id: state.nonStrikerId,
      bowler_id: resolveBowlerId(),
      runs_batter: 0,
      runs_extras: defaultExtras,
      extra_type: type,
      penalty_runs: type === 'penalty' ? 5 : 0,
      is_valid_ball: isValid,
      is_free_hit: false,
    })
  }

  function startWicket() {
    if (!state) return
    setShowWicketModal(true)
  }

  function handleWicketSubmit(payload) {
    setShowWicketModal(false)
    recordBall(payload)
  }

  function handleBowlerSelect(bowlerId) {
    setManualBowlerId(bowlerId)
    setShowBowlerPicker(false)
  }

  function renderKeypad() {
    if (!state || !state.current) return null
    const bowlerId = resolveBowlerId()
    return (
      <div className="keypad">
        <div>
          <button className="btn run" onClick={() => handleRuns(0)}>[0]</button>
          <button className="btn run" onClick={() => handleRuns(1)}>[1]</button>
          <button className="btn run" onClick={() => handleRuns(2)}>[2]</button>
          <button className="btn run" onClick={() => handleRuns(3)}>[3]</button>
          <button className="btn run" onClick={() => handleRuns(4)}>[4]</button>
        </div>
        <div>
          <button className="btn run" onClick={() => handleRuns(5)}>[5]</button>
          <button className="btn run" onClick={() => handleRuns(6)}>[6]</button>
          <button className="btn extra" onClick={() => handleExtras('nb')}>[NB]</button>
          <button className="btn extra" onClick={() => handleExtras('wd')}>[WD]</button>
        </div>
        <div>
          <button className="btn extra" onClick={() => handleExtras('bye')}>[Bye]</button>
          <button className="btn extra" onClick={() => handleExtras('lb')}>[LB]</button>
          <button className="btn wicket" onClick={() => startWicket()}>[Wicket]</button>
        </div>
        <div>
          <button className="btn ctl" onClick={() => setShowUndoConfirm(true)}>[Undo Last Ball]</button>
          <button className={`btn ctl ${deliberateShortRun ? 'active' : ''}`} onClick={() => setDeliberateShortRun(!deliberateShortRun)}>Deliberate SR</button>
          <button className="btn ctl">{state.current.total_wickets >= (match?.playing_xi?.a?.length || 11) - 1 || state.current.total_runs !== undefined ? '✓ Over Complete' : 'Over Complete'}</button>
        </div>
      </div>
    )
  }

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>
  if (!match) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>{error || 'Match not found'}</div>

  const needBowler = state && state.current && state.ballNumber === 1 && state.current.status === 'in_progress' && !resolveBowlerId()

  return (
    <div className="page-wide">
      <div className="topbar">
        <h1>{`${match.team_a_name} vs ${match.team_b_name}`}</h1>
        <div className="muted" style={{ fontSize: '0.85rem' }}>
          {match.format} · {match.overs_per_innings} ov
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}
      {offline && <div className="banner offline">Working offline — data will sync when online</div>}

      {match.status !== 'in_progress' && (
        <div className="card banner result">
          Match {match.status.toUpperCase()}{match.result ? ` — ${match.result}` : ''}
        </div>
      )}

      {state && (
        <>
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: '0.5rem', flexWrap: 'wrap' }}>
            <div style={{ fontSize: '0.8rem' }}>
              Innings {state.current.innings_number} · Batting: {state.battingName}
              {state.current.target_runs && <span style={{ marginLeft: '0.5rem' }}>Target: {state.current.target_runs}</span>}
            </div>
            <div style={{ textAlign: 'right' }}>
              <div className="scoreline">
                {state.current.total_runs}/{state.current.total_wickets}
              </div>
              <div className="sub">
                {Math.floor(state.current.overs_bowled)}.{Math.round((state.current.overs_bowled % 1) * state.ballsPerOver)}
                ov
              </div>
            </div>
          </div>
          <hr style={{ border: 'none', borderTop: '1px solid var(--line)', margin: '0.75rem 0' }} />
          <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', alignItems: 'center' }}>
            <div className="card" style={{ padding: '0.6rem', background: '#f1f5f9' }}>
              <div className="muted">Striker</div>
              <div style={{ fontWeight: '700' }}>{playerName(state.strikerId)}</div>
            </div>
            <div className="card" style={{ padding: '0.6rem', background: '#f1f5f9' }}>
              <div className="muted">Non-Striker</div>
              <div style={{ fontWeight: '700' }}>{playerName(state.nonStrikerId)}</div>
            </div>
            {state.current.free_hit_pending && (
              <div className="banner freehit">FREE HIT</div>
            )}
          </div>
          <hr style={{ border: 'none', borderTop: '1px solid var(--line)', margin: '0.75rem 0' }} />
          <div className="fh">
            <div style={{ flex: 1 }}>
              <div className="muted">Current Bowler</div>
              <div style={{ fontWeight: '700', fontSize: '1.05rem' }}>
                {state.bowler ? playerName(state.bowler.id) : manualBowlerId ? 'Picked' : '—'}
              </div>
            </div>
            {needBowler && (
              <button className="btn small secondary" onClick={() => setShowBowlerPicker(true)}>Pick Bowler</button>
            )}
          </div>
        </div>

        <div className="card">
          <div style={{ marginBottom: '0.75rem' }}>
            <span className="muted" style={{ fontSize: '0.75rem' }}>Last balls</span>
            <div className="ball-log">
              {state.balls.slice(-6).map((b) => {
                let label = String(b.runs_batter + (b.runs_extras || 0))
                let cls = ''
                if (b.is_wicket) { label = 'W'; cls = 'w' }
                else if (b.extra_type) { cls = 'ex'; label = b.extra_type.toUpperCase() + (b.runs_extras > 1 ? `+${b.runs_extras}` : '') }
                else if (b.boundary_type === '4' || b.boundary_type === 4) cls = 'b4'
                else if (b.boundary_type === '6' || b.boundary_type === 6) cls = 'b6'
                return <span key={b.id} className={cls}>{label}</span>
              })}
            </div>
          </div>
        </div>

        {needBowler && state.current && (
          <div style={{ marginBottom: '1rem', textAlign: 'center' }}>
            <p className="muted">Select bowler for over {state.overNumber}</p>
            {state.current.bowling_team_id === 'a' ? (
              <BowlerPicker
                open={showBowlerPicker}
                onClose={() => setShowBowlerPicker(false)}
                onSelect={handleBowlerSelect}
                players={players.filter((p) => p.team_code === 'b')}
              />
            ) : (
              <BowlerPicker
                open={showBowlerPicker}
                onClose={() => setShowBowlerPicker(false)}
                onSelect={handleBowlerSelect}
                players={players.filter((p) => p.team_code === 'a')}
              />
            )}
          </div>
        )}

        <div style={{ marginBottom: '1rem', textAlign: 'center' }}>
          {renderKeypad()}
        </div>
        </>
      )}

      <WicketModal
        open={showWicketModal}
        onClose={() => setShowWicketModal(false)}
        onSubmit={handleWicketSubmit}
        inningsNumber={state?.current?.innings_number}
        overNumber={state?.overNumber}
        ballNumber={state?.ballNumber}
        strikerId={state?.strikerId}
        nonStrikerId={state?.nonStrikerId}
        bowlingTeamCode={state?.bowlingTeamCode}
        players={players}
      />

      {showUndoConfirm && (
        <div className="modal-backdrop">
          <div className="modal">
            <h3>Undo Last Ball?</h3>
            <p className="muted">This will remove the last delivery and update the scoreboard.</p>
            <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end', marginTop: '1rem' }}>
              <button className="btn secondary small" onClick={() => setShowUndoConfirm(false)}>Cancel</button>
              <button className="btn danger small" onClick={undoLast}>Undo</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
