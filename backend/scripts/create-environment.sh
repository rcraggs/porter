#!/usr/bin/env bash

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

ENVIRONMENT="$1"
DATA_ROOT="$2"

if [ -z "$ENVIRONMENT" ] || [ -z "$DATA_ROOT" ]; then
    echo "Usage: ./scripts/create-environment.sh <environment> <data-root>"
    echo "Example: ./scripts/create-environment.sh dev /Users/rc340/music-samples-data"
    exit 1
fi

DATA_ROOT="$(python3 -c 'import os,sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$DATA_ROOT")"

CONFIG="$BACKEND_DIR/config.${ENVIRONMENT}.toml"
TEMPLATE="$BACKEND_DIR/config.example.toml"

ENV_DIR="$DATA_ROOT/$ENVIRONMENT"
INBOX_DIR="$ENV_DIR/inbox"
LIBRARY_DIR="$ENV_DIR/library"
DATABASE="$ENV_DIR/music_samples.db"

if [ ! -f "$TEMPLATE" ]; then
    echo "Template does not exist: $TEMPLATE"
    exit 1
fi

if [ -f "$CONFIG" ]; then
    echo "Environment configuration already exists: $CONFIG"
    exit 1
fi

echo "Creating environment: $ENVIRONMENT"
echo "Database: $DATABASE"
echo "Inbox:    $INBOX_DIR"
echo "Library:  $LIBRARY_DIR"

mkdir -p "$INBOX_DIR"
mkdir -p "$LIBRARY_DIR"

cp "$TEMPLATE" "$CONFIG"

python3 - "$CONFIG" "$DATABASE" "$INBOX_DIR" "$LIBRARY_DIR" <<'PY'
import sys
from pathlib import Path

config_path = Path(sys.argv[1])
database = Path(sys.argv[2])
inbox = Path(sys.argv[3])
library = Path(sys.argv[4])

text = config_path.read_text()

text = text.replace(
    'url = "sqlite:///data/example/music_samples.db"',
    f'url = "sqlite:///{database}"',
)

text = text.replace(
    'inbox = "data/example/inbox"',
    f'inbox = "{inbox}"',
)

text = text.replace(
    'library = "data/example/library"',
    f'library = "{library}"',
)

config_path.write_text(text)
PY

cd "$BACKEND_DIR"

echo
echo "Running database migrations..."

MUSIC_SAMPLES_ENV="$ENVIRONMENT" alembic upgrade head

echo
echo "Environment '$ENVIRONMENT' created successfully."
echo "Config:   $CONFIG"
echo "Database: $DATABASE"
echo "Inbox:    $INBOX_DIR"
echo "Library:  $LIBRARY_DIR"