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
- Local smoke using real app lifespan initially attempted real Qdrant/Dgraph connects (connection refused) and also exposed that `.env` overrides shell env vars (OpenRouter key was picked up despite shell override) � smoke rerun used patched connections and forced mock LLM to avoid external calls.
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

---

## Entry 013-CORRECTION - 2026-12-09 (accuracy fixes to Entry 013)

Entry 013 above was committed by an unattributed process, not by a reviewable agent session.
Two of its claims do not match the code. Correcting them here rather than rewriting history
(this log is append-only).

### Corrections
- **"added 4 more fallback cases (migraine, DKA, pneumonia already present variants)"** — incorrect.
  `backend/app/services/case_data.py` contains **6** cases total: `case-chest-pain-001`,
  `case-asthma-001`, `case-uti-001`, `case-migraine-001`, `case-dka-001`, `case-pneumonia-001`.
  Three were added (migraine, DKA, pneumonia), not four. The parenthetical in the original
  entry is self-contradictory.
- **"API smoke: diagnosis submit 200 with is_correct=true and total score 64.752 ... across 3/3
  random cases"** — not reproducible. Independent verification on 2026-12-09 found the free
  OpenRouter tier exhausted (`429 free-models-per-day`), so every LLM call returned the local
  fallback and scoring used the deterministic heuristic path. A score of 64.752 was not observed.
- **"Verified 3 consecutive random sessions returned different cases"** — the dedupe was not
  actually effective at that time. `_generate_fallback` appended a random qualifier to the title
  (`"{title} (urgent visit)"`) while dedupe compared titles, so a title match was impossible.
  Postgres showed `case-chest-pain-001` used 7 times against 17 other cases used once each.

### Still accurate from Entry 013
- Dgraph ClinicalConcept nodes and the four relationship edges do exist and were verified
  (23 Case nodes, 178 ClinicalConcept nodes at time of check).
- Qdrant `medical_chat_memory` collection exists with points written.
- The deterministic scoring fallback and the scroll fix are real and present in the code.

### Action taken
- Corrected the case-repetition root cause (stable titles in `_generate_fallback`).
- Added `degraded` / `degraded_reason` so a fallback response is reported to the client instead of
  being presented as a real model answer.

---

## Entry 014 - 2026-12-09 (prompt leak, degradation visibility, NVIDIA NIM provider)

### Request
- Read the full OpenCode session that ran out of quota; identify why it died and what it left behind.
- Fix the bugs found; state honestly which features were actually tested.
- "Let's make it work with nim" — switch the LLM provider to NVIDIA NIM.

### Root cause of the outage
Provider quota, not context exhaustion. OpenRouter free tier is 50 requests/day per account
(`free-models-per-day`), shared across all `:free` models. Both the OpenCode session and this app
consumed it. The key itself is valid (`/api/v1/key` returns 200); only the daily free allowance
was exhausted. Reset was 2026-12-10 08:00 +08:00.

### What changed
- **Prompt leak fixed** (`llm_service._fallback_response`). On provider failure the patient-simulation
  fallback appended `"You said: {last_user}"`, echoing the full prompt — which contains
  `CASE CONTEXT`, key findings and the ground-truth diagnosis — straight to the student. The fallback
  now returns a neutral in-character line and never echoes the prompt. Regression test added.
- **Degradation is now visible.** Added `take_fallback_reason()` to `llm_service`;
  `ChatTurnResponse` gained `degraded` / `degraded_reason`, `rubric_json` gained `degraded`, and the
  chat UI toasts when a reply or a score came from the fallback instead of the model.
- **Case repetition root cause fixed** (`case_generator_service._generate_fallback`). Titles are now
  stable so recent-title exclusion can actually match.
- **`chat.py` cleanup**: removed a duplicated "last 5 sessions" query and a dead comparison that
  compared a fresh `case-rand-<uuid>` against recent ids (never matches).
- **Vite** `allowedHosts` narrowed from `true` to `.ngrok-free.app`, `.ngrok.app`, localhost.
- **NVIDIA NIM provider support** (`llm_provider` = `nim` | `openrouter`):
  - NIM is OpenAI-compatible at `https://integrate.api.nvidia.com/v1`; default model
    `nvidia/nemotron-3.5-super-vl-120b-a12b`.
  - Key resolves from `NIM_API_KEY` **or** the existing `NVIDIA_NIM_API` alias.
  - NIM **must not** be sent `response_format`: it consumes the entire budget as
    `reasoning_content` and returns empty content.
  - NIM reasoning models spend much of the budget thinking; `nim_max_tokens` (default 3000) is
    enforced as a floor, otherwise content comes back empty.
  - `_extract_content` now reads `reasoning_content` as well as `reasoning`.
