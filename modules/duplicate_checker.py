"""
modules/duplicate_checker.py – Verhindert Doppelbewerbungen.
Prüft ob eine Stelle bereits in bewerbungen.xlsx eingetragen ist.
"""

import logging
from modules.excel_tracker import ExcelTracker
from modules.models import JobListing

logger = logging.getLogger(__name__)


class DuplicateChecker:
    """
    Hält eine In-Memory-Menge bereits beworbener Stellen
    (Firmenname + Jobtitel, lowercased) für schnelle O(1)-Lookups.
    Wird einmalig aus der Excel-Datei befüllt.
    """

    def __init__(self, tracker: ExcelTracker):
        self._seen: set[str] = set()
        self._load_from_tracker(tracker)

    def _load_from_tracker(self, tracker: ExcelTracker) -> None:
        """Liest alle vorhandenen Einträge aus der Excel-Datei."""
        try:
            rows = tracker.load_all()
            for row in rows:
                key = self._make_key(
                    row.get("Firmenname", ""),
                    row.get("Jobtitel", ""),
                )
                self._seen.add(key)
            logger.debug(
                "DuplicateChecker: %d vorhandene Bewerbungen geladen.", len(self._seen)
            )
        except Exception as exc:
            logger.warning("DuplicateChecker konnte Excel nicht lesen: %s", exc)

    def is_duplicate(self, job: JobListing) -> bool:
        """Gibt True zurück wenn die Stelle bereits beworben wurde."""
        key = self._make_key(job.company, job.title)
        if key in self._seen:
            logger.debug("Duplikat übersprungen: '%s' @ '%s'", job.title, job.company)
            return True
        return False

    def mark_applied(self, job: JobListing) -> None:
        """Markiert eine Stelle als beworben (in-memory, ohne Excel-Schreibzugriff)."""
        self._seen.add(self._make_key(job.company, job.title))

    @staticmethod
    def _make_key(company: str, title: str) -> str:
        return f"{company.strip().lower()}|{title.strip().lower()}"
