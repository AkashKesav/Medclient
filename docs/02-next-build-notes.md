# 02 - Next Build Notes (Post-Boilerplate)

**Status:** Planning/notes (next implementation targets)  
**Date:** 2026-12-06  
**Based on:** `01-backend-boilerplate.md`

This document captures the next implementation priorities after the boilerplate review. It is intentionally detailed so future work can proceed incrementally without losing context.

---

## 1. Immediate priorities (recommended)

## 1.1 Real Qdrant memory (embeddings + retrieval + writeback)

### Why
The architecture requires memory retrieval before LLM generation, but the current boilerplate only wires interfaces. Without embeddings, personalization/adaptation is not actually happening.

### Current gap
- `QdrantMemoryStore.search()` returns empty results by design.
- `QdrantMemoryStore.upsert_memory()` requires a vector but no embedding generator exists.
- `MemoryService.record_outcome_memory()` is a no-op hook.

### Implementation plan
1. **Add embedding provider abstraction**
   - Create `services/embedding_service.py` (or similar).
   - Support one provider first (OpenRouter-compatible embedding endpoint if available, or a dedicated embedding provider).
   - Config vars: embedding model, dimensions, timeout.

2. **Make vector size/config consistent**
   - Ensure `QDRANT_VECTOR_SIZE` matches the embedding model output.
   - Fail with clear startup/config error if mismatch is detected (once embeddings enabled).

3. **Store memory on two events**
   - **Per turn summary** (lightweight): what student asked, inferred skill signal, case id.
   - **Per diagnosis attempt outcome** (high value): diagnosis, score breakdown, rubric strengths/weaknesses, feedback summary.

4. **Retrieve memory before generation/evaluation**
   - Chat turn query: latest student message + case title + recent weakness tags.
   - Evaluation query: submitted diagnosis + case + "prior mistakes/strengths".
   - Filter by `student_id` payload.

5. **Payload schema (Qdrant)**
   - `student_id` (int)
   - `session_id` (int)
   - `case_id` (str)
   - `kind` (`turn_summary` | `attempt_outcome`)
   - `text` (embedded content)
   - `tags` (list[str], e.g. `red_flag_missed`, `good_empathy`)
   - `score` (float, optional)
   - `created_at` (ISO string)

6. **Safety / fallback**
   - If embedding generation fails, do not fail chat; log warning and continue.
   - Memory layer should degrade gracefully (same as now).

### Acceptance criteria
- After a diagnosis attempt, a memory point is stored in Qdrant.
- On next session/message, retrieval returns relevant prior memory for the same student.
- Prompt context includes retrieved memory summaries (not just "No prior student memory found").

---

## 1.2 Alembic migrations (baseline)

### Why
`create_all()` is fine for bootstrapping but not safe for schema evolution.

### Implementation plan
1. Initialize Alembic config properly under `backend/alembic` (env + script template).
2. Wire Alembic to `app.db.postgres.Base.metadata` and app settings.
3. Generate initial revision for current models.
4. Document migration commands in README/docs.
5. Decide startup policy:
   - dev: optional auto-create behind flag
   - prod: migrations only

### Acceptance criteria
- Fresh DB can be migrated to current schema via Alembic.
- Model changes produce new revisions.

---

## 1.3 Scoring pipeline hardening (dynamic rubric)

### Why
Dynamic scoring is core to the product. Current evaluator depends on LLM JSON formatting and best-effort parsing.

### Current gap
- No strict schema validation of evaluator JSON.
- No retry/repair pass on malformed output.
- Rubric dimensions are not normalized into a canonical internal structure.

### Implementation plan
1. **Define canonical evaluator schema (Pydantic)**
   - Validate score ranges, required fields, types.
   - Normalize booleans/strings.

2. **Add structured-output retry strategy**
   - Attempt 1: normal prompt
   - Attempt 2: "repair to valid JSON" prompt with previous raw output
   - Attempt 3: deterministic fallback rubric (safe default + manual-review flag)

3. **Canonical rubric dimensions (internal)**
   - `history_taking`
   - `red_flag_screening`
   - `question_quality`
   - `clinical_reasoning`
   - `communication_empathy`
   - `efficiency_focus`
   - `diagnosis_accuracy`
   (Allow extra keys, but normalize known ones.)