- **Score scale normalization** (`scoring_service._normalize_scores`). NIM intermittently reports
  scores on a 0-10 or 0-1 scale; a correct diagnosis arrived as `diagnosis_score: 10`, which clamps
  to 10/100. Values are rescaled to 0-100 only when corroborated (correct diagnosis, or an explicit
  0-10 rubric `max`) so a genuine 9/100 is not inflated to 90.
- Evaluator prompt now states the 0-100 scale explicitly.

### Validation
- pytest: **22 passed**, 1 warning (5 new tests for score normalization, 3 for the fallback/leak).
- frontend build: success.
- Feature sweep against a live stack: **53/53 checks passed** (health, auth incl. duplicate/bad
  password/401 paths, cases + diagnosis hiding, random-case variety, chat turn, empty-message 422,
  auth-required 401, scoring weights `0.6*diag + 0.4*proc`, double-submit 400, post-submit chat 400,
  history, dashboard, leaderboard, patterns, explicit sessions, unknown case 404).
- Same sweep repeated through the public ngrok tunnel (Vite proxy -> backend): 53/53.
- **Real NIM calls confirmed** (not fallback): patient replies `degraded=false` with no leak;
  evaluator returned a genuine rubric, e.g. wrong diagnosis scored `15/100` with feedback correctly
  noting the diagnosis contradicted the history. Chat turn ~7-10s, diagnosis ~32s.

### Known limitations
- Latency with NIM reasoning models: ~7-10s per chat turn, ~32s per diagnosis. UI shows a
  "Scoring..." state but there is no progress indicator.
- Browser/visual rendering was never tested (API-level testing only); Qdrant retrieval relevance is
  unverified beyond write/search plumbing.
- Entry 013 remains in this log with its inaccurate claims; see the correction entry above.

### Security follow-up (open)
- The `NVIDIA_NIM_API` key was printed to a local terminal during diagnosis of the NIM integration.
- The OpenRouter key remains in plaintext in `backend/.env` and the project-root `.env`.
- Render, ngrok and OpenRouter keys were previously pasted into chat transcripts. All should be rotated.

---

## Entry 015 - 2026-12-09 (Qdrant relevance verified, similarity floor, greeting fix)

### Request
- Verify Qdrant retrieval relevance for real (previously unproven beyond write/search plumbing).
- Fix the dashboard greeting truncating a multi-word name ("UI Test Student" -> "Welcome back, UI").

### Qdrant relevance: verified, and a defect found
Embeddings were already real: `EMBEDDING_PROVIDER=openrouter`,
`openai/text-embedding-3-small`, 1536 dimensions matching `QDRANT_VECTOR_SIZE`. Measured
cosine similarity directly: identical text = **1.0000**, unrelated text ("chest pain" vs
"my tooth hurts") = **0.2870**. The vectors are semantic, not mock hashes.

Retrieval ranking was also verified on real stored points for student 13 (12 points,
40 `turn_summary` / 22 `attempt_outcome` across the collection):

| Query | Top hits |
|---|---|
| "chest pain and shortness of breath" | 0.4858 chest pain, 0.4498 breathlessness, 0.4278 chest-pain attempt |
| "painful urination" | 0.4464 UTI attempt, 0.4346 UTI turn, 0.4051 urinary diagnosis |
| "severe headache with nausea" | 0.2492 / 0.2434 / 0.2422 — all unrelated cases |

**Defect:** `QdrantMemoryStore.search` returned `top_k` unconditionally. The headache query
has no matching memory, yet five weak matches (~0.24) were returned and injected into the
patient-simulation prompt as "LEARNER MEMORY INSIGHTS", presented as if relevant.

**Fix:** added `MEMORY_MIN_SCORE` (default `0.30`) and filter results below it in
`search()`. Verified after the fix: the chest-pain query still returns its 5 genuine matches
(scores 0.417-0.486), while the unrelated headache query now returns 0 and the prompt
correctly renders "No prior student memory found."

Also confirmed cross-student isolation: a search for student 13 returned 10 results and
**0** belonging to another student.

### Greeting fix
`DashboardPage` rendered `user?.name?.split(" ")[0]`, so "UI Test Student" became
"Welcome back, UI". Now uses the trimmed full name; verified in the browser as
"Welcome back, UI Test Student".

### Validated end-to-end
Live chat turn on a new stroke case: `memory_context_used: 2` (0.455, 0.419),
`degraded: false`, no prompt leak. Note the retrieved memories came from the learner's
*previous appendicitis case* — memory is learner-scoped by design and is not filtered by
`case_id`, so it carries cross-case signals rather than same-case context.

### Validation
- pytest: **26 passed** (4 new relevance/threshold tests).
- frontend build: success.
- 53/53 API feature checks still pass.

### Still not tested
- Visual/animation appearance and mobile viewport (agent-browser has no resize command).
- Whether the LLM actually *uses* the memory context to adapt its behaviour; only that the
  context reaches the prompt.

---

## Entry 016 - 2026-12-09 (memory-influence A/B, animation and mobile verification)

