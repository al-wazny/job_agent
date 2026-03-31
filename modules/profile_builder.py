"""
modules/profile_builder.py – Erstellt das Kandidatenprofil (Single Source of Truth).
Liest lebenslauf.pdf, empfehlungsschreiben.pdf und qa_datenbank.json,
lässt Claude daraus ein strukturiertes Profil-Objekt extrahieren.
"""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from config import (
    LEBENSLAUF_PDF,
    EMPFEHLUNGSSCHREIBEN_PDF,
    QA_DATABASE_JSON,
    SALARY_MIN_EUR,
    SALARY_MAX_EUR,
)
from modules.pdf_reader import extract_text
from modules.llm_client import LLMClient

logger = logging.getLogger(__name__)


@dataclass
class CandidateProfile:
    """Vollständiges, typisiertes Kandidatenprofil."""

    # ── Persönliche Daten ────────────────────────────────────────────────────
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""

    # ── Berufliche Daten ─────────────────────────────────────────────────────
    current_title: str = ""
    years_of_experience: int = 0
    skills: list[str] = field(default_factory=list)
    experience_entries: list[dict] = field(default_factory=list)
    # [{"company": str, "title": str, "duration": str, "description": str}]

    # ── Ausbildung ───────────────────────────────────────────────────────────
    education: list[dict] = field(default_factory=list)
    # [{"institution": str, "degree": str, "field": str, "grade": str, "year": str}]

    # ── Empfehlung ───────────────────────────────────────────────────────────
    recommendation_summary: str = ""

    # ── Präferenzen (aus qa_datenbank.json) ─────────────────────────────────
    salary_expectation_min: int = SALARY_MIN_EUR
    salary_expectation_max: int = SALARY_MAX_EUR
    availability: str = ""
    preferred_work_model: str = ""   # remote / hybrid / onsite
    preferred_industries: list[str] = field(default_factory=list)
    languages: list[dict] = field(default_factory=list)
    # [{"language": str, "level": str}]

    # ── Rohe Q&A (für komplexe Fragen) ──────────────────────────────────────
    qa_raw: dict = field(default_factory=dict)

    def to_prompt_string(self) -> str:
        """Gibt das Profil als strukturierten String für LLM-Prompts aus."""
        return json.dumps(
            {
                "name": self.name,
                "contact": {"email": self.email, "phone": self.phone},
                "current_title": self.current_title,
                "years_of_experience": self.years_of_experience,
                "skills": self.skills,
                "experience": self.experience_entries,
                "education": self.education,
                "recommendation_summary": self.recommendation_summary,
                "languages": self.languages,
                "salary_expectation": f"{self.salary_expectation_min}–{self.salary_expectation_max} € brutto/Monat",
                "availability": self.availability,
                "preferred_work_model": self.preferred_work_model,
                "preferred_industries": self.preferred_industries,
                "qa_extras": self.qa_raw,
            },
            ensure_ascii=False,
            indent=2,
        )


