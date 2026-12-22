# Cric-Scorer

A free cricket scoring application for gully/club/school cricketers.

## Project Status

This is a work-in-progress cricket scoring application built with:
- **FastAPI** (Python) — API framework
- **SQLite** — File-based database (no external DB server required, zero-dollar deployment)
- **React 18 + Vite** — Frontend framework
- **VitePWA** — PWA support for offline/mobile install
- **Render** — Free tier deployment

## What's Implemented

### Backend API (FastAPI)
- `GET /health` — Health check endpoint ✅
- `POST /matches` — Create match with team names, format, overs ✅
- `POST /matches/{match_id}/players` — Add players to match ✅
- `POST /matches/{match_id}/playing-xi` — Select Playing XI + designate captains ✅
- `POST /matches/{match_id}/toss/call` — Captain calls heads/tails ✅
- `POST /matches/{match_id}/toss/flip` — Crypto-safe coin flip ✅
- `POST /matches/{match_id}/toss/decision` — Toss winner chooses bat/field ✅
- `POST /matches/{match_id}/balls` — Record ball-by-ball delivery ✅
- `GET /matches/{match_id}` — Match detail ✅
- `GET /matches/{match_id}/public` — Public match summary ✅
- `POST /matches/{match_id}/balls/{ball_id}/undo` — Undo last delivery ✅
- `GET /matches` — List all matches (for HomePage) ✅
- `GET /matches/{match_id}/export/json` — Export as JSON ✅
- `GET /matches/{match_id}/export/csv` — Export scorecard as CSV ✅
- `GET /matches/{match_id}/export/pdf` — Export printable PDF scorecard (pure-Python PDF generator, no deps) ✅
- `POST /matches/{match_id}/confirm` — Confirm scores (initiator) ✅
- `POST /matches/{match_id}/lock` — Lock match result ✅
- `POST /matches/{match_id}/unlock` — Unlock a locked match (audit logged) ✅
- `POST /matches/{match_id}/mvp/award` — Award MVP ✅
- `POST /matches/{match_id}/result` — Set manual result (draw/conceded/awarded/penalty_runs) ✅
- `GET /matches/{match_id}/mvp` — View awarded MVP ✅
- `GET /matches/{match_id}/scorecard` — Full scorecard ✅
- `WS /ws/match/{id}` — Live match state broadcast on every mutation ✅
- `POST /import/json` — Import a match from exported JSON ✅

### Frontend (React 18 + Vite)
- **Full SPA** with 6-page navigation + components:
  - HomePage — create new match, list existing matches, watch by Match ID, import JSON
  - MatchSetupPage — add players, select Playing XI + captains per team
  - TossPage — both captains call heads/tails, flip coin, choose bat/field
  - MatchPage — ball-by-ball scoring UI with touch-friendly keypad, wicket modal, bowler picker, undo; **WebSocket live updates with polling fallback**; **offline queue with IndexedDB** (auto-sync on reconnect)
  - ScorecardPage — full scorecard with batting/bowling tables, fall of wickets, extras, result, MVP, Export JSON/CSV/PDF
  - WatchPage — read-only live scoreboard with WebSocket + polling fallback every 5s, shareable link
- **Touch-friendly** buttons and UI (keypad 0-6, NB, WD, Bye, LB, Wicket)
- **PWA** registered via vite-plugin-pwa (manifest + service worker for `dist/`)
- **WebSocket** (`/ws/match/{id}`) for instant live updates; **5s polling fallback** on Match/Watch pages
- **IndexedDB offline queue** (`services/offlineQueue.js`) — balls queued when offline, auto-sync on reconnect; "Working offline" banner displayed
- **Dev proxy**: `/api` → `http://127.0.0.1:8000` (vite.config.js)
- **Pages**:
  - `HomePage.jsx` — create match, list matches, watch by ID
  - `MatchSetupPage.jsx` — players + captain selection per team
  - `TossPage.jsx` — both captains call, flip, decide bat/field
  - `MatchPage.jsx` — scoring: runs, NB, WD, Bye, LB, Wicket, Undo
  - `Keypad.jsx` — scoring buttons
  - `ScorecardPage.jsx` — full scorecard + export
  - `WatchPage.jsx` — read-only live scoreboard
  - `TossWidget.jsx` — compact toss UI
  - `MVPDisplay.jsx` — MVP stats
  - `WicketModal.jsx` — dismissal selector
  - `BowlerPicker.jsx` — bowler selection for new over

### API Usage Examples

