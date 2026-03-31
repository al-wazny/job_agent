"""
modules/salary_calculator.py – Berechnet eine dynamische Gehaltsvorstellung.
Passt den Betrag auf Basis von Stellenmerkmalen an.
"""

import logging
from config import SALARY_MIN_EUR, SALARY_MAX_EUR

logger = logging.getLogger(__name__)

# Schlüsselwörter, die auf höhere Verantwortung / Qualifikation hinweisen
SENIORITY_KEYWORDS = [
    "senior", "lead", "leiter", "leiterin", "manager", "head of",
    "principal", "architect", "teamleiter", "teamleiterin", "spezialist",
]

JUNIOR_KEYWORDS = [
    "junior", "trainee", "werkstudent", "praktikant", "berufseinsteiger",
    "entry", "graduate",
]


def compute_salary(job_title: str, job_description: str, profile_years: int) -> int:
    """
    Gibt einen Gehaltswunsch in € zurück, angepasst an:
    - Stellentitel (Senior/Junior/Standard)
    - Aufgabenbereich aus der Beschreibung
    - Erfahrungsjahre des Kandidaten

    Bleibt immer innerhalb des konfigurierten SALARY_MIN / SALARY_MAX.
    """
    title_lower       = job_title.lower()
    description_lower = job_description.lower()
    combined          = title_lower + " " + description_lower

    # ── Basissalary: Mitte des Bandes ────────────────────────────────────────
    base = (SALARY_MIN_EUR + SALARY_MAX_EUR) / 2   # 3.000 €

    # ── Senioritäts-Zuschlag / -Abschlag ────────────────────────────────────
    if any(kw in combined for kw in SENIORITY_KEYWORDS):
        base = SALARY_MAX_EUR           # Maximalwert für Senior-Stellen
        logger.debug("Senior-Keywords gefunden → Gehalt: %d €", base)
    elif any(kw in combined for kw in JUNIOR_KEYWORDS):
        base = SALARY_MIN_EUR           # Minimalwert für Junior-Stellen
        logger.debug("Junior-Keywords gefunden → Gehalt: %d €", base)

    # ── Erfahrungs-Korridor (+100 € pro Jahr ab 2 Jahren) ───────────────────
    experience_bonus = max(0, (profile_years - 2)) * 100
    adjusted = base + experience_bonus

    # ── Auf erlaubtes Band kappen ────────────────────────────────────────────
    final = int(max(SALARY_MIN_EUR, min(SALARY_MAX_EUR, adjusted)))
    logger.debug(
        "Gehaltsberechnung: Basis=%.0f + Erfahrung=%d → Final=%d €",
        base, experience_bonus, final,
    )
    return final
