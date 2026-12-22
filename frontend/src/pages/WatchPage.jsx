import React, { useState, useEffect } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { api } from '../services/api.js'
import { openMatchSocket } from '../services/ws.js'

export default function WatchPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [match, setMatch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [lastUpdated, setLastUpdated] = useState(null)

  useEffect(() => {
    loadMatch()
    const timer = setInterval(() => loadMatch(), 5000)
    // WebSocket for live updates (falls back to polling if WS unavailable)
    const socket = openMatchSocket(id, (newMatch) => {
      setMatch(newMatch)
      setLastUpdated(new Date())
    })
    return () => {
      clearInterval(timer)
      socket.close()
    }
  }, [id])

  async function loadMatch() {
    try {
      const data = await api.getMatch(id)
      setMatch(data)
      setLastUpdated(new Date())
      setError(null)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const playersMap = new Map((match?.players || []).map((p) => [p.id, p]))
  const playerName = (pid) => playersMap.get(pid)?.name || `Player ${pid}`

  function formatOvers(overs) {
    if (!overs) return '0.0'
    const whole = Math.floor(overs)
    const frac = Math.round((overs - whole) * 10)
    return `${whole}.${frac}`
  }

  function getCurrentState() {
    if (!match) return null
    const inningsList = match.innings || []
    const current = inningsList.find((i) => i.status === 'in_progress') || inningsList[inningsList.length - 1] || null
    if (!current) return null

    const balls = current.balls || []
    const sorted = [...balls].sort((a, b) => a.over_number - b.over_number || a.ball_number - b.ball_number)
    const lastOverNum = sorted.length ? Math.max(...sorted.map((b) => b.over_number)) : 0
    const validInLastOver = sorted.filter((b) => b.over_number === lastOverNum && b.is_valid_ball).length
    let overNumber, ballNumber
    if (!sorted.length) {
      overNumber = 1
      ballNumber = 1
    } else if (validInLastOver >= (match.balls_per_over || 6)) {
      overNumber = lastOverNum + 1
      ballNumber = 1
    } else {
      overNumber = lastOverNum
      ballNumber = sorted.filter((b) => b.over_number === lastOverNum).length + 1
    }

    return {
      current,
      balls: sorted,
      overNumber,
      ballNumber,
      strikerId: current.current_striker_id,
      nonStrikerId: current.current_non_striker_id,
    }
  }

  const state = getCurrentState()

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>
  if (!match) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>{error || 'Match not found'}</div>

  return (
    <div className="page-wide">
      <div className="topbar">
        <h1>🏏 Watch Match</h1>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
          <div>
            <strong>{match.team_a_name} vs {match.team_b_name}</strong>
            <div className="muted">{match.format} · {match.overs_per_innings} ov · ID: {match.id.slice(0, 8)}</div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="muted">Status: <strong>{match.status}</strong></div>
            {match.result && <div className="banner result" style={{ marginTop: '0.5rem' }}>{match.result}</div>}
          </div>
        </div>
        {match.toss && match.toss.coin_result && (
          <div className="muted" style={{ marginTop: '0.5rem' }}>
            Toss: {match.toss.winner_team_id === 'a' ? match.team_a_name : match.team_b_name} won — chose to {match.toss.toss_decision}
          </div>
        )}
      </div>

      {state && (
        <>
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: '0.5rem', flexWrap: 'wrap' }}>
            <div style={{ fontSize: '0.8rem' }}>
              Innings {state.current.innings_number} · Batting: {state.current.batting_team_id === 'a' ? match.team_a_name : match.team_b_name}
              {state.current.target_runs && <span style={{ marginLeft: '0.5rem' }}>Target: {state.current.target_runs}</span>}
            </div>
            <div style={{ textAlign: 'right' }}>
              <div className="scoreline">
                {state.current.total_runs}/{state.current.total_wickets}
              </div>
              <div className="sub">
                {formatOvers(state.current.overs_bowled)} ov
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
        </div>

        <div className="card">
          <h4>Recent Deliveries</h4>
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

        <div className="card">
          <h4>Batting</h4>
          <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
            {state.current.batting_team_id === 'a'
              ? match?.playing_xi?.a?.map((px) => {
                  const p = playersMap.get(px.player_id)
                  if (!p) return null
                  const b = state.balls.filter((ball) => ball.striker_id === px.player_id || ball.non_striker_id === px.player_id)
                  const runs = b.reduce((s, ball) => s + ball.runs_batter, 0)
                  const ballsFaced = b.filter((ball) => ball.is_valid_ball).length
                  return (
                    <div key={px.player_id} className="card" style={{ flex: 1, minWidth: '120px', textAlign: 'center' }}>
                      <strong>{p.name}</strong>
                      <div className="muted">{runs} ({ballsFaced}b)</div>
                    </div>
                  )
                })
              : match?.playing_xi?.b?.map((px) => {
                  const p = playersMap.get(px.player_id)
                  if (!p) return null
                  const b = state.balls.filter((ball) => ball.striker_id === px.player_id || ball.non_striker_id === px.player_id)
                  const runs = b.reduce((s, ball) => s + ball.runs_batter, 0)
                  const ballsFaced = b.filter((ball) => ball.is_valid_ball).length
                  return (
                    <div key={px.player_id} className="card" style={{ flex: 1, minWidth: '120px', textAlign: 'center' }}>
                      <strong>{p.name}</strong>
                      <div className="muted">{runs} ({ballsFaced}b)</div>
                    </div>
                  )
                })}
          </div>
        </div>

        <div className="card">
          <h4>Bowling</h4>
          <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
            {state.current.bowling_team_id === 'a'
              ? match?.playing_xi?.a?.map((px) => {
                  const p = playersMap.get(px.player_id)
                  if (!p) return null
                  const bowled = state.balls.filter((ball) => ball.bowler_id === px.player_id)
                  const overs = bowled.filter((ball) => ball.is_valid_ball).length
                  const runs = bowled.reduce((s, ball) => s + ball.runs_batter + (ball.extra_type !== 'bye' ? ball.runs_extras : 0), 0)
                  const wkts = bowled.filter((ball) => ball.is_wicket && ['bowled', 'caught', 'lbw', 'stumped', 'hit wicket'].includes(ball.dismissal_mode)).length
                  return (
                    <div key={px.player_id} className="card" style={{ flex: 1, minWidth: '120px', textAlign: 'center' }}>
                      <strong>{p.name}</strong>
                      <div className="muted">{formatOvers(overs)} ov, {runs} runs, {wkts} wkts</div>
                    </div>
                  )
                })
              : match?.playing_xi?.b?.map((px) => {
                  const p = playersMap.get(px.player_id)
                  if (!p) return null
                  const bowled = state.balls.filter((ball) => ball.bowler_id === px.player_id)
                  const overs = bowled.filter((ball) => ball.is_valid_ball).length
                  const runs = bowled.reduce((s, ball) => s + ball.runs_batter + (ball.extra_type !== 'bye' ? ball.runs_extras : 0), 0)
                  const wkts = bowled.filter((ball) => ball.is_wicket && ['bowled', 'caught', 'lbw', 'stumped', 'hit wicket'].includes(ball.dismissal_mode)).length
                  return (
                    <div key={px.player_id} className="card" style={{ flex: 1, minWidth: '120px', textAlign: 'center' }}>
                      <strong>{p.name}</strong>
                      <div className="muted">{formatOvers(overs)} ov, {runs} runs, {wkts} wkts</div>
                    </div>
                  )
                })}
          </div>
        </div>

        <div className="card">
          <div className="muted" style={{ fontSize: '0.75rem', textAlign: 'center' }}>
            Auto-updating every 5s · Last updated: {lastUpdated?.toLocaleTimeString() || '—'}
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'center', marginTop: '0.5rem' }}>
            <button className="btn secondary" onClick={() => navigator.clipboard.writeText(window.location.href)}>
              Share Link
            </button>
            <Link to={`/scorecard/${id}`} className="btn secondary">Scorecard</Link>
          </div>
        </div>
      </>)}
    </div>
  )
}
