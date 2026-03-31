#!/usr/bin/env bash
# setup.sh – Einmalige Einrichtung des Job-Agenten
# Ausführen mit: bash setup.sh

set -e

echo "=== Job-Agent Setup ==="

# 1. Python-Abhängigkeiten installieren
echo "[1/3] Installiere Python-Pakete …"
pip install -r requirements.txt

# 2. Playwright-Browser herunterladen (Chromium)
echo "[2/3] Lade Playwright-Browser herunter …"
playwright install chromium

# 3. Verzeichnisse anlegen
echo "[3/3] Erstelle Verzeichnisse …"
mkdir -p agent_data logs

echo ""
echo "✓ Setup abgeschlossen!"
echo ""
echo "Nächste Schritte:"
echo "  1. Lege deine Dateien in agent_data/ ab:"
echo "       lebenslauf.pdf"
echo "       empfehlungsschreiben.pdf"
echo "       qa_datenbank.json  (Beispiel bereits vorhanden)"
echo ""
echo "  2. Setze deinen API-Key:"
echo "       cp .env.example .env"
echo "       # Trage ANTHROPIC_API_KEY in .env ein"
echo ""
echo "  3. Starte den Agenten:"
echo "       python main.py"
