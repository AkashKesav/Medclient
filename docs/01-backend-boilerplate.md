# 01 - Backend Boilerplate (Detailed)

**Status:** Implemented (boilerplate)  
**Date:** 2026-12-06  
**Scope:** Initial backend scaffold + core service wiring (auth, chat orchestration, GraphRAG context, dynamic scoring)

---

## 1. Purpose of this milestone

This milestone establishes a reviewable backend foundation for the medical student training chatbot.

The product intent captured in this phase:
- Simulate a patient via LLM for student-doctor conversation practice.
- Student submits a final diagnosis after conversation.
- Score is **dynamic** (not fixed +4/-1), based on:
  - final diagnosis correctness (major weight)
  - conversation/process quality (step marks): questioning quality, relevance, reasoning, communication, efficiency
- Use **GraphRAG-style context**:
  - Dgraph for structured case/clinical knowledge
  - Qdrant for student memory/learning signals
- Feed those insights to the LLM during simulation and evaluation.

This phase intentionally focuses on a clean, extensible boilerplate rather than feature-complete production behavior.

---

## 2. What was built (high-level)

### Backend framework
- FastAPI application with app factory pattern (`create_app()`)
- Lifespan startup/shutdown hook
- CORS middleware
- Versioned API prefix (`/api/v1`)
- Health endpoint

### Authentication
- JWT bearer auth (OAuth2 password flow compatible)
- Endpoints for register/login/me
- Password hashing (bcrypt via passlib)
- Role field scaffold (`student` / `admin`)

### Data/storage layers
- **Postgres (SQLAlchemy)** for persistent app data
- **Dgraph** client wrapper for case/knowledge graph context
- **Qdrant** client wrapper for memory retrieval/storage interface

### AI/chat/scoring
- OpenRouter (OpenAI-compatible) LLM service adapter
- Chat orchestration service that composes context before generation:
  1. Qdrant student-memory retrieval
  2. Dgraph case-context retrieval
  3. Prompt composition (system + case + memory + transcript)
  4. LLM response generation
  5. Message persistence + memory writeback hook
- Dynamic scoring service for complete diagnosis attempts (rubric JSON + weighted score)

### Infra/dev ergonomics
- `docker-compose.yml` for Postgres + Qdrant + Dgraph
- `backend/.env.example`
- `backend/requirements.txt`
- Root `README.md` quick start

---

## 3. Repository structure added

```text
backend/
  .env.example
  requirements.txt
  app/
    main.py
    core/
      config.py
      security.py
      dependencies.py
    db/
      postgres.py
      dgraph.py
      qdrant.py
    models/
      user.py
      chat.py
      attempt.py
    schemas/
      auth.py
      chat.py
    api/
      routes/
        health.py
        auth.py
        cases.py
        chat.py
        leaderboard.py
    services/
      auth_service.py
      case_service.py
      memory_service.py
      llm_service.py
      chat_service.py
      scoring_service.py
  alembic/
    versions/           # scaffolded (empty)
frontend/               # placeholder for later UI
docker-compose.yml
docs/                   # rolling documentation
```

### Legacy note
- `backend/api/main.py` still exists as a deprecated compatibility shim that re-exports `app.main:app`.
- The old `backend/api` folder could not be removed during implementation because it was in use by another process.
- This does not affect the new app; prefer `backend/app/main.py`.

---

## 4. Runtime configuration (env-driven)

Configured in `backend/app/core/config.py` using `pydantic-settings` (`.env` supported).

### Core app
- `APP_NAME`
- `APP_ENV`
- `DEBUG`
- `API_V1_PREFIX` (default `/api/v1`)
- `CORS_ORIGINS` (comma-separated)

### Postgres
- `DATABASE_URL`
  - default: `postgresql+psycopg://medchat:medchat@localhost:5432/medchat`

### JWT
- `JWT_SECRET_KEY`
- `JWT_ALGORITHM` (default `HS256`)
- `ACCESS_TOKEN_EXPIRE_MINUTES` (default `60`)

