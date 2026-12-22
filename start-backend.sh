#!/usr/bin/env bash
# Start the Cric-Scorer FastAPI backend
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR="$SCRIPT_DIR/.venv"

echo "=== Starting Cric-Scorer Backend ==="

# Create venv if it doesn't exist
if [ ! -d "$VENV_DIR" ]; then
  echo "Creating Python virtual environment..."
  python3 -m venv "$VENV_DIR"
fi

# Install/upgrade dependencies
echo "Installing dependencies..."
source "$VENV_DIR/bin/activate"
pip install -q -r requirements.txt

# Set default DATABASE_URL if not set
export DATABASE_URL="${DATABASE_URL:-sqlite:///./cric_scorer.db}"
export SECRET_KEY="${SECRET_KEY:-dev-secret-key-change-in-prod}"

# Check if already running
if lsof -i :8000 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Backend already running at http://127.0.0.1:8000"
  exit 0
fi

echo "Backend starting at http://127.0.0.1:8000"
echo "API docs: http://127.0.0.1:8000/docs"
echo "Press Ctrl+C to stop"
echo ""

exec uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
