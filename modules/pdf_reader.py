"""
modules/pdf_reader.py – Liest Text aus PDF-Dateien.
Primär: pdfplumber (gut für strukturierten Text)
Fallback: pymupdf (schneller bei komplexen Layouts)
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def extract_text(pdf_path: Path) -> str:
    """
    Extrahiert den vollständigen Text einer PDF-Datei.
    Versucht zuerst pdfplumber, dann pymupdf als Fallback.
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF nicht gefunden: {pdf_path}")

    # ── Versuch 1: pdfplumber ────────────────────────────────────────────────
    try:
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
        text = "\n".join(pages).strip()
        if text:
            logger.debug("pdfplumber: %d Zeichen aus '%s'", len(text), pdf_path.name)
            return text
        logger.debug("pdfplumber lieferte leeren Text, versuche pymupdf …")
    except ImportError:
        logger.debug("pdfplumber nicht verfügbar, versuche pymupdf …")
    except Exception as exc:
        logger.warning("pdfplumber-Fehler (%s): %s", pdf_path.name, exc)

    # ── Versuch 2: pymupdf (fitz) ────────────────────────────────────────────
    try:
        import fitz  # pymupdf
        doc = fitz.open(str(pdf_path))
        pages = [page.get_text() for page in doc]
        doc.close()
        text = "\n".join(pages).strip()
        logger.debug("pymupdf: %d Zeichen aus '%s'", len(text), pdf_path.name)
        return text
    except ImportError:
        raise ImportError(
            "Weder pdfplumber noch pymupdf ist installiert. "
            "Bitte 'pip install pdfplumber' oder 'pip install pymupdf' ausführen."
        )
    except Exception as exc:
        logger.error("pymupdf-Fehler (%s): %s", pdf_path.name, exc)
        raise
