import React, { useState, useEffect } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { api } from '../services/api.js'
import { getToken, storeToken } from '../services/storage.js'

export default function MatchSetupPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [match, setMatch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [activeTab, setActiveTab] = useState('teamA')
  const [teamAPlayers, setTeamAPlayers] = useState([])
  const [teamBPlayers, setTeamBPlayers] = useState([])
  const [addingPlayer, setAddingPlayer] = useState({ name: '', role: 'batter', jersey: '', team: 'a' })
  const [selectingXI, setSelectingXI] = useState({ a: null, b: null })
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    loadMatch()
  }, [id])

  async function loadMatch() {
    setLoading(true)
    try {
      const data = await api.getMatch(id)
      setMatch(data)
      loadPlayers()
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function loadPlayers() {
    try {
      const data = await api.getMatch(id)
      setTeamAPlayers(data.players?.filter((p) => p.team_code === 'a') || [])
      setTeamBPlayers(data.players?.filter((p) => p.team_code === 'b') || [])
    } catch {}
  }

  async function addPlayer(e) {
    e.preventDefault()
    setError(null)
    try {
      const res = await api.addPlayer(id, {
        name: addingPlayer.name.trim(),
        role: addingPlayer.role,
        jersey_number: addingPlayer.jersey || null,
        team_id: addingPlayer.team,
      })
      loadPlayers()
      setAddingPlayer({ ...addingPlayer, name: '', jersey: '' })
    } catch (e) {
      setError(e.message)
    }
  }

  async function submitXI(e) {
    e.preventDefault()
    const team = activeTab
    const xi = selectingXI[team]
    if (!xi || !xi.playerIds.length) return
    setSubmitting(true)
    try {
      await api.selectPlayingXI(id, {
        team_id: team,
        player_ids: xi.playerIds,
        captain_id: xi.captainId,
      })
      loadMatch()
    } catch (e) {
      setError(e.message)
    } finally {
      setSubmitting(false)
    }
  }

  function togglePlayerInXI(playerId) {
    setSelectingXI({
      ...selectingXI,
      [activeTab]: {
        ...selectingXI[activeTab],
        playerIds: selectingXI[activeTab]?.playerIds.includes(playerId)
          ? selectingXI[activeTab].playerIds.filter((id) => id !== playerId)
          : [...(selectingXI[activeTab]?.playerIds || []), playerId],
      },
    })
  }

  function setCaptain(playerId) {
    setSelectingXI({
      ...selectingXI,
      [activeTab]: { ...selectingXI[activeTab], captainId: playerId },
    })
  }

  function hasCaptain(team) {
    return match?.playing_xi?.[team]?.some((px) => px.is_captain)
  }

  const teamAReady = match?.status === 'players_selected' || (hasCaptain('a') && hasCaptain('b'))
  const canProceed = teamAReady && match?.status === 'players_selected'

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>

  return (
    <div className="page">
      <div className="topbar">
        <h1>🏏 Match Setup</h1>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="card">
        <h2>{match?.team_a_name} vs {match?.team_b_name}</h2>
        <p className="muted">{match?.format} · {match?.overs_per_innings} overs · Status: <strong>{match?.status}</strong></p>
        <div className="fh" style={{ marginBottom: '0.75rem' }}>
          <button className={`btn ${activeTab === 'teamA' ? '' : 'secondary'}`} onClick={() => setActiveTab('teamA')}>Team A</button>
          <button className={`btn ${activeTab === 'teamB' ? '' : 'secondary'}`} onClick={() => setActiveTab('teamB')}>Team B</button>
        </div>

        <div className="card" style={{ marginBottom: '0.5rem' }}>
          <h3>Add Players</h3>
          <form onSubmit={addPlayer} className="row">
            <div className="field" style={{ flex: 2 }}>
              <input name="name" value={addingPlayer.name} onChange={(e) => setAddingPlayer({ ...addingPlayer, name: e.target.value })} placeholder="Player name" required />
            </div>
            <div className="field">
              <select value={addingPlayer.role} onChange={(e) => setAddingPlayer({ ...addingPlayer, role: e.target.value })}>
                <option value="batter">Batter</option>
                <option value="bowler">Bowler</option>
                <option value="all-rounder">All-rounder</option>
                <option value="wicketkeeper">WK</option>
              </select>
            </div>
            <div className="field" style={{ width: '90px' }}>
              <input type="number" min="1" max="99" placeholder="Jersey" value={addingPlayer.jersey} onChange={(e) => setAddingPlayer({ ...addingPlayer, jersey: e.target.value })} />
            </div>
            <button className="btn small" type="submit" disabled={!addingPlayer.name.trim() || submitting}>Add</button>
          </form>
        </div>

        <div className="card">
          <h3>Players ({activeTab === 'teamA' ? match?.team_a_name : match?.team_b_name})</h3>
          {(() => {
            const players = activeTab === 'teamA' ? teamAPlayers : teamBPlayers
            const xi = selectingXI[activeTab] || { playerIds: [], captainId: null }
            if (!players.length) return <p className="muted">No players added yet.</p>
            return (
              <ul className="tick-list">
                {players.map((p) => (
                  <li key={p.id}>
                    <input
                      type="checkbox"
                      checked={xi.playerIds.includes(p.id)}
                      onChange={() => togglePlayerInXI(p.id)}
                    />
                    <span>{p.name}</span>
                    <span className="muted">({p.role})</span>
                    {p.jersey_number && <span className="badge">#{p.jersey_number}</span>}
                    <button
                      className={`btn small ${xi.captainId === p.id ? '' : 'secondary'}`}
                      onClick={() => setCaptain(p.id)}
                      disabled={!xi.playerIds.includes(p.id)}
                    >
                      C
                    </button>
                  </li>
                ))}
              </ul>
            )
          })()}
        </div>

        <form onSubmit={submitXI}>
          <button className="btn" type="submit" disabled={submitting || !selectingXI[activeTab]?.playerIds?.length}>
            {submitting ? 'Saving…' : `Save Playing XI (${activeTab === 'teamA' ? 'A' : 'B'})`}
          </button>
        </form>
      </div>

      <div className="card">
        <h2>Playing XI Status</h2>
        <div className="xi-grid">
          {['a', 'b'].map((t) => (
            <div key={t} className="card">
              <h3>{t === 'a' ? match?.team_a_name : match?.team_b_name}</h3>
              <p>Captain: {hasCaptain(t) ? '✅ Set' : '❌ Missing'}</p>
              <p>Players in XI: {selectingXI[t]?.playerIds?.length || 0}</p>
            </div>
          ))}
        </div>
        {canProceed && (
          <div style={{ marginTop: '1rem', textAlign: 'center' }}>
            <Link to={`/toss/${id}`} className="btn" style={{ minWidth: '200px' }}>
              Next: Toss →
            </Link>
          </div>
        )}
      </div>

      {match?.scoring_token && (
        <div className="card">
          <h2>Initiator Token</h2>
          <code style={{ fontSize: '0.7rem', wordBreak: 'break-all', display: 'block' }}>
            {match.scoring_token}
          </code>
          <p className="muted" style={{ marginTop: '0.5rem' }}>
            Save this token to score. It's also stored in your browser.
          </p>
        </div>
      )}
    </div>
  )
}
