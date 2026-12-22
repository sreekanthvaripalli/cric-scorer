import React, { useState, useEffect, useRef } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { api } from '../services/api.js'
import { getToken, storeToken } from '../services/storage.js'

const ROLES = [
  { value: 'batter', label: 'Batter' },
  { value: 'bowler', label: 'Bowler' },
  { value: 'all-rounder', label: 'All-rounder' },
  { value: 'wicketkeeper', label: 'Wicketkeeper' },
]

const ROLE_LABELS = Object.fromEntries(ROLES.map((r) => [r.value, r.label]))

function RoleIcon({ role, size = 20 }) {
  const props = {
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.85,
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
    'aria-hidden': 'true',
  }

  switch (role) {
    case 'batter':
      return (
        <svg {...props}>
          <path d="M19.5 3.5l1 1-4.2 4.2-1-1 4.2-4.2z" />
          <path d="M14.3 6.7l3 3a1 1 0 0 1 0 1.4l-9.6 9.6a1.8 1.8 0 0 1-2.5 0l-1.9-1.9a1.8 1.8 0 0 1 0-2.5l9.6-9.6a1 1 0 0 1 1.4 0z" />
          <path d="M13 11l-5 5" />
        </svg>
      )
    case 'bowler':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="8.5" />
          <path d="M6.2 6.2c3.8 3.8 7.8 7.8 11.6 11.6" />
          <path d="M8.8 4.8c2.9 2.9 7.5 7.5 10.4 10.4" strokeDasharray="1.6 2.2" />
          <path d="M4.8 8.8c2.9 2.9 7.5 7.5 10.4 10.4" strokeDasharray="1.6 2.2" />
        </svg>
      )
    case 'all-rounder':
      return (
        <svg {...props}>
          <path d="M15.8 3l.9.9-3.1 3.1-.9-.9L15.8 3z" />
          <path d="M12.1 5.6l2.3 2.3a.8.8 0 0 1 0 1.1l-7.2 7.2a1.4 1.4 0 0 1-2 0l-1.4-1.4a1.4 1.4 0 0 1 0-2l7.2-7.2a.8.8 0 0 1 1.1 0z" />
          <circle cx="17.5" cy="17.5" r="3.8" />
          <path d="M14.9 14.9l5.2 5.2" />
        </svg>
      )
    case 'wicketkeeper':
      return (
        <svg {...props}>
          <rect x="8" y="17.5" width="8.5" height="3.5" rx="1" />
          <path d="M8 17.5c-1.8-1.1-3.8-2.9-4.5-4.7-.4-1 .2-2.2 1.3-2.3 1.1-.1 2 .8 2.4 2.1l.8 1" />
          <path d="M7.5 12.6V8a1.4 1.4 0 0 1 2.8 0v2" />
          <path d="M10.3 8V5.6a1.4 1.4 0 0 1 2.8 0V10" />
          <path d="M13.1 6.2a1.4 1.4 0 0 1 2.8 0V10" />
          <path d="M15.9 7.8a1.4 1.4 0 0 1 2.6.8v4.3c0 2-1 3.6-2 4.6" />
          <path d="M6.4 11.4c.5-.4 1-.6 1.6-.6" />
        </svg>
      )
    default:
      return null
  }
}