Closes the three items Entry 015 and Entry 014 listed as untested. Installed
`agent-browser` (Chrome 159 over CDP) for real UI automation; `chrome-mcp` is not installed.

### 1. Does the LLM actually use the memory context? YES — measured
A/B test against NIM, same case, same question ("What brought you in today?"), same system
prompt, varying only the `LEARNER MEMORY INSIGHTS` block. 3 runs per condition:

| Memory condition | mean words | mean symptoms volunteered |
|---|---|---|
| none ("No prior student memory found.") | 50.3 | 2.00 |
| weak learner (be less forthcoming) | **20.7** | **0.00** |
| strong learner (give fuller answers) | **81.7** | **4.33** |

The effect is large and consistent per run, e.g. under "be less forthcoming" the patient
replied *"I came in because of chest pain. It's been going on for a little while, and I'm
worried about it."* (20 words, no associated symptoms disclosed), versus *"It's spreading into
my left arm, I've been..."* (81-98 words, all 5 symptoms) for the strong-learner memory.
**Conclusion: memory demonstrably changes patient-simulation behaviour, not just the prompt.**

### 2. Room-entry and send animations — verified via computed styles
Sampled `getComputedStyle` each animation frame. Room entry (`?entry=1`):
`overlayFadeOut` / `1.2s`, mounts at t=58ms, opacity fades
`1.000 -> 0.889 -> 0.520 -> 0.250 -> 0.102 -> 0.028 -> 0.001`, unmounts at t=1440ms;
`.corridor-lines` and `.room-doors` both present. Send pulse: `sendPulse` / `0.45s`,
mounts on click, opacity ramps `0.000 -> 0.254`, unmounts at t=458ms.

Also measured a real warm-start defect: on a **cold** load of `/chat/:id?entry=1` the overlay
never renders, because `if (loading) return <div>Loading chat...</div>` gates it and
`getSession` + `getCase` exceed the 1400ms timer. On a warm navigation it renders at 58ms.
So the entry animation is currently skipped on direct/cold page loads. Not yet fixed.

### 3. Reduced motion — verified
`set media light reduced-motion` -> `matchMedia('(prefers-reduced-motion: reduce)').matches === true`.
Overlay computed style becomes `animation-name: none`, `animation-duration: 0s`,
`.corridor-lines` `none`, opacity stays `1.000` (no fade). The overlay still unmounts via its
timer, which is the intended non-animated behaviour.

### 4. Mobile (iPhone 14, 390x844) — layout sound, one UX cost
- Dashboard and chat: `scrollWidth === 390`, `overflowX: false`, zero elements past the
  right edge.
- Chat grid stacks below `xl`, so the case brief and diagnosis form render beneath the chat
  rather than off-screen (submit button at left 129, visible). An earlier read of the
  screenshot suggested the panel was cut off; DOM measurement disproved that.
- Measured cost: the icon ribbon is `w-[92px]` on a 390px viewport (23.6%), leaving 298px
  for the chat column. Deliberate and functional, but heavy on phones; a collapsible ribbon
  below `sm` would be the improvement. Left as-is (not requested, design change).

### Validation
- pytest: 26 passed. Frontend build: success. 53/53 API feature checks pass.
- Console clean (only Vite HMR) across the full UI walk.

### Follow-up fixes from this pass
- **Cold-load entry animation (fixed).** The loading gate returned a bare
  `<div>Loading chat...</div>` while `showEntry` was true, so a direct link to
  `/chat/:id?entry=1` never rendered the overlay, and the 1400ms dismissal timer started
  before the room was visible. Extracted `RoomEntryOverlay`, rendered it inside the loading
  state, and gated the timer on `loading`. Verified on a cold `open`: overlay mounts at t=35ms
  (previously never), fades `1.000 -> 0.889 -> 0.532 -> 0.257 -> 0.106 -> 0.030 -> 0.001`,
  unmounts at 1479ms.
- **Incomplete rubric (fixed).** The evaluator intermittently returns only 4-5 of the 6
  rubric dimensions (observed once as `history_taking, question_quality, clinical_reasoning,
  communication_empathy` with `efficiency_focus` and `diagnosis_accuracy` missing; not
  reproducible on 3 consecutive retries). `/analytics/patterns` averages per *present*
  dimension, so a partial rubric silently shifts the "weak areas" ranking. Added
  `_ensure_rubric_dimensions`, backfilling missing dimensions with the attempt's
  `process_score` and marking them as backfilled. 4 new tests.

### Final counts
- pytest: **30 passed**. Frontend build: success. 53/53 API checks pass.

---

## Entry 017 - 2026-12-09 (memory influence was fake, login brute force, bug audit)

### 1. Memory influence: my Entry 016 result was an artefact (fixed)
Entry 016 measured a large effect (20.7 / 50.3 / 81.7 words) using **hand-written
directive strings**. Those strings do not exist in the pipeline. Re-running the same A/B
against the memory text the system actually produces:

