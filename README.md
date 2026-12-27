# Cric-Scorer

A free, offline-capable cricket scoring application for gully/club/school cricketers worldwide.

## Tech Stack

- **Backend**: FastAPI (Python 3.11+) with SQLite
- **Frontend**: React 18 + Vite + React Router
- **PWA**: vite-plugin-pwa (service worker, manifest, offline support)
- **Real-time**: WebSocket (`/ws/match/{id}`) with 5s polling fallback
- **Offline**: IndexedDB ball queue with auto-sync on reconnect
- **Deployment**: Render free tier (single service, $0)

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Git

### One-Command Start (dev)

```bash
# From project root
./start-dev.sh
```

This starts:
- Backend on `http://127.0.0.1:8000` (auto-reload)
- Frontend on `http://localhost:5173` (Vite dev server, proxies `/api` → backend)

### Manual Start

**Backend:**
```bash
cd /Users/ai/Documents/sourceCode/cric-scorer
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend (separate terminal):**
```bash
cd /Users/ai/Documents/sourceCode/cric-scorer/frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

## API Base URL

- **Direct**: `http://127.0.0.1:8000`
- **Via frontend proxy**: `http://localhost:5173/api` (rewrites to backend)

All endpoints below use the direct base URL.

## API Endpoints

### Health & Matches

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/health` | No | Returns `{"status": "ok"}` |
| `POST` | `/matches` | No | Create match (`team_a_name`, `team_b_name`, `format`, `overs_per_innings`). Returns `match_id`, `scoring_token` |
| `GET` | `/matches` | No | List all matches (HomePage) |
| `GET` | `/matches/{id}` | No | Match detail (full state). `id` can be the full UUID or the short 8-char match ID shown on the HomePage |
| `GET` | `/matches/{id}/public` | No | Public match summary (watchers) |

### Players & Playing XI

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/matches/{id}/players` | Initiator | Add player (`name`, `role`, `jersey_number`, `team_id`) |
| `POST` | `/matches/{id}/playing-xi` | Initiator | Select XI + captain (`player_ids[]`, `captain_id`) |

### Toss

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/matches/{id}/toss/call` | Captain | Call `heads`/`tails` |
| `POST` | `/matches/{id}/toss/flip` | Captain | Crypto-safe coin flip, returns winner |
| `POST` | `/matches/{id}/toss/decision` | Winner | Choose `bat` or `field` → starts match |
| `GET` | `/matches/{id}/toss` | No | View toss state |

### Scoring

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/matches/{id}/balls` | Scoring rights | Record delivery (full payload) |
| `POST` | `/matches/{id}/balls/{bid}/undo` | Scoring rights | Undo last ball |
| `GET` | `/matches/{id}/scorecard` | No | Full scorecard (batting/bowling/FoW/extras/result) |
| `GET` | `/matches/{id}/checksum` | No | Integrity hash |

### Scoring Rights

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/matches/{id}/request-scoring` | Any | Request scoring rights |
| `GET` | `/matches/{id}/scoring-requests` | Initiator | List pending requests |
| `POST` | `/matches/{id}/scoring-requests/{rid}/approve` | Initiator | Grant rights |
| `POST` | `/matches/{id}/scoring-requests/{rid}/reject` | Initiator | Deny request |
| `POST` | `/matches/{id}/scoring-rights/revoke` | Initiator | Revoke scorer (not if locked) |
| `POST` | `/matches/{id}/transfer-ownership` | Initiator | Transfer initiator role |

### Match Control

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/matches/{id}/confirm` | Initiator | Confirm scores correct |
| `POST` | `/matches/{id}/lock` | Initiator | Lock match result |
| `POST` | `/matches/{id}/unlock` | Initiator | Unlock (audit logged) |
| `POST` | `/matches/{id}/result` | Initiator | Set manual result (`draw`/`conceded`/`awarded`/`penalty_runs`) |
| `POST` | `/matches/{id}/innings/end` | Initiator | Force-complete in-progress innings (creates innings 2 / finalizes match) |

