#!/usr/bin/env bash
# Stop the Cric-Scorer FastAPI backend
set -uo pipefail

echo "=== Stopping Cric-Scorer Backend ==="

if lsof -i :8000 -sTCP:LISTEN >/dev/null 2>&1; then
  pids=$(lsof -ti :8000 2>/dev/null)
  if [ -n "$pids" ]; then
    echo "$pids" | xargs -r kill 2>/dev/null
    sleep 1
    remaining=$(lsof -ti :8000 2>/dev/null)
    if [ -n "$remaining" ]; then
      echo "$remaining" | xargs -r kill -9 2>/dev/null
    fi
    echo "Backend stopped."
  else
    echo "Backend not running."
  fi
else
  echo "Backend not running (port 8000 free)."
fi