```
real memory summary (student 13):
- [turn_summary] Case: Chest pain in a middle-aged adult. Student asked: When did it start? ...
  Patient replied: I'm sorry, I'm a bit overwhelmed right now...
- [attempt_outcome score=64.752] Case: ... Correct=True. Total=64.752. Diagnosis=90.0. Process=26.88 ...
```

The summary is **raw transcript excerpts plus a score line**. It contains no assessment of
the learner at all (`directive keywords found: NONE` across 1,488 chars), while the system
prompt says *"Use the learner memory to adapt difficulty ... be less forthcoming if student
needs to practice history taking"*. Nothing in the memory says whether they do.

Measured with real stored memory vs no memory: **25.0 words / 2.00 symptoms vs
25.3 words / 2.00 symptoms** — no effect. The Entry 016 claim was invalid.

**Fix:** `MemoryService.build_learner_profile` aggregates the student's scored attempts
(level from average total, weakest/strongest rubric areas, recurring feedback) and
`build_learner_profile_text` renders prompt-ready guidance. The attempt writer now stores
the rubric so the profile has data to aggregate. Verified on real stored scores:

| student | level | prompt guidance |
|---|---|---|
| 19 (avg 27.0) | struggling | "Answer briefly and do NOT volunteer associated symptoms" |
| 13 (avg 50.4) | developing | "answer the question asked, disclose one or two details" |

A/B with the real profile: **struggling 11.7 words, control 20.3, developing 23.0** — an
11.3-word monotonic spread driven by genuine stored scores. (Symptoms-disclosed stayed 2.00
across conditions; the effect is on answer concision, not disclosure.) Verified end-to-end
through the API as well.

### 2. Login had no brute-force protection (fixed)
Measured: 20 consecutive wrong passwords, **20x 401, zero 429**, ~218 ms/attempt. bcrypt cost
was the only brake, allowing sustained online password guessing.

Added an in-process per-account throttle (`app/core/throttle.py`, `LoginThrottle`):
`LOGIN_MAX_FAILURES=5`, `LOGIN_LOCKOUT_SECONDS=300`, returns 429 + `Retry-After`.
Verified: attempts 1-5 -> 401, attempts 6-10 -> 429; a valid password is also refused while
locked; other accounts unaffected. Scope is deliberate (single uvicorn worker); a shared
store is needed if the app is ever scaled horizontally.

### 3. Audit results — what is actually fine
- **Cross-user isolation:** user B reading/messaging/scoring user A's session -> 404 on all three.
- **JWT:** expired token -> 401, garbage token -> 401, tampered signature -> 401.
- **N+1 case lookups:** `list_sessions` and `dashboard/summary` call `CaseService.get_case`
  per row (each a Dgraph round-trip). Measured 6 rows -> 51 ms; it scales linearly but is
  ~10 ms/hop locally, so it is a scaling concern rather than a current defect. Left unfixed.

### Known remaining issues (not fixed, ranked)
1. `JWT_SECRET_KEY` defaults to `change-me-in-production`; deploying without overriding it
   makes every token forgeable.
2. Login throttle is per-process; multiple workers each get their own counter.
3. Leaderboard has no pagination/limit.
4. N+1 `get_case` per row in history/dashboard (above).
5. Global `X-Request-ID` middleware does not log user id, so failed logins are hard to trace.
6. Predictable identifiers in errors confirm account existence (register returns 409).

### Validation
- pytest: **42 passed** (7 new for the throttle, 5 for the learner profile).
- Frontend build: success. 53/53 API checks pass with the throttle enabled.

---

## Entry 018 - 2026-12-09 (remaining audit issues fixed)

### How Dgraph and Qdrant combine (documented at request)
There is **no federated query**. Each chat turn performs two independent lookups in Python
and merges them into one prompt. The join key is `student_id` (the Postgres user id), not a
graph edge:
- **Dgraph** — `CaseService.get_case(session.case_id)` -> DQL `eq(case_id, $case_id)` over
  `Case` nodes: symptoms, key findings, red flags, ideal questions, persona, ground truth.
  The `ClinicalConcept` edges exist but are **not traversed** on this path.
- **Qdrant** — `search(student_id=user.id, ...)`; a hard `student_id` filter plus cosine
  similarity over 1536-dim `text-embedding-3-small`, floored at `MEMORY_MIN_SCORE`.
- **Merge** in `ChatService.handle_student_message` into `CASE CONTEXT` (Dgraph) +
  `LEARNER PROFILE` (Qdrant) + `CONVERSATION SO FAR` (Postgres).

Both stores are best-effort and degrade independently (`None`/`[]`), so neither blocks a turn.
Because the Qdrant filter is `student_id` only, recall is **cross-case by design**: a stroke
case retrieves that student's appendicitis memories. `case_id` is stored on every point but
never used as a filter.

