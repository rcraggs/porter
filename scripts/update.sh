#!/usr/bin/env bash
set -euo pipefail

# Update an existing Music Samples installation checked out from Git.
# Run this script from the repository root.
#
# Required existing installation state:
#   .venv/
#   backend/config.prod.toml (or PROD_CONFIG override)
#   Caddy installed and Caddyfile committed at repository root
#
# Optional environment variables:
#   PROD_CONFIG    Production config filename relative to backend/.
#                  Default: config.prod.toml
#   TEST_DATA_DIR  External directory used when a test environment must be created.
#                  Default: /tmp/music-samples-test
#   SKIP_TESTS     Set to 1 to skip backend/frontend tests.
#                  Default: 0

PROD_CONFIG="${PROD_CONFIG:-config.prod.toml}"
TEST_DATA_DIR="${TEST_DATA_DIR:-/tmp/music-samples-test}"
SKIP_TESTS="${SKIP_TESTS:-0}"

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

step() {
  printf '\n==> %s\n' "$*"
}

ROOT="$(pwd)"

[[ -d "$ROOT/.git" ]] || fail "Run this script from the Music Samples Git repository root."
[[ -f "$ROOT/backend/pyproject.toml" ]] || fail "backend/pyproject.toml was not found."
[[ -f "$ROOT/frontend/package-lock.json" ]] || fail "frontend/package-lock.json was not found."
[[ -x "$ROOT/backend/scripts/create-environment.sh" ]] || fail "backend/scripts/create-environment.sh is missing or not executable."
[[ -d "$ROOT/.venv" ]] || fail "The existing .venv was not found. Recreate it before running this updater."
[[ -f "$ROOT/backend/$PROD_CONFIG" ]] || fail "Production config backend/$PROD_CONFIG was not found."
[[ -f "$ROOT/Caddyfile" ]] || fail "Caddyfile was not found at the repository root."
command -v caddy >/dev/null 2>&1 || fail "Caddy is not installed. Install it with: brew install caddy"
command -v npm >/dev/null 2>&1 || fail "npm is not installed or is not on PATH."

if [[ -n "$(git status --porcelain)" ]]; then
  fail "The Git working tree has uncommitted changes. Commit or stash them before updating."
fi

step "Fetching and fast-forwarding the Git checkout"
git pull --ff-only

# Re-check files that may have arrived or changed in the pull.
[[ -f "$ROOT/Caddyfile" ]] || fail "Caddyfile is missing after git pull."
[[ -f "$ROOT/frontend/package-lock.json" ]] || fail "frontend/package-lock.json is missing after git pull."

step "Activating the existing Python virtual environment"
# shellcheck disable=SC1091
source "$ROOT/.venv/bin/activate"

step "Updating backend dependencies"
python -m pip install --upgrade pip
python -m pip install -e 'backend[dev]'

step "Installing exact frontend dependencies"
npm --prefix frontend ci

step "Applying production database migrations"
(
  cd "$ROOT/backend"
  alembic -x "config=$PROD_CONFIG" upgrade head
)

if [[ "$SKIP_TESTS" != "1" ]]; then
  if [[ ! -f "$ROOT/backend/config.test.toml" ]]; then
    step "Creating an isolated test environment"
    rm -rf "$TEST_DATA_DIR"
    (
      cd "$ROOT/backend"
      ./scripts/create-environment.sh test "$TEST_DATA_DIR"
    )
  fi

  step "Running backend tests"
  (
    cd "$ROOT/backend"
    MUSIC_SAMPLES_CONFIG="$ROOT/backend/config.test.toml" \
      pytest --cov=app --cov-report=term-missing
  )

  step "Running frontend tests"
  npm --prefix frontend test -- --run
else
  step "Skipping automated tests because SKIP_TESTS=1"
fi

step "Building the production PWA"
npm --prefix frontend run build

step "Validating Caddy configuration"
caddy validate --config "$ROOT/Caddyfile"

step "Checking migrated production database revision"
(
  cd "$ROOT/backend"
  alembic -x "config=$PROD_CONFIG" current
)

printf '\nUpdate completed successfully.\n'
printf 'Production config: %s\n' "$ROOT/backend/$PROD_CONFIG"
printf 'Frontend build:    %s\n' "$ROOT/frontend/dist"
printf 'Caddy config:      %s\n' "$ROOT/Caddyfile"
printf '\nRestart the backend and Caddy using the installation-specific service mechanism.\n'
printf '\nBackend command, if started manually:\n'
printf '  cd "%s/backend" && "%s/.venv/bin/python" -m app.server --config "%s" --host 127.0.0.1 --port 8001\n' "$ROOT" "$ROOT" "$PROD_CONFIG"
printf '\nCaddy command, if started manually:\n'
printf '  cd "%s" && caddy run --config Caddyfile\n' "$ROOT"
