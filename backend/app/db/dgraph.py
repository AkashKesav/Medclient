from __future__ import annotations

import json
import logging
from typing import Any

import pydgraph

from app.core.config import get_settings

logger = logging.getLogger(__name__)

CASE_SCHEMA = """
case_id: string @index(exact) .
title: string @index(term) .
description: string .
diagnosis: string @index(term) .
difficulty: string @index(exact) .
specialty: string @index(term) .
symptoms: [string] .
key_findings: [string] .
red_flags: [string] .
ideal_questions: [string] .
patient_persona: string .

type Case {
    case_id
    title
    description
    diagnosis
    difficulty
    specialty
    symptoms
    key_findings
    red_flags
    ideal_questions
    patient_persona
}

app_user_id: string @index(exact) .
email: string @index(exact) .
name: string @index(term) .
role: string @index(exact) .
created_at: string .

type AppUser {
    app_user_id
    email
    name
    role
    created_at
}
"""


class DgraphStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.client: pydgraph.DgraphClient | None = None
        self._stub: pydgraph.DgraphClientStub | None = None

    def connect(self) -> None:
        if not (self.settings.dgraph_addr or "").strip():
            logger.info("Dgraph address not configured; using fallback case data / degraded identity sync.")
            self.client = None
            return
        try:
            self._stub = pydgraph.DgraphClientStub(self.settings.dgraph_addr)
            self.client = pydgraph.DgraphClient(self._stub)
            self._ensure_schema()
            self._ensure_seed_case()
            logger.info("Dgraph connected: %s", self.settings.dgraph_addr)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Dgraph unavailable (%s). Case graph will use fallback stub.", exc)
            self.client = None

    def close(self) -> None:
        if self._stub:
            try:
                self._stub.close()
            except Exception:  # noqa: BLE001
                pass
            finally:
                self._stub = None
                self.client = None

    def _ensure_schema(self) -> None:
        if not self.client:
            return
        op = pydgraph.Operation(schema=CASE_SCHEMA)
        self.client.alter(op)

    def _ensure_seed_case(self) -> None:
        """Seed default cases so the boilerplate flow works end-to-end."""
        if not self.client:
            return
        from app.services.case_data import DEFAULT_CASES

        for idx, case in enumerate(DEFAULT_CASES, start=1):
            existing = self.get_case(case["case_id"])
            if existing:
                continue
            txn = self.client.txn()
            try:
                payload = {"uid": f"_:case{idx}", "dgraph.type": "Case", **case}
                txn.mutate(set_obj=payload)
                txn.commit()
                logger.info("Seeded Dgraph case: %s", case["case_id"])
            finally:
                txn.discard()

    def upsert_user_identity(self, user: dict[str, Any]) -> dict[str, Any]:
        """Create or update an AppUser identity node in Dgraph (no password).

        Returns a small status payload for API/UI notification handling.
        """
        if not self.client:
            return {
                "ok": False,
                "status": "degraded",
                "message": "Identity sync unavailable (Dgraph not connected).",
            }

        app_user_id = str(user["user_id"])
        query = """
        query GetUser($app_user_id: string) {
          u(func: eq(app_user_id, $app_user_id), first: 1) {
            uid
            app_user_id
          }
        }
        """
        txn = self.client.txn(read_only=True)
        try:
            res = txn.query(query, variables={"$app_user_id": app_user_id})
            data = json.loads(res.json)
            existing = (data.get("u") or [None])[0]
        finally:
            txn.discard()

        uid = existing.get("uid") if isinstance(existing, dict) else f"_:user_{app_user_id}"
        payload = {
            "uid": uid,
            "dgraph.type": "AppUser",
            "app_user_id": app_user_id,
            "email": str(user.get("email", "")),
            "name": str(user.get("name", "")),
            "role": str(user.get("role", "student")),
            "created_at": str(user.get("created_at", "")),
        }

        mutation = self.client.txn()
        try:
            mutation.mutate(set_obj=payload)
            mutation.commit()
            return {"ok": True, "status": "ok", "message": "Identity synced to Dgraph."}
        except Exception as exc:  # noqa: BLE001
            logger.warning("Dgraph user identity upsert failed: %s", exc)
            return {
                "ok": False,
                "status": "degraded",
                "message": "Signed in, but identity sync to Dgraph failed.",
            }
        finally:
            mutation.discard()

    def upsert_case(self, case: dict[str, Any]) -> bool:
        """Upsert a case node by case_id. Used for random case generation."""
        if not self.client:
            return False
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            return False
        existing = self.get_case(case_id)
        uid = existing.get("uid") if isinstance(existing, dict) and existing.get("uid") else f"_:case_{case_id}"
        payload = {"uid": uid, "dgraph.type": "Case", **case, "case_id": case_id}
        txn = self.client.txn()
        try:
            txn.mutate(set_obj=payload)
            txn.commit()
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Dgraph case upsert failed for %s: %s", case_id, exc)
            return False
        finally:
            txn.discard()

    def get_case(self, case_id: str) -> dict[str, Any] | None:
        if not self.client:
            return None
        query = """
        query GetCase($case_id: string) {
          case(func: eq(case_id, $case_id), first: 1) {
            uid
            case_id
            title
            description
            diagnosis
            difficulty
            specialty
            symptoms
            key_findings
            red_flags
            ideal_questions
            patient_persona
          }
        }
        """
        txn = self.client.txn(read_only=True)
        try:
            res = txn.query(query, variables={"$case_id": case_id})
            data = json.loads(res.json)
            cases = data.get("case", [])
            return cases[0] if cases else None
        finally:
            txn.discard()

    def list_cases(self) -> list[dict[str, Any]]:
        if not self.client:
            return []
        query = """
        {
          cases(func: type(Case), first: 50) {
            case_id
            title
            description
            diagnosis
            difficulty
            specialty
          }
        }
        """
        txn = self.client.txn(read_only=True)
        try:
            res = txn.query(query)
            data = json.loads(res.json)
            return data.get("cases", [])
        finally:
            txn.discard()


dgraph_store = DgraphStore()