### OpenRouter (OpenAI-compatible LLM)
- `OPENROUTER_BASE_URL` (default `https://openrouter.ai/api/v1`)
- `OPENROUTER_API_KEY`
- `OPENROUTER_MODEL` (default `deepseek/deepseek-chat`)
- `OPENROUTER_TIMEOUT_SECONDS`

### Qdrant
- `QDRANT_URL`
- `QDRANT_API_KEY`
- `QDRANT_COLLECTION`
- `QDRANT_VECTOR_SIZE`

### Dgraph
- `DGRAPH_ADDR`

### Dynamic scoring weights
- `SCORE_DIAGNOSIS_WEIGHT` (default `0.6`)
- `SCORE_PROCESS_WEIGHT` (default `0.4`)

**Note:** weights are config-driven and the scoring service enforces the weighted formula for consistency.

---

## 5. API surface (boilerplate)

## 5.1 Health
- `GET /health`
  - Returns basic service status.

## 5.2 Auth (`/api/v1/auth`)
- `POST /register`
  - Creates a student/admin user (default role `student`).
  - Rejects duplicate emails.
- `POST /login`
  - OAuth2 password form login.
  - `username` field is treated as email.
  - Returns JWT bearer access token.
- `GET /me`
  - Returns current authenticated user.

## 5.3 Cases (`/api/v1/cases`)
- `GET /cases`
  - Lists available cases (auth required).
- `GET /cases/{case_id}`
  - Returns case details for simulation (auth required).
  - **Ground-truth diagnosis is hidden** from this public case endpoint.

## 5.4 Chat (`/api/v1/chat`)
- `POST /sessions`
  - Creates a new chat session for a case.
  - Seeds an initial patient opening message.
- `GET /sessions/{session_id}`
  - Returns session metadata + message history (owner-only).
- `POST /sessions/{session_id}/messages`
  - Main conversation turn endpoint.
  - Runs memory + graph retrieval, calls LLM, stores both student and patient messages.
  - Returns user message, assistant message, and context metadata used.
- `POST /sessions/{session_id}/diagnosis`
  - Submits a **complete diagnosis attempt** for the session.
  - Triggers dynamic scoring/evaluation and stores attempt.
  - Marks session as `submitted`.

## 5.5 Leaderboard (`/api/v1/leaderboard`)
- `GET /leaderboard`
  - Returns aggregated per-user attempt stats (attempts, total, average, best).

---

## 6. Data model (Postgres)

### 6.1 `users`
Stores auth/user identity.
- `id` (PK)
- `email` (unique, indexed)
- `name`
- `role` (`student`/`admin`)
- `hashed_password`
- `created_at`

### 6.2 `chat_sessions`
Represents one student attempt/session on a case.
- `id` (PK)
- `user_id` (FK -> users)
- `case_id` (Dgraph case reference string)
- `status` (`active` / `submitted` / `closed`)
- `created_at`, `updated_at`

### 6.3 `messages`
Stores conversation transcript turns.
- `id` (PK)
- `session_id` (FK -> chat_sessions)
- `role` (`student` / `patient` / `system`)
- `content`
- `turn_index`
- `created_at`

### 6.4 `diagnosis_attempts`
Stores dynamic scoring result per complete diagnosis attempt.
- `id` (PK)
- `session_id` (FK -> chat_sessions)
- `user_id` (FK -> users)
- `case_id`
- `submitted_diagnosis`
- `is_correct`
- `diagnosis_score` (major component)
- `process_score` (process/step-mark component)
- `total_score` (weighted final)
- `rubric_json` (rubric + strengths/improvements/metadata)
- `feedback`
- `created_at`

---

## 7. Dgraph case graph (current boilerplate)

### 7.1 Role
Dgraph is used as the structured case/knowledge graph for GraphRAG context:
- case description/persona
- symptoms and key findings
- red flags
- ideal questions
- ground-truth diagnosis (used internally for evaluation)

