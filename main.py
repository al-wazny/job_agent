"""
main.py – Einstiegspunkt des Job-Agenten.
Orchestriert: Profil → Suche → Duplikat-Check → Bewerben → Tracken.
"""

import asyncio
import logging
import os
from pathlib import Path

# .env laden (falls python-dotenv installiert ist)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # Ohne dotenv: Umgebungsvariablen müssen manuell gesetzt sein

from config import AGENT_DATA_DIR, LOG_FILE
from modules.logger import setup_logger
from modules.llm_client import LLMClient
from modules.profile_builder import ProfileBuilder
from modules.job_searcher import JobSearcher
from modules.application_handler import ApplicationHandler
from modules.excel_tracker import ExcelTracker
from modules.duplicate_checker import DuplicateChecker


async def run_agent() -> None:
    # ── Logging einrichten ───────────────────────────────────────────────────
    logger = setup_logger(LOG_FILE)
    logger.info("=" * 60)
    logger.info("Job-Agent gestartet")
    logger.info("=" * 60)

    # ── API-Key-Prüfung ──────────────────────────────────────────────────────
    if not os.environ.get("ANTHROPIC_API_KEY"):
        logger.error("ANTHROPIC_API_KEY nicht gesetzt. Bitte .env befüllen.")
        raise EnvironmentError("ANTHROPIC_API_KEY fehlt.")

    # ── Datenpfad prüfen ─────────────────────────────────────────────────────
    data_dir = Path(AGENT_DATA_DIR)
    if not data_dir.exists():
        logger.error("Verzeichnis nicht gefunden: %s", data_dir)
        raise FileNotFoundError(
            f"Bitte lege das Verzeichnis an und füge Quelldateien hinzu:\n  {data_dir}"
        )

    # ── Kern-Instanzen erstellen ─────────────────────────────────────────────
    llm     = LLMClient()
    tracker = ExcelTracker()           # Erstellt bewerbungen.xlsx automatisch

    # ── Schritt 1: Kandidatenprofil aufbauen ─────────────────────────────────
    logger.info("SCHRITT 1/3 – Kandidatenprofil aufbauen")
    builder = ProfileBuilder(llm)
    profile = builder.build()
    logger.info(
        "Profil geladen: %s | %d Skills | %d Jahre Erfahrung",
        profile.name,
        len(profile.skills),
        profile.years_of_experience,
    )

    # ── Schritt 2: Stellen suchen ────────────────────────────────────────────
    logger.info("SCHRITT 2/3 – Stellensuche auf StepStone / Indeed / XING")
    searcher = JobSearcher(profile)
    jobs     = await searcher.search_all()

    if not jobs:
        logger.warning("Keine passenden Stellen gefunden. Agent beendet.")
        return

    logger.info("%d geo-gefilterte Stellen gefunden.", len(jobs))

    # ── Schritt 3: Duplikat-Check + Bewerben ─────────────────────────────────
    logger.info("SCHRITT 3/3 – Bewerbungen versenden")
    dup_checker = DuplicateChecker(tracker)
    handler     = ApplicationHandler(profile, llm, tracker)

    stats = {"ok": 0, "skip_dup": 0, "abort": 0, "error": 0}

    for i, job in enumerate(jobs, start=1):
        logger.info("[%d/%d] %s", i, len(jobs), job)

        # Bereits beworben? → überspringen
        if dup_checker.is_duplicate(job):
            logger.info("  → Duplikat, übersprungen.")
            stats["skip_dup"] += 1
            continue

        success = await handler.apply(job)

        if success:
            dup_checker.mark_applied(job)   # In-Memory-Cache aktualisieren
            stats["ok"] += 1
        else:
            stats["abort"] += 1

        # Höfliche Pause zwischen Bewerbungen
        await asyncio.sleep(4)

    # ── Abschlussbericht ─────────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("Agent abgeschlossen.")
    logger.info("  Erfolgreich beworben  : %d", stats["ok"])
    logger.info("  Duplikate übersprungen: %d", stats["skip_dup"])
    logger.info("  Abgebrochen/Fehler    : %d", stats["abort"] + stats["error"])
    logger.info("  Excel-Datei           : %s", tracker.path)
    logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_agent())
