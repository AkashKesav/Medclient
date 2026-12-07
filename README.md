# Medical Chatbot (Student-Doctor Training)

An AI conversation agent that simulates a patient for medical students. Students interview the patient, submit a diagnosis, and receive dynamic, rubric-based feedback and scoring. The system uses GraphRAG-style context (Dgraph case knowledge + Qdrant student memory) to guide both simulation and evaluation.

## Stack

- **Backend**: FastAPI (Python)
- **Auth**: JWT (OAuth2 password flow)
- **Postgres**: users, chat sessions, messages, diagnosis attempts (source of truth / leaderboard)
- **Dgraph**: clinical case/knowledge graph (conditions, symptoms, findings, rubric criteria)
- **Qdrant**: vector memory for student history/learning signals
- **LLM**: OpenRouter (OpenAI-compatible API)

## Project layout

```text
backend/
  app/
    api/routes/      # HTTP routes (auth, chat, cases, leaderboard)
    core/            # config, security, dependencies
    db/              # Postgres/Dgraph/Qdrant clients
    models/          # SQLAlchemy models
    schemas/         # Pydantic schemas
    services/        # chat orchestration, memory, case graph, LLM, scoring
  alembic/           # DB migrations
frontend/            # (planned) chat UI
docker-compose.yml   # local infra
```

## Quick start (backend)

1. Start infra:

```bash
docker compose up -d
```

2. Create env and install deps:

```bash
cd backend
copy .env.example .env
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

3. Run API:

```bash
uvicorn app.main:app --reload --port 8000
```

4. Open docs: http://localhost:8000/docs

## Core flow

1. Student logs in (JWT).
2. Student starts a case session.
3. Each message: Qdrant retrieves student memory + Dgraph retrieves case context -> prompt composed -> OpenRouter generates patient reply.
4. Student submits a complete diagnosis attempt.
5. Evaluator scores dynamically (major diagnosis weight + process/step-mark rubric) and stores feedback; outcome is written back to memory.

## Scoring (dynamic)

Per complete diagnosis attempt:
- **Diagnosis score (major weight)**: correctness of final diagnosis.
- **Process score (step marks)**: question quality, relevance/coverage, reasoning, communication, efficiency.
- Final score is case-aware and rubric-based (not fixed +/-). Good questioning with wrong diagnosis still earns process credit; lucky correct diagnosis with poor questioning earns lower process credit.
