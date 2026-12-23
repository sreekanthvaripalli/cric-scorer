#!/usr/bin/env bash
# Stop both Cric-Scorer backend and frontend (dev mode)
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== Cric-Scorer: Stopping Backend & Frontend ==="
echo ""

stop_port() {
  local port="$1"
  local name="$2"
  if lsof -i ":$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Stopping $name (port $port)..."
    # Get PIDs listening on the port and kill them (and children)
    local pids
    pids=$(lsof -ti ":$port" 2>/dev/null)
    if [ -n "$pids" ]; then
      # Kill uvicorn/vite and any child reload workers
      echo "$pids" | xargs -r kill 2>/dev/null
      # Give it a moment, then force if still alive
      sleep 1
      local remaining
      remaining=$(lsof -ti ":$port" 2>/dev/null)
      if [ -n "$remaining" ]; then
        echo "$remaining" | xargs -r kill -9 2>/dev/null
      fi
      echo "$name stopped."
    else
      echo "$name not running."
    fi
  else
    echo "$name not running (port $port free)."
  fi
}

stop_port 8000 "Backend"
stop_port 5173 "Frontend"

echo ""
echo "Done."