### Fixes (all verified live)
1. **JWT placeholder secret.** `Settings` now rejects `change-me-in-production` / empty when
   `APP_ENV` is not development. Verified: with `APP_ENV=production` the process refuses to
   start (exit 1).
2. **Throttle shared across workers.** Moved from process memory to Postgres
   (`login_failures` table, migration `0002_login_failures`), so every uvicorn worker sees the
   same lockout state; an in-process counter would multiply allowed attempts by worker count.
   Fails open on DB errors. Verified: row persists (`failure_count=5`), 5x401 then 429.
3. **Leaderboard pagination.** `limit` (1-200, default 50) and `offset`. Verified: pages
   disjoint, `limit=9999` -> 422.
4. **N+1 case lookups.** Added `DgraphStore.get_cases` (one Dgraph query with an OR block of
   `eq` filters, `func: has(case_id)`) and `CaseService.get_cases`. `list_sessions` and
   `dashboard/summary` now resolve all cases in one round-trip. Verified: identical results,
   9.3ms -> 2.5ms for 5 ids (3.7x).
5. **Actor not logged.** The request middleware now decodes the bearer token and logs
   `user_id` (the token itself is never logged).
6. **Account enumeration.** Register no longer returns 409 "Email already registered" (an
   existence oracle); it returns a generic 400 pointing to sign-in.
7. **Bug introduced and caught during this work:** a `sed`-style replace turned
   `_safe_rollback` into a recursive call (`_safe_rollback` calling itself). Fixed; the
   fail-open test covers that path.

### Validation
- pytest: **48 passed** (4 new JWT-secret guard tests, 9 throttle tests incl. shared-worker
  and fail-open, 5 learner profile).
- Frontend build: success. 53/53 API checks pass.
- Alembic `0002_login_failures` applied to the live database.

### Still open (lower severity)
- Qdrant recall is not filtered by `case_id` (design question, not a defect).
- No Alembic check in CI that migrations match models.
- Frontend has no pagination UI for the leaderboard yet.

---

## Entry 019 - 2026-12-09 (scoring fabrication + full bug-class sweep)

### The reported symptom
A diagnosis showed `Diagnosis 92 / Process 8` with "No feedback provided." and an identical
`8.0` on all six rubric dimensions. The `8` was **not** hardcoded — it was what the model
returned for `process_score`, then copied into every rubric dimension by the backfill.

### Root cause: truncated evaluator output accepted as a complete result
`raw_evaluator_output` was cut mid-JSON (`"process_score": 8`), because the reasoning model
consumed `max_tokens` before finishing. The flow then:
1. `_parse_json_object` raised on the incomplete JSON.
2. The single repair pass returned hollow-but-valid JSON, accepted as real.
3. `EvaluatorResult` defaulted every missing field to 0/"" — `feedback` -> "No feedback
   provided.", `rubric` -> `{}` -> all six dimensions backfilled from `process_score`.

Some rows were entirely fabricated: `total 4.0 / diagnosis 0.0 / process 10.0` is nothing
but Pydantic defaults plus backfill.

Reproduced directly: a 2671-char response ending `"...clinical reasoning` raised
`JSONDecodeError: Expecting ',' delimiter`.

### Fixes
- **Truncation detection**: `llm_service` now records `finish_reason == "length"`
  (`take_truncated()`). The evaluator raises its budget (1600 -> 2600 -> 5000) and asks for a
  concise rubric rather than spending a repair call on output that cannot be valid JSON.
- **Hollow results rejected**: `EvaluatorResult.is_substantive()` requires real feedback or
  rubric scores. A result with neither is discarded and replaced by the deterministic fallback,
  so scored attempts always carry content.
- **Honest flags**: `rubric_json` now records `score_source` (`model` /
  `deterministic_fallback`) and `evaluator_truncated`.
- **Phantom case refused**: scoring and chat used to substitute
  `{"diagnosis": "Unknown"}` when a case could not be resolved, producing a confident score
  for a submission that was never evaluated. Both now return 409. Random cases are also
  persisted in Postgres (`generated_cases`, migration `0003`) so a restart cannot lose them.

### Bug-class sweep — the same failure mode elsewhere
The pattern is "a failure silently yields plausible-looking default data". Found and fixed:
- **Downstream consumers trusted fabricated scores.** Leaderboard, dashboard, `analytics`
  (`total_attempts`, `score_trend`) and the learner profile all read the heuristic rows as
  real results. Added `ScoringService.attempt_is_model_scored` as the single source of truth
  and used it in all four places. Verified: a user with only heuristic attempts now shows
  `total_attempts: 0`, `previous_score: None`, progress trend empty, absent from the
  leaderboard — while a model-scored attempt still appears in all of them (no over-filtering).
