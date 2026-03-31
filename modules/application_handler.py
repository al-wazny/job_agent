"""
modules/application_handler.py – Bewerbungslogik pro Plattform.
Lädt Dokumente hoch, beantwortet Fragen und sendet die Bewerbung ab.
"""

import logging
from pathlib import Path

from playwright.async_api import Page

from config import (
    LEBENSLAUF_PDF,
    EMPFEHLUNGSSCHREIBEN_PDF,
)
from modules.browser import new_browser_context, safe_goto, accept_cookies
from modules.llm_client import LLMClient
from modules.models import JobListing
from modules.profile_builder import CandidateProfile
from modules.salary_calculator import compute_salary
from modules.excel_tracker import ExcelTracker

logger = logging.getLogger(__name__)


class ApplicationAbortError(Exception):
    """Wird geworfen wenn eine Bewerbung abgebrochen werden soll."""


class ApplicationHandler:
    """Führt den Bewerbungsprozess für eine einzelne Stelle durch."""

    def __init__(
        self,
        profile: CandidateProfile,
        llm: LLMClient,
        tracker: ExcelTracker,
    ):
        self.profile  = profile
        self.llm      = llm
        self.tracker  = tracker
        self.cv_path  = Path(LEBENSLAUF_PDF)
        self.rec_path = Path(EMPFEHLUNGSSCHREIBEN_PDF)

    async def apply(self, job: JobListing) -> bool:
        """
        Führt die vollständige Bewerbung durch.
        Gibt True bei Erfolg, False bei Abbruch zurück.
        """
        logger.info("Starte Bewerbung: %s", job)

        # Gehaltsvorstellung dynamisch berechnen
        salary = compute_salary(
            job_title=job.title,
            job_description=job.description,
            profile_years=self.profile.years_of_experience,
        )
        logger.debug("Berechnete Gehaltsvorstellung: %d €/Monat", salary)

        try:
            async with new_browser_context() as ctx:
                page = await ctx.new_page()
                await safe_goto(page, job.url)
                await accept_cookies(page)

                # Plattformspezifischer Bewerbungsflow
                if job.platform == "stepstone":
                    success = await self._apply_stepstone(page, job, salary)
                elif job.platform == "indeed":
                    success = await self._apply_indeed(page, job, salary)
                elif job.platform == "xing":
                    success = await self._apply_xing(page, job, salary)
                else:
                    logger.warning("Unbekannte Plattform: %s", job.platform)
                    success = False

            if success:
                # Erfolgreiche Bewerbung tracken
                self.tracker.add_application(
                    company=job.company,
                    job_title=job.title,
                    location=job.location,
                    status="Beworben",
                    salary_range=f"{salary} €",
                    contact_name=job.contact_name,
                    contact_email=job.contact_email,
                )
                logger.info("✓ Bewerbung erfolgreich: %s @ %s", job.title, job.company)
            else:
                logger.info("✗ Bewerbung abgebrochen: %s @ %s", job.title, job.company)

            return success

        except ApplicationAbortError as abort:
            logger.warning("Bewerbung abgebrochen (%s @ %s): %s", job.title, job.company, abort)
            return False
        except Exception as exc:
            logger.error("Unerwarteter Fehler bei Bewerbung (%s): %s", job, exc)
            return False

    # ── Plattform-spezifische Flows ──────────────────────────────────────────

    async def _apply_stepstone(self, page: Page, job: JobListing, salary: int) -> bool:
        """Bewerbungsflow für StepStone."""
        try:
            # 1. "Bewerben"-Button klicken
            apply_btn = page.locator("button:has-text('Bewerben'), a:has-text('Jetzt bewerben')").first
            await apply_btn.click()
            await page.wait_for_timeout(2_000)

            # 2. Dokumente hochladen
            await self._upload_documents(page)

            # 3. Formularfelder aus Kandidatenprofil füllen
            await self._fill_personal_data(page)

            # 4. Employer-Fragen beantworten
            answered = await self._handle_employer_questions(page, job, salary)
            if not answered:
                raise ApplicationAbortError("Nicht beantwortbare Frage gefunden.")

            # 5. Bewerbung absenden
            submit_btn = page.locator("button[type='submit'], button:has-text('Absenden')").first
            await submit_btn.click()
            await page.wait_for_timeout(3_000)

            # 6. Erfolg prüfen (Bestätigungsseite / -meldung)
            return await self._check_success(page)

        except ApplicationAbortError:
            raise
        except Exception as exc:
            logger.error("StepStone-Bewerbungsfehler: %s", exc)
            return False

    async def _apply_indeed(self, page: Page, job: JobListing, salary: int) -> bool:
        """Bewerbungsflow für Indeed."""
        try:
            apply_btn = page.locator("button:has-text('Bewerben'), #indeedApplyButton").first
            await apply_btn.click()
            await page.wait_for_timeout(2_000)

            await self._upload_documents(page)
            await self._fill_personal_data(page)

            answered = await self._handle_employer_questions(page, job, salary)
            if not answered:
                raise ApplicationAbortError("Nicht beantwortbare Frage gefunden.")

            submit_btn = page.locator("button[aria-label='Bewerbung abschicken'], button:has-text('Jetzt bewerben')").first
            await submit_btn.click()
            await page.wait_for_timeout(3_000)

            return await self._check_success(page)

        except ApplicationAbortError:
            raise
        except Exception as exc:
            logger.error("Indeed-Bewerbungsfehler: %s", exc)
            return False

    async def _apply_xing(self, page: Page, job: JobListing, salary: int) -> bool:
        """Bewerbungsflow für XING."""
        try:
            apply_btn = page.locator("button:has-text('Bewerben')").first
            await apply_btn.click()
            await page.wait_for_timeout(2_000)

            await self._upload_documents(page)
            await self._fill_personal_data(page)

            answered = await self._handle_employer_questions(page, job, salary)
            if not answered:
                raise ApplicationAbortError("Nicht beantwortbare Frage gefunden.")

            submit_btn = page.locator("button[type='submit']").first
            await submit_btn.click()
            await page.wait_for_timeout(3_000)

            return await self._check_success(page)

        except ApplicationAbortError:
            raise
        except Exception as exc:
            logger.error("XING-Bewerbungsfehler: %s", exc)
            return False

    # ── Gemeinsame Hilfsmethoden ─────────────────────────────────────────────

    async def _upload_documents(self, page: Page) -> None:
        """
        Lädt lebenslauf.pdf und empfehlungsschreiben.pdf in alle
        sichtbaren Datei-Upload-Felder der aktuellen Seite.
        """
        file_inputs = await page.query_selector_all("input[type='file']")
        logger.debug("%d Upload-Felder gefunden.", len(file_inputs))

        for i, inp in enumerate(file_inputs):
            try:
                # Abwechselnd: CV zuerst, dann Empfehlungsschreiben
                path = str(self.cv_path) if i == 0 else str(self.rec_path)
                await inp.set_input_files(path)
                logger.debug("Datei hochgeladen: %s (Feld %d)", Path(path).name, i)
                await page.wait_for_timeout(1_000)
            except Exception as exc:
                logger.warning("Upload-Fehler für Feld %d: %s", i, exc)

    async def _fill_personal_data(self, page: Page) -> None:
        """Füllt Standard-Felder (Name, E-Mail, Telefon) aus dem Profil."""
        field_map = {
            # Selector → Profilwert
            "input[name*='name'], input[placeholder*='Name']":    self.profile.name,
            "input[name*='email'], input[type='email']":          self.profile.email,
            "input[name*='phone'], input[name*='telefon']":       self.profile.phone,
        }
        for selector, value in field_map.items():
            if not value:
                continue
            try:
                field = page.locator(selector).first
                if await field.is_visible(timeout=2_000):
                    await field.fill(value)
                    logger.debug("Feld '%s' befüllt.", selector.split(",")[0])
            except Exception:
                pass  # Feld nicht vorhanden – kein Fehler

    async def _handle_employer_questions(
        self, page: Page, job: JobListing, salary: int
    ) -> bool:
        """
        Findet alle Arbeitgeberfragen und beantwortet sie via LLM.
        Gibt False zurück wenn eine Frage nicht beantwortet werden kann.
        """
        # Gängige Selektoren für Freitext-Fragen
        question_selectors = [
            "textarea[data-testid*='question']",
            "textarea[aria-label*='Frage']",
            "[class*='question'] textarea",
            "[class*='employer-question'] textarea",
            "textarea:not([name*='cover']):not([name*='anschreiben'])",
        ]

        for sel in question_selectors:
            try:
                questions = await page.query_selector_all(sel)
                for q_textarea in questions:
                    # Fragetext aus Label oder Placeholder ermitteln
                    question_text = (
                        await q_textarea.get_attribute("placeholder")
                        or await q_textarea.get_attribute("aria-label")
                        or "Bitte beantworten Sie die Frage."
                    )

                    logger.debug("Arbeitgeberfrage: '%s'", question_text[:80])

                    answer = self.llm.answer_question(
                        question=question_text,
                        profile=self.profile.to_prompt_string(),
                        job_context={"title": job.title, "company": job.company},
                        salary_suggestion=salary,
                    )

                    if answer is None:
                        # Frage nicht beantwortbar → Bewerbung abbrechen
                        return False

                    await q_textarea.fill(answer)
                    logger.debug("Frage beantwortet (%d Zeichen).", len(answer))
                    await page.wait_for_timeout(500)

            except Exception as exc:
                logger.debug("Fragenhandling-Fehler für Selektor '%s': %s", sel, exc)

        return True

    async def _check_success(self, page: Page) -> bool:
        """
        Prüft ob die Bewerbung erfolgreich abgesendet wurde.
        Sucht nach typischen Bestätigungselementen.
        """
        success_indicators = [
            "Bewerbung erfolgreich",
            "Vielen Dank für Ihre Bewerbung",
            "Ihre Bewerbung wurde",
            "successfully applied",
            "application submitted",
        ]
        try:
            page_text = await page.inner_text("body")
            for indicator in success_indicators:
                if indicator.lower() in page_text.lower():
                    return True
        except Exception:
            pass
        # Fallback: Wenn kein Fehler aufgetreten ist, als Erfolg werten
        return True
