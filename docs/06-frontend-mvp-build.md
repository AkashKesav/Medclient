# 06 - Frontend MVP Build (Login + Dashboard + Chat)

Date: 2026-12-07

## What was built

Frontend scaffolded in `frontend/` (React + Vite + TypeScript + Tailwind):
- `/login` (and `/register`): split layout
  - left: brand + clinical-practice description (bottom-left content block)
  - right: Email/Password fields + Login button
  - below: "Create account" / "Login" toggle
- Protected app shell with left ribbon: Dashboard, Chat history, Leaderboard, Patterns and mistakes, Settings (+ logout)
- `/dashboard`: previous score card, quote of the day, quick stats, bottom sticky "Start the chat with the patient" bar
- `/chat/:sessionId`: AI patient chat workspace + right panel (case brief + diagnosis submit + score result)
- `/history`, `/leaderboard`, `/insights`, `/settings`: MVP pages wired to backend APIs

## Backend additions (to support frontend)

- Dgraph identity sharing:
  - Added `AppUser` schema fields/type in `backend/app/db/dgraph.py`
  - Added `upsert_user_identity()` (idempotent, no password stored)
  - Auth register/login now sync identity to Dgraph (best-effort)
  - Auth responses include `identity_sync` + `identity_sync_message`; login/register still succeed if Dgraph is down (frontend shows warning toast)
- Random case generation/start:
  - `POST /api/v1/chat/sessions/random` generates a random case on the spot (LLM first, deterministic random fallback), stores/caches it, creates a session
  - Added case generator service and in-memory case cache fallback
- Dashboard/analytics endpoints:
  - `GET /api/v1/dashboard/summary`
  - `GET /api/v1/chat/sessions` (history list)
  - `GET /api/v1/analytics/patterns`

## Animation (user-confirmed)

- Chat entry: vertical "speeding to hospital room" overlay (vertical moving lines/background slide, no zoom), auto-fades; respects `prefers-reduced-motion`.
- Message send: subtle vertical pulse effect.
- Implemented in `frontend/src/index.css` + `ChatWorkspacePage.tsx`.

## Validation

- `python -m pytest backend/tests -q` => 14 passed, 1 warning (existing FastAPI/opentelemetry deprecation warning)
- `npm run build` (frontend) => success

## Notes

- Frontend uses localStorage token (MVP, as confirmed).
- Vite dev server proxies `/api` and `/health` to `http://localhost:8000`.
- Real end-to-end UI smoke with running backend+DBs was not executed in this turn after frontend build (backend tests/build were run).