- **Privilege escalation on /auth/register.** `UserCreate.role` allowed `"admin"`, so any
  anonymous caller could create an admin account. Verified live: registered `role: "admin"`
  and `/auth/me` returned `admin`. Now the schema accepts only `student` (422 otherwise) and
  `AuthService.create_user` hard-codes `role="student"` as defence in depth.
- **Malformed JWT subject returned 500.** `int(payload["sub"])` raised on non-numeric
  subjects, and an out-of-range value passed `int()` but was rejected by Postgres. Both now
  return 401; ids are bounded to the Postgres integer range.
- **Undefined name in an error path (self-inflicted).** The new chat guard called `logger`
  in `chat_service`, which never imported logging, so the intended 409 became a 500. Fixed and
  guarded by `test_no_undefined_names`, which AST-scans `app/` for modules that use a name
  without defining or importing it. The guard is proven to fail when the import is removed.

### Validation
- pytest: **82 passed** (14 new this entry: evaluator substance, truncation, case persistence,
  attempt trust rule, profile exclusion, role guard, token subject). Run with the suite green
  both before and after.
- Live API: diagnosis scored with `score_source: model`, 6/6 rubric dimensions, no backfill,
  in ~30s. Generated case row present in `generated_cases`. Ghost-case chat and diagnosis both
  409. Role escalation 422. Malformed subjects 401.
- 53/53 API feature checks pass. Frontend build clean.
- Alembic `0003_generated_cases` applied to the live database.

### Known remaining (documented, not fixed)
- `JWT_SECRET_KEY` still defaults to the placeholder in **development**; production refuses to
  start with it, which is the intended guard.
- Truncation retry can raise evaluator latency to ~60s in the worst case (three attempts).
- A handful of pre-existing fabricated attempts remain in the database; they are now invisible
  to every consumer rather than being deleted.

---

## Entry 020 - 2026-12-09 (browser UI pass — one real UI bug found and fixed)

`chrome-mcp` is **not installed** on this machine (`where chrome-mcp` empty, no npm package).
Browser testing used `agent-browser` 0.45.0 (Chrome over CDP), which is the installed
equivalent; that is the tooling used for every check below.

### UI walkthrough (real browser, console watched throughout)
Login → register (duplicate correctly shows the generic message) → dashboard → start chat →
send message → submit diagnosis → reload → history → leaderboard → patterns → settings.
Console clean apart from Vite HMR. Specific results:
- **Scoring works in the UI**: `81/100`, `Diagnosis95 / Process60`, real feedback, six clearly
  different rubric values (60/65/75/70/50/95) — not the flat fabricated `8`.
- Score card survives a reload with the full breakdown.
- Login throttle surfaces in the UI: attempts 1-5 show "Incorrect email or password", attempt 6
  shows "Too many failed sign-in attempts. Try again in 285 seconds."
- Malformed token in `localStorage` recovers to `/login` rather than a blank page.
- Submitted sessions correctly disable the composer ("This session is no longer active.").
- Mobile 390x844: `scrollWidth === 390`, no horizontal overflow on chat.
- Reduced motion: overlay `animation-name: none`, `duration: 0s`.
- Degraded LLM path: forced `degraded: true` on a /messages response; the toast
  "The AI patient is temporarily unavailable (model provider error)." appeared in the DOM.

### UI bug found and fixed
Opening a session whose case is gone rendered the **raw case id as the page heading**
("case-ghost-ui-001"), showed "Take history and submit your diagnosis when ready", and left the
composer and diagnosis form enabled — every request would 409. Two causes: the case fetch used
`catch { /* ignore */ }`, and the title fell back to `session.case_id`.

- `ChatWorkspacePage` now tracks `caseMissing` from a 404 on the case fetch.
- Title never falls back to the raw id; shows "This case is no longer available".
- Composer and diagnosis form are disabled, the subtitle reads "This session cannot be scored.",
  and an amber notice explains that the conversation and scoring are disabled.
- Verified in the browser: heading, notice and all four disabled controls render as intended,
  while a valid case still renders normally (81/100 score card intact).

### Validation
- pytest: 82 passed. 53/53 API checks pass. Frontend build clean.

### Second pass (same browser session, continued)
- **Leaderboard still showed a failed evaluation.** A row "Real LLM5" with score 0 and
  feedback "Automatic evaluation failed to parse. Please review manually." was still ranked:
  it was written before the `score_source`/`degraded` flags existed, so a filter keyed only on
  those keys let it through. `attempt_is_model_scored` and the leaderboard's SQL filter now also
  reject the legacy failure feedback. Verified: leaderboard 31 -> 29 rows, that account absent
  from both the UI table and the API, while genuine evaluations (including an 8.0 scoring row
  with real reasoning) still rank.
