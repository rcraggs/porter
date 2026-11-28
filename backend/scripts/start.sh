#!/usr/bin/env bash

set -e

ENVIRONMENT="${1:-dev}"

CONFIG="config.${ENVIRONMENT}.toml"

if [ ! -f "$CONFIG" ]; then
  echo "Environment '$ENVIRONMENT' does not exist."
  echo "Create it with:"
  echo "./scripts/create-environment.sh $ENVIRONMENT"
  exit 1
fi

echo "Starting music-samples"
echo "Environment: $ENVIRONMENT"
echo "Config:      $CONFIG"
echo

export MUSIC_SAMPLES_ENV="$ENVIRONMENT"

exec uvicorn app.web:app \
  --reload \
  --port 8001