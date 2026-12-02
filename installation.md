# Music Samples: Installation Guide

This guide installs the Music Samples backend, creates a production environment, builds the frontend as a production PWA, and runs the application locally.

## 1. Clone the repository

Run from the directory where you want the project created:

```bash
git clone git@github.com:rc340/music-samples.git
cd music-samples
```

All commands below assume you are in the project root unless stated otherwise.

## 2. Check prerequisites

From the project root:

```bash
python3 --version
node --version
npm --version
git --version
```

The backend requires Python 3.14. You also need Node.js and npm for the frontend.

## 3. Create the Python virtual environment

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

When starting a new terminal session later, reactivate the environment from the project root with:

```bash
source .venv/bin/activate
```

## 4. Install the backend

From the project root, with the virtual environment activated:

```bash
pip install -e 'backend[dev]'
```

This installs the backend and its development and test dependencies.

## 5. Install the frontend

From the project root:

```bash
npm --prefix frontend ci
```

`npm ci` installs the dependency versions recorded in `frontend/package-lock.json`.

## 6. Create the production environment

The production database, inbox and audio library should live outside the Git repository.

From the project root, run the environment-creation script and specify the external data directory. For example:

```bash
cd backend
./scripts/create-environment.sh prod /Users/rc340/git/2026/linkus/data
cd ..
```

This creates the production configuration and required external directories.

The generated configuration is:

```text
backend/config.prod.toml
```

Before continuing, check that the generated configuration points to the intended:

- SQLite database
- inbox directory
- audio library directory
- AI endpoint and model

## 7. Apply database migrations

Run from the `backend` directory:

```bash
alembic -x config=config.prod.toml upgrade head
```

To check the current revision:

```bash
alembic -x config=config.prod.toml current
```

## 8. Create a test environment

The test suite requires an explicit application configuration.

Run from the `backend` directory:

```bash
./scripts/create-environment.sh test /tmp/music-samples-test
```

This generates:

```text
backend/config.test.toml
```

and a separate test database and storage environment.

Do not point automated tests at the production database.

## 9. Test the backend

Run from the `backend` directory:

```bash
MUSIC_SAMPLES_CONFIG="$(pwd)/config.test.toml" \
pytest --cov=app --cov-report=term-missing
```

Do not continue if the backend tests fail.

## 10. Test the frontend

Run from the project root:

```bash
npm --prefix frontend test -- --run
```

All frontend tests should pass before building the production application.

## 11. Build the PWA

Run from the project root:

```bash
npm --prefix frontend run build
```

The compiled application is created in:

```text
frontend/dist/
```

Use this build when testing PWA installation, service-worker behaviour, offline operation and audio caching.

## 12. Start the backend

Open a terminal at the project root and activate the virtual environment:

```bash
source .venv/bin/activate
```

Then run:

```bash
cd backend
python -m app.server \
  --config config.prod.toml \
  --host 127.0.0.1 \
  --port 8001
```

Leave this terminal running.

The explicit `--config` argument is required. Do not use the old `MUSIC_SAMPLES_ENV=prod` startup method.

The backend API is served under `/api`, for example:

```text
/api/health
/api/samples
/api/songs
/api/tag-categories
```

## 13. Check the backend

From another terminal, test the backend directly:

```bash
curl -s http://127.0.0.1:8001/api/health | python3 -m json.tool
```

The health response should identify the intended production configuration and database. Check the database path carefully before proceeding.

## 14. Run the compiled frontend for initial testing

Vite Preview may be used to inspect the compiled frontend:

```bash
cd frontend
npm run preview -- --host 0.0.0.0
```

Vite normally displays a local address similar to:

```text
http://localhost:4173/
```

and a network address similar to:

```text
http://192.168.1.50:4173/
```

Vite Preview is not the intended permanent production server. The final server must proxy `/api` requests correctly. Do not assume the development Vite proxy automatically provides the same behaviour for the production build.

## 15. Test from another device

Make sure the device and the Mac are on the same network, or use the configured private-network connection such as Tailscale.

To find the Mac's Wi-Fi address:

```bash
ipconfig getifaddr en0
```

Then open the application's network address from the other device.

When testing the PWA, verify:

- the application loads;
- sample audio plays;
- Offline Storage Sync completes;
- the application can subsequently display cached library data offline;
- cached audio plays for eligible samples.

## 16. Configure the production web server

For permanent operation, do not use Vite Preview.

Configure the production web server to perform two distinct jobs.

### Serve the frontend

Serve the static files from:

```text
frontend/dist/
```

React Router uses client-side routes such as:

```text
/
/songs/12
/tags
```

Requests for frontend routes that do not correspond to physical files must fall back to:

```text
frontend/dist/index.html
```

This is required so that refreshing `/songs/12`, or opening that URL directly, loads the React application rather than returning an error.

### Proxy the API

Proxy only:

```text
/api/*
```

to:

```text
http://127.0.0.1:8001
```

The resulting division is deliberate:

```text
/songs/12       -> React application
/api/songs/12   -> FastAPI JSON API
```

Do not proxy `/songs`, `/samples` or other frontend paths directly to FastAPI.

## 17. HTTPS and PWA operation

The public-facing application should use HTTPS.

A secure origin is required for reliable production service-worker and PWA behaviour, with `localhost` being the normal development exception.

The final arrangement should be:

```text
Browser
   |
   | HTTPS
   v
Production web server
   |-- /, /songs/*, /tags, static assets
   |      -> frontend/dist
   |
   `-- /api/*
          -> FastAPI on 127.0.0.1:8001
```

## 18. Update an existing installation

After pulling a new version, run from the project root:

```bash
git pull
source .venv/bin/activate
pip install -e 'backend[dev]'
npm --prefix frontend ci
```

Apply migrations from the `backend` directory:

```bash
cd backend
alembic -x config=config.prod.toml upgrade head
cd ..
```

Run the tests and rebuild the frontend:

```bash
cd backend
MUSIC_SAMPLES_CONFIG="$(pwd)/config.test.toml" \
pytest
cd ..

npm --prefix frontend test -- --run
npm --prefix frontend run build
```

Restart the backend and production web server after the tests and build complete successfully.
