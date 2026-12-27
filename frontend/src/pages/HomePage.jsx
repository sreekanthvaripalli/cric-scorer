import React, { useState, useEffect } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { api } from '../services/api.js'
import { storeToken } from '../services/storage.js'

export default function HomePage() {
  const [matches, setMatches] = useState([])
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({
    team_a_name: '',
    team_b_name: '',
    format: 'Custom',
    overs_per_innings: 6,
  })
  const [error, setError] = useState(null)
  const navigate = useNavigate()
  let importInput = null

  async function handleImport(e) {
    const file = e.target.files?.[0]
    if (!file) return
    setError(null)
    try {
      const text = await file.text()
      const payload = JSON.parse(text)
      const res = await api.importJson(payload)
      await loadMatches()
      navigate(`/match-setup/${res.id}`)
    } catch (err) {
      setError(`Import failed: ${err.message}`)
    } finally {
      e.target.value = ''
    }
  }

  useEffect(() => {
    loadMatches()
  }, [])

  async function loadMatches() {
    try {
      const data = await api.listMatches()
      setMatches(data.matches || [])
    } catch (e) {
      setMatches([])
    } finally {
      setLoading(false)
    }
  }

  async function createMatch(e) {
    e.preventDefault()
    setError(null)
    setCreating(true)
    try {
      const res = await api.createMatch(form)
      storeToken(res.id, res.scoring_token)
      navigate(`/match-setup/${res.id}`)
    } catch (e) {
      setError(e.message)
    } finally {
      setCreating(false)
    }
  }

  function handleChange(e) {
    const { name, value, type } = e.target
    if (name === 'format') {
      let overs = form.overs_per_innings
      if (value === 'T20') overs = 20
      else if (value === 'ODI') overs = 50
      else if (value === 'Test') overs = 0
      setForm({ ...form, format: value, overs_per_innings: overs })
      return
    }
    setForm({ ...form, [name]: type === 'number' ? Number(value) : value })
  }

  return (
    <div className="page">
      <div className="topbar">
        <h1>🏏 Cric-Scorer</h1>
      </div>

      <div className="card">
        <h2>Create New Match</h2>
        {error && <div className="error-box">{error}</div>}
        <form onSubmit={createMatch}>
          <div className="row">
            <div className="field">
              <label>Team A Name</label>
              <input name="team_a_name" value={form.team_a_name} onChange={handleChange} required placeholder="e.g. Tigers" />
            </div>
            <div className="field">
              <label>Team B Name</label>
              <input name="team_b_name" value={form.team_b_name} onChange={handleChange} required placeholder="e.g. Lions" />
            </div>
          </div>
          <div className="row">
            <div className="field">
              <label>Format</label>
                <select name="format" value={form.format} onChange={handleChange}>
                  <option value="Custom">Custom</option>
                  <option value="T20">T20</option>
                  <option value="ODI">ODI</option>
                  <option value="Test">Test</option>
                </select>
            </div>
            <div className="field">
              <label>Overs / Innings</label>
              <input type="number" name="overs_per_innings" min="0" max="500" value={form.overs_per_innings} onChange={handleChange} disabled={form.format === 'Test'} />
            </div>
          </div>
          <button className="btn" type="submit" disabled={creating || !form.team_a_name || !form.team_b_name}>
            {creating ? 'Creating…' : 'Create Match →'}
          </button>
        </form>
      </div>

      <div className="card">
        <h2>Existing Matches {matches.length ? `(${matches.length})` : ''}</h2>
        {loading ? (
          <p className="muted">Loading…</p>
        ) : matches.length === 0 ? (
          <p className="muted">No matches yet. Create your first match above.</p>
        ) : (
          <ul className="list">
            {matches.map((m) => (
              <li key={m.id}>
                <div className="match-item">
                  <div>
                    <strong>{m.team_a_name} vs {m.team_b_name}</strong>
                    <div className="meta">
                      <span className="badge">{m.format}</span>
                      {' '}{m.overs_per_innings} ov{' '}
                      <span className="badge" style={{ fontSize: '0.75rem' }}>ID: {m.short_id || m.id.slice(0, 8)}</span>
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                    <Link to={`/watch/${m.id}`} className="btn secondary small">Watch</Link>
                    {m.status === 'in_progress' ? (
                      <Link to={`/match/${m.id}`} className="btn small">Score</Link>
                    ) : m.status === 'completed' || m.status === 'locked' ? (
                      <Link to={`/scorecard/${m.id}`} className="btn secondary small">Scorecard</Link>
                    ) : (
                      <Link to={`/match-setup/${m.id}`} className="btn small">Setup</Link>
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="card">
        <h2>Watch by Match ID</h2>
        <WatchById navigate={navigate} />
      </div>
      <div className="card">
        <h2>Import Match</h2>
        <p className="muted">Upload a previously exported match JSON to load it.</p>
        <input type="file" accept=".json" onChange={handleImport} style={{ display: 'none' }} ref={el => (importInput = el)} />
        <button className="btn secondary small" onClick={() => importInput?.click()}>Choose JSON File</button>
      </div>
      <div style={{ textAlign: 'center', marginTop: '2rem', paddingTop: '1rem', borderTop: '1px solid var(--line)', color: 'var(--muted)', fontSize: '0.85rem' }}>
        <a href="https://github.com/sreekanthvaripalli/cric-scorer" target="_blank" rel="noopener noreferrer" style={{ color: 'var(--muted)', textDecoration: 'none' }}>
          ⭐ Star on GitHub
        </a>
      </div>
    </div>
  )
}

function WatchById({ navigate }) {
  const [id, setId] = useState('')
  return (
    <div className="row">
      <div className="field" style={{ flex: 1 }}>
        <input value={id} onChange={(e) => setId(e.target.value.trim())} placeholder="Enter Match ID" />
      </div>
      <button className="btn secondary" onClick={() => id && navigate(`/watch/${id}`)} disabled={!id}>Watch</button>
    </div>
  )
}