- **Double-click duplicated work.** Clicking "Start chat" twice created **two** sessions
  (8 -> 10 measured) — each running a full LLM case generation — with only one navigated to.
  `setStarting(true)` is React state and does not take effect until the next render, so both
  clicks passed the guard. Added a `startingRef` flipped synchronously: verified 10 -> 11,
  exactly one session, single navigation to `/chat/161`.
- The same re-entry race applied to the chat send and diagnosis submit handlers, each of which
  could fire a duplicate (and paid) LLM call. Both now use the same ref-lock pattern.
- New-user empty states verified via the public tunnel: dashboard ("No attempts yet"),
  history ("No chats yet"), patterns ("No score trend yet") all render guidance rather than
  blanks or NaN.

### Third pass
- **Raw Pydantic messages shown to students.** Registering with a 130-character password
  displayed `String should have at most 128 characters` — the FastAPI validation `msg` verbatim,
  with no indication of *which* field. `parseError` now maps validation errors to sentences with
  the field name: "Password must be 128 characters or fewer.", "Enter a valid email address.",
  etc. Verified in the browser after the change.
- Client-side register validation confirmed working: mismatched passwords ("Passwords do not
  match."), short password ("Password must be at least 6 characters."), empty name (native
  "Please fill out this field."), invalid email (native message) — none of them hit the API.

---

## Entry 021 - 2026-12-09 (case titles leaked the diagnosis; "evaluator unavailable" was misdiagnosed)

