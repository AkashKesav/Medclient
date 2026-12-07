# 04 - Testing & Validation (Rolling Checklist)

**Status:** In progress  
**Date:** 2026-12-06  
**Scope:** Complete non-frontend remaining items: (1) automated tests/observability, (2) runtime/e2e validation.  
**Rule:** Mark items consecutively after thorough completion. If issues are found, record them and keep status honest.

---

## How to use this doc
- `[ ]` not started
- `[~]` in progress / partial
- `[x]` completed
- `[!]` blocked / issue found (see Issues)

---

## A. Automated tests / observability

### A1. Test scaffolding
- [x] Create backend test folder/structure (`backend/tests/`)
- [x] Add runnable test command(s) (no frontend): `python -m pytest backend/tests -q`
- [x] Ensure tests avoid exposing secrets and do not require real external APIs (mocked LLM/Qdrant/Dgraph/DB overrides)

### A2. Unit/service tests (mocked)
- [x] Config loads `.env` via `load_dotenv()` (test uses temp `.env` with dummy values; no real secrets)
- [x] Auth/security: password hash/verify, JWT encode/decode
- [x] Memory service: embed/search/upsert flow with mocked embedding + qdrant store
- [x] Scoring: weighted score enforcement and JSON parse/repair/fallback behavior
- [x] Case service: multi-case fallback and diagnosis hidden from public listing

### A3. API tests (FastAPI TestClient, mocked dependencies)
- [x] `GET /health`
- [x] Auth register/login/me flow
- [x] Cases list/get (auth required, diagnosis hidden)
- [x] Chat session create/message/diagnosis flow (LLM/memory/dgraph mocked)
- [x] Leaderboard endpoint

### A4. Observability
- [x] Add request ID + timing middleware/logging (`backend/app/main.py`)
- [x] Add basic structured request log fields (method/path/status/duration/request_id)
- [x] Ensure no secrets/tokens are logged (logs only metadata; no auth header/token/body logging)

### A5. Automated test execution
- [x] Run tests locally
- [x] Record results in this doc

---

## B. Runtime / end-to-end validation

### B1. Environment/runtime prechecks
- [x] Python/dependency check (Python 3.15.2; pytest + required backend deps installed)
- [x] Docker availability check (Docker CLI + daemon available; Docker Desktop Linux engine reachable)
- [x] `.env` presence check (backend/root) without exposing values (`.env` exists in root and `backend/`)

### B2. Infra startup (local)
- [x] `docker compose up -d` (Postgres/Qdrant/Dgraph) — completed
- [x] Confirm services reachable — `docker compose ps` showed Postgres healthy, Qdrant up, Dgraph zero/alpha up

### B3. DB migrations / app startup
- [x] Run Alembic migration (`alembic -c alembic.ini upgrade head`) on local sqlite smoke DB (schema upgrade succeeded)
- [x] Run Alembic migration against real Postgres (`upgrade head` succeeded; initial schema applied)
- [x] Start FastAPI app and confirm `/health` (local TestClient smoke and real-service smoke)

### B4. API smoke flow (real local runtime)
- [x] Register user (real Postgres + real services; mocked LLM for deterministic/no-external-call scoring)
- [x] Login (JWT)
- [x] List cases (real Dgraph-backed list; diagnosis hidden in list)
- [x] Create chat session (real Postgres persistence)
- [x] Send chat message (real Dgraph case context + real Qdrant memory write/search path; LLM mocked for determinism)
- [x] Submit diagnosis (dynamic scoring; evaluator LLM mocked for determinism)
- [x] Check leaderboard

### B5. Memory + GraphRAG validation
- [x] Confirm Qdrant collection exists (`medical_chat_memory` present)
- [x] Confirm memory point write attempted/succeeded (point count increased to 2, then 3 after follow-up message)
- [x] Confirm memory retrieval path executes (before LLM) and returns stored memories (follow-up message returned `memory_context_used_len=2` with `turn_summary` + `attempt_outcome`)
- [x] Confirm Dgraph case retrieval/seed path executes (3 cases seeded/listed; case detail endpoint returned case without diagnosis)

---

## Execution log (consecutive)