function RoleSelect({ value, onChange }) {
  const [open, setOpen] = useState(false)
  const containerRef = useRef(null)
  const selected = ROLES.find((r) => r.value === value) || ROLES[0]

  useEffect(() => {
    if (!open) return
    function handleClickOutside(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false)
      }
    }
    function handleKeyDown(e) {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', handleClickOutside)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  return (
    <div className="role-select" ref={containerRef}>
      <button
        type="button"
        className="role-select-trigger"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`Player role: ${selected.label}`}
        title={selected.label}
        onClick={() => setOpen((prev) => !prev)}
      >
        <RoleIcon role={selected.value} size={20} />
        <span className="role-select-caret" aria-hidden="true">▾</span>
      </button>
      {open && (
        <ul className="role-select-menu" role="listbox" aria-label="Player role">
          {ROLES.map((r) => {
            const active = r.value === value
            return (
              <li key={r.value} role="option" aria-selected={active}>
                <button
                  type="button"
                  className={`role-select-option${active ? ' active' : ''}`}
                  aria-label={r.label}
                  title={r.label}
                  onClick={() => {
                    onChange(r.value)
                    setOpen(false)
                  }}
                >
                  <RoleIcon role={r.value} size={20} />
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}

export default function MatchSetupPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [match, setMatch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [activeTab, setActiveTab] = useState('teamA')
  const [teamAPlayers, setTeamAPlayers] = useState([])
  const [teamBPlayers, setTeamBPlayers] = useState([])
  const [addingPlayer, setAddingPlayer] = useState({ name: '', role: 'batter', jersey: '' })
  const [selectingXI, setSelectingXI] = useState({ teamA: null, teamB: null })
  const [submitting, setSubmitting] = useState(false)

  function serverKeyForTab(tab) {
    return tab === 'teamA' ? 'a' : 'b'
  }

  function syncFromSavedXI(savedPx) {
    if (!savedPx?.length) return { playerIds: [], captainId: null }
    return {
      playerIds: savedPx.map((px) => px.player_id),
      captainId: savedPx.find((px) => px.is_captain)?.player_id ?? null,
    }
  }

  useEffect(() => {
    loadMatch()
  }, [id])

  async function loadMatch() {
    setLoading(true)
    try {
      const data = await api.getMatch(id)
      setMatch(data)
      if (data.playing_xi) {
        setSelectingXI({
          teamA: syncFromSavedXI(data.playing_xi.a),
          teamB: syncFromSavedXI(data.playing_xi.b),
        })
      }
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
    const teamCode = activeTab === 'teamA' ? 'a' : 'b'
    try {
      const res = await api.addPlayer(id, {
        name: addingPlayer.name.trim(),
        role: addingPlayer.role,
        jersey_number: addingPlayer.jersey || null,
        team_id: teamCode,
      })
      loadPlayers()
      setAddingPlayer({ ...addingPlayer, name: '', jersey: '' })
    } catch (e) {
      setError(e.message)
    }
  }

  async function submitXI(e) {
    e.preventDefault()
    const teamCode = activeTab === 'teamA' ? 'a' : 'b'
    const xi = selectingXI[activeTab]
    if (!xi || !xi.playerIds.length) return
    setSubmitting(true)
    try {
      await api.selectPlayingXI(id, {
        team_id: teamCode,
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
          ? selectingXI[activeTab].playerIds.filter((pId) => pId !== playerId)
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

  function hasCaptain(tab) {
    const sKey = serverKeyForTab(tab)
    return match?.playing_xi?.[sKey]?.some((px) => px.is_captain)
  }

  const teamAReady = match?.status === 'players_selected' || (hasCaptain('teamA') && hasCaptain('teamB'))
  const canProceed = teamAReady && match?.status === 'players_selected'

  if (loading) return <div className="page" style={{ textAlign: 'center', paddingTop: '4rem' }}>Loading…</div>

  return (
    <div className="page">
      <div className="topbar">
        <h1>🏏 Match Setup</h1>
        <button className="btn secondary" onClick={() => navigate('/')}>← Back</button>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="card">
        <h2>{match?.team_a_name} vs {match?.team_b_name}</h2>
        <p className="muted">{match?.format} · {match?.overs_per_innings} overs · Status: <strong>{match?.status}</strong></p>
        <div className="fh" style={{ marginBottom: '0.75rem' }}>
          <button className={`btn ${activeTab === 'teamA' ? '' : 'secondary'}`} onClick={() => setActiveTab('teamA')}>{match?.team_a_name || 'Team A'}</button>
          <button className={`btn ${activeTab === 'teamB' ? '' : 'secondary'}`} onClick={() => setActiveTab('teamB')}>{match?.team_b_name || 'Team B'}</button>
        </div>

        <div className="card" style={{ marginBottom: '0.5rem' }}>
          <h3>Add Players</h3>
          <form onSubmit={addPlayer} className="row add-player-row">
            <div className="field" style={{ flex: 2 }}>
              <input name="name" value={addingPlayer.name} onChange={(e) => setAddingPlayer({ ...addingPlayer, name: e.target.value })} placeholder="Player name" required />
            </div>
            <div className="field" style={{ flex: '0 0 auto' }}>
              <RoleSelect
                value={addingPlayer.role}
                onChange={(role) => setAddingPlayer({ ...addingPlayer, role })}
              />
            </div>
            <button className="btn" type="submit" disabled={!addingPlayer.name.trim() || submitting}>Add</button>
          </form>
        </div>

        <div className="card">
          <h3>Players ({activeTab === 'teamA' ? match?.team_a_name : match?.team_b_name})</h3>
          {(() => {
            const players = activeTab === 'teamA' ? teamAPlayers : teamBPlayers
            const xi = selectingXI[activeTab] || { playerIds: [], captainId: null }
            const sKey = serverKeyForTab(activeTab)
            const savedCaptainId = (match?.playing_xi?.[sKey] || []).find((px) => px.is_captain)?.player_id
            const captainId = savedCaptainId || xi.captainId
            const xiSaved = match?.status === 'players_selected'
            if (!players.length) return <p className="muted">No players added yet.</p>
            return (
              <ul className="tick-list">
                {players.map((p) => (
                  <li key={p.id} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <input
                      type="checkbox"
                      checked={xi.playerIds.includes(p.id)}
                      onChange={() => togglePlayerInXI(p.id)}
                    />
                    <span style={{ flex: 1, minWidth: '120px' }}>{p.name}{captainId === p.id ? ' (C)' : ''}</span>
                    <span className="role-icon-badge" title={ROLE_LABELS[p.role] || p.role} aria-label={ROLE_LABELS[p.role] || p.role}>
                      <RoleIcon role={p.role} size={16} />
                    </span>
                    {p.jersey_number && <span className="badge">#{p.jersey_number}</span>}
                    {!xiSaved && (
                      <button
                        className={`btn small ${captainId === p.id ? 'captain-active' : 'secondary'}`}
                        onClick={() => setCaptain(p.id)}
                        disabled={!xi.playerIds.includes(p.id)}
                        title={captainId === p.id ? 'Captain ✓' : 'Set as Captain'}
                      >
                        {captainId === p.id ? '✓' : 'C'}
                      </button>
                    )}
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
          {['teamA', 'teamB'].map((tab) => {
            const sKey = serverKeyForTab(tab)
            const savedXI = match?.playing_xi?.[sKey] || []
            const savedCaptainId = savedXI.find((px) => px.is_captain)?.player_id
            const localXI = selectingXI[tab] || { playerIds: [], captainId: null }
            const captainId = savedCaptainId || localXI.captainId
            const captainPlayer = captainId ? match?.players?.find((p) => p.id === captainId) : null
            const xiCount = savedXI.length || localXI.playerIds?.length || 0
            return (
              <div key={tab} className="card">
                <h3>{tab === 'teamA' ? match?.team_a_name : match?.team_b_name}</h3>
                <p>Captain: {captainPlayer ? `${captainPlayer.name} (${captainPlayer.role})` : '❌ Not set'}</p>
                <p>Players in XI: {xiCount}</p>
              </div>
            )
          })}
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
