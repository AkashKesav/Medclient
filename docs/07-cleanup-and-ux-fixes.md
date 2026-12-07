# 07 - Cleanup and UX Fixes

Date: 2026-12-07

## Cleanup / stubs

- Removed duplicate public_case() from case_generator_service.py; case routes use CaseService.public_case() only.
- Public case payload now consistently hides diagnosis and internal rubric clues (symptoms/key_findings/red_flags/ideal_questions) in list/get endpoints.
- Fixed random-case opening message to avoid leaking case title/placeholder text.
- Reworded LLM/embedding fallback labels from "mock" to "local fallback" in code paths/messages (behavior unchanged; still no fake external calls).

## UI fixes

- App shell layout changed from centered framed window to full-page layout (fits the website viewport).
- Chat page layout made full-height/viewport-safe; chat column uses min-height-safe flex so the message list scrolls inside the pane (fixes background cut/overflow feeling).
- Reworked animations (still vertical, no zoom): softer corridor/room-entry overlay and a short send pulse that auto-clears.
- Cleaned placeholder-like case-brief text in chat UI and improved empty-chat state.

## Validation

- python -m pytest backend/tests -q => 14 passed, 1 warning (existing FastAPI/opentelemetry deprecation warning)
- rontend npm run build => success

## Notes

- Docker was stopped by user during this pass; no live DB-backed smoke run performed.