4. **Case-aware weighting hooks (future-ready)**
   - Keep global diagnosis/process weights now.
   - Add optional per-case/per-difficulty overrides later.

5. **Guardrails**
   - Enforce weighted total server-side (already done).
   - Clamp all scores (already done).
   - Record evaluator raw output when parse/validation fails.

### Acceptance criteria
- Invalid evaluator JSON does not crash the endpoint.
- Stored attempts always contain valid normalized score/rubric payload.
- Feedback remains meaningful even in fallback mode.

---

## 2. Dgraph / case graph expansion

## 2.1 Richer schema (GraphRAG-ready)

### Goal
Move from a single flat case node to a graph that can support better prompts and rubric grounding.

### Suggested next schema entities
- `Case`
- `Condition`
- `Symptom`
- `RedFlag`
- `Question` (ideal/discriminating questions)
- `Finding`
- `DifficultyProfile` (optional)

### Suggested relationships
- `Case -> presents_with -> Symptom`
- `Case -> suggests -> Condition` (ground truth / differential)
- `Case -> has_red_flag -> RedFlag`
- `Case -> has_key_finding -> Finding`
- `Case -> ideal_question -> Question`
- `Symptom/Question -> discriminates -> Condition`

### Why this matters
- Better simulation control (what patient can reveal and when)
- Better evaluation grounding (which red flags/questions were covered)
- Better adaptive difficulty and case selection later

## 2.2 Case seeding/import tooling
- Add a script to seed multiple cases from JSON/YAML.
- Keep a small curated starter set (e.g., chest pain, asthma exacerbation, UTI, meningitis red flags).

## 2.3 Case authoring/admin APIs (later)
- Admin-only CRUD endpoints for cases.
- Validation of case completeness (diagnosis, symptoms, red flags, ideal questions).

---

## 3. Chat realism and teaching quality improvements

## 3.1 Prompting improvements
- Separate "patient simulation prompt" and "evaluator prompt" templates into versioned files/constants.
- Add explicit nondisclosure rules and "only reveal when asked" behavior.
- Add patient emotional style variability by case persona.

## 3.2 Session controls
- Add session status transitions (`active` -> `submitted` -> `closed`).
- Optionally prevent diagnosis submission before minimum interaction threshold (configurable).

## 3.3 Adaptive difficulty (using memory + outcomes)
- Use Qdrant memory summaries to adjust:
  - how directly the patient responds
  - number of hints (if enabled)
  - case difficulty recommendation

---

## 4. Frontend (basic but functional)

## 4.1 MVP screens
- Login/register
- Case selection
- Chat window (student/patient messages)
- "Submit diagnosis" panel
- Score + rubric feedback view
- Leaderboard view

## 4.2 Frontend-backend contract notes
Current backend already supports the MVP flow:
- auth endpoints
- case list/get
- session create/get
- message send
- diagnosis submit
- leaderboard

## 4.3 UX priorities
- Show loading state during LLM response.
- Render feedback by rubric dimension (strengths / areas for improvement).
- Display score breakdown clearly: diagnosis vs process.

---

## 5. Testing and observability (next quality pass)

## 5.1 Tests to add
- Unit tests
  - scoring weight enforcement
  - evaluator JSON parsing/normalization
  - auth password/JWT helpers
- API integration tests
  - register/login/me
  - create session -> send message -> submit diagnosis -> leaderboard
- Service tests with mocked OpenRouter/Qdrant/Dgraph clients

## 5.2 Observability
- Structured logs with request/session IDs.
- LLM latency/error metrics.
- Basic tracing around chat turn and diagnosis evaluation.

---

## 6. DevEx / ops follow-ups

- Add `Makefile`/PowerShell scripts for common commands.
- Add CI check for compile/tests/lint.
- Add Dockerized backend service (optional) for one-command full stack.
- Add seed script entrypoint for Dgraph cases.
- Clean up legacy `backend/api` shim once no process is locking it.

---

## 7. Suggested execution sequence (practical)

1. **Embeddings + Qdrant memory end-to-end** (highest product impact)
2. **Alembic baseline migration** (schema safety)
3. **Scoring JSON schema validation + retry** (reliability)
4. **Dgraph multi-case seed** (better demo/training value)
5. **Minimal frontend chat UI** (usable product loop)
6. **Tests + logging polish**

This sequence preserves the architecture you asked for and makes the system meaningfully adaptive (not just structurally wired).
