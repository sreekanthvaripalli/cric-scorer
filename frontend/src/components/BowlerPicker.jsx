import React, { useState } from 'react'

export default function BowlerPicker({ open, onClose, onSelect, players }) {
  if (!open) return null

  const [selectedId, setSelectedId] = useState(null)

  return (
    <div className="modal-backdrop">
      <div className="modal">
        <h3>Select Bowler</h3>
        <p className="muted">Choose a bowler for this over.</p>

        <div className="card">
          <div className="chips">
            {players.map((p) => (
              <label key={p.id} className={`chip ${selectedId === p.id ? 'active' : ''}`} onClick={() => setSelectedId(p.id)}>
                <input type="radio" name="bowler" value={p.id} style={{ display: 'none' }} />
                {p.name}
                {p.jersey_number && <span className="badge">#{p.jersey_number}</span>}
              </label>
            ))}
          </div>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end', marginTop: '1rem' }}>
          <button className="btn secondary small" onClick={onClose}>Cancel</button>
          <button className="btn small" onClick={() => { onClose(); onSelect(selectedId) }} disabled={!selectedId}>Confirm</button>
        </div>
      </div>
    </div>
  )
}
