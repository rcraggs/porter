#!/usr/bin/env bash
set -euo pipefail

# Start the production Music Samples stack:
#   FastAPI on 127.0.0.1:8001
#   Caddy serving frontend/dist and proxying /api/* on :8008
#
# This script does NOT install dependencies, migrate the database, run tests,
# or build the frontend. Run ./scripts/update.sh first when deploying changes.
#
# It may be run from any directory.

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND="$ROOT/backend"
PYTHON="$ROOT/.venv/bin/python"
CONFIG="${PROD_CONFIG:-config.prod.toml}"
CADDYFILE="$ROOT/Caddyfile"
FRONTEND_INDEX="$ROOT/frontend/dist/index.html"
BACKEND_LOG="${BACKEND_LOG:-$ROOT/backend-prod.log}"
CADDY_LOG="${CADDY_LOG:-$ROOT/caddy-prod.log}"

BACKEND_PID=""
CADDY_PID=""

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

step() {
  printf '\n==> %s\n' "$*"
}

cleanup() {
  status=$?
  trap - EXIT INT TERM

  printf '\nStopping Music Samples production services...\n'

  if [[ -n "$CADDY_PID" ]] && kill -0 "$CADDY_PID" 2>/dev/null; then
    kill "$CADDY_PID" 2>/dev/null || true
  fi

  if [[ -n "$BACKEND_PID" ]] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi

  if [[ -n "$CADDY_PID" ]]; then
    wait "$CADDY_PID" 2>/dev/null || true
  fi
  if [[ -n "$BACKEND_PID" ]]; then
    wait "$BACKEND_PID" 2>/dev/null || true
  fi

  exit "$status"
}

trap cleanup EXIT INT TERM

[[ -x "$PYTHON" ]] || fail "Python virtual environment not found at $PYTHON"
[[ -f "$BACKEND/$CONFIG" ]] || fail "Production config not found: $BACKEND/$CONFIG"
[[ -f "$CADDYFILE" ]] || fail "Caddyfile not found: $CADDYFILE"
[[ -f "$FRONTEND_INDEX" ]] || fail "Production frontend build not found. Run ./scripts/update.sh or npm --prefix frontend run build first."
command -v caddy >/dev/null 2>&1 || fail "Caddy is not installed. Install it with: brew install caddy"
command -v curl >/dev/null 2>&1 || fail "curl is required but was not found."

step "Validating Caddy configuration"
caddy validate --config "$CADDYFILE"

step "Starting FastAPI on 127.0.0.1:8001"
(
  cd "$BACKEND"
  exec "$PYTHON" -m app.server \
    --config "$CONFIG" \
    --host 127.0.0.1 \
    --port 8001
) >>"$BACKEND_LOG" 2>&1 &
BACKEND_PID=$!

# Wait up to 15 seconds for FastAPI health to become available.
backend_ready=0
for _ in $(seq 1 30); do
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    tail -n 50 "$BACKEND_LOG" >&2 || true
    fail "FastAPI exited during startup."
  fi

  if curl -fsS http://127.0.0.1:8001/api/health >/dev/null 2>&1; then
    backend_ready=1
    break
  fi

  sleep 0.5
done

if [[ "$backend_ready" != "1" ]]; then
  tail -n 50 "$BACKEND_LOG" >&2 || true
  fail "FastAPI did not become healthy within 15 seconds."
fi

step "Starting Caddy"
(
  cd "$ROOT"
  exec caddy run --config "$CADDYFILE"
) >>"$CADDY_LOG" 2>&1 &
CADDY_PID=$!

# Give Caddy a moment to bind before reporting success.
sleep 1
if ! kill -0 "$CADDY_PID" 2>/dev/null; then
  tail -n 50 "$CADDY_LOG" >&2 || true
  fail "Caddy exited during startup."
fi

printf '\nMusic Samples production stack is running.\n'
printf 'Backend PID: %s\n' "$BACKEND_PID"
printf 'Caddy PID:   %s\n' "$CADDY_PID"
printf 'Backend log: %s\n' "$BACKEND_LOG"
printf 'Caddy log:   %s\n' "$CADDY_LOG"
printf '\nPress Ctrl-C to stop both services.\n'

# macOS ships an older Bash, so avoid wait -n. Monitor both processes instead.
while true; do
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    printf '\nFastAPI stopped unexpectedly. Recent backend log:\n' >&2
    tail -n 50 "$BACKEND_LOG" >&2 || true
    exit 1
  fi

  if ! kill -0 "$CADDY_PID" 2>/dev/null; then
    printf '\nCaddy stopped unexpectedly. Recent Caddy log:\n' >&2
    tail -n 50 "$CADDY_LOG" >&2 || true
    exit 1
  fi

  sleep 2
done
