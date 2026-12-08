# Technical context

- Backend: Python 3.14, FastAPI, Pydantic, SQLAlchemy, SQLite, Alembic; pytest tests in `backend/tests/`.
- Frontend: React and Vite, JavaScript/JSX, Vitest; tests colocated under `frontend/src/`.
- Browser storage: IndexedDB and service worker for PWA/offline library and audio use.
- Audio analysis: backend audio-analysis code and an isolated `tools/bpm-worker/` managed with `uv`.
- CI: `.github/workflows/test.yml` runs backend pytest/coverage, frontend tests and build.
- Dependency manifests: `backend/pyproject.toml`, `frontend/package.json`, `tools/bpm-worker/pyproject.toml`.
- Runtime config: `backend/config.example.toml` template; local test/dev/prod TOML files should be treated as environment-specific.
- Local development and deployment: `scripts/`, `backend/scripts/`, `installation.md`, `Caddyfile.example`.
- macOS hosts include Apple Silicon and Intel; Android PWA is a relevant client.

Confirm exact package versions from manifests before making version-specific changes.
