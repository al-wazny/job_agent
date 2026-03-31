"""
modules/logger.py – Zentrales Logging für den gesamten Agenten.
Schreibt gleichzeitig in Konsole und in agent.log.
"""

import logging
import sys
from pathlib import Path


def setup_logger(log_file: Path) -> logging.Logger:
    """
    Richtet einen Logger ein, der in Datei UND Konsole schreibt.
    Wird einmalig in main.py aufgerufen; alle anderen Module
    rufen einfach logging.getLogger(__name__) auf.
    """
    log_file.parent.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    # ── Datei-Handler (vollständig, inkl. DEBUG) ─────────────────────────────
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    # ── Konsolen-Handler (nur INFO+) ─────────────────────────────────────────
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    root.addHandler(ch)

    return logging.getLogger("job_agent")
