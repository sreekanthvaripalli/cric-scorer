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

  function formatOvers(overs) {
    if (!overs) return '0.0'
    const whole = Math.floor(overs)
    const frac = Math.round((overs - whole) * 10)
    return `${whole}.${frac}`
  }

  function fowList(innings) {
    const fow = []
    let runsAtFall = 0
    let wickets = 0
    for (const b of (innings?.balls || [])) {
      if (b.is_wicket) {
        wickets++
        runsAtFall += b.runs_batter + (b.runs_extras || 0)
        fow.push(`${wickets}-${runsAtFall} (${b.over_number}.${b.ball_number})`)
      }
    }
    return fow
  }

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>
  if (!match) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>{error || 'Match not found'}</div>

  return (
    <div className="page-wide">
      <div className="topbar">
        <h1>📊 Scorecard</h1>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
          <div>
            <strong>{match.team_a_name} vs {match.team_b_name}</strong>
            <div className="muted">{match.format} · {match.overs_per_innings} ov · ID: {match.id.slice(0, 8)}</div>
          </div>
          <div style={{ textAlign: 'right' }}>
            {match.result && (
              <div className="banner result" style={{ marginBottom: '0.5rem' }}>
                Result: {match.result}
              </div>
            )}
            <div className="muted">Status: <strong>{match.status}</strong></div>
          </div>
        </div>
        {match.toss && match.toss.coin_result && (
          <div className="muted">
            Toss: {match.toss.winner_team_id === 'a' ? match.team_a_name : match.team_b_name} won — chose to {match.toss.toss_decision}
          </div>
        )}
      </div>

      {(scorecard?.innings || []).map((inn) => (
        <div key={`innings-${inn.innings_number}`} className="card">
          <h2>
            Innings {inn.innings_number}
            <span className="muted">
              · Batting: {inn.batting_team_id === 'a' ? match.team_a_name : match.team_b_name}
            </span>
          </h2>
          <div className="muted">
            Total: {inn.total_runs}/{inn.total_wickets} ({formatOvers(inn.overs_bowled)} ov)
          </div>

          <table className="stats">
            <thead>
              <tr>
                <th>Batsman</th>
                <th className="num">R</th>
                <th className="num">B</th>
                <th className="num">4s</th>
                <th className="num">6s</th>
                <th className="num">Dismissal</th>
              </tr>
            </thead>
            <tbody>
              {(inn.batting || []).map((b) => (
                <tr key={b.striker_id}>
                  <td>{playerName(b.striker_id)}</td>
                  <td className="num">{b.runs}</td>
                  <td className="num">{b.balls}</td>
                  <td className="num">{b.fours}</td>
                  <td className="num">{b.sixes}</td>
                  <td>{b.dismissed ? playerName(b.striker_id) : 'not out'}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <table className="stats" style={{ marginTop: '0.75rem' }}>
            <thead>
              <tr>
                <th>Bowler</th>
                <th className="num">O</th>
                <th className="num">R</th>
                <th className="num">W</th>
              </tr>
            </thead>
            <tbody>
              {(inn.bowling || []).map((bow) => (
                <tr key={bow.bowler_id}>
                  <td>{playerName(bow.bowler_id)}</td>
                  <td className="num">{formatOvers(bow.overs)}</td>
                  <td className="num">{bow.runs}</td>
                  <td className="num">{bow.wickets}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <div style={{ marginTop: '0.75rem' }}>
            <h4>Extras</h4>
            <div className="chips">
              {Object.entries(inn.extras || {}).map(([type, val]) => (
                <span key={type} className="chip">{type.toUpperCase()}: {val}</span>
              ))}
            </div>
          </div>

          {fowList(match?.innings?.find((i) => i.innings_number === inn.innings_number)).length > 0 && (
            <div style={{ marginTop: '0.75rem' }}>
              <h4>Fall of Wickets</h4>
              <p className="muted">{fowList(match?.innings?.find((i) => i.innings_number === inn.innings_number)).join('  ·  ')}</p>
            </div>
          )}
        </div>
      ))}

      <div className="card" style={{ marginTop: '1rem' }}>
        <h3>🏆 MVP</h3>
        {mvp ? (
          <div style={{ display: 'flex', gap: '1rem', alignItems: 'center' }}>
            <strong>{playerName(mvp.player_id)}</strong> — {mvp.points} pts
            {mvp.reason_summary && <span className="muted" style={{ marginLeft: '0.5rem' }}>({mvp.reason_summary})</span>}
          </div>
        ) : (
          <div className="muted">MVP not awarded yet.</div>
        )}
      </div>

      <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'center', marginTop: '1.5rem', flexWrap: 'wrap' }}>
        <button className="btn" onClick={exportJSON} style={{ minWidth: '120px' }}>Export JSON</button>
        <button className="btn secondary" onClick={exportCSV} style={{ minWidth: '120px' }}>Export CSV</button>
        <button className="btn secondary" onClick={exportPDF} style={{ minWidth: '120px' }}>Export PDF</button>
        <button className="btn secondary" onClick={() => navigate(`/watch/${id}`)} style={{ minWidth: '120px' }}>Watch</button>
      </div>
    </div>
  )

  function exportJSON() {
    api.exportJson(id).then((data) => {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `match-${id}.json`
      a.click()
      URL.revokeObjectURL(url)
    }).catch((e) => setError(e.message))
  }

  function exportCSV() {
    fetch(`/api/matches/${id}/export/csv`)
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
