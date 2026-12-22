#!/usr/bin/env bash
# Start both Cric-Scorer backend and frontend (dev mode)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Cric-Scorer: Starting Backend & Frontend ==="
echo ""

# --- Start Backend ---
echo "Starting backend..."
source "$SCRIPT_DIR/start-backend.sh" &
BACKEND_PID=$!

# Wait a moment for backend to start
sleep 3

# Start Frontend (this will block, but backend is already backgrounded)
echo ""
echo "Starting frontend..."
source "$SCRIPT_DIR/start-frontend.sh"

# If frontend exits, also stop backend
echo ""
echo "Stopping backend (PID=$BACKEND_PID)..."
kill "$BACKEND_PID" 2>/dev/null || true
