#!/usr/bin/env bash

set -u

APP_URL="http://localhost:3000"
BACKEND_PORT=8000
FRONTEND_PORT=3000

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/app/backend"
FRONTEND_DIR="$SCRIPT_DIR/app/frontend"
BACKEND_REQUIREMENTS="$BACKEND_DIR/requirements.txt"
BACKEND_VENV="$BACKEND_DIR/.venv"

backend_pid=""
frontend_pid=""
cleanup_done=0

fail() {
  echo
  echo "ERROR: $1" >&2
  echo
  exit 1
}

terminate_process_tree() {
  pid="$1"

  if [ -z "$pid" ] || ! kill -0 "$pid" 2>/dev/null; then
    return
  fi

  if command -v pgrep >/dev/null 2>&1; then
    for child_pid in $(pgrep -P "$pid" 2>/dev/null || true); do
      terminate_process_tree "$child_pid"
    done
  fi

  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
}

cleanup() {
  if [ "$cleanup_done" -eq 1 ]; then
    return
  fi
  cleanup_done=1
  trap - EXIT INT TERM

  if [ -n "${frontend_pid:-}" ] || [ -n "${backend_pid:-}" ]; then
    echo
    echo "Stopping NC Biotech services..."
  fi

  terminate_process_tree "${frontend_pid:-}"
  terminate_process_tree "${backend_pid:-}"
}

trap cleanup EXIT
trap 'cleanup; exit 130' INT
trap 'cleanup; exit 143' TERM

find_python() {
  if command -v python3 >/dev/null 2>&1; then
    command -v python3
    return
  fi

  if command -v python >/dev/null 2>&1; then
    command -v python
    return
  fi

  return 1
}

port_in_use() {
  "$PYTHON_CMD" - "$1" <<'PY'
import socket
import sys

port = int(sys.argv[1])
with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
    sock.settimeout(0.5)
    sys.exit(0 if sock.connect_ex(("127.0.0.1", port)) == 0 else 1)
PY
}

wait_for_port() {
  port="$1"
  pid="$2"
  name="$3"

  for _ in $(seq 1 60); do
    if port_in_use "$port"; then
      return 0
    fi

    if ! kill -0 "$pid" 2>/dev/null; then
      fail "$name stopped before it was ready. Check the messages above for details."
    fi

    sleep 1
  done

  fail "$name did not start listening on port $port within 60 seconds."
}

open_browser() {
  if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$APP_URL" >/dev/null 2>&1 &
    return
  fi

  if command -v sensible-browser >/dev/null 2>&1; then
    sensible-browser "$APP_URL" >/dev/null 2>&1 &
    return
  fi

  echo "Could not open the browser automatically. Open this URL manually: $APP_URL"
}

echo "Starting NC Biotech localhost web application..."
echo "Repository: $SCRIPT_DIR"

[ -d "$BACKEND_DIR" ] || fail "The backend folder was not found at app/backend. Make sure this script is in the repository root."
[ -d "$FRONTEND_DIR" ] || fail "The frontend folder was not found at app/frontend. Make sure this script is in the repository root."
[ -f "$BACKEND_REQUIREMENTS" ] || fail "The backend requirements file was not found at app/backend/requirements.txt."

PYTHON_CMD="$(find_python)" || fail "Python was not found. Install Python 3, then run this launcher again."
command -v npm >/dev/null 2>&1 || fail "npm was not found. Install Node.js and npm, then run this launcher again."

if port_in_use "$BACKEND_PORT"; then
  fail "Port 8000 is already in use. The backend may already be running, or another app is using that port. Close the other process and run this launcher again."
fi

if port_in_use "$FRONTEND_PORT"; then
  fail "Port 3000 is already in use. The frontend may already be running, or another app is using that port. Close the other process and run this launcher again."
fi

if [ ! -x "$BACKEND_VENV/bin/python" ]; then
  echo "Creating backend Python virtual environment at app/backend/.venv..."
  "$PYTHON_CMD" -m venv "$BACKEND_VENV" || fail "Could not create app/backend/.venv. Make sure Python includes the venv module."
fi

BACKEND_PYTHON="$BACKEND_VENV/bin/python"

echo "Installing backend dependencies..."
"$BACKEND_PYTHON" -m pip install --upgrade pip || fail "Could not upgrade pip in app/backend/.venv."
"$BACKEND_PYTHON" -m pip install -r "$BACKEND_REQUIREMENTS" || fail "Could not install backend dependencies from app/backend/requirements.txt."

if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "Installing frontend dependencies with npm install..."
  (cd "$FRONTEND_DIR" && npm install) || fail "Could not install frontend dependencies. Check npm and your network connection."
else
  echo "Frontend dependencies already installed. Skipping npm install."
fi

echo "Starting FastAPI backend on http://127.0.0.1:8000..."
(cd "$BACKEND_DIR" && "$BACKEND_PYTHON" -m uvicorn app.main:app --reload --host 127.0.0.1 --port "$BACKEND_PORT") &
backend_pid=$!

echo "Starting Next.js frontend on http://localhost:3000..."
(cd "$FRONTEND_DIR" && npm run dev) &
frontend_pid=$!

echo "Waiting for services to be ready..."
wait_for_port "$BACKEND_PORT" "$backend_pid" "The backend"
wait_for_port "$FRONTEND_PORT" "$frontend_pid" "The frontend"

open_browser

echo
echo "NC Biotech is running at $APP_URL"
echo "Leave this terminal open while using the app."
echo "Press Ctrl+C or close this terminal to stop the backend and frontend."

while true; do
  if ! kill -0 "$backend_pid" 2>/dev/null; then
    fail "The backend stopped unexpectedly. Check the messages above for details."
  fi

  if ! kill -0 "$frontend_pid" 2>/dev/null; then
    fail "The frontend stopped unexpectedly. Check the messages above for details."
  fi

  sleep 2
done
