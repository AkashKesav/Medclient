from __future__ import annotations

import logging
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class QdrantMemoryStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.client: QdrantClient | None = None

    def connect(self) -> None:
        if not (self.settings.qdrant_url or "").strip():
            logger.info("Qdrant URL not configured; memory features disabled.")
            self.client = None
            return
        try:
            self.client = QdrantClient(url=self.settings.qdrant_url, api_key=self.settings.qdrant_api_key or None)
            self._ensure_collection()
            self._ensure_payload_indexes()
            logger.info("Qdrant connected: %s", self.settings.qdrant_url)
        except Exception as exc:  # noqa: BLE001
            # Keep app bootable in dev when infra is not running.
            logger.warning("Qdrant unavailable (%s). Memory features will degrade gracefully.", exc)
            self.client = None

    def _ensure_collection(self) -> None:
        if not self.client:
            return
        existing = [c.name for c in self.client.get_collections().collections]
        if self.settings.qdrant_collection in existing:
            return
        self.client.create_collection(
            collection_name=self.settings.qdrant_collection,
            vectors_config=qmodels.VectorParams(
                size=self.settings.qdrant_vector_size,
                distance=qmodels.Distance.COSINE,
            ),
        )
        logger.info("Created Qdrant collection: %s", self.settings.qdrant_collection)

    def _ensure_payload_indexes(self) -> None:
        """Index the payload keys that are filtered on.

        Without these, every student_id/kind filter is a linear scan of the collection.
        """
        if not self.client:
            return
        indexes = (
            ("student_id", qmodels.PayloadSchemaType.INTEGER),
            ("kind", qmodels.PayloadSchemaType.KEYWORD),
            ("case_id", qmodels.PayloadSchemaType.KEYWORD),
            ("session_id", qmodels.PayloadSchemaType.INTEGER),
        )
        for field, schema in indexes:
            try:
                self.client.create_payload_index(
                    collection_name=self.settings.qdrant_collection,
                    field_name=field,
                    field_schema=schema,
                )
            except Exception as exc:  # noqa: BLE001
                logger.debug("Payload index for %s not created (may already exist): %s", field, exc)

    def search(
        self,
        *,
        student_id: int,
        query_vector: list[float],
        limit: int = 5,
        kind: str | None = None,
        exclude_session_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Return memory points for a student, filtered and ranked by vector similarity.

        `kind` keeps turn transcripts from competing with scored attempt outcomes for the
        same top-k slots. `exclude_session_id` drops the current session, whose turns are
        already present in the prompt as conversation history.
        """
        if not self.client or not query_vector:
            return []
        try:
            must = [
                qmodels.FieldCondition(
                    key="student_id",
                    match=qmodels.MatchValue(value=student_id),
                )
            ]
            if kind:
                must.append(qmodels.FieldCondition(key="kind", match=qmodels.MatchValue(value=kind)))
            must_not = []
            if exclude_session_id is not None:
                must_not.append(
                    qmodels.FieldCondition(
                        key="session_id",
                        match=qmodels.MatchValue(value=exclude_session_id),
                    )
                )
            query_filter = qmodels.Filter(must=must, must_not=must_not or None)

            # Apply the relevance floor server-side so `limit` returns the best points that
            # actually clear it, instead of a truncated set that is then filtered to nothing.
            min_score = self.settings.memory_min_score
            threshold = min_score if min_score > 0 else None

            # qdrant-client API compatibility: prefer query_points when available.
            if hasattr(self.client, "query_points"):
                res = self.client.query_points(
                    collection_name=self.settings.qdrant_collection,
                    query=query_vector,
                    query_filter=query_filter,
                    limit=limit,
                    score_threshold=threshold,
                    with_payload=True,
                )
                points = res.points
            else:
                points = self.client.search(
                    collection_name=self.settings.qdrant_collection,
                    query_vector=query_vector,
                    query_filter=query_filter,
                    limit=limit,
                    score_threshold=threshold,
                    with_payload=True,
                )

            results: list[dict[str, Any]] = []
            for p in points:
                score = float(getattr(p, "score", 0.0) or 0.0)
                if min_score > 0 and score < min_score:
                    continue
                results.append(
                    {
                        "id": str(p.id),
                        "score": score,
                        "payload": p.payload or {},
                    }
                )
            return results
        except Exception as exc:  # noqa: BLE001
            logger.warning("Qdrant search failed; continuing without memory context: %s", exc)
            return []

    def upsert_memory(self, point_id: str, vector: list[float], payload: dict[str, Any]) -> bool:
        if not self.client:
            return False
        if not vector:
            return False
        try:
            self.client.upsert(
                collection_name=self.settings.qdrant_collection,
                points=[qmodels.PointStruct(id=point_id, vector=vector, payload=payload)],
            )
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Qdrant upsert failed; memory not stored: %s", exc)
            return False


qdrant_store = QdrantMemoryStore()
