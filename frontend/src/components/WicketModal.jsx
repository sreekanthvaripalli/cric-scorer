import React, { useState } from 'react'

export default function WicketModal({ open, onClose, onSubmit, inningsNumber, overNumber, ballNumber, strikerId, nonStrikerId, bowlingTeamCode, players, bowlerId }) {
  if (!open) return null

  const [mode, setMode] = useState('caught')
  const [outBatterId, setOutBatterId] = useState(null)
  const [fielderId, setFielderId] = useState(null)
  const [runOutRuns, setRunOutRuns] = useState('0')

  const validModes = ['caught', 'bowled', 'lbw', 'run out', 'stumped', 'retired hurt', 'hit wicket', 'obstructing the field', 'handled the ball', 'hit the ball twice']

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

  return (
    <div className="modal-backdrop">
      <div className="modal">
        <h3>Dismissal Type</h3>
        <p className="muted">Select the type of dismissal and which batter is out.</p>

        <div className="card">
          <h4>Dismissal Mode</h4>
          <ul>
            {validModes.map((m) => (
              <label key={m} className={`chip ${m === mode ? 'active' : ''}`} onClick={() => setMode(m)}>
                {m}
              </label>
            ))}
          </ul>
        </div>

        <div className="card">
          <h4>Batter Out</h4>
          <select
            onChange={(e) => {
              const val = e.target.value
              setOutBatterId(val ? Number(val) : null)
            }}
          >
            <option value="">Select…</option>
            {battingPlayers().map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        {mode === 'run out' && (
          <div className="card">
            <h4>Runs completed before run-out</h4>
            <input
              type="number"
              min="0"
              max="5"
              value={runOutRuns}
              onChange={(e) => setRunOutRuns(e.target.value)}
            />
          </div>
        )}

        <div className="card">
          <h4>Fielder (optional)</h4>
          <div className="chips">
            {bowlingPlayers().map((p) => (
              <label key={p.id} className={`chip ${fielderId === p.id ? 'active' : ''}`} onClick={() => setFielderId(p.id)}>
                <input type="radio" name="fielder" value={p.id} style={{ display: 'none' }} />
                {p.name}
              </label>
            ))}
          </div>
        </div>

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
              out_batter_id: outBatterId || null,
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
