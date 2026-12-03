#!/usr/bin/env bash
set -euo pipefail

# Start the Music Samples backend with an explicit config file.
# Run this script from the backend directory.
#
# Usage:
#   ./scripts/start.sh [environment]
#
# Examples:
#   ./scripts/start.sh          # config.dev.toml
#   ./scripts/start.sh dev      # config.dev.toml
#   ./scripts/start.sh test     # config.test.toml
#   ./scripts/start.sh prod     # config.prod.toml

ENVIRONMENT="${1:-dev}"
CONFIG="config.${ENVIRONMENT}.toml"

if [[ ! -f "$CONFIG" ]]; then
  echo "Environment '$ENVIRONMENT' does not exist."
  echo "Expected config: $CONFIG"
  echo "Create it with:"
  echo "  ./scripts/create-environment.sh $ENVIRONMENT <data-root>"
  exit 1
fi

echo "Starting music-samples"
echo "Environment: $ENVIRONMENT"
echo "Config:      $CONFIG"
echo

ARGS=(
  -m app.server
  --config "$CONFIG"
  --host 127.0.0.1
  --port 8001
)

# Keep automatic reload for development only.
if [[ "$ENVIRONMENT" == "dev" ]]; then
  ARGS+=(--reload)
fi

exec python "${ARGS[@]}"