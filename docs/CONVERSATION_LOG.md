# Conversation Log (Rolling, Append-Only)

> This file maintains a rolling list of project conversations/requests and outcomes.
> Append new entries to the bottom. Do not rewrite prior entries.

---

## Entry 001 - 2026-12-06

### Conversation context
- Project: `Medical_chatbot` (workspace: `C:\Users\Akash Kesav\Documents\Projects\Medical_chatbot`)
- Agent/session mode: started in Plan mode, then switched to implementation mode.

### Rolling conversation list

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 1 | User | Requested a plan of action: (1) create backend framework, (2) create auth + routes for AI agent chat and link Dgraph, use Qdrant for memory search on top of LLM call, (3) create Postgres DB for user info, (4) expose routes and later build frontend chat. Shared product vision: LLM simulates patient symptoms; students diagnose; scoring/leaderboard; memory adapts difficulty; aimed at NUS student-doctor training. Asked to build boilerplate first for review. | Assistant reviewed workspace (found minimal `backend/api/main.py` FastAPI health/CORS only) and proposed a detailed boilerplate plan: FastAPI structure, Postgres models/migrations, JWT auth, Dgraph case graph, Qdrant memory, OpenRouter/LLM adapter, chat orchestration flow (memory + graph retrieval before LLM), diagnosis/leaderboard endpoints, docker-compose, and asked 5 confirmation questions. |
| 2 | User | Confirmed/changed decisions: use OpenRouter for now; JWT OAuth for now; scoring should be dynamic (not +4/-1) with major weight on final diagnosis and step marks for intermediate questioning/process (coverage, style, reasoning, efficiency), per complete diagnosis attempt; GraphRAG should provide insights to LLM. Asked to start. | Assistant finalized plan with confirmed decisions (OpenRouter, JWT OAuth2 password flow, Dgraph as case/knowledge graph, Qdrant memory before LLM call, dynamic rubric scoring model) and was ready to implement. |
| 3 | User | "Start pls" (after system note that Plan mode restrictions were lifted). | Assistant implemented backend boilerplate: created `backend/app` structure, config/env, docker-compose, Postgres models, JWT auth routes, Dgraph+Qdrant clients, OpenRouter LLM service (mock fallback), chat orchestration service/routes, dynamic scoring service/diagnosis endpoint, leaderboard route, health route, README. Verified with `python -m compileall app` (pass). Reported what was built, how to run, and next targets. |
| 4 | User | "Yes, I checked it, you have done it good. I need you keep rolling docs, updating it sequentially, not overwriting it, I need you to detail things in there, and after that is done, you can continue with notes" | Assistant created rolling docs: `docs/README.md`, `docs/DEVLOG.md` (append-only), `docs/01-backend-boilerplate.md` (detailed milestone), `docs/02-next-build-notes.md` (next priorities/notes). Followed sequential/non-overwrite convention. |
| 5 | User | "and also, mention what has been changed, and maintain a rolling list of our conversations as well." | Assistant added this rolling conversation log, appended a DEVLOG entry documenting the doc changes, updated docs index, and reported the changes made. |

### Notes
- This log is a summary log (not a verbatim transcript) to keep project context clear and maintainable.
- Future conversations/requests should be appended as new entries (or new rows/sections) without rewriting prior history.

---

## Entry 002 - 2026-12-06 (next items started: memory pipeline)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 6 | User | Asked to proceed with the next list of items once requirements and stubs are completed, and to let them know. | Assistant started with the highest-priority next item from `02-next-build-notes.md`: real Qdrant memory pipeline. Implemented embedding abstraction + Qdrant vector search/upsert + memory service embed/write/read + wired chat/scoring to store/retrieve memories. Verified with compile check. Updated rolling docs (DEVLOG Entry 003) and reported completion/status. |

### What changed in this step (summary)
- Code: added `backend/app/services/embedding_service.py`; updated `config.py`, `db/qdrant.py`, `services/memory_service.py`, `services/chat_service.py`, `services/scoring_service.py`, `.env.example`, `requirements.txt`.
- Docs: appended DEVLOG Entry 003; appended this conversation entry.
- Verification: `python -m compileall app` passed.

### Status
- Completed: memory pipeline requirements/stubs/interfaces and code wiring (ready for runtime validation).
- Remaining next items: Alembic baseline migration, scoring JSON schema hardening/retry, Dgraph multi-case seed/schema expansion, frontend MVP, tests/observability.

---

