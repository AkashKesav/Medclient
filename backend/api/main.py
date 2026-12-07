"""Deprecated entrypoint.

Use the new app:
    uvicorn app.main:app --reload --port 8000
Run this command from the `backend/` directory.
"""

from app.main import app  # re-export for backward compatibility

__all__ = ["app"]