class ProfileBuilder:
    """Liest alle Quelldateien und baut daraus ein CandidateProfile-Objekt."""

    EXTRACT_SYSTEM_PROMPT = """
Du bist ein Datenextraktions-Assistent. Extrahiere aus dem gegebenen Lebenslauf-Text
alle relevanten Informationen und gib sie als JSON-Objekt zurück.
Antworte NUR mit validen JSON, ohne Markdown-Fences, ohne Erklärungen.
Fehlende Felder als leeren String "" oder leeres Array [].

Gewünschte Struktur:
{
  "name": "",
  "email": "",
  "phone": "",
  "location": "",
  "linkedin": "",
  "current_title": "",
  "years_of_experience": 0,
  "skills": [],
  "experience_entries": [
    {"company": "", "title": "", "duration": "", "description": ""}
  ],
  "education": [
    {"institution": "", "degree": "", "field": "", "grade": "", "year": ""}
  ],
  "languages": [
    {"language": "", "level": ""}
  ]
}
""".strip()

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def build(self) -> CandidateProfile:
        """
        Hauptmethode: Liest alle Quelldateien und gibt ein
        vollständiges CandidateProfile zurück.
        """
        logger.info("Lese Quelldateien für Kandidatenprofil …")

        # ── 1. Lebenslauf ────────────────────────────────────────────────────
        cv_text = self._read_pdf(LEBENSLAUF_PDF, "Lebenslauf")

        # ── 2. Empfehlungsschreiben ──────────────────────────────────────────
        rec_text = self._read_pdf(EMPFEHLUNGSSCHREIBEN_PDF, "Empfehlungsschreiben")

        # ── 3. Q&A-Datenbank ─────────────────────────────────────────────────
        qa_data = self._read_qa_json()

        # ── 4. LLM extrahiert strukturierte Daten aus CV-Text ────────────────
        logger.info("Extrahiere Profildaten via Claude …")
        extracted = self.llm.extract_json(
            system=self.EXTRACT_SYSTEM_PROMPT,
            user=f"Lebenslauf-Text:\n\n{cv_text}",
        )

        # ── 5. Profil zusammenbauen ──────────────────────────────────────────
        profile = CandidateProfile(
            name=extracted.get("name", ""),
            email=extracted.get("email", ""),
            phone=extracted.get("phone", ""),
            location=extracted.get("location", ""),
            linkedin=extracted.get("linkedin", ""),
            current_title=extracted.get("current_title", ""),
            years_of_experience=int(extracted.get("years_of_experience", 0)),
            skills=extracted.get("skills", []),
            experience_entries=extracted.get("experience_entries", []),
            education=extracted.get("education", []),
            languages=extracted.get("languages", []),
            recommendation_summary=self._summarize_recommendation(rec_text),
            # Präferenzen aus qa_datenbank.json
            salary_expectation_min=qa_data.get("salary_min", SALARY_MIN_EUR),
            salary_expectation_max=qa_data.get("salary_max", SALARY_MAX_EUR),
            availability=qa_data.get("availability", ""),
            preferred_work_model=qa_data.get("preferred_work_model", ""),
            preferred_industries=qa_data.get("preferred_industries", []),
            qa_raw=qa_data,
        )

        logger.info("Kandidatenprofil erstellt für: %s", profile.name or "(unbekannt)")
        return profile

    # ── Hilfsmethoden ────────────────────────────────────────────────────────

    def _read_pdf(self, path: Path, label: str) -> str:
        try:
            text = extract_text(path)
            logger.debug("%s gelesen (%d Zeichen)", label, len(text))
            return text
        except FileNotFoundError:
            logger.warning("%s nicht gefunden: %s", label, path)
            return ""
        except Exception as exc:
            logger.error("Fehler beim Lesen von %s: %s", label, exc)
            return ""

    def _read_qa_json(self) -> dict:
        try:
            with open(QA_DATABASE_JSON, encoding="utf-8") as f:
                data = json.load(f)
            logger.debug("qa_datenbank.json gelesen (%d Einträge)", len(data))
            return data
        except FileNotFoundError:
            logger.warning("qa_datenbank.json nicht gefunden – verwende Defaults")
            return {}
        except json.JSONDecodeError as exc:
            logger.error("JSON-Fehler in qa_datenbank.json: %s", exc)
            return {}

    def _summarize_recommendation(self, text: str) -> str:
        """Fasst das Empfehlungsschreiben in 2–3 Sätzen zusammen."""
        if not text.strip():
            return ""
        try:
            return self.llm.complete(
                system=(
                    "Fasse das folgende Empfehlungsschreiben in maximal 3 Sätzen "
                    "sachlich zusammen. Nur die Zusammenfassung, kein Kommentar."
                ),
                user=text,
            )
        except Exception as exc:
            logger.warning("Empfehlung konnte nicht zusammengefasst werden: %s", exc)
            return text[:500]  # Rohtext als Fallback