```bash
# Health check
curl http://127.0.0.1:8000/health
# Returns: {"status": "ok"}

# Create a match
curl -X POST http://127.0.0.1:8000/matches \
  -H "Content-Type: application/json" \
  -d '{"team_a_name": "Tigers", "team_b_name": "Lions", "format": "T20", "overs_per_innings": 20}'
# Returns: match_id and scoring_token

# Store token (frontend does this automatically via localStorage)
# Then score a ball:
curl -X POST http://127.0.0.1:8000/api/matches/{match_id}/balls \
  -H "Content-Type: application/json" \
  -H "x-scoring-token: {scoring_token}" \
  -d '{"innings_id": 1, "over_number": 1, "ball_number": 1, "striker_id": 1, "non_striker_id": 2, "bowler_id": 3, "runs_batter": 4, "runs_extras": 0, "extra_type": null, "is_valid_ball": true, "boundary_type": 4}'

# List matches
curl http://127.0.0.1:8000/api/matches

# Watch a match by ID
open http://localhost:5173/watch/{match_id}
```

### API Status

| Endpoint | Status | Description |
|----------|--------|-------------|
| `GET /health` | ✅ **Working** | Returns `{"status": "ok"}` |
| `POST /matches` | ✅ **Working** | Create match with team names, format, overs |
| `POST /matches/{id}/players` | ✅ **Working** | Add players to match |
| `POST /matches/{id}/playing-xi` | ✅ **Working** | Select Playing XI + designate captains |
| `POST /matches/{id}/toss/call` | ✅ **Working** | Captain calls heads/tails |
| `POST /matches/{id}/toss/flip` | ✅ **Working** | Crypto-safe coin flip |
| `POST /matches/{id}/toss/decision` | ✅ **Working** | Toss winner chooses bat/field |
| `GET /matches/{id}` | ✅ **Working** | Match detail |
| `GET /matches/{id}/public` | ✅ **Working** | Public match summary |
| `POST /matches/{id}/balls` | ✅ **Working** | Record ball-by-ball delivery |
| `GET /matches` | ✅ **Working** | List all matches |
| `GET /matches/{id}/export/json` | ✅ **Working** | Export as JSON |
| `GET /matches/{id}/export/csv` | ✅ **Working** | Export as CSV |
| `GET /matches/{id}/export/pdf` | ✅ **Working** | Export as PDF (printable scorecard) |
| `POST /matches/{id}/result` | ✅ **Working** | Set manual result type |
| `GET /matches/{id}/mvp` | ✅ **Working** | View awarded MVP |
| `GET /matches/{id}/scorecard` | ✅ **Working** | Full scorecard |
| `GET /matches/{id}/balls/{bid}/undo` | ✅ **Working** | Undo last delivery |
| `WS /ws/match/{id}` | ✅ **Working** | WebSocket live match updates |
| `POST /import/json` | ✅ **Working** | Import match from exported JSON |

### Frontend Setup

```bash
cd /Users/ai/Documents/sourceCode/cric-scorer/frontend
npm install      # (already installed: react, react-dom, vite, @vitejs/plugin-react, vite-plugin-pwa, chart.js, react-chartjs-2)
npm run dev      # Frontend dev server at http://localhost:5173
               # Proxy: /api → http://127.0.0.1:8000
npm run build    # Build optimized dist/ for Render deployment
```

## License

MIT — Free forever, zero-dollar investment.

## Project Structure

```
cric-scorer/
├ app/              # FastAPI backend
│   ├── __init__.py
│   ├── main.py       # API endpoints (all endpoints + additive changes for frontend)
│   ├── models.py     # SQLAlchemy models (14 models)
│   ├── db.py         # SQLAlchemy configuration
│   └── ...
├ frontend/         # React 18 + Vite frontend
│   ├── package.json
│   ├── vite.config.js   # Vite + react plugin + vite-plugin-PWA + dev proxy /api → 127.0.0.1:8000
│   ├── index.html     # root div + PWA meta tags + manifest href
│   ├── manifest.json  # PWA manifest (name, icons 192/512, theme_color, etc.)
│   ├── src/
│   │   ├── main.jsx   # ReactDOM.createRoot + <App />
│   │   ├── App.jsx    # BrowserRouter + Routes with :id params
│   │   ├── pages/     # HomePage, MatchSetupPage, TossPage, MatchPage, ScorecardPage, WatchPage
│   │   ├── components/  # Keypad, WicketModal, BowlerPicker, TossWidget, MVPDisplay
│   │   │   └── services/  # api.js (fetch wrapper with /api base), storage.js (localStorage token helpers)
│   │   └── styles.css # Tailwind-like utility classes
│   ├── dist/        # Built output (generated by npm run build)
├ FUNCTIONAL_SPEC.md — Updated specification (v1.1)
├ PAGE_FLOW.md — 6-page wireframes
├ IMPLEMENTATION_TASKS.md — 175-line task checklist
├ requirements.txt — Trimmed dependencies
├ .env.example — Environment variables
├ .gitignore — Git ignore rules
├ render.yaml       # Render deployment config
├ README.md — This file
├ rulebook/         # Cricket Laws PDFs and text files
└── cric_scorer.db  # Default database file