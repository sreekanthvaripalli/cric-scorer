# Cric-Scorer

A free cricket scoring application for gully/club/school cricketers.

## Project Status

This is a work-in-progress cricket scoring application built with:
- **FastAPI** (Python) — API framework
- **SQLite** — File-based database (no external DB server required, zero-dollar deployment)
- **React + Vite** — Frontend framework
- **Render** — Free tier deployment

## What's Implemented

### Backend API (FastAPI)
- `GET /health` — Health check endpoint ✅
- `POST /matches` — Create match with team names, format, overs ✅
- `POST /matches/{id}/players` — Add players to match ✅
- `POST /matches/{id}/playing-xi` — Select Playing XI + designate captains ✅
- `POST /matches/{id}/toss/call` — Captain calls heads/tails ✅
- `POST /matches/{id}/toss/flip` — Crypto-safe coin flip ✅
- `POST /matches/{id}/toss/decision` — Toss winner chooses bat/field ✅
- `POST /matches/{id}/balls` — Record ball-by-ball delivery ✅
- `GET /matches/{id}` — Match detail ✅
- `GET /matches/{id}/public` — Public match summary ✅
- `POST /matches/{id}/balls/{ball_id}/undo` — Undo last delivery ✅

### Database
- **SQLite** (`sqlite:///./cric_scorer.db`) — File-based, no external DB server required ✅
- All 14 models defined and importable ✅
- Alembic migration set up ✅

## How to Run Locally

### Backend Setup
```bash
cd /Users/ai/Documents/sourceCode/cric-scorer
python -m uvicorn app.main:app --reload
```
Server will start at `http://127.0.0.1:8000`

### Frontend Setup
```bash
cd /Users/ai/Documents/sourceCode/cric-scorer/frontend
npm install
npm run dev
```
Frontend will be available at `http://localhost:5173`

### API Usage Examples

```bash
# Health check
curl http://127.0.0.1:8000/health
# Returns: {"status": "ok"}

# Create a match
curl -X POST http://127.0.0.1:8000/matches \
  -H "Content-Type: application/json" \
  -d '{"team_a_name": "Tigers", "team_b_name": "Lions", "format": "T20", "overs_per_innings": 20}'
# Returns: match_id and match details

# Add players
curl -X POST http://127.0.0.1:8000/matches/{match_id}/players \
  -H "Content-Type: application/json" \
  -d '{"name": "Player 1", "role": "batter", "jersey_number": 1}'
# Returns: player added response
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
| `POST /matches/{id}/balls` | ✅ **Working** | Record ball-by-ball delivery |
| `GET /matches/{id}` | ✅ **Working** | Match detail |
| `GET /matches/{id}/public` | ✅ **Working** | Public match summary |
| `POST /matches/{id}/balls/{ball_id}/undo` | ✅ **Working** | Undo last delivery |

## License

MIT — Free forever, zero-dollar investment.

## Project Structure

```
cric-scorer/
├── app/              # FastAPI backend
│   ├── __init__.py
│   ├── main.py       # API endpoints (all 14 endpoints)
│   ├── models.py     # SQLAlchemy models (14 models)
│   ├── db.py         # SQLAlchemy configuration
│   └── ...
├── frontend/         # React + Vite frontend
│   ├── vite.config.js
│   ├── index.html
│   ├── src/
│   │   ├── main.jsx
│   │   ├── App.jsx
│   │   ├── pages/
│   │   │   ├── HomePage.jsx
│   │   │   ├── MatchSetupPage.jsx
│   │   │   ├── TossPage.jsx
│   │   │   ├── MatchPage.jsx
│   │   │   ├── ScorecardPage.jsx
│   │   │   └── WatchPage.jsx
│   │   ├── components/
│   │   │   ├── Keypad.jsx
│   │   │   ├── TossWidget.jsx
│   │   │   └── MVPDisplay.jsx
│   │   └── services/
│   │   │   └── api.js
│   ├── package.json
│   ├── vite.config.js
│   └── index.html
├── FUNCTIONAL_SPEC.md — Updated specification (v1.1)
├── PAGE_FLOW.md — 6-page wireframes
├── IMPLEMENTATION_TASKS.md — 175-line task checklist
├── requirements.txt — Trimmed dependencies
├── .env.example — Environment variables
├── .gitignore — Git ignore rules
├── rulebook/ — Cricket Laws PDFs and text files
└── README.md — This file
```