### 7.2 Minimal schema implemented
A `Case` type with fields such as:
- `case_id` (exact index)
- `title`, `description`, `diagnosis`, `difficulty`
- `symptoms`, `key_findings`, `red_flags`, `ideal_questions`
- `patient_persona`

### 7.3 Seed data
On connect, the app ensures a default case exists:
- `case-chest-pain-001` (chest pain / ACS-spectrum teaching case)

### 7.4 Fallback behavior
If Dgraph is unavailable, case service falls back to a built-in default case so the flow can still be exercised locally.

---

## 8. Qdrant memory layer (current boilerplate)

### 8.1 Role
Qdrant is the memory store for student-specific learning signals (to be embedded/searched semantically).

Planned memory payload examples:
- prior weak areas (e.g., missed red flags)
- communication/style issues
- past case outcomes and scores
- summarized turn/attempt insights

### 8.2 What is implemented now
- Client connection + collection ensure (`medical_chat_memory` by default)
- `search(query, student_id, limit)` interface
- `upsert_memory(...)` interface
- Memory service wrapper used by chat/scoring flows

### 8.3 Important current limitation
- **No embedding generation pipeline yet.**
- Retrieval currently returns no vector matches by design (safe no-op behavior).
- Writeback hook is called but does not persist vectors until embedding service is added.

This preserves the correct architecture (memory retrieval before LLM call) while keeping the boilerplate runnable.

---

## 9. LLM integration (OpenRouter)

### 9.1 Provider choice
- OpenRouter (OpenAI-compatible chat completions API)

### 9.2 Implementation
`llm_service` provides a single `generate(...)` method used by both:
- patient simulation (chat)
- evaluator/scorer (diagnosis attempt)

### 9.3 Fallback behavior
- If `OPENROUTER_API_KEY` is not configured, service returns deterministic mock responses.
- Mock includes a JSON-shaped response path for evaluator prompts so scoring flow remains testable.

This allows local bootstrapping without secrets.

---

## 10. Core chat flow (detailed)

Endpoint: `POST /api/v1/chat/sessions/{id}/messages`

For each student message:
1. **Auth + session ownership check** (JWT + DB session owner)
2. **Load case context from Dgraph** (fallback default if unavailable)
3. **Retrieve student memory from Qdrant** (before LLM call)
4. **Persist student message** in Postgres
5. **Build prompt**
   - system instructions: act as patient, do not reveal diagnosis, disclose gradually/realistically
   - case context: persona, symptoms, findings, red flags (ground truth included only in internal prompt context; not returned to client)
   - learner memory summary
   - recent transcript
   - latest student message
6. **Call OpenRouter via `llm_service`**
7. **Persist assistant/patient reply** in Postgres
8. **Call memory writeback hook** (best-effort; currently no-op without embeddings)
9. **Return response** including safe case context (ground truth removed) and memory context metadata

### Design note (duplication fix applied)
The prompt builder excludes the just-saved latest student message from the "conversation so far" block because that message is also passed explicitly as "Student's latest message".

---

## 11. Dynamic scoring flow (detailed)

Endpoint: `POST /api/v1/chat/sessions/{id}/diagnosis`

### 11.1 Why dynamic scoring
The user requirement explicitly replaced fixed +4/-1 scoring. The score must reflect:
- final diagnosis quality (major)
- process quality (step marks)
- conversation length/efficiency
- question style and clinical reasoning
- possibility of good process but wrong diagnosis (partial credit)
- possibility of poor process but lucky correct diagnosis (lower process credit)

### 11.2 Inputs to evaluator
- Full transcript (student/patient messages)
- Submitted diagnosis
- Case graph context (including ground truth diagnosis, key findings, red flags, ideal questions)
- Retrieved Qdrant learner memory summary
- Conversation/question count

