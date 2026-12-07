# 03 - Memory Pipeline + Alembic Baseline + Scoring Hardening

**Status:** Implemented (code/scaffolding complete; runtime validation pending)  
**Date:** 2026-12-06  
**Scope:** Next items after boilerplate review (from `02-next-build-notes.md`): memory pipeline wiring, Alembic baseline, scoring JSON hardening, and `.env` loading via `load_dotenv`.

---

## 1. What changed in this milestone

### 1.1 `.env` loading (requested)
- Added `load_dotenv()` in `backend/app/core/config.py`.
- Loads (if present):
  - `backend/.env`
  - project-root `.env`
- This supports running from `backend/` while still using the root `.env`.
- No secret values are printed/logged by the code.
- For local convenience, root `.env` was copied to `backend/.env` (both are gitignored).

### 1.2 Qdrant memory pipeline (real wiring)
Previously memory was interface-only. Now the end-to-end path is wired:

- **Embedding service added** (`backend/app/services/embedding_service.py`)
  - Providers:
    - `openrouter`: OpenAI-compatible `/embeddings` call (uses OpenRouter settings)
    - `mock`: deterministic local pseudo-vector (dev/testing, not semantic)
    - `disabled`: skip embeddings
  - Safe fallback: returns empty vector on missing key/error (chat/scoring continues)

- **Qdrant store upgraded** (`backend/app/db/qdrant.py`)
  - Real vector search with student filter (`student_id`)
  - Upsert with error handling
  - Compatibility handling for `query_points` / `search` client APIs

- **Memory service upgraded** (`backend/app/services/memory_service.py`)
  - `retrieve_student_memory()` now: embed query -> Qdrant vector search
  - `record_memory()` now: embed text -> Qdrant upsert with payload
  - `record_outcome_memory()` retained as compatibility wrapper

- **Chat flow wired** (`backend/app/services/chat_service.py`)
  - Retrieves top-k student memory before LLM generation (`MEMORY_TOP_K`)
  - Writes per-turn memory summary after assistant response (best-effort)

- **Scoring flow wired** (`backend/app/services/scoring_service.py`)
  - Retrieves top-k student memory before evaluation
  - Writes diagnosis-attempt outcome memory (score + metadata/tags)

### 1.3 Alembic baseline (migrations scaffolding)
- Added Alembic files:
  - `backend/alembic.ini`
  - `backend/alembic/env.py`
  - `backend/alembic/script.py.mako`
  - `backend/alembic/versions/0001_initial_schema.py`
- `alembic/env.py` loads DB URL from app settings (which now load `.env` via `load_dotenv()`).
- `alembic/env.py` imports `app.models` so metadata is available.
- Added `AUTO_CREATE_TABLES` config flag and gated startup `create_all()` in `app/main.py`.
  - Default remains `true` for dev convenience.
  - Set `AUTO_CREATE_TABLES=false` when using Alembic-managed schema.

### 1.4 Scoring hardening (JSON validation + repair)
- Added Pydantic schema validation for evaluator output (`EvaluatorResult`).
- Added one repair retry pass when JSON parsing fails (asks LLM to return strict JSON).
- On parse/validation failure, stores a safe fallback attempt payload (and keeps raw evaluator output snippet for debugging).
- Server-side weighted score formula remains enforced:
  - `total = diagnosis_score * diagnosis_weight + process_score * process_weight`

---

## 2. Config/env additions

Added to config / `.env.example`:
- `EMBEDDING_PROVIDER` (`openrouter` | `mock` | `disabled`)
- `OPENROUTER_EMBEDDING_MODEL`
- `EMBEDDING_DIMENSIONS`
- `EMBEDDING_TIMEOUT_SECONDS`
- `MEMORY_TOP_K`
- `AUTO_CREATE_TABLES`

Notes:
- `QDRANT_VECTOR_SIZE` should match embedding dimensions.
- For local dev without embedding calls, use `EMBEDDING_PROVIDER=mock` (deterministic, non-semantic vectors).

---

## 3. Verification performed

- `python -m compileall app` (from `backend/`) passed after memory pipeline changes.
- `python -m compileall app` (from `backend/`) passed after Alembic/scoring/config changes.

## 4. Runtime validation still needed (environment dependent)

- Install deps in active environment (`pip install -r requirements.txt`).
- Run Postgres/Qdrant/Dgraph (`docker compose up -d`).
- Run Alembic migration against DB:
  - `cd backend`
  - `alembic -c alembic.ini upgrade head`
- Start API and smoke test:
  - register/login
  - create session
  - send messages
  - submit diagnosis
  - confirm memory points are written/retrieved in Qdrant

## 5. Known limitations / next follow-ups

- Embedding semantic quality depends on configured provider/model and valid key.
- Memory write/read is best-effort by design (failures do not break chat).
- Alembic CLI execution was not fully runtime-validated in this environment (scaffolding + revision file created).
- Scoring still depends on LLM quality; schema validation/retry improves robustness but not clinical correctness.
- Dgraph still uses a single seeded case (next: multi-case schema/seed expansion).
- No automated tests yet.

## 6. Files changed/added in this milestone

### Added
- `backend/app/services/embedding_service.py`
- `backend/alembic.ini`
- `backend/alembic/env.py`
- `backend/alembic/script.py.mako`
- `backend/alembic/versions/0001_initial_schema.py`
- `docs/03-memory-alembic-scoring-update.md`

### Updated
- `backend/app/core/config.py`
- `backend/app/db/qdrant.py`
- `backend/app/services/memory_service.py`
- `backend/app/services/chat_service.py`
- `backend/app/services/scoring_service.py`
- `backend/app/main.py`
- `backend/.env.example`
- `backend/requirements.txt` (note)
- `docs/README.md` (index/recent changes)
- `docs/DEVLOG.md` (append-only entries)
- `docs/CONVERSATION_LOG.md` (append-only entries)
