import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api } from '../services/api.js'
import { getToken } from '../services/storage.js'

export default function ScorecardPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [match, setMatch] = useState(null)
  const [scorecard, setScorecard] = useState(null)
  const [mvp, setMVP] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    loadData()
  }, [id])

  async function loadData() {
    setLoading(true)
    try {
      const [mData, sData] = await Promise.all([api.getMatch(id), api.getScorecard(id)])
      setMatch(mData)
      setScorecard(sData)
      const mvpData = await api.getMVP(id).catch(() => ({ mvp: null }))
      setMVP(mvpData.mvp || null)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const playersMap = new Map((match?.players || []).map((p) => [p.id, p]))

  function playerName(pid) {
    const p = playersMap.get(pid)
    return p ? p.name : `Player ${pid}`
  }

  const ballsPerOver = match?.balls_per_over || 6
  const currentStrikerByInnings = {}
  ;(match?.innings || []).forEach((inn) => {
    if (inn.current_striker_id) currentStrikerByInnings[inn.innings_number] = inn.current_striker_id
  })

  function formatBallsAsOvers(validBalls) {
    const balls = validBalls || 0
    return `${Math.floor(balls / ballsPerOver)}.${balls % ballsPerOver}`
  }

  function formatOvers(balls) {
    return formatBallsAsOvers(balls)
  }

  function fowList(innings) {
    const fow = []
    let runsAtFall = 0
    let wickets = 0
    const sorted = [...(innings?.balls || [])].sort(
      (a, b) => a.over_number - b.over_number || a.ball_number - b.ball_number
    )
    for (const b of sorted) {
      runsAtFall += (b.runs_batter || 0) + (b.runs_extras || 0) + (b.penalty_runs || 0)
      if (b.is_wicket) {
        wickets++
        fow.push(`${wickets}-${runsAtFall} (${b.over_number - 1}.${b.ball_number})`)
      }
    }
    return fow
  }

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>
  if (!match) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>{error || 'Match not found'}</div>

  return (
    <div className="page-wide">
      <div className="topbar" style={{ alignItems: 'center' }}>
        <h1 style={{ margin: 0 }}>📊 Scorecard</h1>
        <button className="btn secondary small" onClick={() => navigate(`/watch/${match?.id || id}`)}>Watch</button>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="card">
        <div className="score-header">
          <div>
            <strong>{match.team_a_name} vs {match.team_b_name}</strong>
            <div className="muted">{match.format} · {match.overs_per_innings} ov · ID: {match.id.slice(0, 8)}</div>
          </div>
          <span className={`badge ${match.status === 'in_progress' ? 'live' : (match.status === 'completed' || match.status === 'locked') ? 'done' : ''}`}>
            {match.status.replace('_', ' ')}
          </span>
        </div>
        {match.toss && match.toss.coin_result && (
          <div className="muted" style={{ marginTop: '0.5rem' }}>
            Toss: {match.toss.winner_team_id === 'a' ? match.team_a_name : match.team_b_name} won — chose to {match.toss.toss_decision}
          </div>
        )}
        {match.result && (
          <div className="banner result" style={{ marginTop: '0.65rem', marginBottom: 0 }}>
            Result: {match.result}
          </div>
        )}
      </div>

      {(scorecard?.innings || []).map((inn) => {
        const fow = fowList(match?.innings?.find((i) => i.innings_number === inn.innings_number))
        return (
          <div key={`innings-${inn.innings_number}`} className="card">
            <div className="innings-header">
              <h2>
                <span>Innings {inn.innings_number}</span>
                <span className="muted">
                  · Batting: {inn.batting_team_id === 'a' ? match.team_a_name : match.team_b_name}
                </span>
              </h2>
              <div className="innings-total">
                {inn.total_runs}/{inn.total_wickets} <span>({formatOvers(inn.overs_bowled)} ov)</span>
              </div>
            </div>

            <div className="section-label first">Batting</div>
            <div className="table-wrap">
              <table className="stats">
                <thead>
                  <tr>
                    <th>Batsman</th>
                    <th className="num">R</th>
                    <th className="num">B</th>
                    <th className="num">4s</th>
                    <th className="num">6s</th>
                    <th>Dismissal</th>
                  </tr>
                </thead>
                <tbody>
                  {(inn.batting || []).map((b) => (
                    <tr key={b.striker_id}>
                      <td className="player-col">{playerName(b.striker_id)}{currentStrikerByInnings[inn.innings_number] === b.striker_id ? ' *' : ''}</td>
                      <td className="num">{b.runs}</td>
                      <td className="num">{b.balls}</td>
                      <td className="num">{b.fours}</td>
                      <td className="num">{b.sixes}</td>
                      <td>{b.dismissed ? 'out' : 'not out'}</td>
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
                    <th className="num">B</th>
                    <th className="num">R</th>
                    <th className="num">W</th>
                    <th className="num">Ex</th>
                  </tr>
                </thead>
                <tbody>
                  {(inn.bowling || []).map((bow) => (
                    <tr key={bow.bowler_id}>
                      <td className="player-col">{playerName(bow.bowler_id)}</td>
                      <td className="num">{formatBallsAsOvers(bow.overs)}</td>
                      <td className="num">{bow.balls ?? 0}</td>
                      <td className="num">{bow.runs}</td>
                      <td className="num">{bow.wickets}</td>
                      <td className="num">{bow.extras ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="section-label">Extras</div>
            <div className="extras-row">
              {Object.entries(inn.extras || {}).map(([type, val]) => (
                <span key={type} className="extra-chip">{type.toUpperCase()}: {val}</span>
              ))}
            </div>

            {fow.length > 0 && (
              <>
                <div className="section-label">Fall of Wickets</div>
                <p className="muted" style={{ margin: 0 }}>{fow.join(' · ')}</p>
              </>
            )}
          </div>
        )
      })}

      <div className="card">
        <div className="section-label first">🏆 MVP</div>
        {mvp ? (
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <strong>{playerName(mvp.player_id)}</strong>
            <span>— {mvp.points} pts</span>
            {mvp.reason_summary && <span className="muted">({mvp.reason_summary})</span>}
          </div>
        ) : (
          <div className="muted">MVP not awarded yet.</div>
        )}
      </div>

      <div className="action-row">
        <button className="btn secondary" onClick={exportCSV}>Export CSV</button>
        <button className="btn secondary" onClick={exportPDF}>Export PDF</button>
      </div>
    </div>
  )

  function exportCSV() {
    fetch(`/api/matches/${match?.id || id}/export/csv`)
      .then((res) => res.blob())
      .then((blob) => {
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `match-${id}.csv`
        a.click()
        URL.revokeObjectURL(url)
      })
      .catch((e) => setError(e.message))
  }

  function exportPDF() {
    api.exportPdf(id)
      .then((res) => res.blob())
      .then((blob) => {
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `match-${id}.pdf`
        a.click()
        URL.revokeObjectURL(url)
      })
      .catch((e) => setError(e.message))
  }
}
