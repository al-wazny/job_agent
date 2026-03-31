"""
modules/excel_tracker.py – Verwaltet bewerbungen.xlsx.
Erstellt die Datei automatisch, fügt Einträge hinzu und
aktualisiert das Dashboard-Sheet mit einem Status-Diagramm.
"""

import logging
from datetime import date
from pathlib import Path

import openpyxl
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from config import (
    BEWERBUNGEN_XLSX,
    EXCEL_COLUMNS,
    STATUS_VALUES,
    SHEET_BEWERBUNGEN,
    SHEET_DASHBOARD,
)

logger = logging.getLogger(__name__)

# Farbpalette für den Header
HEADER_FILL  = PatternFill("solid", fgColor="2B579A")   # MS-Blau
HEADER_FONT  = Font(bold=True, color="FFFFFF", size=11)
ALT_ROW_FILL = PatternFill("solid", fgColor="EEF2FB")   # Hellblau für Zebrastreifen

# Status-Farben für die bedingte Formatierung (manuell gesetzt)
STATUS_COLORS = {
    "Beworben":  "C9DAF8",
    "Einladung": "D9EAD3",
    "Interview": "FFF2CC",
    "Angebot":   "B6D7A8",
    "Absage":    "F4CCCC",
}


class ExcelTracker:
    """Lese- und Schreibzugriff auf bewerbungen.xlsx."""

    def __init__(self, path: Path = BEWERBUNGEN_XLSX):
        self.path = Path(path)
        self._ensure_file()

    # ── Öffentliche API ──────────────────────────────────────────────────────

    def add_application(
        self,
        company: str,
        job_title: str,
        location: str,
        status: str = "Beworben",
        salary_range: str = "",
        contact_name: str = "",
        contact_email: str = "",
    ) -> None:
        """Fügt eine neue Bewerbung ein und aktualisiert das Dashboard."""
        if status not in STATUS_VALUES:
            raise ValueError(f"Ungültiger Status: '{status}'. Erlaubt: {STATUS_VALUES}")

        try:
            wb = openpyxl.load_workbook(self.path)
            ws = wb[SHEET_BEWERBUNGEN]

            # Nächste freie Zeile bestimmen
            next_row = ws.max_row + 1

            # Zeilendaten schreiben
            row_data = [
                company,
                job_title,
                location,
                date.today().isoformat(),    # ISO 8601: 2025-06-01
                status,
                salary_range,
                contact_name,
                contact_email,
            ]
            for col_idx, value in enumerate(row_data, start=1):
                cell = ws.cell(row=next_row, column=col_idx, value=value)
                # Zebrastreifen
                if next_row % 2 == 0:
                    cell.fill = ALT_ROW_FILL
                # Status-Farbe in Spalte 5
                if col_idx == 5:
                    color = STATUS_COLORS.get(status)
                    if color:
                        cell.fill = PatternFill("solid", fgColor=color)

            # Dashboard aktualisieren und speichern
            self._update_dashboard(wb)
            wb.save(self.path)
            logger.info(
                "Bewerbung eingetragen: '%s' @ '%s' (Status: %s)",
                job_title, company, status,
            )
        except Exception as exc:
            logger.error("Fehler beim Schreiben in Excel: %s", exc)
            raise

    def update_status(self, company: str, job_title: str, new_status: str) -> bool:
        """
        Aktualisiert den Status einer vorhandenen Bewerbung.
        Gibt True zurück wenn gefunden und aktualisiert, sonst False.
        """
        if new_status not in STATUS_VALUES:
            raise ValueError(f"Ungültiger Status: '{new_status}'")

        try:
            wb = openpyxl.load_workbook(self.path)
            ws = wb[SHEET_BEWERBUNGEN]
            updated = False

            for row in ws.iter_rows(min_row=2):   # Zeile 1 = Header
                # Spalte 1 = Firmenname, Spalte 2 = Jobtitel
                if (
                    str(row[0].value).lower() == company.lower()
                    and str(row[1].value).lower() == job_title.lower()
                ):
                    status_cell = row[4]           # Spalte 5 = Status
                    status_cell.value = new_status
                    color = STATUS_COLORS.get(new_status)
                    if color:
                        status_cell.fill = PatternFill("solid", fgColor=color)
                    updated = True
                    break

            if updated:
                self._update_dashboard(wb)
                wb.save(self.path)
                logger.info("Status aktualisiert: '%s' @ '%s' → %s", job_title, company, new_status)
            else:
                logger.warning("Eintrag nicht gefunden: '%s' @ '%s'", job_title, company)

            return updated
        except Exception as exc:
            logger.error("Fehler beim Status-Update: %s", exc)
            raise

    def load_all(self) -> list[dict]:
        """Gibt alle Bewerbungseinträge als Liste von Dicts zurück."""
        try:
            wb = openpyxl.load_workbook(self.path, read_only=True)
            ws = wb[SHEET_BEWERBUNGEN]
            rows = list(ws.iter_rows(min_row=2, values_only=True))
            return [
                dict(zip(EXCEL_COLUMNS, row))
                for row in rows
                if any(cell is not None for cell in row)
            ]
        except Exception as exc:
            logger.error("Fehler beim Lesen der Bewerbungen: %s", exc)
            return []

    # ── Interne Hilfsmethoden ────────────────────────────────────────────────

    def _ensure_file(self) -> None:
        """Erstellt bewerbungen.xlsx mit korrektem Schema, falls nicht vorhanden."""
        self.path.parent.mkdir(parents=True, exist_ok=True)

        if self.path.exists():
            logger.debug("bewerbungen.xlsx bereits vorhanden.")
            return

        logger.info("Erstelle neue bewerbungen.xlsx …")
        wb = Workbook()

        # ── Tracking-Sheet ───────────────────────────────────────────────────
        ws = wb.active
        ws.title = SHEET_BEWERBUNGEN
        self._write_header(ws)

        # ── Dashboard-Sheet ──────────────────────────────────────────────────
        ws_dash = wb.create_sheet(SHEET_DASHBOARD)
        self._init_dashboard(ws_dash)

        wb.save(self.path)
        logger.info("bewerbungen.xlsx erstellt: %s", self.path)

    def _write_header(self, ws) -> None:
        """Schreibt die Header-Zeile mit Formatierung."""
        thin = Side(style="thin", color="AAAAAA")
        border = Border(left=thin, right=thin, bottom=thin, top=thin)

        for col_idx, col_name in enumerate(EXCEL_COLUMNS, start=1):
            cell = ws.cell(row=1, column=col_idx, value=col_name)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border

        # Spaltenbreiten setzen
        col_widths = [22, 30, 20, 22, 14, 18, 24, 32]
        for i, width in enumerate(col_widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = width

        ws.row_dimensions[1].height = 22
        ws.freeze_panes = "A2"   # Header einfrieren

    def _init_dashboard(self, ws) -> None:
        """Erstellt die leere Statistiktabelle im Dashboard-Sheet."""
        ws["A1"] = "Status"
        ws["B1"] = "Anzahl"
        ws["A1"].font = Font(bold=True)
        ws["B1"].font = Font(bold=True)

        for i, status in enumerate(STATUS_VALUES, start=2):
            ws.cell(row=i, column=1, value=status)
            ws.cell(row=i, column=2, value=0)   # Startwert

    def _update_dashboard(self, wb: Workbook) -> None:
        """
        Zählt die Status-Werte aus dem Tracking-Sheet und
        aktualisiert die Tabelle + das Balkendiagramm im Dashboard.
        """
        ws_data  = wb[SHEET_BEWERBUNGEN]
        ws_dash  = wb[SHEET_DASHBOARD]

        # ── Statusverteilung zählen ──────────────────────────────────────────
        counts = {s: 0 for s in STATUS_VALUES}
        for row in ws_data.iter_rows(min_row=2, values_only=True):
            status_val = row[4]   # Spalte 5 = Status (0-indiziert: Index 4)
            if status_val in counts:
                counts[status_val] += 1

        # Werte in Dashboard-Tabelle schreiben
        for i, status in enumerate(STATUS_VALUES, start=2):
            ws_dash.cell(row=i, column=1, value=status)
            ws_dash.cell(row=i, column=2, value=counts[status])

        # ── Altes Diagramm entfernen ─────────────────────────────────────────
        ws_dash._charts = []   # type: ignore[attr-defined]

        # ── Neues Balkendiagramm erstellen ───────────────────────────────────
        chart = BarChart()
        chart.type    = "col"        # Vertikale Balken
        chart.title   = "Bewerbungsstatus – Übersicht"
        chart.y_axis.title = "Anzahl"
        chart.x_axis.title = "Status"
        chart.style   = 10
        chart.width   = 18
        chart.height  = 12

        # Datenbereiche referenzieren
        n_rows = len(STATUS_VALUES)
        data   = Reference(ws_dash, min_col=2, min_row=1, max_row=n_rows + 1)
        cats   = Reference(ws_dash, min_col=1, min_row=2, max_row=n_rows + 1)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)

        # Datenbeschriftungen einblenden
        chart.dataLabels = DataLabelList()
        chart.dataLabels.showVal = True

        # Diagramm platzieren (Zelle D2)
        ws_dash.add_chart(chart, "D2")
