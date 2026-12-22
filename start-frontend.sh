#!/usr/bin/env bash
# Start the Cric-Scorer React frontend (Vite dev server)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND_DIR="$SCRIPT_DIR/frontend"

echo "=== Starting Cric-Scorer Frontend ==="

cd "$FRONTEND_DIR"

# Install dependencies if node_modules doesn't exist
if [ ! -d "node_modules" ]; then
  echo "Installing npm dependencies..."
  npm install
fi

# Remove stale Vite command lock (avoids "Found another Vite dev process" error)
rm -rf "$FRONTEND_DIR/node_modules/.vite" 2>/dev/null || true

# Check if already running
if lsof -i :5173 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Frontend already running at http://localhost:5173"
  exit 0
fi

echo "Frontend starting at http://localhost:5173"
echo "Proxy: /api → http://127.0.0.1:8000"
echo "Press Ctrl+C to stop"
echo ""

exec npm run dev