### MVP & Exports

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/matches/{id}/mvp/award` | Scorer/Initiator | Award MVP (`player_id`, `points`, `reason`) — overrides auto-award |
| `GET` | `/matches/{id}/mvp` | No | View awarded MVP (auto-awarded on completion) |
| `GET` | `/matches/{id}/export/json` | No | Export match as JSON |
| `GET` | `/matches/{id}/export/csv` | No | Export scorecard as CSV |
| `GET` | `/matches/{id}/export/pdf` | No | Export printable PDF (pure Python) |
| `POST` | `/import/json` | No | Import match from exported JSON |

### Real-time

| Protocol | Endpoint | Auth | Description |
|----------|----------|------|-------------|
| `WS` | `/ws/match/{id}` | No | Live match state broadcast on every mutation |

## Frontend Pages

| Route | Page | Features |
|-------|------|----------|
| `/` | **HomePage** | Create match, list matches, watch by ID, import JSON |
| `/match-setup/:id` | **MatchSetupPage** | Add players per team, then select Playing XI + designate **captain** (click "Captain" button next to any XI player) per team |
| `/toss/:id` | **TossPage** | Both captains call, flip coin, winner chooses bat/field |
| `/match/:id` | **MatchPage** | Ball-by-ball scoring: runs 0–6, NB/WD/Bye/LB, Wicket modal, Undo, **WebSocket live updates**, **offline queue (IndexedDB)**, bowler picker |
| `/scorecard/:id` | **ScorecardPage** | Full scorecard, batting/bowling tables, FoW, extras, result, MVP, Export JSON/CSV/PDF |
| `/watch/:id` | **WatchPage** | Read-only live scoreboard, WebSocket + polling, shareable link |

### Components

- `Keypad.jsx` — Touch-friendly scoring buttons (0–6, NB, WD, Bye, LB, Wicket, Deliberate SR toggle)
- `WicketModal.jsx` — Dismissal selector (all 10 modes) + out batter + fielder
- `BowlerPicker.jsx` — Bowler selection for new over (enforces no consecutive overs)
- `TossWidget.jsx` — Compact toss UI for WatchPage
- `MVPDisplay.jsx` — MVP stats display

### Services

- `api.js` — Fetch wrapper (`/api` base, token header)
- `storage.js` — localStorage helpers for scoring tokens
- `ws.js` — WebSocket client with auto-reconnect + 5s polling fallback
- `offlineQueue.js` — IndexedDB queue; auto-drains on `window.online` event

## Project Structure

```
cric-scorer/
├── app/                    # FastAPI backend
│   ├── __init__.py
│   ├── main.py             # All API endpoints + WebSocket + PDF generator
│   ├── models.py           # 14 SQLAlchemy models
│   ├── db.py               # SQLAlchemy engine/session
│   └── ...
├── frontend/               # React 18 + Vite
│   ├── package.json
│   ├── vite.config.js      # React + PWA + dev proxy /api → 127.0.0.1:8000 (ws: true)
│   ├── index.html
│   ├── manifest.json
│   ├── src/
│   │   ├── main.jsx
│   │   ├── App.jsx         # BrowserRouter + 6 routes
│   │   ├── pages/          # 6 page components
│   │   ├── components/     # 5 reusable components
│   │   ├── services/       # api, storage, ws, offlineQueue
│   │   └── styles.css
│   └── dist/               # Built output (npm run build)
├── alembic/                # DB migrations (7 migrations, clean chain)
├── tests/                  # 136 passing tests (unit + E2E)
├── FUNCTIONAL_SPEC.md      # v1.1 specification
├── PAGE_FLOW.md            # 6-page wireframes
├── IMPLEMENTATION_TASKS.md # Task checklist (Phases 1–6 complete)
├── requirements.txt        # Trimmed deps
├── clear_db.py             # Drop/recreate tables to purge DB (python3 clear_db.py)
├── .env.example
├── .gitignore
├── render.yaml             # Render deployment config
└── README.md
```

## Example API Usage

```bash
# Health check
curl http://127.0.0.1:8000/health

# Create a match
curl -X POST http://127.0.0.1:8000/matches \
  -H "Content-Type: application/json" \
  -d '{"team_a_name": "Tigers", "team_b_name": "Lions", "format": "T20", "overs_per_innings": 20}'

