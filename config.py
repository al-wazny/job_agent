"""
config.py – Zentrale Konfiguration für den Job-Agenten.
Alle Pfade, Konstanten und Einstellungen an einem Ort.
"""

from pathlib import Path

# ── Verzeichnisse ────────────────────────────────────────────────────────────
BASE_DIR        = Path(__file__).parent
AGENT_DATA_DIR  = BASE_DIR / "agent_data"
LOG_FILE        = BASE_DIR / "logs" / "agent.log"

# ── Eingabedateien ───────────────────────────────────────────────────────────
LEBENSLAUF_PDF          = AGENT_DATA_DIR / "lebenslauf.pdf"
EMPFEHLUNGSSCHREIBEN_PDF = AGENT_DATA_DIR / "empfehlungsschreiben.pdf"
QA_DATABASE_JSON        = AGENT_DATA_DIR / "qa_datenbank.json"
BEWERBUNGEN_XLSX        = AGENT_DATA_DIR / "bewerbungen.xlsx"

# ── Jobsuche ─────────────────────────────────────────────────────────────────
CITIES          = ["Berlin", "Hamburg"]   # Erweiterbar
RADIUS_KM       = 20                      # Maximaler Umkreis in km
MAX_RADIUS_M    = RADIUS_KM * 1000        # Für Geo-Berechnungen (Meter)

# Zielplattformen
JOB_PLATFORMS = {
    "stepstone": "https://www.stepstone.de",
    "indeed":    "https://de.indeed.com",
    "xing":      "https://www.xing.com/jobs",
}

# ── Gehaltsrahmen ────────────────────────────────────────────────────────────
SALARY_MIN_EUR  = 2_500   # brutto / Monat
SALARY_MAX_EUR  = 3_500

# ── LLM ─────────────────────────────────────────────────────────────────────
ANTHROPIC_MODEL     = "claude-sonnet-4-20250514"
LLM_MAX_TOKENS      = 1_024
LLM_TEMPERATURE     = 0.2   # Niedrig → deterministisch / faktentreu

# ── Browser ──────────────────────────────────────────────────────────────────
BROWSER_HEADLESS    = True   # False zum Debuggen
BROWSER_TIMEOUT_MS  = 30_000
BROWSER_SLOW_MO_MS  = 150    # Verzögerung zwischen Aktionen (Anti-Bot)

# ── Excel-Sheet-Namen ────────────────────────────────────────────────────────
SHEET_BEWERBUNGEN   = "Bewerbungen"
SHEET_DASHBOARD     = "Dashboard"

# Spaltenreihenfolge im Tracking-Sheet
EXCEL_COLUMNS = [
    "Firmenname",
    "Jobtitel",
    "Standort",
    "Datum der Bewerbung",
    "Status",
    "Gehaltsspanne",
    "Kontaktperson Name",
    "Kontaktperson E-Mail",
]

# Erlaubte Status-Werte (Enum-Ersatz für openpyxl)
STATUS_VALUES = ["Beworben", "Einladung", "Interview", "Angebot", "Absage"]