## Entry 003 - 2026-12-06 (continue request: dotenv + next items)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 7 | User | Asked to continue, requested using the `.env` file and `load_dotenv` to extract values without exposing API keys, and to get started with the next items on the list. | Assistant implemented dotenv loading in backend config (`load_dotenv` for `backend/.env` and root `.env`), copied root `.env` to `backend/.env` locally, added Alembic baseline scaffolding + initial migration revision, added `AUTO_CREATE_TABLES` toggle, hardened scoring JSON parsing with schema validation + repair retry + safe fallback. Re-ran compile checks (pass). Updated rolling docs with a new milestone doc and appended log entries. |

### What changed in this step (summary)
- Code/config: `backend/app/core/config.py`, `backend/app/main.py`, `backend/app/services/scoring_service.py`, Alembic files (`alembic.ini`, `env.py`, `script.py.mako`, `versions/0001_initial_schema.py`)
- Local env handling: used existing `.env` (root) and copied to `backend/.env`; no API keys exposed in logs/docs.
- Docs: added `docs/03-memory-alembic-scoring-update.md`; appended DEVLOG Entry 004; updated README index/recent changes.

### Status
- Completed: dotenv loading, Alembic baseline scaffolding/revision, scoring hardening pass.
- Pending runtime validation: install deps in env, run docker services, execute `alembic upgrade head`, smoke test chat/diagnosis and Qdrant memory persistence.

---

## Entry 004 - 2026-12-06 (complete-list attempt + frontend correction)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 8 | User | Asked to do a favor: complete the entire list, then let them know (they will check after). | Assistant proceeded with remaining backend/doc items (expanded Dgraph to multi-case defaults/seed + case service updates) and mistakenly started frontend MVP files. |
| 9 | User | Corrected: "wait, I asked you not to start with the frontend, right" | Assistant immediately removed frontend files created in that pass (`frontend/index.html`, `frontend/styles.css`; no `app.js` created), kept pre-existing `frontend/Inspiration_frontend.webp`, and recorded the correction in rolling docs. |

### What changed in this step (summary)
- Backend: added `backend/app/services/case_data.py`; updated `backend/app/db/dgraph.py` and `backend/app/services/case_service.py` for multi-case fallback/seed and safer public case listing.
- Docs: appended DEVLOG Entries 005-006 and this conversation entry.
- Frontend: no frontend implementation retained (reverted per instruction).

### Status
- Completed (non-frontend): dotenv loading, memory pipeline wiring, Alembic baseline scaffolding/revision, scoring hardening pass, Dgraph multi-case default/seed expansion, rolling docs.
- Not completed: frontend (explicitly excluded by user), automated tests/observability, and runtime end-to-end validation in a live environment.

---

## Entry 006 - 2026-12-06 (testing doc + tests/observability + runtime validation pass)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 10 | User | Asked (except frontend) to complete the other two items: automated tests/observability and runtime/e2e validation. Requested a testing doc listing what must be tested, mark items consecutively after thorough completion, note issues if any, then start second pass. | Assistant created `docs/04-testing-and-validation.md` checklist, added backend tests (`backend/tests/*`), added observability middleware (`X-Request-ID` + timing logs) in `backend/app/main.py`, installed missing deps in env, ran tests, fixed one test issue on second pass, reran tests (14 passed), ran local sqlite/TestClient smoke + Alembic sqlite upgrade. Reported Docker daemon blocker preventing real Postgres/Qdrant/Dgraph runtime validation and documented issues. |

### Status
- Completed: testing doc + automated tests/observability (local/mocked) + second-pass test fix/rerun.
- Blocked/partial: real Docker/Postgres/Qdrant/Dgraph runtime e2e validation (Docker daemon unavailable).

---

## Entry 007 - 2026-12-07 (Docker recheck + runtime validation completed)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 11 | User | "i have opened docker, please check again" | Assistant rechecked Docker (now reachable), started compose services (Postgres/Qdrant/Dgraph), ran Alembic migration on Postgres, executed real-service smoke flow (API end-to-end) with deterministic mocked LLM, verified Qdrant memory write/retrieval and Dgraph seed/list/case-context behavior, updated testing doc consecutively, and reported remaining minor notes. |

### Status
- Runtime second pass completed for non-frontend scope.
- Remaining optional check: live OpenRouter generation smoke (non-mocked) if desired.

---

## Entry 008 - 2026-12-07 (actual LLM calls + minor issue fixes)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 12 | User | Asked to do actual LLM calls with free available models, and clear the other minor issue stated. | Assistant tested available free OpenRouter models, made real (non-mocked) LLM calls using a currently available free model, fixed minor issues (Dgraph close lifecycle, dotenv override precedence), hardened LLM/scoring fallback behavior, reran tests, and updated rolling docs. |

### Status
- Real free-model LLM chat call: completed (success).
- Real free-model evaluator call: attempted (provider variability/empty-content on free reasoning model; fallback path verified).
- Minor code issues addressed (RT-003, ENV-002 mitigation). 

