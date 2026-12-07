from __future__ import annotations

import hashlib
import logging
from typing import List

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Embedding provider abstraction for memory vectors.

    Supports:
    - openrouter: OpenAI-compatible /embeddings endpoint via OpenRouter
    - mock: deterministic local hash-based vectors (for local dev without embedding credits)
    - disabled: no embeddings
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def enabled(self) -> bool:
        return self.settings.embedding_provider.lower() not in {"disabled", "none", "off"}

    @property
    def dimensions(self) -> int:
        return self.settings.embedding_dimensions

    async def embed_text(self, text: str) -> List[float]:
        provider = self.settings.embedding_provider.lower().strip()
        text = (text or "").strip()
        if not text or not self.enabled:
            return []

        if provider == "mock":
            return self._mock_embedding(text)

        if provider == "openrouter":
            if not self.settings.openrouter_api_key:
                logger.info("Embedding provider=openrouter but OPENROUTER_API_KEY is missing; skipping embedding.")
                return []
            return await self._embed_openrouter(text)

        logger.warning("Unknown embedding provider '%s'; skipping embedding.", provider)
        return []

    async def _embed_openrouter(self, text: str) -> List[float]:
        url = f"{self.settings.openrouter_base_url.rstrip('/')}/embeddings"
        headers = {
            "Authorization": f"Bearer {self.settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:3000",
            "X-Title": self.settings.app_name,
        }
        payload = {
            "model": self.settings.openrouter_embedding_model,
            "input": text,
        }
        try:
            async with httpx.AsyncClient(timeout=self.settings.embedding_timeout_seconds) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
            vector = data["data"][0]["embedding"]
            if not isinstance(vector, list):
                return []
            # Safety: enforce configured dimensions when possible.
            if len(vector) != self.settings.embedding_dimensions:
                logger.warning(
                    "Embedding dimension mismatch (got %s, expected %s). Check EMBEDDING_DIMENSIONS/QDRANT_VECTOR_SIZE.",
                    len(vector),
                    self.settings.embedding_dimensions,
                )
            return [float(x) for x in vector]
        except Exception as exc:  # noqa: BLE001
            logger.warning("Embedding request failed; continuing without memory write/search vector: %s", exc)
            return []

    def _mock_embedding(self, text: str) -> List[float]:
        # Deterministic pseudo-embedding for local dev/testing (not semantically meaningful).
        # Produces a stable vector of configured dimension in [0, 1].
        dim = max(8, int(self.settings.embedding_dimensions))
        out: List[float] = []
        seed = text.encode("utf-8")
        counter = 0
        while len(out) < dim:
            h = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
            for b in h:
                out.append(b / 255.0)
                if len(out) >= dim:
                    break
            counter += 1
        return out


embedding_service = EmbeddingService()