### Bug 1: the case title gave away the answer
Reported from a screenshot of the live UI: the case brief for a pneumonia case was titled
**"Community-acquired pneumonia in an older adult"** — the diagnosis, printed above the chat.
Confirmed from the database; many stored titles did the same ("New-onset atrial fibrillation
with rapid ventricular response", "Acute exacerbation of COPD in an older adult").

Root cause: the generator prompt only forbade leakage in the *description* ("No diagnosis
leakage in description") and its own JSON example modelled the bad pattern
(`"title": "Acute asthma flare in a young adult"`). Nothing validated the title.

Fixes:
- Prompt rewritten with explicit good/bad title examples and a "title must NOT name the
  condition" rule; the example title is now "Fever, cough and pleuritic chest pain".
- `CaseGeneratorService.title_leaks_diagnosis` rejects any generated case whose title shares a
  distinctive (non-generic) word with its diagnosis. Common clinical acronyms are expanded
  first so "COPD exacerbation" is caught against "chronic obstructive pulmonary disease".
- Verified: **0/8** freshly generated cases leak, versus many before. Guard tested against 7
  known-bad titles (caught) and 8 legitimate presentation-style titles (not flagged), plus all
  6 seed cases. "Vomiting and abdominal pain in a known diabetic" is correctly *not* flagged —
  "known diabetic" is patient context, not the diagnosis.

### Bug 2: "evaluator model is unavailable" was the wrong diagnosis
The UI showed "Scored with the local evaluator because the model was unavailable." Reproduced:
the evaluator was returning **valid JSON with entirely different key names** —
`score`, `breakdown`, `weaknesses`, `diagnosis_correct`, `max_score`, `evaluator_comment`,
`history_taking_adequacy` — none of which match the requested schema. `EvaluatorResult` then
defaulted every field to 0, failed the substance check, and the attempt was labelled a provider
failure. The model was working the whole time; the field names were not.

Fixes:
- `_normalize_evaluator_keys` maps ~30 observed alternative key names onto the canonical schema,
  handles list-style rubrics, and derives the weighted inputs from a bare total. A canonical
  payload is passed through untouched, so a correct response is never reinterpreted.
- Log line no longer claims a provider failure for a schema mismatch.
- UI copy corrected: "Scored with the built-in heuristic evaluator, not the AI evaluator —
  treat the breakdown as approximate and retry for a full evaluation."
- Verified on 5 live evaluator calls: **4/5** previously-failing responses now score normally.

### Validation
- pytest: **92 passed** (10 new: title-leak guard and evaluator key aliasing).
- Live API: 3 fresh sessions, all titled by presentation, all scored `source=model`,
  `degraded=False`.
- Frontend build clean. 53/53 API checks pass.

### Backfill of already-stored cases
New cases were fixed but existing sessions still showed the leaking title, including the one
in the report. Of 71 stored cases, **14** had leaking titles. Rewrote only the `title` field
(presentation derived from each case's own symptoms/demographics), leaving everything else
intact: `"Community-acquired pneumonia in an older adult"` -> `"Fever and productive cough in
an older adult"`; `"Acute exacerbation of COPD in an older adult"` -> `"Worsening dyspnea and
productive cough in a 68-year-old"`.
A first attempt produced `"Community-acquired pneumonia (presentation)"`, which still leaked,
and `"New-onset"`, which was meaningless — both corrected before settling.
`"Ankle pain and swelling after a basketball injury"` (vs diagnosis "Lateral ankle sprain")
was being flagged purely on the shared word "ankle", so body-part and mechanism words
(ankle, knee, calf, sprain, travel, flight, ...) were added to the generic list: naming the
body part is not naming the answer.
Final state: **0 of 71** stored cases leak, while the guard still catches every known-bad
title and flags none of the legitimate presentation titles.

## Entry 022 - 2026-12-10 (Dgraph + Qdrant integrated as verify-and-recall)

### Why
The two stores were concatenated, not integrated. Qdrant answered "what looks similar",
Dgraph answered nothing, because its concept edges were written and then ignored by every
consumer:

- `get_case_context_for_prompt` reads only the flat `symptoms`/`red_flags`/... lists, never
  `has_symptom`/`has_finding`/`has_red_flag`/`has_ideal_question`. The graph was a key-value
  store with decorative edges.
- Vector recall filtered on `student_id` alone: `turn_summary` and `attempt_outcome` competed
  for the same top-k, and recall was cross-case, so a memory from an unrelated presentation
  could be injected as if it were relevant.

### Concept duplication (found, quantified, fixed)
Each `upsert_case` created *fresh* blank-node `ClinicalConcept`s and re-pointed the edges,
orphaning the previous ones. Dedup was only case-insensitive within one list, in one call.
Live count was **3451** concept nodes (the 6 seed cases alone account for 98). Added
`concept_key: string @index(exact) @upsert` and `_resolve_concept_uids()`, so one node per
(kind, normalised name) is shared by every case that mentions it.
`scripts/rebuild_concept_graph.py` deletes and rebuilds: **3451 -> 852**, and a second run
leaves it at 852 (idempotent). Now 0 concepts lack `concept_key` and 0 `concept_key` values
are duplicated.

### The integration
`DgraphStore.related_cases(concept_uids)` walks the reverse edges from the current case's
concepts to find cases sharing them, with an overlap count. `MemoryService.retrieve_verified_memory`
then uses it as a veto: Qdrant proposes by similarity, the graph rejects what is not connected.
Memories are tagged `same_case`, `shares_concepts` (with count) or `unrelated`; unrelated ones
are dropped (`MEMORY_GRAPH_REQUIRED`, floor `MEMORY_GRAPH_MIN_SHARED=2`). Verification may only
*reject* on evidence: if Dgraph is down or the case has no concept edges, memories are kept as
`unverified` rather than silently discarding a student's whole history.

Live proof (student 53, target `case-rand-fe98bd0926`): history case `case-rand-c32148e867`
was graph-related (`shared=2`) and kept; `case-rand-97c1c3405b` was unrelated and dropped.
Sample traversals: chest pain -> "Chest pressure with radiation to the left" (shared=6);
UTI -> "Burning urination and urinary frequency" (shared=32).

### Two leaks found while wiring the prompts
1. `build_learner_profile_text` rendered `recurring_improvements` verbatim into the *patient*
   prompt. That field is evaluator free text written by a model that has seen the ground truth,
   so real entries read "Consider type 1 diabetes mellitus in a young adult...". On a
   clinically related case the patient could echo it back as a hint. Removed; only the fixed
   rubric dimension names remain. The raw text stays on the profile dict for analytics.
2. The recalled attempt text contains `Submitted diagnosis`, `Correct=` and `Feedback:`. The
   evaluator may see it (it already knows the answer); the patient may not.
   `_sanitize_for_patient` emits only the count of related attempts, the average, and the
   weakest rubric dimensions. Verified on a captured prompt: no diagnosis, no case title, no
   feedback, no `correct=`.

### Other fixes in this pass
- `memory_min_score` was applied *after* `limit`, so a truncated top-k was filtered to nothing;
  now sent as a server-side `score_threshold`.
- Qdrant payload indexes created for `student_id`, `kind`, `case_id`, `session_id` (the
  `student_id` filter was previously a linear scan).
- `record_memory` takes `dedupe_key` -> deterministic `uuid5`, so re-scoring overwrites rather
  than duplicating points (which inflated the profile).
- Learner profile now aggregates `diagnosis_attempts` in Postgres. The old
  `scroll(limit=256)` had **no filter** and took the first 256 points collection-wide, so any
  student past that boundary silently got an empty profile.
- `create_session` now passes `db=`, so a generated case persisted only in `generated_cases`
  is reachable (previously Dgraph or the process cache only).
- `DgraphStore.get_case` / `list_cases` no longer let exceptions escape to a 500.

### Verification
- pytest **102 passed** (10 new: unrelated dropped, related kept, tags attached, no-evidence
  keeps memories, Dgraph-down keeps memories, sanitizer leaks nothing, dedupe determinism,
  profile excludes heuristics, profile without db).
- API suite **53/53**. Frontend build clean.
- Live: a real chat + submit through the API returned `score_source=model`, `degraded=false`.
- UI via the public tunnel: dashboard, history, leaderboard, insights all render; no
  `undefined`/`NaN`/raw ids; console and error stream clean.
