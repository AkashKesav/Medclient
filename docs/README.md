# Project Documentation (Rolling)

This folder contains **rolling, sequential documentation** for the Medical Chatbot project.

## Convention (important)

- Docs are updated **sequentially**.
- Do **not overwrite** existing historical entries/files.
- Add new numbered docs for major milestones (`03-...`, `04-...`, etc.).
- Append new dated entries to `DEVLOG.md` (append-only log).
- If a decision changes, add a new entry/doc that supersedes the old one; keep the old record for context.

## Index

| Seq | Document | Purpose |
|---|---|---|
| 00 | [`DEVLOG.md`](./DEVLOG.md) | Rolling chronological log (append-only) |
| 00b | [`CONVERSATION_LOG.md`](./CONVERSATION_LOG.md) | Rolling conversation/request log (append-only summary) |
| 01 | [`01-backend-boilerplate.md`](./01-backend-boilerplate.md) | Detailed record of initial backend boilerplate implementation |
| 02 | [`02-next-build-notes.md`](./02-next-build-notes.md) | Next implementation notes/priorities after boilerplate review |
| 03 | [`03-memory-alembic-scoring-update.md`](./03-memory-alembic-scoring-update.md) | Memory pipeline + dotenv loading + Alembic baseline + scoring hardening update |
| 04 | [`04-testing-and-validation.md`](./04-testing-and-validation.md) | Automated tests, observability, and runtime/e2e validation log |
| 05 | [`05-frontend-inspiration-analysis.md`](./05-frontend-inspiration-analysis.md) | Inspiration image analysis + frontend adaptation notes |
| 06 | [`06-frontend-mvp-build.md`](./06-frontend-mvp-build.md) | Frontend MVP build (login/dashboard/chat) + backend support |
| 07 | [`07-cleanup-and-ux-fixes.md`](./07-cleanup-and-ux-fixes.md) | Cleanup of placeholders/stubs + UI layout/animation fixes |

## Current System Snapshot (latest)

- Backend: FastAPI boilerplate in `backend/app`
- Auth: JWT (OAuth2 password flow)
- DB: Postgres (users/sessions/messages/diagnosis attempts)
- Case knowledge graph: Dgraph (seeded starter case)
- Memory: Qdrant retrieval hook (before LLM call) + writeback interface
- LLM: OpenRouter (OpenAI-compatible), mock fallback when key missing
- Scoring: dynamic rubric-based scoring per complete diagnosis attempt

See `01-backend-boilerplate.md` for full details.

## What changed recently (code + docs update)

- Implemented next-step memory pipeline (Qdrant + embeddings) in code:
  - Added `backend/app/services/embedding_service.py`
  - Updated memory/Qdrant wiring in `backend/app/db/qdrant.py`, `backend/app/services/memory_service.py`, `backend/app/services/chat_service.py`, `backend/app/services/scoring_service.py`
  - Added embedding/memory config in `backend/app/core/config.py` and `backend/.env.example`
- Added `.env` loading via `load_dotenv()` in `backend/app/core/config.py` (loads `backend/.env` and root `.env`; no secrets exposed)
- Added Alembic baseline scaffolding + initial migration (`backend/alembic/*`, `versions/0001_initial_schema.py`) and `AUTO_CREATE_TABLES` toggle
- Hardened scoring with Pydantic schema validation + one JSON-repair retry + safe fallback (`backend/app/services/scoring_service.py`)
- Added milestone doc [`03-memory-alembic-scoring-update.md`](./03-memory-alembic-scoring-update.md)
- Appended DEVLOG entries 003-004 and Conversation Log entries 002-003 (append-only)

