import React, { useState, useEffect } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { api } from '../services/api.js'
import { openMatchSocket } from '../services/ws.js'

const BOWLER_CREDITED_MODES = new Set(['bowled', 'caught', 'lbw', 'stumped', 'hit wicket', 'hit_wicket'])

export default function WatchPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [match, setMatch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [lastUpdated, setLastUpdated] = useState(null)
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    loadMatch()
    // WebSocket for live updates (falls back to polling if WS unavailable)
    const socket = openMatchSocket(id, (newMatch) => {
      setMatch(newMatch)
      setLastUpdated(new Date())
    })
    return () => {
      socket.close()
    }
  }, [id])

  useEffect(() => {
    if (!match || match.status === 'completed' || match.status === 'locked') return
    const timer = setInterval(() => {
      loadMatch()
    }, 5000)
    return () => clearInterval(timer)
  }, [id, match?.status])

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
  const playerName = (pid) => {
    if (pid == null) return '—'
    return playersMap.get(pid)?.name || `Player ${pid}`
  }

  const ballsPerOver = match?.balls_per_over || 6

  function formatBallsAsOvers(validBalls) {
    const count = validBalls || 0
    return `${Math.floor(count / ballsPerOver)}.${count % ballsPerOver}`
  }

  function formatOvers(overs) {
    if (!overs) return '0.0'
    return formatBallsAsOvers(Math.round(Number(overs) * ballsPerOver))
  }

  function statusBadgeClass(status) {
    if (status === 'in_progress') return 'badge live'
    if (status === 'completed' || status === 'locked') return 'badge done'
    return 'badge'
  }

  function getCurrentState() {
    if (!match) return null
    const inningsList = match.innings || []
    const current = inningsList.find((i) => i.status === 'in_progress') || inningsList[inningsList.length - 1] || null
    if (!current) return null

    const balls = [...(current.balls || [])].sort(
      (a, b) => a.over_number - b.over_number || a.ball_number - b.ball_number
    )
    const battingCode = current.batting_team_id
    const bowlingCode = current.bowling_team_id
    const battingTeamName = battingCode === 'a' ? match.team_a_name : match.team_b_name

    // Build batting rows from deliveries (striker stats only) + XI fallback order.
    const battingStats = new Map()
    const outIds = new Set()
    for (const ball of balls) {
      if (ball.is_wicket && ball.out_batter_id != null) {
        outIds.add(ball.out_batter_id)
      }
      if (ball.striker_id == null) continue
      const row = battingStats.get(ball.striker_id) || {
        playerId: ball.striker_id,
        runs: 0,
        balls: 0,
        fours: 0,
        sixes: 0,
        dismissed: false,
      }
      row.runs += ball.runs_batter || 0
      if (ball.is_valid_ball) row.balls += 1
      if (ball.boundary_type === '4' || ball.boundary_type === 4) row.fours += 1
      if (ball.boundary_type === '6' || ball.boundary_type === 6) row.sixes += 1
      if (ball.is_wicket && (ball.out_batter_id == null || ball.out_batter_id === ball.striker_id)) {
        row.dismissed = true
      }
      battingStats.set(ball.striker_id, row)
    }

    const battingOrderIds = (match.playing_xi?.[battingCode] || []).map((px) => px.player_id)
    const seenBatters = new Set()
    const battingRows = []
    for (const pid of [...battingOrderIds, ...battingStats.keys()]) {
      if (seenBatters.has(pid)) continue
      seenBatters.add(pid)
      const stats = battingStats.get(pid)
      if (!stats) continue
      battingRows.push({
        ...stats,
        dismissed: stats.dismissed || outIds.has(pid),
      })
    }

    // Build bowling rows from deliveries.
    const bowlingStats = new Map()
    for (const ball of balls) {
      if (ball.bowler_id == null) continue
      const row = bowlingStats.get(ball.bowler_id) || {
        playerId: ball.bowler_id,
        validBalls: 0,
        runs: 0,
        wickets: 0,
        extras: 0,
      }
      if (ball.is_valid_ball) row.validBalls += 1
      row.runs += ball.runs_batter || 0
      if (ball.extra_type !== 'bye' && ball.extra_type !== 'penalty') {
        row.runs += ball.runs_extras || 0
      }
      if (ball.extra_type) {
        row.extras = (row.extras || 0) + (ball.runs_extras || 0)
      }
      if (ball.is_wicket && BOWLER_CREDITED_MODES.has((ball.dismissal_mode || '').toLowerCase())) {
        row.wickets += 1
      }
      bowlingStats.set(ball.bowler_id, row)
    }

    const bowlingRows = [...bowlingStats.values()]

    return {
      current,
      balls,
      battingCode,
      bowlingCode,
      battingTeamName,
      battingRows,
      bowlingRows,
      strikerId: current.current_striker_id,
      nonStrikerId: current.current_non_striker_id,
    }
  }

  function handleShare() {
    navigator.clipboard?.writeText(window.location.href).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }).catch(() => {})
  }

  function formatResult(text) {
    if (!text) return ''
    return text
      .replace(/\b1\s+Runs\b/gi, '1 run')
      .replace(/\b1\s+Wickets\b/gi, '1 wicket')
      .replace(/\bWon By\b/g, 'won by')
      .replace(/\bRuns\b/g, 'runs')
      .replace(/\bWickets\b/g, 'wickets')
  }

  const state = getCurrentState()

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>
  if (!match) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>{error || 'Match not found'}</div>

  const tossWinner = match.toss?.winner_team_id === 'a' ? match.team_a_name : match.team_b_name

  return (
    <div className="page-wide scorecard-page">
      <div className="topbar sc-topbar">
        <h1>🏏 Watch Match</h1>
        <button className="btn secondary small" onClick={() => navigate('/')}>← Back</button>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="sc-card sc-match-card">
        <div className="sc-match-body">
          <div className="sc-match-title-row">
            <strong className="sc-match-title">{match.team_a_name} vs {match.team_b_name}</strong>
            <span className={statusBadgeClass(match.status)}>
              {match.status.replace('_', ' ')}
            </span>
          </div>
          <div className="sc-match-meta">
            <span>{match.format} · {match.overs_per_innings} ov</span>
            <span className="sc-meta-sep">·</span>
            <span className="match-card-id">{match.id.slice(0, 8)}</span>
            {match.toss && match.toss.coin_result && (
              <>
                <span className="sc-meta-sep">·</span>
                <span>Toss: {tossWinner} chose to {match.toss.toss_decision}</span>
              </>
            )}
          </div>
        </div>
        {match.result && (
          <div className="sc-match-result">{formatResult(match.result)}</div>
        )}
      </div>

      {state ? (
        <>
          <div className="sc-card">
            <div className="sc-innings-bar">
              <div className="sc-innings-title">
                <strong>Innings {state.current.innings_number}</strong> · Batting: {state.battingTeamName}
              </div>
              <div className="sc-innings-score">
                {state.current.total_runs}-{state.current.total_wickets}{' '}
                <span>({formatOvers(state.current.overs_bowled)} Ov)</span>
              </div>
            </div>
            <div className="sc-live-body">
              {state.current.target_runs && (
                <div className="score-meta" style={{ marginBottom: '0.6rem' }}>
                  Target: <strong>{state.current.target_runs}</strong>
                </div>
              )}
              <div className="crease-grid two-col">
                <div className="crease-player">
                  <div className="muted">Striker</div>
                  <div className="name">{playerName(state.strikerId)}</div>
                </div>
                <div className="crease-player">
                  <div className="muted">Non-Striker</div>
                  <div className="name">{playerName(state.nonStrikerId)}</div>
                </div>
              </div>
              {state.current.free_hit_pending && (
                <div className="banner freehit" style={{ marginTop: '0.75rem', marginBottom: 0 }}>FREE HIT</div>
              )}
            </div>
          </div>

          <div className="sc-card">
            <table className="sc-table sc-batting-table">
              <thead>
                <tr>
                  <th className="sc-name-col">Batter</th>
                  <th className="num sc-stat-col">R</th>
                  <th className="num sc-stat-col">B</th>
                  <th className="num sc-stat-col">4s</th>
                  <th className="num sc-stat-col">6s</th>
                  <th className="num sc-sr-col">SR</th>
                </tr>
              </thead>
              <tbody>
                {state.battingRows.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="muted" style={{ padding: '0.75rem' }}>
                      No batting stats yet.
                    </td>
                  </tr>
                ) : (
                  state.battingRows
                    .filter((b) => b.playerId === state.strikerId || b.playerId === state.nonStrikerId)
                    .map((b) => (
                      <tr key={b.playerId}>
                        <td className="sc-batter-cell">
                          <div className="sc-batter-inner">
                            <span className="sc-player-name">
                              {playerName(b.playerId)}{b.playerId === state.strikerId ? ' *' : ''}
                            </span>
                            <span className="sc-dismissal">{b.dismissed ? 'out' : 'not out'}</span>
                          </div>
                        </td>
                        <td className="num sc-bold-stat">{b.runs}</td>
                        <td className="num">{b.balls}</td>
                        <td className="num">{b.fours}</td>
                        <td className="num">{b.sixes}</td>
                        <td className="num">{b.balls ? ((b.runs / b.balls) * 100).toFixed(2) : '0.00'}</td>
                      </tr>
                    ))
                )}
              </tbody>
            </table>

            <table className="sc-table sc-bowling-table sc-watch-bowling-table">
              <thead>
                <tr>
                  <th className="sc-name-col">Bowler</th>
                  <th className="num sc-bowl-stat">O</th>
                  <th className="num sc-bowl-stat">R</th>
                  <th className="num sc-bowl-stat">W</th>
                  <th className="num sc-bowl-stat">Ex</th>
                  <th className="num sc-eco-col">ECO</th>
                </tr>
              </thead>
              <tbody>
                {state.bowlingRows.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="muted" style={{ padding: '0.75rem' }}>
                      No bowling stats yet.
                    </td>
                  </tr>
                ) : (
                  state.bowlingRows
                    .filter((bw) => state.balls.length && bw.playerId === state.balls[state.balls.length - 1].bowler_id)
                    .map((bw) => (
                      <tr key={bw.playerId}>
                        <td className="sc-bowler-cell">
                          <span className="sc-player-name">{playerName(bw.playerId)}</span>
                        </td>
                        <td className="num">{formatBallsAsOvers(bw.validBalls)}</td>
                        <td className="num">{bw.runs}</td>
                        <td className="num sc-bold-stat">{bw.wickets}</td>
                        <td className="num">{bw.extras || 0}</td>
                        <td className="num">{bw.validBalls ? (bw.runs / (bw.validBalls / 6)).toFixed(2) : '0.00'}</td>
                      </tr>
                    ))
                )}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <div className="card">
          <p className="muted" style={{ margin: 0, textAlign: 'center' }}>
            Match has not started yet. Check back after the toss.
          </p>
        </div>
      )}

      <div className="card">
        <div className="muted" style={{ fontSize: '0.78rem', textAlign: 'center' }}>
          {match?.status === 'completed' || match?.status === 'locked'
            ? `Match completed · Last updated: ${lastUpdated?.toLocaleTimeString() || '—'}`
            : `Auto-updating every 5s · Last updated: ${lastUpdated?.toLocaleTimeString() || '—'}`}
        </div>
        <div className="action-row" style={{ marginTop: '0.75rem' }}>
          <button className="btn secondary" onClick={handleShare}>
            {copied ? 'Link Copied!' : 'Share Link'}
          </button>
          <Link to={`/scorecard/${match?.id || id}`} className="btn secondary">Scorecard</Link>
        </div>
      </div>

      <div className="card">
        <div className="section-label first">Commentary (last 2 overs)</div>
        {(() => {
          const lastTwoOvers = [...new Set(state.balls.map((b) => b.over_number))].sort((a, b) => b - a).slice(0, 2)
          const balls = state.balls.filter((b) => lastTwoOvers.includes(b.over_number)).sort((a, b) => b.over_number - a.over_number || b.ball_number - a.ball_number)
          if (balls.length === 0) return <p className="muted" style={{ margin: 0 }}>No deliveries yet.</p>
          let prevOver = null
          return balls.map((b) => {
            const sep = prevOver !== null && prevOver !== b.over_number
            prevOver = b.over_number
            return (
              <div key={b.id}>
                {sep && <hr style={{ border: 'none', borderTop: '1px solid var(--line)', margin: '0.4rem 0' }} />}
                <div className="muted" style={{ fontSize: '0.85rem', padding: '0.15rem 0' }}>
                  {b.over_number - 1}.{b.ball_number}: {playerName(b.bowler_id)} to {playerName(b.striker_id)} — {b.is_wicket ? 'WICKET' : `${(b.runs_batter || 0) + (b.runs_extras || 0)} runs`}{b.extra_type ? ` (${b.extra_type})` : ''}
                </div>
              </div>
            )
          })
        })()}
      </div>
    </div>
  )
}
