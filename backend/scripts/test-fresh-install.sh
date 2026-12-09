#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PYTHON_CMD="${PYTHON_CMD:-python3}"
TEMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/porter-fresh-install.XXXXXXXX")"
# Unique name avoids overwriting any existing config in backend/.
ENVIRONMENT="fresh_test_$(basename "$TEMP_ROOT" | tr -cd 'A-Za-z0-9_')"
CONFIG="$BACKEND_DIR/config.${ENVIRONMENT}.toml"
cleanup() {
  status=$?
  trap - EXIT
  rm -f -- "$CONFIG"
  rm -rf -- "$TEMP_ROOT"
  exit "$status"
}
trap cleanup EXIT

"$PYTHON_CMD" -m venv "$TEMP_ROOT/venv"
VENV_BIN="$TEMP_ROOT/venv/bin"
"$VENV_BIN/python" -m pip install --upgrade pip
cd "$BACKEND_DIR"
"$VENV_BIN/python" -m pip install -e '.[dev]'

# Explicit executables ensure the setup uses the fresh venv, not global tools.
PYTHON_BIN="$VENV_BIN/python" ALEMBIC_BIN="$VENV_BIN/alembic" \
  "$SCRIPT_DIR/create-environment.sh" "$ENVIRONMENT" "$TEMP_ROOT/data"

MUSIC_SAMPLES_CONFIG="$CONFIG" "$VENV_BIN/python" -m pytest -q "$@"