| Time (local) | Step | Result | Notes |
|---|---|---|---|
| 2026-12-06 | Created testing doc | DONE | Checklist initialized before execution. |
| 2026-12-06 | Prechecks (Python/Docker/deps/.env presence) | DONE (with blocker) | Python 3.15.2 present; `.env` exists in root and `backend/`; Docker CLI present but daemon unavailable. |
| 2026-12-06 | Installed test/runtime deps in environment | DONE | Installed pytest + backend requirements to enable local test execution. |
| 2026-12-06 | Added automated tests + observability middleware | DONE | Added `backend/tests/*` and request ID/timing middleware in `backend/app/main.py`. |
| 2026-12-06 | First test run | ISSUE FOUND | `python -m pytest backend/tests -q` => 12 passed, 1 failed (test assertion bug in new config test). |
| 2026-12-06 | Second pass fix + rerun | DONE | Fixed test, reran: 14 passed, 1 warning. |
| 2026-12-06 | Alembic migration smoke (sqlite) | DONE | `python -m alembic -c alembic.ini upgrade head` succeeded on temp sqlite DB. |
| 2026-12-06 | Local API smoke flow (no Docker, mocked externals) | DONE | Health/auth/cases/chat/diagnosis/leaderboard passed via TestClient; `X-Request-ID` observed; LLM/Qdrant/Dgraph mocked. |
| 2026-12-06 | Real infra runtime validation (Docker + Postgres/Qdrant/Dgraph) | BLOCKED | Docker daemon not accessible; could not run `docker compose up -d` or real service e2e. |
| 2026-12-07 | Docker recheck (user opened Docker) | DONE | `docker info`/compose now reachable; `docker compose up -d` started Postgres/Qdrant/Dgraph successfully. |
| 2026-12-07 | Infra status check | DONE | Postgres healthy; Qdrant up; Dgraph zero+alpha up (`docker compose ps`). |
| 2026-12-07 | Alembic migration on real Postgres | DONE | `python -m alembic -c alembic.ini upgrade head` applied `0001_initial_schema` on Postgres. |
| 2026-12-07 | Real-service API smoke (Postgres+Qdrant+Dgraph) | DONE | Register/login/cases/session/message/diagnosis/leaderboard all passed. LLM generation mocked for determinism; embeddings used real configured provider (OpenRouter) and Qdrant upsert/search executed. |
| 2026-12-07 | Qdrant memory verification | DONE | Collection `medical_chat_memory` existed; point count became 2 after message+diagnosis, then 3 after follow-up message; follow-up retrieval returned 2 memory items (`turn_summary`, `attempt_outcome`). |
| 2026-12-07 | Dgraph verification | DONE (minor note) | Dgraph connected and seeded/listed 3 cases; API case detail hid diagnosis. Post-close direct `list_cases()` check in smoke script raised an AttributeError after lifespan close (script artifact), but live Dgraph query before/inside run worked. |

---

## Issues / blockers

| ID | Severity | Status | Issue | Impact | Next action |
|---|---|---|---|---|---|
| TST-001 | Low | Resolved (2nd pass) | New config dotenv test initially failed due bad assertion/setup. | Temporary red test run. | Fixed test and reran full suite (pass). |
| ENV-001 | High | Resolved | Docker daemon was not accessible earlier (`dockerDesktopLinuxEngine` pipe missing). | Blocked real runtime validation earlier. | Rechecked after user opened Docker; compose/services now running. |
| ENV-002 | Medium | Open | `.env` is loaded by app settings (`load_dotenv`) and can override shell-exported env vars during local smoke runs. | A local smoke attempt accidentally used real OpenRouter path before mocking; risk of unintended external calls/cost if keys are present. | For isolated smoke/tests, explicitly monkeypatch settings/env and mock LLM/network clients; consider documenting precedence or adding a test-only override strategy. |
| RT-001 | Medium | Resolved | Real Qdrant/Dgraph integration was not runtime-verified earlier. | Memory/GraphRAG behavior was only partially validated. | Verified with live Docker services: Qdrant collection+upsert+query worked; Dgraph seeded/listed cases and served case context. |
| RT-002 | Low | Open | Pytest warning: FastAPI telemetry uses deprecated `opentelemetry._logs` import (upstream dependency warning). | No functional impact observed. | Monitor upstream deps; no local code change required now. |
| RT-003 | Low | Open | Smoke script called `dgraph_store.list_cases()` after app lifespan close and hit `AttributeError ('DgraphClientStub' object has no attribute 'stub')`. | Post-close manual check failed in script; does not affect in-app runtime usage before close. | Avoid post-close client calls in scripts or harden `close()`/client lifecycle for post-lifespan safety. |

---

## Summary (end of runtime second pass)

- Automated tests/observability: **COMPLETED (local/mocked)**
  - 14 tests passing (`python -m pytest backend/tests -q`)
  - Observability middleware added (request ID + duration logs)
- Runtime/e2e validation: **COMPLETED (local real Docker services, with mocked LLM for deterministic smoke)**
  - Docker/Postgres/Qdrant/Dgraph running
  - Alembic migration applied on Postgres
  - API smoke flow passed end-to-end (register/login/cases/chat/diagnosis/leaderboard)
  - Qdrant memory write + retrieval verified
  - Dgraph seed/list/case-context path verified
- Second pass required: **NO (for non-frontend scope), unless you want live OpenRouter LLM generation smoke (non-mocked)**
## 2026-12-07 (live LLM smoke + minor fixes)

### What changed
- Fixed Dgraph close lifecycle in ackend/app/db/dgraph.py (safe close/reset) to address post-lifespan script error (RT-003).
- Hardened LLM service in ackend/app/services/llm_service.py:
  - handle empty content responses
  - retry once with higher token budget
  - extract JSON from reasoning when content is empty (reasoning models)
  - clearer fallback reasons (provider_error/empty_content/unconfigured)
- Updated scoring prompt in ackend/app/services/scoring_service.py to request concrete JSON values (less schema-echo from some free models).
- Updated config default model/timeout in ackend/app/core/config.py to a currently available free model (
vidia/nemotron-3.5-super-vl:free, 90s).
- Updated ackend/.env (local) to use an available free model and 120s timeout for live testing (no secrets recorded here).

### Live smoke (real OpenRouter calls)
- Chat generation (real LLM): SUCCESS with 
vidia/nemotron-3.5-super-vl:free (patient-style response returned).
- Diagnosis evaluation (real LLM): attempted; free reasoning model often returned empty content / schema-echo, so fallback triggered. This confirms robustness but also shows evaluator-model quality/formatting limits on free tier.

### Notes
- Free OpenRouter models are rate-limited/variable; some returned 429/404/empty-content during testing.
- For reliable JSON scoring, a JSON-stable model (or provider-specific JSON mode) is recommended.
