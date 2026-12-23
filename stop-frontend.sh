#!/usr/bin/env bash
# Stop the Cric-Scorer React frontend (Vite dev server)
set -uo pipefail

echo "=== Stopping Cric-Scorer Frontend ==="

if lsof -i :5173 -sTCP:LISTEN >/dev/null 2>&1; then
  pids=$(lsof -ti :5173 2>/dev/null)
  if [ -n "$pids" ]; then
    echo "$pids" | xargs -r kill 2>/dev/null
    sleep 1
    remaining=$(lsof -ti :5173 2>/dev/null)
    if [ -n "$remaining" ]; then
      echo "$remaining" | xargs -r kill -9 2>/dev/null
    fi
    echo "Frontend stopped."
  else
    echo "Frontend not running."
  fi
else
  echo "Frontend not running (port 5173 free)."
fi
