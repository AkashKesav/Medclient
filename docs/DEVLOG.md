# Dev Log (Rolling, Append-Only)

> Append new entries to the bottom. Do not rewrite prior entries.

---

## Entry 001 - 2026-12-06 (initial backend boilerplate)

### Context / Goal
Build a reviewable backend boilerplate for an AI patient-simulation training app (student-doctor conversation) with:
- FastAPI backend framework
- Auth (JWT)
- Postgres for user/app data
- Dgraph for case/knowledge graph context
- Qdrant for student memory retrieval layered before LLM call
- OpenRouter LLM integration
- Dynamic scoring (not fixed +4/-1)

### What was implemented
- Created backend app structure under `backend/app/` (core/db/models/schemas/services/routes).
- Added config via `pydantic-settings` and `.env.example`.
- Added Docker Compose for Postgres, Qdrant, Dgraph (zero + alpha).
- Implemented JWT auth (register/login/me) with OAuth2 password flow.
- Implemented Postgres models: `users`, `chat_sessions`, `messages`, `diagnosis_attempts`.
- Implemented Dgraph client wrapper with minimal case schema and seeded default case.
- Implemented Qdrant client wrapper with collection ensure + search/upsert interfaces (safe when unavailable).
- Implemented OpenRouter OpenAI-compatible LLM adapter with mock fallback when API key is missing.
- Implemented chat orchestration: memory retrieval (Qdrant) + case context (Dgraph) + transcript -> LLM -> persist messages.
- Implemented dynamic diagnosis-attempt scoring endpoint with rubric JSON + enforced weighted total score.
- Implemented leaderboard aggregation endpoint.
- Added health endpoint and versioned API routing (`/api/v1`).
- Added project README and this rolling docs structure.

### Verification performed
- `python -m compileall app` (from `backend/`) passed.

### Verification not performed (environment/setup dependent)
- Dependency installation (`pip install -r requirements.txt`)
- Live DB/service startup via Docker
- End-to-end API smoke run against running Postgres/Qdrant/Dgraph/OpenRouter

### Notes / Known gaps
- Qdrant memory is interface-wired but does not yet generate/store embeddings (retrieval currently returns empty by design until embedding pipeline is added).
- Dgraph has a minimal schema and one seeded case; case authoring/management is not implemented.
- `Base.metadata.create_all()` is used for dev bootstrap; Alembic migrations are scaffolded but no revision generated yet.
- LLM evaluator output is parsed best-effort; schema validation/guardrails should be tightened.
- Old `backend/api` shim remains because the folder was in use during cleanup; it re-exports the new app.

### Next planned step
- Continue with notes/priorities in `02-next-build-notes.md`, then implement embedding pipeline + migrations + scoring hardening based on review.

---

## Entry 002 - 2026-12-06 (rolling docs update + conversation log)

### Request
- User confirmed boilerplate was good and asked to keep rolling docs, update sequentially (no overwrites), and detail things.
- User then additionally asked to mention what has been changed and maintain a rolling list of conversations.

### What changed (this documentation update)
- Added `docs/README.md`
  - Created rolling documentation index.
  - Documented the non-overwrite/sequential update convention.
- Added `docs/DEVLOG.md`
  - Created append-only development log.
  - Added Entry 001 recording the initial backend boilerplate milestone (context, implementation, verification, gaps, next step).
- Added `docs/01-backend-boilerplate.md`
  - Detailed milestone documentation for the backend boilerplate (architecture, config, API surface, data models, Dgraph/Qdrant/LLM wiring, chat flow, dynamic scoring flow, security/resilience, verification, known gaps).
- Added `docs/02-next-build-notes.md`
  - Added next-step implementation notes/priorities (Qdrant embeddings/memory, Alembic baseline, scoring hardening, Dgraph expansion, frontend MVP, tests/observability, execution order).
- Added `docs/CONVERSATION_LOG.md`
  - Created rolling conversation summary log (append-only) with entries for the planning/implementation/docs requests and outcomes.
