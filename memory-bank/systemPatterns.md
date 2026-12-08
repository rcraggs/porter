# System patterns

- `backend/app/server.py` starts the backend; `backend/app/web.py` provides FastAPI routes under `/api`.
- `backend/app/models.py` defines SQLAlchemy entities; `backend/migrations/versions/` holds Alembic schema history.
- `backend/app/config.py` requires explicit TOML configuration selection; database initialization occurs at import time.
- `backend/app/ingest.py` and `backend/app/workflow.py` manage audio ingest and persistence.
- `frontend/src/pages/` contains screens; `frontend/src/components/` contains reusable UI.
- `frontend/src/context/` holds shared React state; `frontend/src/data/` encapsulates API, IndexedDB, synchronization and repository access.
- `frontend/src/audio/` contains playback, preview, tempo, and normalization logic.
- `frontend/src/sw.js` and Vite PWA configuration support offline operation.
- `tools/bpm-worker/` is a separate Python worker with its own dependencies.
- Production routing serves `frontend/dist/` with SPA fallback and proxies only `/api/*` to FastAPI.

Check current source before relying on these notes; snapshots may become stale.
