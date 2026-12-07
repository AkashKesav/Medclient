from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure `app` package is importable when running tests from repo root.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Safe defaults for tests (no real secrets).
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key")
os.environ.setdefault("OPENROUTER_API_KEY", "")
os.environ.setdefault("AUTO_CREATE_TABLES", "false")
os.environ.setdefault("EMBEDDING_PROVIDER", "disabled")