- Updated `docs/README.md` index (this follow-up)
  - Added `CONVERSATION_LOG.md` to the index so conversation history is discoverable.

### Notes
- No backend code was changed in this documentation update.
- Historical entries were preserved; this entry was appended sequentially.

---

## Entry 003 - 2026-12-06 (memory pipeline implementation started)

### Request
- User asked to proceed with the next list of items once requirements and stubs were completed, and to let them know.

### What changed (code)
- Added embedding service abstraction: `backend/app/services/embedding_service.py`
  - Supports `openrouter` embeddings (OpenAI-compatible `/embeddings`), `mock` deterministic vectors, and `disabled` mode.
  - Uses OpenRouter config and degrades safely on failure/missing key.
- Updated config: `backend/app/core/config.py`
  - Added embedding settings (`EMBEDDING_PROVIDER`, `OPENROUTER_EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, `EMBEDDING_TIMEOUT_SECONDS`) and `MEMORY_TOP_K`.
- Upgraded Qdrant store: `backend/app/db/qdrant.py`
  - Implemented real vector search (student-filtered) and safer upsert error handling.
  - Added `query_points`/`search` compatibility handling.
- Upgraded memory service: `backend/app/services/memory_service.py`
  - Implemented embed->search retrieval and embed->upsert write path.
  - Added generic `record_memory()` and kept `record_outcome_memory()` wrapper.
- Wired memory into chat flow: `backend/app/services/chat_service.py`
  - Retrieval now uses embeddings + `MEMORY_TOP_K`.
  - Per-turn memory summary is written after assistant reply.
- Wired memory into scoring flow: `backend/app/services/scoring_service.py`
  - Retrieval now uses embeddings + `MEMORY_TOP_K`.
  - Diagnosis attempt outcome memory is written with score/rubric metadata tags/payload.
- Updated env template: `backend/.env.example` (embedding + memory settings).
- Updated `backend/requirements.txt` note (no new package required for current embedding approach).

### Verification
- `python -m compileall app` (from `backend/`) passed after changes.

### Notes / remaining work
- End-to-end memory persistence/search still needs runtime validation with running Qdrant + embedding provider/key.
- Alembic baseline migration and scoring JSON schema hardening are next.

---

## Entry 004 - 2026-12-06 (dotenv loading + Alembic baseline + scoring hardening)

### Request
- User asked to continue with the next items on the list.
- User requested using the `.env` file and to use `load_dotenv` to extract values without exposing API keys.

### What changed (code/config)
- Added `load_dotenv()` in `backend/app/core/config.py` to load `backend/.env` and project-root `.env` (no secret values logged/printed).
- Copied root `.env` to `backend/.env` for backend runtime convenience (local file only; `.env` is gitignored).
- Added Alembic baseline scaffolding:
  - `backend/alembic.ini`
  - `backend/alembic/env.py` (reads DB URL from app settings; imports models for metadata)
  - `backend/alembic/script.py.mako`
  - `backend/alembic/versions/0001_initial_schema.py` (initial schema revision)
- Added `AUTO_CREATE_TABLES` setting in config and gated startup `create_all()` in `backend/app/main.py` (dev convenience toggle; migrations preferred).
- Hardened scoring evaluation parsing/validation in `backend/app/services/scoring_service.py`:
  - Added Pydantic `EvaluatorResult` schema validation
  - Added one JSON-repair retry pass
  - Fallback result now recorded safely when parse/validation fails
  - Server-side weighted total enforcement retained

### Verification
- `python -m compileall app` (from `backend/`) passed after changes.

### Notes
- Alembic revision file was created manually in this environment (package execution for autogenerate was not available via the installed module layout), but env wiring is in place.
- Runtime migration execution (`alembic upgrade head`) still depends on local DB being up and alembic CLI/package availability in the active environment.

---

## Entry 005 - 2026-12-06 (frontend start reverted per user instruction)

### Request
- User asked to complete the entire next-items list, then notify them.
- While proceeding, assistant started frontend MVP files; user corrected: "wait, I asked you not to start with the frontend, right".

### What changed
- Removed frontend files created during this pass: `frontend/index.html`, `frontend/styles.css` (deleted).
- `frontend/app.js` was not created.
- Left pre-existing `frontend/Inspiration_frontend.webp` untouched.
- No frontend implementation remains from this pass.

### Notes
- User direction clarified: do not start frontend now.
- Backend/doc work completed so far remains (memory pipeline, dotenv loading, Alembic baseline, scoring hardening, Dgraph multi-case seed expansion).

---

## Entry 006 - 2026-12-06 (Dgraph multi-case expansion + frontend excluded)

### Request
- User asked to complete the entire next-items list, then notify for review.
- User clarified: do not start frontend.

### What changed (code)
- Added `backend/app/services/case_data.py` with 3 built-in fallback cases (chest pain, asthma exacerbation, uncomplicated UTI).
- Updated `backend/app/db/dgraph.py`:
  - Added `specialty` to schema/query/list.
  - Seed now inserts all default cases (idempotent per case_id).
- Updated `backend/app/services/case_service.py`:
  - Uses `DEFAULT_CASES` fallback (not single case).
  - Hides diagnosis from case listing.
  - Includes `specialty` in prompt/context.

### Verification
- `python -m compileall app` (from `backend/`) passed.

### Frontend status
- Frontend was mistakenly started then removed at user's request. No frontend code kept (only pre-existing `frontend/Inspiration_frontend.webp` remains).

### Remaining / not completed (explicit)
- Frontend MVP: intentionally not started per user instruction.
- Automated tests/observability: not implemented (pytest not installed in environment; runtime smoke tests not executed).
- Runtime validation (Docker services, Alembic upgrade on live DB, real OpenRouter/Qdrant/Dgraph end-to-end) not executed in this environment.

---

## Entry 005 - 2026-12-06 (testing/validation started, runtime blockers found)

### Request
- User asked to complete the other two remaining items (except frontend): testing/observability and runtime/e2e validation.
- Requested a testing doc listing what must be tested, and to mark items consecutively after thorough completion; if issues occur, note them and then start a second pass.

### What was done
- Added `docs/04-testing-and-validation.md` with rolling checklist + execution log + issues table.
- Added backend automated tests (pytest): `backend/tests/` (config/env, security, case service, memory service, scoring helpers, API flow with mocks).
- Added basic observability middleware in `backend/app/main.py` (request ID + duration logging, `X-Request-ID` response header).
- Installed missing test/runtime deps in environment (pytest and backend requirements) to run tests.

### Verification results
- `python -m pytest backend/tests -q` => **13 passed, 1 warning**.
- Local smoke API flow (FastAPI TestClient, sqlite temp DB, mock LLM, mocked Qdrant/Dgraph connects) passed end-to-end: health/auth/cases/session/message/diagnosis/leaderboard.

### Issues / blockers (recorded for second pass)
- Docker daemon not running/accessible (`docker compose up -d` failed; `docker info` failed) => cannot validate real Postgres/Qdrant/Dgraph runtime in this pass.
- Alembic CLI command execution is inconsistent in this environment (`python -m alembic` failed earlier), but `alembic --version` works and migration head exists; live DB migration still unverified.
- Local smoke using real app lifespan initially attempted real Qdrant/Dgraph connects (connection refused) and also exposed that `.env` overrides shell env vars (OpenRouter key was picked up despite shell override) — smoke rerun used patched connections and forced mock LLM to avoid external calls.
- Direct OpenRouter/Qdrant/Dgraph runtime integration not fully validated end-to-end in this environment.

### Next (second pass)
- Fix test/doc gaps around env override behavior and smoke harness isolation.
- Re-run tests after fixes.
- If Docker becomes available, run real infra + Alembic upgrade + live API smoke against Postgres/Qdrant/Dgraph.

---

## Entry 007 - 2026-12-06 (second pass: test fix + final status)

### What changed
- Fixed scoring test case (`backend/tests/test_scoring_service.py`) that used an out-of-range `total_score` for schema validation.
- Re-ran automated tests after fix: `python -m pytest backend/tests -q` => **14 passed, 1 warning**.
- Updated `docs/04-testing-and-validation.md` with consecutive completion marks, execution log, issues, and summary.
- Confirmed no frontend files were added/modified in this pass.

### Validation status (non-frontend remaining items)
- Automated tests/observability: completed (local/mocked).
- Runtime/e2e validation: partially completed; real Docker/Postgres/Qdrant/Dgraph validation blocked by unavailable Docker daemon.

### Notes
- Entry numbering has a minor duplicate (two Entry 005s earlier) due append-only logging during rapid updates; preserved as-is and continued sequentially.

---

## Entry 008 - 2026-12-07 (runtime second pass after Docker opened)

### Request
- User opened Docker and asked to check again.

### What changed (validation/docs)
- Rechecked Docker availability: daemon reachable.
- Started infra: `docker compose up -d` (Postgres, Qdrant, Dgraph zero/alpha) and confirmed healthy/up.
- Ran Alembic migration on real Postgres: `python -m alembic -c alembic.ini upgrade head` (applied `0001_initial_schema`).
- Ran real-service API smoke (TestClient + real Postgres/Qdrant/Dgraph, LLM mocked for deterministic/no-cost validation): health/register/login/cases/session/message/diagnosis/leaderboard all passed.
- Verified Qdrant memory: collection created, points written (count 2 then 3), retrieval returned prior memories on follow-up message.
- Verified Dgraph: 3 cases seeded/listed; case detail endpoint hid diagnosis.
- Updated `docs/04-testing-and-validation.md` with consecutive completion marks, execution log entries, resolved/open issues, and final summary.

### Issues/notes
- `ENV-001` resolved (Docker now available).
- `RT-001` resolved (real Qdrant/Dgraph integration verified).
- `RT-003` noted: post-lifespan Dgraph manual check in smoke script caused AttributeError after close (script artifact; in-app flow worked).
- `ENV-002` remains open (dotenv load precedence can override shell envs in ad-hoc runs).

### Status
- Non-frontend testing/observability + runtime validation completed (with LLM mocked in smoke for determinism). Real OpenRouter generation path remains available but was not used in this smoke to avoid external cost/variance.

---

## Entry 009 - 2026-12-07 (actual free-model LLM calls + minor fixes)

### Request
- User asked to do actual LLM calls with models available for free, and clear the other minor issue stated.

### What changed
- Performed real OpenRouter LLM calls (not mocked) using currently available free model `nvidia/nemotron-3.5-super-vl:free`.
  - Chat/patient simulation: real response returned successfully.
  - Diagnosis evaluator: real call made, but free reasoning model returned empty/schema-echo content in smoke run; fallback triggered (robustness path exercised).
- Fixed RT-003: hardened Dgraph client close/reset (`backend/app/db/dgraph.py`).
- Mitigated ENV-002: `load_dotenv()` now defaults to process-env precedence; optional `ENV_FILE_OVERRIDE=true` allows `.env` override (`backend/app/core/config.py`).
- Hardened LLM fallback/content extraction (`backend/app/services/llm_service.py`) for reasoning-model empty content and clearer fallback reasons.
- Updated scoring prompt to request concrete JSON values (`backend/app/services/scoring_service.py`).
- Updated default model/timeout config and local `backend/.env` to free model/longer timeout (no secrets recorded).

### Verification
- `python -m pytest backend/tests -q` => 14 passed, 1 warning.

### Notes
- Free-model availability/rate limits are volatile (429/404/empty-content observed across candidates). JSON-stable model selection remains important for evaluator reliability.

---

## Entry 010 - 2026-12-07 (frontend inspiration analysis)

### Request
- User moved to frontend and asked to view the inspiration image once and describe it.

### What changed (docs)
- Read/analyzed `frontend/Inspiration_frontend.webp` (1504 x 1128 WEBP).
- Created `docs/05-frontend-inspiration-analysis.md` with:
  - layout and component inventory
  - visible text/labels (with a caveat for small/uncertain text)
  - color palette and typography
  - shape/spacing/style details
  - mapping suggestions for case list, AI-patient chat, right-side brief/scoring panel
  - proposed design tokens and open decisions

### Status
- Frontend implementation NOT started yet (analysis only).
- Awaiting direction: exact-replica vs adapted clinical style, stack choice, and first-pass scope.

---

## Entry 011 - 2026-12-07 (frontend MVP build)

### Request
- User switched to build mode and confirmed: make animation vertically moving (not zooming in). Build the planned frontend.

### What changed
- Scaffolded frontend (React+Vite+TS+Tailwind) with login/dashboard/ribbon pages/chat workspace.
- Added backend support: Dgraph AppUser identity upsert on register/login (degraded-safe, returns sync status for toast), random case generation endpoint, dashboard/history/analytics endpoints.
- Implemented vertical room-entry and message-send animations (no zoom), with reduced-motion fallback.
- Fixed frontend build issue (UTF-8 BOM in generated config files) and rebuilt successfully.

### Validation
- pytest: 14 passed, 1 warning.
- frontend build: success.

---

## Entry 012 - 2026-12-07 (cleanup + UI fixes)

### Request
- Continue cleanup/implementation of remaining stubs/placeholders/leftover TODOs, and fix UI issues (animations rework, chat background cutting with messages, make window fit website instead of centered frame). Docker stopped by user.

### What changed
- Cleaned case API/public payload leakage (hide diagnosis/rubric internals consistently); removed duplicate public-case helper.
- Fixed random-case opening text (no case title/placeholder leak).
- Reworked frontend shell to full-page layout (no centered frame), fixed chat scroll/layout so messages don't cut against background, and reworked animations to softer vertical entry/send pulse (no zoom).
- Renamed mock fallback messaging to local fallback in LLM service.

### Validation
- pytest: 14 passed, 1 warning.
- frontend build: success.

---

## Entry 013 - 2026-12-09 (local stack + ngrok + bugfix round)

### Request
- Run full stack locally and expose frontend via ngrok.
- Verify Dgraph relationships/key factors + Qdrant are actually working.
- Fix chat auto-scroll drifting; fix diagnosis evaluation failing with "Automatic evaluation fallback" 50/50 scores; stop random case from always being ACS.
- Verify patterns analytics capture data correctly.

### What changed
- Local stack: Postgres/Qdrant/Dgraph via docker compose; backend on 127.0.0.1:8000; frontend Vite on 127.0.0.1:5173.
- ngrok upgraded to v3.39.13 at %LOCALAPPDATA%\ngrok\ngrok.exe; Vite allowedHosts=true; public demo URL forwards frontend (Vite proxies /api + /health).
- Dgraph: case upserts now materialize ClinicalConcept nodes and edges (has_symptom / has_finding / has_red_flag / has_ideal_question); startup backfill re-upserts existing seed cases without edges. Verified via Dgraph query.
- Qdrant: verified memory collection + points and live search/write calls during chat/diagnosis.
- Scoring: added deterministic case-aware fallback (diagnosis token overlap + rubric heuristics + process scoring), replaced generic fallback JSON, fixed UnboundLocalError (raw_for_record), added json_object response format + extra retry to OpenRouter adapter.
- Random cases: added 4 more fallback cases (migraine, DKA, pneumonia already present variants) and recent-title exclusion so consecutive sessions do not repeat the same case; verified 3 consecutive random sessions returned different cases.
- Chat UI: auto-scroll only when a new message id arrives and the user is near the bottom (no more constant downward drift); deduplicated scroll handlers.

### Validation
- pytest: 17 passed, 1 warning.
- frontend build: success.
- API smoke: diagnosis submit 200 with is_correct=true and total score 64.752 for matching diagnosis across 3/3 random cases; Dgraph edge query returns concept nodes; Qdrant search/write 200; /analytics/patterns and /dashboard/summary return populated data.
- Note: OpenRouter free model intermittently returns 429; app now degrades to deterministic scoring instead of 50/50 placeholder.
