"""
modules/llm_client.py – Wrapper um die Anthropic Claude API.
Stellt einfache Methoden für Text-Completion und strukturierte
Extraktion bereit.
"""

import logging
import os
import anthropic

from config import ANTHROPIC_MODEL, LLM_MAX_TOKENS, LLM_TEMPERATURE

logger = logging.getLogger(__name__)


class LLMClient:
    """Zentraler Claude-API-Client – einmal instanziieren, überall nutzen."""

    def __init__(self):
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "Umgebungsvariable ANTHROPIC_API_KEY nicht gesetzt."
            )
        # Anthropic SDK liest den Key automatisch aus der Env-Var
        self.client = anthropic.Anthropic(api_key=api_key)
        logger.debug("LLM-Client initialisiert (Modell: %s)", ANTHROPIC_MODEL)

    def complete(
        self,
        system: str,
        user: str,
        max_tokens: int = LLM_MAX_TOKENS,
    ) -> str:
        """
        Einfache Completion mit System- und User-Prompt.
        Gibt den reinen Text-Inhalt zurück.
        """
        try:
            response = self.client.messages.create(
                model=ANTHROPIC_MODEL,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": user}],
                system=system,
            )
            text = response.content[0].text
            logger.debug("LLM-Antwort erhalten (%d Zeichen)", len(text))
            return text
        except anthropic.APIError as exc:
            logger.error("Anthropic API-Fehler: %s", exc)
            raise

    def extract_json(self, system: str, user: str) -> dict:
        """
        Wie complete(), aber parst die Antwort direkt als JSON.
        Das System-Prompt sollte explizit JSON-only anfordern.
        """
        import json
        import re

        raw = self.complete(system=system, user=user)

        # JSON-Block aus Markdown-Fences extrahieren, falls vorhanden
        match = re.search(r"```json\s*(.*?)```", raw, re.DOTALL)
        json_str = match.group(1) if match else raw

        try:
            return json.loads(json_str.strip())
        except json.JSONDecodeError as exc:
            logger.error("JSON-Parsing fehlgeschlagen: %s\nRohtext: %s", exc, raw[:300])
            raise

    def answer_question(
        self,
        question: str,
        profile: dict,
        job_context: dict,
        salary_suggestion: int,
    ) -> str | None:
        """
        Beantwortet eine Arbeitgeberfrage ausschließlich auf Basis des Profils.
        Gibt None zurück, wenn die Frage nicht beantwortet werden kann
        → Signal zum Abbruch der Bewerbung.
        """
        system = (
            "Du bist ein Bewerbungsassistent. "
            "Beantworte die folgende Frage eines Arbeitgebers kurz und präzise "
            "ausschließlich auf Basis der bereitgestellten Kandidatendaten. "
            "Wenn die Frage nicht auf Basis dieser Daten beantwortet werden kann, "
            "antworte ausschließlich mit dem Wort: CANNOT_ANSWER. "
            "Erfinde KEINE Fakten. Keine Spekulationen."
        )
        user = (
            f"Kandidatenprofil:\n{profile}\n\n"
            f"Stellenkontext:\n{job_context}\n\n"
            f"Gehaltsvorstellung für diese Stelle: {salary_suggestion} € brutto/Monat\n\n"
            f"Arbeitgeberfrage: {question}"
        )

        try:
            answer = self.complete(system=system, user=user)
            if "CANNOT_ANSWER" in answer.upper():
                logger.warning("Frage nicht beantwortbar: '%s'", question[:80])
                return None
            return answer.strip()
        except Exception as exc:
            logger.error("Fehler beim Beantworten der Frage: %s", exc)
            return None
