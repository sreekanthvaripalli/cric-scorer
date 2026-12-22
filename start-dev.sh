#!/usr/bin/env bash
# Start both Cric-Scorer backend and frontend (dev mode)
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Cric-Scorer: Starting Backend & Frontend ==="
echo ""

# --- Start Backend ---
if lsof -i :8000 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Backend already running at http://127.0.0.1:8000"
else
  echo "Starting backend..."
  # Create venv if missing
  if [ ! -d ".venv" ]; then
    python3 -m venv .venv
  fi
  # Install/upgrade dependencies
  pip install -q -r requirements.txt
  # Run uvicorn in background properly
  (source .venv/bin/activate && uvicorn app.main:app --reload --host 127.0.0.1 --port 8000) &
  BACKEND_PID=$!
  echo "Backend PID: $BACKEND_PID"
  sleep 3
fi

# --- Start Frontend ---
if lsof -i :5173 -sTCP:LISTEN >/dev/null 2>&1; then
  echo ""
  echo "Frontend already running at http://localhost:5173"
else
  echo ""
  echo "Starting frontend..."
  # Remove stale Vite command lock
  rm -rf "$SCRIPT_DIR/frontend/node_modules/.vite" 2>/dev/null || true
  (cd "$SCRIPT_DIR/frontend" && npm run dev) &
  FRONTEND_PID=$!
  echo "Frontend PID: $FRONTEND_PID"
fi

# Wait for both (or Ctrl+C)
echo ""
echo "Both services started. Press Ctrl+C to stop."
wait
