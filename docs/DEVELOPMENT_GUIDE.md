# Development Guide (`docs/DEVELOPMENT_GUIDE.md`)

This guide covers local setup, environment variables, fallback behaviors, testing, linting, and database migrations for RoadSight AI without Docker or Docker Compose.

---

## 1. Prerequisites

- **Node.js** 20+ and **npm** (verified on Node.js v24.22.0 / npm 11.19.1)
- **Python** 3.11+ and **`uv`** (`uv` provisions an isolated Python 3.12 virtualenv in `backend/.venv` so binary wheels like `psycopg[binary]` and `pydantic-core` install cleanly on Windows, macOS, and Linux)
- *(Optional)* **PostgreSQL** 15+ (with optional `postgis` and `vector` extensions) if running against PostgreSQL instead of the default local SQLite database

---

## 2. Backend Setup (`backend/`)

### Windows (PowerShell 5.1)
```powershell
cd d:\roadsight-ai\backend
Copy-Item .env.example .env
uv venv --python 3.12
uv sync
```

### macOS / Linux (POSIX)
```bash
cd backend
cp .env.example .env
uv venv --python 3.12
uv sync
```

### Optional Dependency Extras
- **RAG document parsers (`pypdf`, `python-docx`, `openpyxl`):**
  ```powershell
  uv sync --extra rag
  ```
- **S3 / MinIO / R2 storage (`boto3`):**
  ```powershell
  uv sync --extra s3
  ```

### Running the Backend Server
```powershell
cd d:\roadsight-ai\backend
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- API root: `http://127.0.0.1:8000/api/v1`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

---

## 3. Frontend Setup (`frontend/`)

### Windows (PowerShell) / POSIX
```powershell
cd d:\roadsight-ai\frontend
Copy-Item .env.example .env.local   # (use `cp .env.example .env.local` on POSIX)
npm install
npm run dev
```
*(Note: `frontend/package.json` includes `"overrides": { "react-is": "^19.0.0" }` so `recharts` resolves cleanly under React 19 without `--legacy-peer-deps`.)*

Open `http://localhost:3000`.

---

## 4. Environment Variables & Missing-Credential Fallbacks

### Backend (`backend/.env`)

| Variable | Default (`backend/.env.example`) | Missing / Unconfigured Behavior |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./storage/roadsight_dev.db` | With SQLite default: tables & reference material presets initialize automatically on startup. If explicitly set empty (`DATABASE_URL=`) or pointing to unreachable PostgreSQL: startup **does not crash**; `GET /api/v1/health/database` reports `unconfigured`/`unreachable`, and DB routes return `503 DATABASE_UNAVAILABLE`. |
| `STORAGE_BACKEND` | `local` | Defaults to `LocalDiskStorageBackend` at `LOCAL_STORAGE_PATH` (`./storage/uploads`). If set to `s3` without `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, or `boto3`, operations raise `503 StorageNotConfiguredError`. |
| `MAX_UPLOAD_SIZE_MB` | `50` | Bounds streaming upload reads (`1..2048` MB); oversized payloads abort with `413 PAYLOAD_TOO_LARGE`. |
| `GEMINI_API_KEY` | *(blank)* | Startup succeeds; `GET /api/v1/ai/status` reports `gemini.configured: false`; `POST /api/v1/chat` returns `503 AI_NOT_CONFIGURED` cleanly without fabricating replies. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Target model passed to `google-genai` SDK. |
| `GEMINI_EMBEDDING_MODEL` | `text-embedding-004` | Target model for `GeminiEmbeddingProvider`. |
| `GEMINI_RATE_LIMIT_RPM` | `30` | Sliding-window RPM cap (`1..6000`); exceeding returns `429 AI_RATE_LIMITED`. |
| `CORS_ORIGINS` | `["http://localhost:3000","http://127.0.0.1:3000"]` | Accepts JSON array or comma-separated origins. |
| `LOG_LEVEL` / `LOG_FORMAT` | `INFO` / `json` | Supports `json` or `text` formatting with `request_id` injection. |

### Frontend (`frontend/.env.local`)

| Variable | Default (`frontend/.env.example`) | Missing / Unconfigured Behavior |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Axios client normalizes connection failures to `BACKEND_UNREACHABLE` with inline retry states. |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | *(blank)* | When blank or placeholder (`pk_test_...` / `pk_live_...` absent), `AuthWrapper` mounts `PREVIEW_AUTH_STATE` (`Field Engineer (Preview)`) and omits `<ClerkProvider>` so no Clerk hooks fail. |
| `CLERK_SECRET_KEY` | *(blank)* | When either Clerk key is missing/placeholder, `src/middleware.ts` passes requests through (`NextResponse.next()`) so all routes and `npm run build` succeed without Clerk credentials. |
| `NEXT_PUBLIC_CLERK_SIGN_IN_URL` | `/sign-in` | Renders Clerk `<SignIn />` when configured, or setup guidance card when unconfigured. |
| `NEXT_PUBLIC_CLERK_SIGN_UP_URL` | `/sign-up` | Renders Clerk `<SignUp />` when configured, or setup guidance card when unconfigured. |
| `NEXT_PUBLIC_CLERK_AFTER_SIGN_IN_URL` | `/dashboard` | Post-authentication redirect target. |
| `NEXT_PUBLIC_CLERK_AFTER_SIGN_UP_URL` | `/dashboard` | Post-registration redirect target. |

---

## 5. Testing, Linting & Build Commands

### Backend (`d:\roadsight-ai\backend`)
```powershell
# Lint & style check (Ruff)
uv run ruff check app tests

# Run unit & API test suite (Pytest with isolated SQLite + temp storage)
uv run pytest -v
```

### Frontend (`d:\roadsight-ai\frontend`)
```powershell
# Strict TypeScript check
npx tsc --noEmit

# ESLint check
npm run lint

# Vitest unit tests (jsdom + React Testing Library)
npm test

# Production Next.js build (succeeds with zero Clerk/backend env vars)
npm run build
```

---

## 6. Database Migrations (Alembic)

Alembic runs synchronously (`backend/alembic/env.py`) and reads `DATABASE_URL` from environment / `backend/.env`.

### Running Against Local SQLite
```powershell
cd d:\roadsight-ai\backend
uv run alembic upgrade head
```

### Running Against PostgreSQL
1. Ensure PostgreSQL is running and create the database (e.g., `roadsight_ai`).
2. Set `DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/roadsight_ai` in `backend/.env`.
3. Run migrations:
   ```powershell
   cd d:\roadsight-ai\backend
   uv run alembic upgrade head
   ```
   `0001_initial_schema.py` checks `pg_available_extensions` and automatically enables `postgis` and `vector` columns/indexes only if those extensions are installed on the PostgreSQL server.
4. Optionally seed reference materials (`materials`, `material_prices`) immediately via:
   ```powershell
   uv run python -c "from app.db.init_db import init_db; print(init_db(create_tables=False))"
   ```
   (Or start FastAPI once—lifespan calls `init_db()` cleanly.)
