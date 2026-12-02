# Music Samples: Installation Guide

This guide installs the backend, builds the frontend as a production PWA, and runs both locally.

## 1. Clone the repository

Run from the directory where you want the project created:

```bash
git clone git@github.com:rc340/music-samples.git
cd music-samples
```

All commands below assume you are now in the project root unless stated otherwise.

## 2. Check prerequisites

From the project root:

```bash
python3 --version
node --version
npm --version
git --version
```

## 3. Create the Python environment

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

When starting a new terminal session later, reactivate it from the project root with:

```bash
source .venv/bin/activate
```

## 4. Install the backend

Check which Python dependency file is present:

```bash
ls -la backend
```

If the project contains `backend/requirements.txt`:

```bash
pip install -r backend/requirements.txt
```

If it contains `backend/pyproject.toml` instead:

```bash
pip install -e backend
```

## 5. Configure the production environment

Configure the production environment so that it points to the external:

- SQLite database
- inbox
- audio library

These should live outside the Git repository.

## 6. Apply database migrations

From the project root:

```bash
(
  cd backend
  MUSIC_SAMPLES_ENV=prod alembic upgrade head
)
```

## 7. Test the backend

From the project root:

```bash
(
  cd backend
  pytest
)
```

Do not continue if the backend tests fail.

## 8. Install the frontend

From the project root:

```bash
npm --prefix frontend ci
```

Using `npm ci` ensures the versions recorded in `package-lock.json` are installed.

## 9. Test the frontend

From the project root:

```bash
npm --prefix frontend test -- --run
```

## 10. Build the PWA

From the project root:

```bash
npm --prefix frontend run build
```

The compiled PWA will be created in:

```text
frontend/dist/
```

Use this production build for testing the service worker, offline operation and audio caching.

## 11. Run the backend

From the project root:

```bash
source .venv/bin/activate
cd backend
MUSIC_SAMPLES_ENV=prod uvicorn app.web:app --host 127.0.0.1 --port 8001
```

Leave this terminal running.

## 12. Run the compiled frontend

Open a second terminal and go to the `frontend` directory inside the project:

```bash
cd frontend
npm run preview -- --host 0.0.0.0
```

Vite will display both a local and network address. The network address will normally look similar to:

```text
http://192.168.1.50:4173/
```

## 13. Test from another device

Make sure the phone and server are connected to the same network.

If necessary, find the Mac's network address:

```bash
ipconfig getifaddr en0
```

Then open the Vite network address on the phone, for example:

```text
http://192.168.1.50:4173/
```

## 14. Final production setup

Vite Preview is suitable for initial testing, but should not be the permanent server.

The final configuration should serve the compiled `frontend/dist` PWA and proxy API requests to:

```text
FastAPI → 127.0.0.1:8001
```x§

The public-facing server should use HTTPS so that the PWA has a secure origin for reliable service-worker installation and offline operation.