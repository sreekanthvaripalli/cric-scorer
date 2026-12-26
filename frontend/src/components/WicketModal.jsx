import React, { useState, useEffect } from 'react'

const NO_FIELDER_MODES = new Set(['bowled', 'lbw', 'hit wicket', 'obstructing the field', 'handled the ball', 'hit the ball twice', 'retired hurt'])
const BATTER_SELECT_MODES = new Set(['run out'])

export default function WicketModal({ open, onClose, onSubmit, inningsNumber, overNumber, ballNumber, strikerId, nonStrikerId, bowlingTeamCode, players, bowlerId }) {
  if (!open) return null

  const [mode, setMode] = useState('caught')
  const [outBatterId, setOutBatterId] = useState(strikerId)
  const [fielderId, setFielderId] = useState(null)
  const [runOutRuns, setRunOutRuns] = useState('0')

  const validModes = ['caught', 'bowled', 'lbw', 'run out', 'stumped', 'retired hurt', 'hit wicket', 'obstructing the field', 'handled the ball', 'hit the ball twice']

  useEffect(() => {
    // Auto-default batter out to striker unless run-out (where non-striker can be out).
    if (!BATTER_SELECT_MODES.has(mode)) {
      setOutBatterId(strikerId)
    }
    // Clear fielder for modes that don't use one.
    if (NO_FIELDER_MODES.has(mode)) {
      setFielderId(null)
    }
  }, [mode, strikerId])

  function playerName(pid) {
    const p = players.find((p) => p.id === pid)
    return p ? p.name : `Player ${pid}`
  }

  function battingPlayers() {
    return players.filter((p) => p.team_code !== bowlingTeamCode)
  }

  function bowlingPlayers() {
    return players.filter((p) => p.team_code === bowlingTeamCode)
  }

  function getRunsExtras() {
    if (mode === 'run out') return Number(runOutRuns) || 0
    return 0
  }

  const showFielder = !NO_FIELDER_MODES.has(mode)
  const showBatterSelect = BATTER_SELECT_MODES.has(mode)
  const showRunOutRuns = mode === 'run out'

  return (
    <div className="modal-backdrop">
      <div className="modal">
        <h3>Dismissal</h3>
        <p className="muted">Ball {overNumber}.{ballNumber}</p>

        <div style={{ marginBottom: '0.75rem' }}>
          <div className="muted" style={{ marginBottom: '0.35rem', fontWeight: 600 }}>Dismissal Mode</div>
          <div className="chips" style={{ gap: '0.4rem' }}>
            {validModes.map((m) => (
              <label key={m} className={`chip ${m === mode ? 'active' : ''}`} onClick={() => setMode(m)} style={{ padding: '0.3rem 0.7rem', fontSize: '0.85rem' }}>
                {m}
              </label>
            ))}
          </div>
        </div>

        {showBatterSelect && (
          <div className="field" style={{ marginBottom: '0.75rem' }}>
            <label>Batter Out</label>
            <select value={outBatterId ?? ''} onChange={(e) => setOutBatterId(e.target.value ? Number(e.target.value) : null)}>
              <option value="">Select…</option>
              {battingPlayers().map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>
        )}

        {!showBatterSelect && (
          <div className="muted" style={{ marginBottom: '0.75rem', fontSize: '0.85rem' }}>
            Batter out: {playerName(strikerId)} (on strike)
          </div>
        )}

        {showRunOutRuns && (
          <div className="field" style={{ marginBottom: '0.75rem' }}>
            <label>Runs completed before run-out</label>
            <input type="number" min="0" max="5" value={runOutRuns} onChange={(e) => setRunOutRuns(e.target.value)} />
          </div>
        )}

        {showFielder && (
          <div className="field" style={{ marginBottom: '0.75rem' }}>
            <label>Fielder (optional)</label>
            <select value={fielderId ?? ''} onChange={(e) => setFielderId(e.target.value ? Number(e.target.value) : null)}>
              <option value="">None</option>
              {bowlingPlayers().map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>
        )}

        <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end', marginTop: '1rem' }}>
          <button className="btn secondary small" onClick={onClose}>Cancel</button>
          <button className="btn danger small" onClick={() => {
            const isWicket = mode !== 'retired hurt'
            const payload = {
              innings_id: inningsNumber,
              over_number: overNumber,
              ball_number: ballNumber,
              striker_id: strikerId,
              non_striker_id: nonStrikerId,
              bowler_id: bowlerId ?? null,
              runs_batter: 0,
              runs_extras: getRunsExtras(),
              extra_type: null,
              is_valid_ball: true,
              is_wicket: isWicket,
              dismissal_mode: mode,
              out_batter_id: outBatterId || strikerId,
              fielder_id: fielderId || null,
              short_runs: 0,
              deliberate_short_run: false,
            }
            onClose()
            onSubmit(payload)
          }}>Submit</button>
        </div>
      </div>
    </div>
  )
}