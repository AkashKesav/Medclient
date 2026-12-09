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
No markdown. Keep it safe and educational.
Use realistic, specific values. Do NOT use placeholder text like "short case title" or "...".

CRITICAL - the TITLE must NOT reveal the diagnosis:
- Describe only the presenting complaint, age and setting.
- NEVER name the condition, syndrome or final diagnosis in the title.
- Bad:  "Community-acquired pneumonia in an older adult"   (states the answer)
- Bad:  "New-onset atrial fibrillation with rapid ventricular response"
- Bad:  "Acute asthma flare in a young adult"
- Good: "Fever and productive cough in an older adult"
- Good: "Fever, cough and pleuritic chest pain"
- Good: "Sudden palpitations in a middle-aged woman"
The `description` and `patient_persona` must not leak the diagnosis either.

Return JSON with this structure (example field names only, diagnosis sits ONLY in "diagnosis"):
{{
  "title": "Fever, cough and pleuritic chest pain",
  "description": "A 45-year-old presents with fever and productive cough for four days, now with sharp pain on inspiration.",
  "diagnosis": "Community-acquired pneumonia",
  "difficulty": "{difficulty}",
  "specialty": "{specialty}",
  "patient_persona": "Fatigued and coughing, but able to answer clearly.",
  "symptoms": ["fever", "productive cough", "pleuritic chest pain"],
  "key_findings": ["symptoms worsening over 3 days", "green sputum"],
  "red_flags": ["confusion", "hypotension", "rapid breathing"],
  "ideal_questions": ["fever and cough timeline", "sputum colour", "breathlessness severity"]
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
            # A title that names the diagnosis hands the student the answer, so reject it
            # rather than shipping it (the failure mode that produced
            # "Community-acquired pneumonia in an older adult").
            if CaseGeneratorService.title_leaks_diagnosis(data["title"], data["diagnosis"]):
                return None
            return data
        except Exception:
            return None

    # Words too generic to count as a diagnosis leak. Note this includes body systems and
    # patient characteristics: "a known diabetic" or "burning urination" describes the
    # presenting context, exactly like "older adult", and does not name the answer.
    _GENERIC = {
        "acute", "chronic", "adult", "adults", "young", "middle-aged", "older", "elderly",
        "child", "teenager", "male", "female", "woman", "man", "patient", "presents",
        "syndrome", "disease", "disorder", "infection", "injury", "exacerbation", "attack",
        "the", "with", "and", "after", "new", "onset", "sudden", "severe", "mild",
        "diabetic", "diabetes", "urinary", "urination", "breath", "breathing", "chest",
        "pain", "fever", "cough", "nausea", "vomiting", "headache", "swelling", "weakness",
        "known", "history", "recurrent", "worsening", "burning", "frequency", "abdominal",
        "pleuritic", "productive", "shortness", "breathlessness", "wheeze",
        # Anatomical/mechanism words that legitimately appear in both the presentation and the
        # diagnosis ("Ankle pain and swelling" vs "Lateral ankle sprain"; "after a long-haul
        # flight" vs "... deep vein thrombosis"). Naming the body part is not the answer.
        "ankle", "knee", "hip", "wrist", "elbow", "shoulder", "back", "neck", "leg", "arm",
        "calf", "thigh", "foot", "hand", "finger", "toe", "abdomen", "abdominal", "groin",
        "flank", "sprain", "strain", "fracture", "basketball", "injury", "travel", "flight",
        "air", "long-haul", "rolling", "rolled", "twisted", "fall", "fell", "sport", "sports",
    }

    @classmethod
    def title_leaks_diagnosis(cls, title: str, diagnosis: str) -> bool:
        """True when the title names the condition, which would reveal the answer."""
        import re

        # Expand common clinical acronyms so "COPD" in one field matches the long form in the
        # other. Without this a title saying "COPD exacerbation" slips past a diagnosis written
        # as "chronic obstructive pulmonary disease".
        acronyms = {
            "copd": "chronic obstructive pulmonary disease",
            "acs": "acute coronary syndrome",
            "uti": "urinary tract infection",
            "dka": "diabetic ketoacidosis",
            "pe": "pulmonary embolism",
            "dvt": "deep vein thrombosis",
            "cva": "cerebrovascular accident stroke",
            "af": "atrial fibrillation",
        }

        def words(text: str) -> set[str]:
            lowered = (text or "").lower()
            for short, long in acronyms.items():
                lowered = re.sub(rf"\b{short}\b", long, lowered)
            return {
                w for w in re.findall(r"[a-z0-9]+", lowered)
                if len(w) > 3 and w not in cls._GENERIC
            }

        t = words(title)
        d = words(diagnosis)
        if not t or not d:
            return False
        # A distinctive diagnosis word appearing in the title is a leak. The threshold of
        # one is deliberate: "pneumonia", "migraine", "appendicitis" are each sufficient.
        leaked = t & d
        return bool(leaked)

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


