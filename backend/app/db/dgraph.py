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
# Relationship edges (Case -> clinical concept nodes)
has_symptom: [uid] @reverse .
has_finding: [uid] @reverse .
has_red_flag: [uid] @reverse .
has_ideal_question: [uid] @reverse .

# Clinical concept node fields
concept_name: string @index(exact, term) .
concept_kind: string @index(exact) .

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
    has_symptom
    has_finding
    has_red_flag
    has_ideal_question
}

type ClinicalConcept {
    concept_name
    concept_kind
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
            self._backfill_case_relationships()
            logger.info("Dgraph connected: %s", self.settings.dgraph_addr)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Dgraph unavailable (%s). Case graph will use fallback stub.", exc)
            self.client = None

    def _backfill_case_relationships(self) -> None:
        """Add concept/relationship edges for existing cases that were created before graph links existed."""
        if not self.client:
            return
        q = """{ cases(func: type(Case), first: 100) { case_id has_symptom { uid } has_finding { uid } has_red_flag { uid } has_ideal_question { uid } } }"""
        txn = self.client.txn(read_only=True)
        try:
            res = txn.query(q)
            data = json.loads(res.json)
            cases = data.get('cases', [])
        except Exception:
            return
        finally:
            txn.discard()
        # If a case has no relationship edges but exists, re-upsert from known defaults by matching case_id.
        from app.services.case_data import DEFAULT_CASES
        default_by_id = {c['case_id']: c for c in DEFAULT_CASES}
        for c in cases:
            if c.get('has_symptom') or c.get('has_finding') or c.get('has_red_flag') or c.get('has_ideal_question'):
                continue
            cid = c.get('case_id')
            src = default_by_id.get(cid)
            if src:
                try:
                    self.upsert_case(src)
                except Exception:
                    pass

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
        """Upsert a case node by case_id and link symptom/finding/red-flag/question concept nodes.
        Relationships are materialized as edges to ClinicalConcept nodes (key factors) for graph analysis.
        """
        if not self.client:
            return False
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            return False
        existing = self.get_case(case_id)
        uid = existing.get("uid") if isinstance(existing, dict) and existing.get("uid") else f"_:case_{case_id}"

        def concept_edges(kind: str, values: Any) -> list[dict[str, Any]]:
            if not isinstance(values, list):
                values = [values] if values else []
            edges: list[dict[str, Any]] = []
            seen: set[str] = set()
            for i, v in enumerate(values[:12]):
                name = str(v or "").strip()
                if not name:
                    continue
                key = name.lower()
                if key in seen:
                    continue
                seen.add(key)
                edges.append({
                    "uid": f"_:c_{case_id}_{kind}_{i}",
                    "dgraph.type": "ClinicalConcept",
                    "concept_name": name,
                    "concept_kind": kind,
                })
            return edges

        payload: dict[str, Any] = {"uid": uid, "dgraph.type": "Case", **case, "case_id": case_id}
        symptom_edges = concept_edges("symptom", case.get("symptoms", []))
        finding_edges = concept_edges("finding", case.get("key_findings", []))
        red_flag_edges = concept_edges("red_flag", case.get("red_flags", []))
        question_edges = concept_edges("ideal_question", case.get("ideal_questions", []))
        if symptom_edges:
            payload["has_symptom"] = symptom_edges
        if finding_edges:
            payload["has_finding"] = finding_edges
        if red_flag_edges:
            payload["has_red_flag"] = red_flag_edges
        if question_edges:
            payload["has_ideal_question"] = question_edges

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

    def get_cases(self, case_ids: list[str]) -> list[dict[str, Any]]:
        """Fetch many cases in a single Dgraph query.

        Dgraph has no list form of `eq`, so this issues one query with an OR block of
        `eq(case_id, $idN)` filters. One round-trip regardless of how many ids are requested.
        """
        if not self.client:
            return []
        ids = [str(c) for c in dict.fromkeys(case_ids) if c]
        if not ids:
            return []

        variables = {f"$id{i}": cid for i, cid in enumerate(ids)}
        var_decls = ", ".join(f"$id{i}: string" for i in range(len(ids)))
        filters = " OR ".join(f"eq(case_id, $id{i})" for i in range(len(ids)))
        query = f"""
        query GetCases({var_decls}) {{
          cases(func: has(case_id), first: {len(ids) * 4}) @filter({filters}) {{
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
          }}
        }}
        """
        txn = self.client.txn(read_only=True)
        try:
            res = txn.query(query, variables=variables)
            data = json.loads(res.json)
            return data.get("cases", []) or []
        except Exception as exc:  # noqa: BLE001
            logger.warning("Dgraph batch case fetch failed: %s", exc)
            return []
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
            has_symptom { uid concept_name concept_kind }
            has_finding { uid concept_name concept_kind }
            has_red_flag { uid concept_name concept_kind }
            has_ideal_question { uid concept_name concept_kind }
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