# Response: {"id": "abc123", "scoring_token": "xyz789", ...}
# Save the scoring_token (frontend stores in localStorage)

# Add players (team_id: "a" or "b")
curl -X POST http://127.0.0.1:8000/matches/abc123/players \
  -H "Content-Type: application/json" \
  -d '{"name": "John Doe", "role": "batter", "jersey_number": 7, "team_id": "a"}'

# Select Playing XI + captain (player_ids from previous responses)
curl -X POST http://127.0.0.1:8000/matches/abc123/playing-xi \
  -H "Content-Type: application/json" \
  -d '{"team_id": "a", "player_ids": [1,2,3,4,5,6,7,8,9,10,11], "captain_id": 1}'

# Toss: both captains call
curl -X POST http://127.0.0.1:8000/matches/abc123/toss/call -H "Content-Type: application/json" -d '{"team_id": "a", "call": "heads"}'
curl -X POST http://127.0.0.1:8000/matches/abc123/toss/call -H "Content-Type: application/json" -d '{"team_id": "b", "call": "tails"}'

# Flip
curl -X POST http://127.0.0.1:8000/matches/abc123/toss/flip

# Winner decides (e.g., team a won, chooses bat)
curl -X POST http://127.0.0.1:8000/matches/abc123/toss/decision \
  -H "Content-Type: application/json" \
  -d '{"team_id": "a", "decision": "bat"}'

# Score a ball (requires x-scoring-token header)
curl -X POST http://127.0.0.1:8000/matches/abc123/balls \
  -H "Content-Type: application/json" \
  -H "x-scoring-token: xyz789" \
  -d '{"innings_id": 1, "over_number": 1, "ball_number": 1, "striker_id": 1, "non_striker_id": 2, "bowler_id": 12, "runs_batter": 4, "runs_extras": 0, "extra_type": null, "is_valid_ball": true, "boundary_type": 4}'

# View scorecard
curl http://127.0.0.1:8000/matches/abc123/scorecard

# Export PDF
curl http://127.0.0.1:8000/matches/abc123/export/pdf -o scorecard.pdf
```

## Key Behaviors

- **Format defaults:** T20 = 20 overs a side, ODI = 50 overs a side, Custom = 6 overs (user-defined, editable), Test = unlimited (no overs limit; runs until all out). T20/ODI overs can be reduced for rain/light.
- **Auto MVP:** On match completion, MVP is auto-awarded (runs×1 + wickets×20 + fours×1 + sixes×2 across both innings); manual award overrides.
- **Auto match completion:** When innings 2 reaches/exceeds the target, the match completes immediately (no need to finish overs). All-out and overs-exhausted also complete innings; innings 1 creates innings 2.
- **End innings:** Use the "End Innings" button (or `POST /matches/{id}/innings/end`) to force-complete the current innings.
- **Clear DB:** `python3 clear_db.py` drops/recreates all tables (purges all matches).
- **Auto-close:** Matches left `in_progress` for >24h are auto-closed as 'No Result' (audit logged).

## Testing

```bash
# Backend tests (136 tests, ~94% coverage)
cd /Users/ai/Documents/sourceCode/cric-scorer
python -m pytest -q

# Run specific test file
python -m pytest tests/test_e2e.py -v

# Frontend build (verifies no JSX/transform errors)
cd /Users/ai/Documents/sourceCode/cric-scorer/frontend
npm run build
```

## Deployment (Render Free Tier)

1. Push to GitHub
2. Create new **Web Service** on Render:
   - Build Command: `pip install -r requirements.txt && cd frontend && npm install && npm run build`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Add **Persistent Disk** (1 GB) at `/data`
4. Set Environment Variable: `DATABASE_URL=sqlite:////data/cric_scorer.db` (4 slashes)
5. Deploy — auto-sleeps after 15 min inactivity, wakes on first request

See `DEPLOYMENT_GUIDE.md` for detailed steps.

## License

MIT — Free forever, zero-dollar investment.

## Credits

- MCC Laws of Cricket (2017 Code, 4th Edition 2026)
- ICC T20/ODI/Test Playing Conditions