### 11.3 LLM evaluator output (expected JSON)
The scoring service asks the LLM to return JSON containing:
- `is_correct`
- `diagnosis_score` (0-100)
- `process_score` (0-100)
- `total_score` (0-100)
- `feedback`
- `rubric` (per-dimension comments/scores)
- `strengths`
- `areas_for_improvement`

### 11.4 Score enforcement / normalization
The backend enforces:
- score clamping to `[0, 100]`
- weighted total formula:
  - `total = diagnosis_score * SCORE_DIAGNOSIS_WEIGHT + process_score * SCORE_PROCESS_WEIGHT`

This guarantees consistency even if the model returns an inconsistent `total_score`.

### 11.5 Persistence
A `DiagnosisAttempt` row is stored with:
- scores
- rubric JSON payload (rubric + strengths/improvements/weights/question_count/ground_truth)
- feedback
- submitted diagnosis and correctness

Session status is then set to `submitted`.

### 11.6 Memory writeback hook
After scoring, the service calls memory writeback with outcome summary/tags (best-effort; vector persistence comes later).

---

## 12. Security and access control (boilerplate level)

Implemented:
- Password hashing (bcrypt)
- JWT bearer auth
- Protected routes via dependency (`get_current_user`)
- Session ownership checks for chat/session access
- Role guard helper scaffold (`require_role`) for future admin routes

Not yet implemented (future):
- Refresh tokens / token revocation
- Rate limiting
- Account verification / password reset
- Audit logging
- Fine-grained admin permissions / SSO

---

## 13. Error handling and resilience (current behavior)

- App startup is resilient for local dev:
  - Postgres table bootstrap is wrapped in try/except (logs warning if DB unavailable)
  - Qdrant connection is best-effort
  - Dgraph connection is best-effort
- LLM service falls back to mock response if OpenRouter call fails or key is missing.
- Scoring JSON parsing is best-effort (fenced JSON / object extraction); fallback attempt record is created on parse failure.

This is good for boilerplate iteration but should be hardened before production.

---

## 14. Verification performed

### Completed
- Python syntax/compile check:
  - `cd backend && python -m compileall app` ✅ passed

### Not completed (requires environment setup)
- Install dependencies from `backend/requirements.txt`
- Run Docker services (`docker compose up -d`)
- Execute live API smoke test end-to-end
- Validate real OpenRouter responses
- Validate Dgraph/Qdrant live integrations under running infra

---

## 15. Known gaps / technical debt (intentional at boilerplate stage)

1. **Embedding pipeline missing (Qdrant memory not actually semantic yet)**
   - No embedding model/service configured.
   - No vector upsert/search with real vectors.

2. **Dgraph is minimal**
   - Single seeded case, no case authoring endpoints.
   - No rich schema for conditions/symptoms relations beyond basic case fields.

3. **Migrations**
   - Alembic folder exists but no generated revision yet.
   - Dev bootstrap currently uses `Base.metadata.create_all()`.

4. **Scoring robustness**
   - LLM JSON parsing should be stricter (schema validation / retry / repair).
   - Rubric dimensions/weights per criterion are prompt-defined, not formally validated.

5. **No frontend yet**
   - Backend contracts are ready for a basic chat UI.

6. **Legacy shim cleanup pending**
   - `backend/api` deprecated shim remains because folder was in use during cleanup.

7. **Observability/testing**
   - No automated tests yet.
   - No structured tracing/metrics.

---

## 16. Recommended next implementation order (from this baseline)

1. Add embedding service + real Qdrant upsert/search (student-scoped memory).
2. Generate Alembic initial migration and switch dev startup policy.
3. Harden scoring pipeline (JSON schema validation, retries, deterministic fallback rubric).
4. Expand Dgraph case model + seed/import tooling.
5. Add basic frontend chat flow (login -> case -> chat -> diagnosis -> feedback/leaderboard).
6. Add tests (unit for services, integration for API flow).

(See `02-next-build-notes.md` for detailed notes.)
