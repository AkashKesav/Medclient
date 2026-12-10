"""Rebuild the Dgraph concept graph with canonical concept nodes.

Background: `upsert_case` used to create a fresh blank-node ClinicalConcept per case,
so "shortness of breath" existed once per case (178 nodes for what should be ~98) and
the reverse edges could not be traversed to find related cases. Concepts are now keyed
by `concept_key`, so a single node is shared by every case that mentions it.

This script deletes every ClinicalConcept node and re-upserts every case, which
recreates the canonical set. Safe to run repeatedly: a second run produces the same
count.

Usage (from the backend directory, with the app importable):

    python -m scripts.rebuild_concept_graph

or directly:

    python scripts/rebuild_concept_graph.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.dgraph import dgraph_store  # noqa: E402


def main() -> int:
    dgraph_store.connect()
    if dgraph_store.client is None:
        print("Dgraph is not reachable; nothing to rebuild.")
        return 1

    before = dgraph_store.count_concepts()
    print(f"concept nodes before: {before}")

    if not dgraph_store.delete_all_concepts():
        print("Failed to delete existing concept nodes; aborting before re-upsert.")
        return 1

    cases: list[dict] = []
    seen: set[str] = set()

    # Generated cases live in Postgres; seed cases live in code.
    from sqlalchemy import select

    from app.db.postgres import SessionLocal
    from app.models.generated_case import GeneratedCase

    with SessionLocal() as db:
        for row in db.scalars(select(GeneratedCase)).all():
            payload = row.payload or {}
            cid = str(payload.get("case_id") or "")
            if cid and cid not in seen:
                seen.add(cid)
                cases.append(payload)

    from app.services.case_data import DEFAULT_CASES

    for case in DEFAULT_CASES:
        cid = str(case.get("case_id") or "")
        if cid and cid not in seen:
            seen.add(cid)
            cases.append(case)

    ok = 0
    for case in cases:
        if dgraph_store.upsert_case(case):
            ok += 1

    after = dgraph_store.count_concepts()
    print(f"cases re-upserted: {ok}/{len(cases)}")
    print(f"concept nodes after: {after}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
