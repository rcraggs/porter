#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ $# -ne 2 || -z "${1:-}" || -z "${2:-}" ]]; then
  echo "Usage: ./scripts/create-environment.sh <environment> <data-root>" >&2
  exit 1
fi
ENVIRONMENT="$1"
DATA_ROOT="$2"
if [[ ! "$ENVIRONMENT" =~ ^[A-Za-z0-9_-]+$ ]]; then
  echo "Environment name must contain only letters, digits, underscores or hyphens" >&2
  exit 1
fi
# Honour the activated virtualenv; otherwise preserve historical python3/alembic behaviour.
PYTHON_BIN="${PYTHON_BIN:-python3}"
ALEMBIC_BIN="${ALEMBIC_BIN:-alembic}"
DATA_ROOT="$("$PYTHON_BIN" -c 'import os,sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$DATA_ROOT")"
CONFIG="$BACKEND_DIR/config.${ENVIRONMENT}.toml"
TEMPLATE="$BACKEND_DIR/config.example.toml"
ENV_DIR="$DATA_ROOT/$ENVIRONMENT"
INBOX_DIR="$ENV_DIR/inbox"
LIBRARY_DIR="$ENV_DIR/library"
DATABASE="$ENV_DIR/music_samples.db"

[[ -f "$TEMPLATE" ]] || { echo "Template does not exist: $TEMPLATE" >&2; exit 1; }
[[ ! -e "$CONFIG" ]] || { echo "Environment configuration already exists: $CONFIG" >&2; exit 1; }
[[ ! -e "$ENV_DIR" ]] || { echo "Environment data directory already exists: $ENV_DIR" >&2; exit 1; }

mkdir -p "$INBOX_DIR" "$LIBRARY_DIR"
# Atomic config creation; never overwrite an existing environment config.
"$PYTHON_BIN" - "$TEMPLATE" "$CONFIG" "$DATABASE" "$INBOX_DIR" "$LIBRARY_DIR" <<'PY'
import os
import sys
from pathlib import Path

template, config, database, inbox, library = map(Path, sys.argv[1:])
text = template.read_text()
replacements = {
    'url = "sqlite:///data/example/music_samples.db"': f'url = "sqlite:///{database}"',
    'inbox = "data/example/inbox"': f'inbox = "{inbox}"',
    'library = "data/example/library"': f'library = "{library}"',
}
for old, new in replacements.items():
    if text.count(old) != 1:
        raise SystemExit(f"Expected exactly one template setting: {old}")
    text = text.replace(old, new, 1)
# Exclusive creation protects existing files if two processes race.
with config.open('x') as f:
    f.write(text)
PY

cd "$BACKEND_DIR"
echo "Running database migrations for $ENVIRONMENT..."
"$ALEMBIC_BIN" -x "config=$CONFIG" upgrade head
printf 'Environment %s created successfully.\nConfig: %s\nDatabase: %s\n' "$ENVIRONMENT" "$CONFIG" "$DATABASE"