---

## Entry 009 - 2026-12-07 (frontend inspiration described)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 13 | User | Asked to start frontend and to view/describe the inspiration image once. | Assistant analyzed `frontend/Inspiration_frontend.webp` and described it: Slack/Discord-style three-column team chat in a dark rounded shell on a lavender topographic background, purple accents, chat list + active thread + Group Info/member panels, composer, attachments/audio waveform. Created `docs/05-frontend-inspiration-analysis.md` with layout, colors, components, and adaptation notes for the medical chatbot. No frontend code started yet; awaiting direction/stack. |

### Status
- Inspiration image analyzed and documented.
- Next: confirm design direction and scaffold the frontend.

---

## Entry 010 - 2026-12-07 (frontend MVP implemented)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 14 | User | Confirmed plan decisions (localStorage, Dgraph identity sync, auth succeeds on Dgraph down with notification, random case generated on the spot, room/speed animation, React+Vite+TS+Tailwind). | Assistant updated plan with confirmed decisions and animation/flow details. |
| 15 | User | Requested vertical movement (not zooming) and switched to build mode. | Assistant implemented frontend MVP + backend support (identity sync, random case, dashboard/history/analytics endpoints), used vertical animations, ran tests/build, and documented changes. |

### Status
- Frontend MVP implemented (not live-smoke tested end-to-end in browser this turn).
- Backend tests pass; frontend builds.

---

## Entry 011 - 2026-12-07 (cleanup/UI follow-up)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 16 | User | Reported generated chat opening showed "short case title" and asked what it means. | Assistant identified prompt-placeholder leakage in random case generator, fixed generator prompt/validation, reran tests. |
| 17 | User | Asked for cleanup/implementation of remaining stubs/placeholders/leftover TODOs, plus rolling docs/convs; then requested UI animation rework, fix background cutting with messages, and make window fit website (not centered). Docker stopped. | Assistant cleaned backend case/public payload and opening-message leaks, removed duplicate helper, renamed mock-fallback wording to local fallback, reworked shell/chat layout and vertical animations (no zoom), fixed Insights empty-state rendering, updated rolling docs; tests/build passed (no live DB smoke). |

---

## Entry 012 - 2026-12-09 (OpenCode session review, bug fixes, NVIDIA NIM)

### Rolling conversation list (continued)

| # | Who | Message / Request (summary) | Outcome / Response (summary) |
|---|---|---|---|
| 18 | User | OpenCode session ran out of messages; asked to check that conversation. | Assistant recovered the session from `opencode.db` (759 messages, 4 compactions), identified the failure as OpenRouter's 50/day free-tier quota rather than context exhaustion, and reviewed the uncommitted work it left behind. |
| 19 | User | Asked to read the whole transcript, look into the codebase, and remember the ngrok tunnel is the public demo path. | Assistant read all 59 user turns, mapped the codebase, and verified the live stack. Found the real defect: on LLM failure the patient simulation echoed the prompt (including ground-truth diagnosis) to the student. |
| 20 | User | "Fix the bugs which you mentioned, and also did you test all the features? give me the checklist." | Assistant fixed the prompt leak, case-repetition root cause, silent degradation, `chat.py` duplication, and Vite `allowedHosts`; added regression tests; ran a 53-check feature sweep (53/53) locally and via ngrok; gave an explicit tested/not-tested checklist. Corrected its own earlier misreport about a 15/100 score. |
| 21 | User | "Alright, so openrouter, is it working?" | Assistant tested live: key valid, but 50/day free quota exhausted account-wide (429 on three different `:free` models); reset 2026-12-10 08:00 +08:00. |
| 22 | User | "Let's make it work with nim" | Assistant added a `nim` provider (OpenAI-compatible NIM endpoint), handled NIM's empty-content behaviour with `response_format`, reasoning token floor, `reasoning_content` field, and 0-10 score scale normalization; switched `.env` to `LLM_PROVIDER=nim`; verified real model calls end-to-end. |
| 23 | User | Asked to commit and append an accurate DEVLOG entry. | Assistant appended Entry 013-CORRECTION (Entry 013 contained false claims from an unattributed commit) and Entry 014, updated this log, and committed. |

### Status
- LLM provider is now NVIDIA NIM (`nvidia/nemotron-3.5-super-vl-120b-a12b`); real calls confirmed, no fallback.
- pytest 22 passed; frontend build success; 53/53 API checks pass locally and through ngrok.
- Open items: rotate exposed keys; browser/visual testing not performed; NIM latency ~7-10s per turn, ~32s per diagnosis.
