from __future__ import annotations

import json
import random
import uuid
from typing import Any

from app.db.dgraph import dgraph_store
from app.services.case_data import DEFAULT_CASES
from app.services.case_service import CaseService
from app.services.llm_service import llm_service


SPECIALTIES = ["cardiology", "respiratory", "infectious disease", "neurology", "gastroenterology", "endocrinology"]
DIFFICULTIES = ["beginner", "intermediate"]


class CaseGeneratorService:
    @staticmethod
    async def generate_random_case(
        *, exclude_titles: set[str] | None = None, db: Any = None
    ) -> dict[str, Any]:
        """Generate a case on the spot (LLM first, deterministic random fallback)."""
        case = await CaseGeneratorService._generate_with_llm(exclude_titles=exclude_titles)
        if not case:
            case = CaseGeneratorService._generate_fallback(exclude_titles=exclude_titles)
        case.setdefault("case_id", f"case-rand-{uuid.uuid4().hex[:10]}")
        # Persist so the case still resolves after a restart even if the Dgraph write fails;
        # otherwise the session later scores against a phantom case.
        CaseService.cache_case(case, db=db)
        try:
            dgraph_store.upsert_case(case)
        except Exception:
            pass
        return case

    @staticmethod
    async def _generate_with_llm(*, exclude_titles: set[str] | None = None) -> dict[str, Any] | None:
        specialty = random.choice(SPECIALTIES)
        difficulty = random.choice(DIFFICULTIES)
        exclude_titles = {t.lower().strip() for t in (exclude_titles or set())}
        prompt = f"""
Generate ONE realistic medical training case as strict JSON only.
No markdown. No diagnosis leakage in description. Keep it safe and educational.
Use realistic, specific values. Do NOT use placeholder text like "short case title" or "...".

Return JSON with this structure (example field names only):
{{
  "title": "Acute asthma flare in a young adult",
  "description": "A 22-year-old presents with sudden wheeze and breathlessness after a recent cold.",
  "diagnosis": "Acute asthma exacerbation",
  "difficulty": "{difficulty}",
  "specialty": "{specialty}",
  "patient_persona": "Anxious, speaks in short sentences, cooperative.",
  "symptoms": ["wheeze", "shortness of breath"],
  "key_findings": ["uses accessory muscles", "history of asthma"],
  "red_flags": ["cannot complete full sentences"],
  "ideal_questions": ["When did symptoms start?", "Have you had asthma before?"]
}}
""".strip()
        try:
            raw = await llm_service.generate(
                [{"role": "system", "content": "Return strict JSON only."}, {"role": "user", "content": prompt}],
                temperature=0.8,
                max_tokens=900,
            )
            start, end = raw.find("{"), raw.rfind("}")
            if start == -1 or end <= start:
                return None
            data = json.loads(raw[start : end + 1])
            required = ["title", "description", "diagnosis", "difficulty", "specialty", "patient_persona", "symptoms", "key_findings", "red_flags", "ideal_questions"]
            if not all(k in data and data[k] for k in required):
                return None
            data["case_id"] = f"case-rand-{uuid.uuid4().hex[:10]}"
            # normalize list fields
            for k in ["symptoms", "key_findings", "red_flags", "ideal_questions"]:
                if isinstance(data[k], str):
                    data[k] = [data[k]]
                data[k] = [str(x) for x in data[k]][:8]
            for k in ["title", "description", "diagnosis", "difficulty", "specialty", "patient_persona"]:
                data[k] = str(data[k]).strip()

            bad_placeholders = {"short case title", "ground truth diagnosis", "brief persona", "..."}
            if data["title"].strip().lower() in bad_placeholders or len(data["title"]) < 8:
                return None
            return data
        except Exception:
            return None

    @staticmethod
    def _generate_fallback(exclude_titles: set[str] | None = None) -> dict[str, Any]:
        exclude_titles = {t.lower().strip() for t in (exclude_titles or set())}
        pool = [c for c in DEFAULT_CASES if c.get("title","").lower().strip() not in exclude_titles] or list(DEFAULT_CASES)
        base = random.choice(pool).copy()
        age = random.choice([19, 24, 33, 42, 52, 61, 68])
        sex = random.choice(["woman", "man", "person"])
        onset = random.choice(["this morning", "two hours ago", "last night", "over the past day", "for the past 2 days"])
        trigger = random.choice(["after mild exertion", "after a meal", "at rest", "after a recent cold", "without a clear trigger"])
        # Keep the base title stable: recent-case exclusion compares titles, so varying it
        # here would defeat deduplication and repeat the same diagnosis back-to-back.
        case = {
            **base,
            "case_id": f"case-rand-{uuid.uuid4().hex[:10]}",
            "description": f"A {age}-year-old {sex} presents {onset} {trigger}. Student must take history and propose a diagnosis.",
        }
        # small random symptom shuffle to make it feel "on the spot"
        symptoms = list(case.get("symptoms", []))
        random.shuffle(symptoms)
        case["symptoms"] = symptoms
        return case


