import React, { useState, useEffect, useMemo } from 'react'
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
  const [scorecard, setScorecard] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [offline, setOffline] = useState(false)
  const [showWicketModal, setShowWicketModal] = useState(false)
  const [showBowlerPicker, setShowBowlerPicker] = useState(false)
  const [showUndoConfirm, setShowUndoConfirm] = useState(false)
  const [manualBowlerId, setManualBowlerId] = useState(null)
  const [showStrikeEdit, setShowStrikeEdit] = useState(false)
  const [deliberateShortRun, setDeliberateShortRun] = useState(false)

  useEffect(() => {
    loadMatch()
    // WebSocket for live updates (with polling fallback in ws.js)
    const socket = openMatchSocket(id, (newMatch) => {
      setMatch(newMatch)
    })
    return () => {
      socket.close()
    }
  }, [id])

  async function loadMatch() {
    setLoading(true)
    try {
      const [mData, sData] = await Promise.all([api.getMatch(id), api.getScorecard(id).catch(() => null)])
      setMatch(mData)
      setScorecard(sData)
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
      battingName: current.batting_team_id === 'a' ? match.team_a_name : match.team_b_name,
      bowlingName: current.bowling_team_id === 'a' ? match.team_a_name : match.team_b_name,
    }
  }

  const state = getCurrentState()

  const curInnScorecard = scorecard?.innings?.find((i) => i.innings_number === state?.current?.innings_number)

  const outBatterIds = useMemo(() => {
    if (!state?.balls) return new Set()
    return new Set(state.balls.filter((b) => b.is_wicket && b.out_batter_id).map((b) => b.out_batter_id))
  }, [state?.balls])

  // Bowling team's players from the playing XI (for auto-defaulting the bowler)
  const bowlingXiPlayers = useMemo(() => {
    if (!match) return []
    const code = state?.current?.bowling_team_id
    if (!code) return []
    const xi = match.playing_xi?.[code] || []
    const fromXi = xi
      .map((px) => players.find((p) => p.id === px.player_id))
      .filter(Boolean)
    if (fromXi.length >= 1) return fromXi
    return players.filter((p) => p.team_code === code)
  }, [match, state])

  // All batting-team players (for striker/non-striker selection). The backend
  // accepts any batting-team batter here, so offer the whole team rather than
  // only the XI subset (the XI governs batting order, not eligibility to be on strike).
  const battingXiPlayers = useMemo(() => {
    if (!match) return []
    const code = state?.current?.batting_team_id
    if (!code) return []
    const fromTeam = players.filter((p) => p.team_code === code)
    if (fromTeam.length > 0) return fromTeam
    // Fallback: whatever the XI contains (e.g. if player team_code is missing)
    const xi = match.playing_xi?.[code] || []
    return xi.map((px) => players.find((p) => p.id === px.player_id)).filter(Boolean)
  }, [match, state])

  function resolveBowlerId() {
    if (manualBowlerId) return manualBowlerId
    if (state?.bowler) return state.bowler.id
    // First ball of an innings (or new innings): auto-default to the first
    // bowler of the bowling team so we never send a null bowler_id.
    const bowlers = bowlingXiPlayers
    return bowlers.length > 0 ? bowlers[0].id : null
  }

  async function setStrike(strikerId, nonStrikerId) {
    if (!strikerId) return
    // If non-striker not set, pick another batter from the XI (prefer a different one)
    if (!nonStrikerId || nonStrikerId === strikerId) {
      const alt = battingXiPlayers.find((p) => p.id !== strikerId)
      if (!alt) return
      nonStrikerId = alt.id
    }
    if (strikerId === nonStrikerId) return
    setError(null)
    // Optimistically update local state so the UI reflects the selection immediately
    setMatch((prev) => {
      if (!prev) return prev
      const innings = (prev.innings || []).map((inn) =>
        inn.status === 'in_progress'
          ? { ...inn, current_striker_id: strikerId, current_non_striker_id: nonStrikerId }
          : inn
      )
      return { ...prev, innings }
    })
    try {
      await api.setStrike(id, { striker_id: strikerId, non_striker_id: nonStrikerId })
      await loadMatch()
    } catch (e) {
      setError(e.message)
      // Revert optimistic update on failure
      await loadMatch()
    }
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

  async function endInnings() {
    const token = getToken(id)
    setError(null)
    try {
      await api.endInnings(id, token)
      await loadMatch()
    } catch (e) {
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
    return (
      <div className="keypad">
        <button className="btn run" onClick={() => handleRuns(0)}>0</button>
        <button className="btn run" onClick={() => handleRuns(1)}>1</button>
        <button className="btn run" onClick={() => handleRuns(2)}>2</button>
        <button className="btn run" onClick={() => handleRuns(3)}>3</button>

        <button className="btn run" onClick={() => handleRuns(4)}>4</button>
        <button className="btn run" onClick={() => handleRuns(5)}>5</button>
        <button className="btn run" onClick={() => handleRuns(6)}>6</button>
        <button className="btn wicket" onClick={() => startWicket()}>W</button>

        <button className="btn extra" onClick={() => handleExtras('nb')}>NB</button>
        <button className="btn extra" onClick={() => handleExtras('wd')}>WD</button>
        <button className="btn extra" onClick={() => handleExtras('bye')}>Bye</button>
        <button className="btn extra" onClick={() => handleExtras('lb')}>LB</button>

        <button className="btn ctl" onClick={() => setShowUndoConfirm(true)}>Undo</button>
        <button className={`btn ctl ${deliberateShortRun ? 'active' : ''}`} onClick={() => setDeliberateShortRun(!deliberateShortRun)}>Short Run</button>
        <button className="btn danger span-2" onClick={endInnings}>End Innings</button>
      </div>
    )
  }

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>
  if (!match) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>{error || 'Match not found'}</div>

  // Show the bowler picker on the first ball of an innings (so the scorer can
// pick/change the bowler). A default bowler is auto-selected in the background
// so a valid bowler_id is always sent, but the picker stays available.
  const needBowler = state && state.current && state.ballNumber === 1 && state.current.status === 'in_progress'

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

      {state && (() => {
        const totalValidBalls = Math.round(Number(state.current.overs_bowled || 0) * state.ballsPerOver)
        const formattedOvers = `${Math.floor(totalValidBalls / state.ballsPerOver)}.${totalValidBalls % state.ballsPerOver}`
        return (
        <>
        <div className="card">
          <div className="score-header">
            <div className="score-meta">
              <div><strong>Innings {state.current.innings_number}</strong> · Batting: {state.battingName}</div>
              {state.current.target_runs && <div>Target: <strong>{state.current.target_runs}</strong></div>}
            </div>
            <div className="scoreline">
              {state.current.total_runs}/{state.current.total_wickets}
              <span className="sub">({formattedOvers} ov)</span>
            </div>
          </div>
          <hr style={{ border: 'none', borderTop: '1px solid var(--line)', margin: '0.75rem 0' }} />
          <div className="crease-grid">
            <div className="crease-player">
              <div className="muted">Striker</div>
              <div className="name">{playerName(state.strikerId)}</div>
              {showStrikeEdit && (
                <select
                  className="btn small secondary"
                  style={{ marginTop: '0.35rem', width: '100%' }}
                  value={state.strikerId ?? ''}
                  onChange={(e) => setStrike(parseInt(e.target.value, 10), state.nonStrikerId)}
                >
                  <option value="">Select striker…</option>
                  {battingXiPlayers.filter((p) => !outBatterIds.has(p.id)).map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              )}
            </div>
            <div className="crease-player">
              <div className="muted">Non-Striker</div>
              <div className="name">{playerName(state.nonStrikerId)}</div>
              {showStrikeEdit && (
                <select
                  className="btn small secondary"
                  style={{ marginTop: '0.35rem', width: '100%' }}
                  value={state.nonStrikerId ?? ''}
                  onChange={(e) => setStrike(state.strikerId, parseInt(e.target.value, 10))}
                >
                  <option value="">Select non-striker…</option>
                  {battingXiPlayers.filter((p) => !outBatterIds.has(p.id)).map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              )}
            </div>
            <button className="btn small secondary crease-edit-btn" onClick={() => setShowStrikeEdit(!showStrikeEdit)}>
              {showStrikeEdit ? 'Done' : 'Edit strike'}
            </button>
          </div>
          {state.current.free_hit_pending && (
            <div className="banner freehit" style={{ marginTop: '0.75rem', marginBottom: 0 }}>FREE HIT</div>
          )}
          <hr style={{ border: 'none', borderTop: '1px solid var(--line)', margin: '0.75rem 0' }} />
          <div className="fh" style={{ alignItems: 'center' }}>
            <div style={{ flex: 1 }}>
              <div className="muted">Current Bowler</div>
              <div style={{ fontWeight: '700', fontSize: '1.05rem' }}>
                {resolveBowlerId() ? playerName(resolveBowlerId()) : '—'}
              </div>
            </div>
            {needBowler && (
              <button className="btn small secondary" onClick={() => setShowBowlerPicker(true)}>Pick Bowler</button>
            )}
          </div>
        </div>

        <div className="card">
          <div className="section-label first">Last balls</div>
          <div className="ball-log">
            {state.balls.length === 0 ? (
              <div className="muted">No deliveries yet</div>
            ) : (
              state.balls.slice(-6).map((b) => {
                let label = String(b.runs_batter + (b.runs_extras || 0))
                let cls = ''
                if (b.is_wicket) { label = 'W'; cls = 'w' }
                else if (b.extra_type) { cls = 'ex'; label = b.extra_type.toUpperCase() + (b.runs_extras > 1 ? `+${b.runs_extras}` : '') }
                else if (b.boundary_type === '4' || b.boundary_type === 4) cls = 'b4'
                else if (b.boundary_type === '6' || b.boundary_type === 6) cls = 'b6'
                return <span key={b.id} className={cls}>{label}</span>
              })
            )}
          </div>
        </div>

        {curInnScorecard && (
          <div className="card">
            <div className="section-label first">Batting</div>
            <div className="table-wrap">
              <table className="stats">
                <thead>
                  <tr>
                    <th>Batter</th>
                    <th className="num">R</th>
                    <th className="num">B</th>
                    <th className="num">4s</th>
                    <th className="num">6s</th>
                  </tr>
                </thead>
                <tbody>
                  {curInnScorecard.batting.map((b) => (
                    <tr key={b.striker_id}>
                      <td className="player-col">{playerName(b.striker_id)}{b.striker_id === state?.strikerId ? ' *' : ''}</td>
                      <td className="num">{b.runs}</td>
                      <td className="num">{b.balls}</td>
                      <td className="num">{b.fours}</td>
                      <td className="num">{b.sixes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="section-label">Bowling</div>
            <div className="table-wrap">
              <table className="stats">
                <thead>
                  <tr>
                    <th>Bowler</th>
                    <th className="num">O</th>
                    <th className="num">R</th>
                    <th className="num">W</th>
                  </tr>
                </thead>
                <tbody>
                  {curInnScorecard.bowling.map((bw) => (
                    <tr key={bw.bowler_id}>
                      <td className="player-col">{playerName(bw.bowler_id)}</td>
                      <td className="num">{Math.floor(bw.overs / state.ballsPerOver)}.{bw.overs % state.ballsPerOver}</td>
                      <td className="num">{bw.runs}</td>
                      <td className="num">{bw.wickets}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
        {needBowler && (
          <div style={{ marginBottom: '1rem', textAlign: 'center' }}>
            <p className="muted">Select bowler for over {state.overNumber}</p>
            <BowlerPicker
              open={showBowlerPicker}
              onClose={() => setShowBowlerPicker(false)}
              onSelect={handleBowlerSelect}
              players={players.filter((p) => p.team_code === state.current.bowling_team_id)}
            />
          </div>
        )}

        <div style={{ marginBottom: '1rem' }}>
          {renderKeypad()}
        </div>
        </>
        )
      })()}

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
        bowlerId={resolveBowlerId()}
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
