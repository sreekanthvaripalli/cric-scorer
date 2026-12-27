import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api } from '../services/api.js'

const BOWLER_CREDITED_MODES = new Set([
  'bowled',
  'caught',
  'lbw',
  'stumped',
  'hit wicket',
  'hit_wicket',
])

function ordinalInnings(n) {
  const mod100 = n % 100
  if (mod100 >= 11 && mod100 <= 13) return `${n}th Innings`
  switch (n % 10) {
    case 1: return `${n}st Innings`
    case 2: return `${n}nd Innings`
    case 3: return `${n}rd Innings`
    default: return `${n}th Innings`
  }
}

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
  const teamsMap = new Map((match?.teams || []).map((t) => [t.code, t]))

  const roleFlagsByPlayer = new Map()
  ;['a', 'b'].forEach((code) => {
    ;(match?.playing_xi?.[code] || []).forEach((px) => {
      roleFlagsByPlayer.set(px.player_id, {
        isCaptain: Boolean(px.is_captain),
        isKeeper: Boolean(px.is_keeper),
        battingOrder: px.batting_order,
      })
    })
  })

  function playerName(pid) {
    if (pid == null) return ''
    const p = playersMap.get(pid)
    return p ? p.name : `Player ${pid}`
  }

  function playerLabel(pid, { withBadges = true } = {}) {
    const base = playerName(pid)
    if (!withBadges) return base
    const flags = roleFlagsByPlayer.get(pid)
    if (!flags) return base
    if (flags.isCaptain && flags.isKeeper) return `${base} (c & wk)`
    if (flags.isCaptain) return `${base} (c)`
    if (flags.isKeeper) return `${base} (wk)`
    return base
  }

  function teamNames(teamCode) {
    const t = teamsMap.get(teamCode)
    const full = t?.name || (teamCode === 'a' ? match?.team_a_name : match?.team_b_name) || ''
    const short = t?.short_name || full
    return { full, short }
  }

  const ballsPerOver = match?.balls_per_over || 6

  function formatOversCompact(validBalls) {
    const balls = validBalls || 0
    const completed = Math.floor(balls / ballsPerOver)
    const rem = balls % ballsPerOver
    return rem === 0 ? `${completed}` : `${completed}.${rem}`
  }

  function formatOversFull(validBalls) {
    const balls = validBalls || 0
    return `${Math.floor(balls / ballsPerOver)}.${balls % ballsPerOver}`
  }

  function formatDismissal(ball) {
    const mode = (ball.dismissal_mode || '').toLowerCase().trim()
    const bowler = ball.bowler_id != null ? playerName(ball.bowler_id) : ''
    const fielder = ball.fielder_id != null ? playerName(ball.fielder_id) : ''

    if (mode === 'caught') {
      if (ball.fielder_id != null && ball.fielder_id === ball.bowler_id) {
        return `c & b ${bowler}`
      }
      return fielder ? `c ${fielder} b ${bowler}` : `c b ${bowler}`
    }
    if (mode === 'bowled') return bowler ? `b ${bowler}` : 'bowled'
    if (mode === 'lbw') return bowler ? `lbw b ${bowler}` : 'lbw'
    if (mode === 'run out' || mode === 'run_out') {
      return fielder ? `run out (${fielder})` : 'run out'
    }
    if (mode === 'stumped') {
      return fielder ? `st ${fielder} b ${bowler}` : `st b ${bowler}`
    }
    if (mode === 'hit wicket' || mode === 'hit_wicket') {
      return bowler ? `hit wicket b ${bowler}` : 'hit wicket'
    }
    if (mode === 'retired hurt' || mode === 'retired_hurt') return 'retired hurt'
    if (mode === 'obstructing') return 'obstructing the field'
    if (mode === 'handled') return 'handled the ball'
    if (mode === 'hit the ball twice') return 'hit the ball twice'
    return mode || 'out'
  }

  function buildInningsView(scInn, matchInn) {
    const balls = [...(matchInn?.balls || [])].sort(
      (a, b) => a.over_number - b.over_number || a.ball_number - b.ball_number
    )
    const isLive = matchInn?.status === 'in_progress'
    const currentStriker = matchInn?.current_striker_id ?? null
    const currentNonStriker = matchInn?.current_non_striker_id ?? null
    const validBallsTotal = balls.filter((b) => b.is_valid_ball).length
    const totalRuns = scInn?.total_runs ?? matchInn?.total_runs ?? 0
    const totalWickets = scInn?.total_wickets ?? matchInn?.total_wickets ?? 0

    // Batting aggregation (handles non-striker run-outs & batters yet to face a ball).
    const battingMap = new Map()
    const appearanceOrder = []
    const ensureBatter = (pid) => {
      if (pid == null) return null
      if (!battingMap.has(pid)) {
        battingMap.set(pid, {
          playerId: pid,
          runs: 0,
          balls: 0,
          fours: 0,
          sixes: 0,
          dismissed: false,
          dismissalText: '',
        })
        appearanceOrder.push(pid)
      }
      return battingMap.get(pid)
    }

    for (const b of balls) {
      const striker = ensureBatter(b.striker_id)
      // Also record the non-striker so openers/batters who appeared at the
      // crease without facing a ball show up as not out rather than Yet to Bat.
      if (b.non_striker_id != null) {
        ensureBatter(b.non_striker_id)
      }
      if (striker) {
        striker.runs += b.runs_batter || 0
        if (b.is_valid_ball) striker.balls += 1
        if (b.boundary_type === '4' || b.boundary_type === 4) striker.fours += 1
        if (b.boundary_type === '6' || b.boundary_type === 6) striker.sixes += 1
      }
      if (b.is_wicket) {
        const outId = b.out_batter_id ?? b.striker_id
        const outRow = ensureBatter(outId)
        if (outRow) {
          outRow.dismissed = true
          outRow.dismissalText = formatDismissal(b)
        }
      }
    }

    // Ensure current batters at the crease appear in the batting table even with 0 balls faced.
    if (isLive) {
      if (currentStriker != null) ensureBatter(currentStriker)
      if (currentNonStriker != null) ensureBatter(currentNonStriker)
    }

    // Preserve batting appearance order (fallback to scorecard API order if no balls).
    const orderedIds = appearanceOrder.length > 0
      ? appearanceOrder
      : (scInn?.batting || []).map((b) => b.striker_id)

    const battingRows = orderedIds.map((pid) => {
      const stats = battingMap.get(pid)
      if (!stats) {
        const scRow = (scInn?.batting || []).find((b) => b.striker_id === pid)
        const r = scRow?.runs || 0
        const bl = scRow?.balls || 0
        return {
          playerId: pid,
          label: playerLabel(pid),
          runs: r,
          balls: bl,
          fours: scRow?.fours || 0,
          sixes: scRow?.sixes || 0,
          sr: bl ? ((r / bl) * 100).toFixed(2) : '0.00',
          dismissalText: scRow?.dismissed ? 'out' : (isLive ? 'batting' : 'not out'),
        }
      }
      let statusText = stats.dismissalText
      if (!stats.dismissed) {
        const atCrease = isLive && (pid === currentStriker || pid === currentNonStriker)
        statusText = atCrease ? 'batting' : 'not out'
      }
      const isStrikerNow = isLive && pid === currentStriker && !stats.dismissed
      return {
        playerId: pid,
        label: `${playerLabel(pid)}${isStrikerNow ? ' *' : ''}`,
        runs: stats.runs,
        balls: stats.balls,
        fours: stats.fours,
        sixes: stats.sixes,
        sr: stats.balls ? ((stats.runs / stats.balls) * 100).toFixed(2) : '0.00',
        dismissalText: statusText,
      }
    })

    // Yet to bat (from Playing XI batting order excluding anyone in battingRows).
    const battedSet = new Set(battingRows.map((r) => r.playerId))
    const xiBatting = match?.playing_xi?.[scInn.batting_team_id] || []
    const yetToBat = xiBatting
      .map((px) => px.player_id)
      .filter((pid) => !battedSet.has(pid))
      .map((pid) => ({ playerId: pid, label: playerLabel(pid) }))

    // Extras breakdown.
    const extras = { nb: 0, wd: 0, bye: 0, lb: 0, penalty: 0 }
    if (balls.length > 0) {
      for (const b of balls) {
        if (b.extra_type && b.extra_type in extras) {
          extras[b.extra_type] += b.runs_extras || 0
        }
        extras.penalty += b.penalty_runs || 0
      }
    } else if (scInn?.extras) {
      Object.assign(extras, scInn.extras)
    }
    const extrasTotal = extras.bye + extras.lb + extras.wd + extras.nb + extras.penalty

    // Bowling aggregation (includes maidens, NB, WD counts).
    const bowlMap = new Map()
    const overMap = new Map()
    const bowlerOrder = []
    for (const b of balls) {
      const bid = b.bowler_id
      if (bid == null) continue
      if (!bowlMap.has(bid)) {
        bowlMap.set(bid, {
          bowlerId: bid,
          validBalls: 0,
          maidens: 0,
          runs: 0,
          wickets: 0,
          nb: 0,
          wd: 0,
        })
        bowlerOrder.push(bid)
      }
      const row = bowlMap.get(bid)
      if (b.is_valid_ball) row.validBalls += 1
      if (b.extra_type === 'nb') row.nb += 1
      if (b.extra_type === 'wd') row.wd += 1
      const bowlerCharged = (b.runs_batter || 0) + (b.extra_type !== 'bye' ? (b.runs_extras || 0) : 0)
      row.runs += bowlerCharged
      const mode = (b.dismissal_mode || '').toLowerCase()
      if (b.is_wicket && BOWLER_CREDITED_MODES.has(mode)) {
        row.wickets += 1
      }

      const ovKey = b.over_number
      if (!overMap.has(ovKey)) {
        overMap.set(ovKey, { valid: 0, runsForMaiden: 0, bowlers: new Set() })
      }
      const ov = overMap.get(ovKey)
      ov.bowlers.add(bid)
      if (b.is_valid_ball) ov.valid += 1
      if (b.extra_type === 'nb' || b.extra_type === 'wd') {
        ov.runsForMaiden += b.runs_extras || 0
      }
      ov.runsForMaiden += b.runs_batter || 0
    }

    for (const ov of overMap.values()) {
      if (ov.valid >= ballsPerOver && ov.runsForMaiden === 0 && ov.bowlers.size === 1) {
        const [soleBowlerId] = ov.bowlers
        const row = bowlMap.get(soleBowlerId)
        if (row) row.maidens += 1
      }
    }

    const bowlingRows = bowlerOrder.length > 0
      ? bowlerOrder.map((bid) => {
          const row = bowlMap.get(bid)
          return {
            bowlerId: bid,
            name: playerName(bid),
            overs: formatOversCompact(row.validBalls),
            maidens: row.maidens,
            runs: row.runs,
            wickets: row.wickets,
            nb: row.nb,
            wd: row.wd,
            econ: row.validBalls > 0
              ? (row.runs / (row.validBalls / ballsPerOver)).toFixed(2)
              : '0.00',
          }
        })
      : (scInn?.bowling || []).map((bow) => ({
          bowlerId: bow.bowler_id,
          name: playerName(bow.bowler_id),
          overs: formatOversCompact(bow.overs),
          maidens: 0,
          runs: bow.runs,
          wickets: bow.wickets,
          nb: 0,
          wd: 0,
          econ: bow.overs > 0
            ? (bow.runs / (bow.overs / ballsPerOver)).toFixed(2)
            : '0.00',
        }))

    // Fall of wickets (excludes retired hurt).
    const fow = []
    let runsAtFall = 0
    let wicketsCount = 0
    let validSoFar = 0
    for (const b of balls) {
      runsAtFall += (b.runs_batter || 0) + (b.runs_extras || 0) + (b.penalty_runs || 0)
      if (b.is_valid_ball) validSoFar += 1
      if (b.is_wicket && (b.dismissal_mode || '').toLowerCase() !== 'retired hurt') {
        wicketsCount += 1
        const outName = playerName(b.out_batter_id ?? b.striker_id)
        const ovText = formatOversFull(validSoFar)
        fow.push(outName ? `${wicketsCount}-${runsAtFall} (${outName}, ${ovText})` : `${wicketsCount}-${runsAtFall} (${ovText})`)
      }
    }

    const oversCompact = formatOversCompact(validBallsTotal)
    const runRate = validBallsTotal > 0
      ? (totalRuns / (validBallsTotal / ballsPerOver)).toFixed(2)
      : '0.00'
    const oversWord = validBallsTotal === ballsPerOver ? 'Over' : 'Overs'

    return {
      team: teamNames(scInn.batting_team_id),
      inningsLabel: ordinalInnings(scInn.innings_number),
      totalRuns,
      totalWickets,
      oversCompact,
      oversWord,
      runRate,
      battingRows,
      yetToBat,
      extras,
      extrasTotal,
      bowlingRows,
      fow,
    }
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

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>
  if (!match) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>{error || 'Match not found'}</div>

  const tossWinner = match.toss?.winner_team_id === 'a' ? match.team_a_name : match.team_b_name

  return (
    <div className="page-wide scorecard-page">
      <div className="topbar sc-topbar">
        <h1>📊 Scorecard</h1>
        <button className="btn secondary small" onClick={() => navigate(`/watch/${match?.id || id}`)}>Watch</button>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="sc-card sc-match-card">
        <div className="sc-match-body">
          <div className="sc-match-title-row">
            <strong className="sc-match-title">{match.team_a_name} vs {match.team_b_name}</strong>
            <span className={`badge ${match.status === 'in_progress' ? 'live' : (match.status === 'completed' || match.status === 'locked') ? 'done' : ''}`}>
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

      {(scorecard?.innings || []).map((inn) => {
        const matchInn = match?.innings?.find((i) => i.innings_number === inn.innings_number)
        const view = buildInningsView(inn, matchInn)

        return (
          <div key={`innings-${inn.innings_number}`} className="sc-card">
            <div className="sc-innings-bar">
              <div className="sc-innings-title">
                <span className="sc-team-full">{view.team.full}</span>
                <span className="sc-team-short">{view.team.short}</span>{' '}
                {view.inningsLabel}
              </div>
              <div className="sc-innings-score">
                {view.totalRuns}-{view.totalWickets} <span>({view.oversCompact} Ov)</span>
              </div>
            </div>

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
                {view.battingRows.length > 0 ? view.battingRows.map((row) => (
                  <tr key={row.playerId}>
                    <td className="sc-batter-cell">
                      <div className="sc-batter-inner">
                        <span className="sc-player-name">{row.label}</span>
                        <span className="sc-dismissal">{row.dismissalText}</span>
                      </div>
                    </td>
                    <td className="num sc-bold-stat">{row.runs}</td>
                    <td className="num">{row.balls}</td>
                    <td className="num">{row.fours}</td>
                    <td className="num">{row.sixes}</td>
                    <td className="num">{row.sr}</td>
                  </tr>
                )) : (
                  <tr>
                    <td colSpan={6} className="muted" style={{ padding: '0.75rem' }}>
                      No batting data yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>

            <div className="sc-summary-row">
              <span className="sc-summary-label">Extras</span>
              <span className="sc-summary-val">
                <strong>{view.extrasTotal}</strong>{' '}
                <span className="sc-summary-detail">
                  (b {view.extras.bye}, lb {view.extras.lb}, w {view.extras.wd}, nb {view.extras.nb}, p {view.extras.penalty})
                </span>
              </span>
            </div>

            <div className="sc-summary-row sc-total-row">
              <span className="sc-summary-label">Total</span>
              <span className="sc-summary-val">
                <strong>{view.totalRuns}-{view.totalWickets}</strong>{' '}
                <span className="sc-summary-detail">
                  ({view.oversCompact} {view.oversWord}, RR: {view.runRate})
                </span>
              </span>
            </div>

            {view.yetToBat.length > 0 && (
              <div className="sc-meta-row">
                <div className="sc-meta-label">Yet to Bat</div>
                <div className="sc-meta-content">
                  {view.yetToBat.map((p, idx) => (
                    <React.Fragment key={p.playerId}>
                      <span className="sc-player-name">{p.label}</span>
                      {idx < view.yetToBat.length - 1 ? ', ' : ''}
                    </React.Fragment>
                  ))}
                </div>
              </div>
            )}

            {view.fow.length > 0 && (
              <div className="sc-meta-row">
                <div className="sc-meta-label">Fall of Wickets</div>
                <div className="sc-meta-content sc-fow-text">{view.fow.join(', ')}</div>
              </div>
            )}

            {view.bowlingRows.length > 0 && (
              <table className="sc-table sc-bowling-table">
                <thead>
                  <tr>
                    <th className="sc-name-col">Bowler</th>
                    <th className="num sc-bowl-stat">O</th>
                    <th className="num sc-bowl-stat">M</th>
                    <th className="num sc-bowl-stat">R</th>
                    <th className="num sc-bowl-stat">W</th>
                    <th className="num sc-bowl-stat sc-col-desktop">NB</th>
                    <th className="num sc-bowl-stat sc-col-desktop">WD</th>
                    <th className="num sc-eco-col">ECO</th>
                  </tr>
                </thead>
                <tbody>
                  {view.bowlingRows.map((bow) => (
                    <tr key={bow.bowlerId}>
                      <td className="sc-bowler-cell">
                        <span className="sc-player-name">{bow.name}</span>
                      </td>
                      <td className="num">{bow.overs}</td>
                      <td className="num">{bow.maidens}</td>
                      <td className="num">{bow.runs}</td>
                      <td className="num sc-bold-stat">{bow.wickets}</td>
                      <td className="num sc-col-desktop">{bow.nb}</td>
                      <td className="num sc-col-desktop">{bow.wd}</td>
                      <td className="num">{bow.econ}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )
      })}

      <div className="card">
        <div className="section-label first">🏆 MVP</div>
        {mvp ? (
          <div>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <strong>{playerName(mvp.player_id)}</strong>
              <span>— {mvp.points} pts</span>
              {mvp.team_name && <span className="muted">({mvp.team_name})</span>}
            </div>
            {mvp.reason_summary && (
              <div className="muted" style={{ marginTop: '0.35rem', fontSize: '0.85rem' }}>
                Awarded for: {mvp.reason_summary.replace(/^Auto:\s*/i, '')}
              </div>
            )}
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
