"""
modules/job_searcher.py – Sucht Stellenangebote auf StepStone, Indeed und XING.
Gibt eine gefilterte Liste von JobListing-Objekten zurück.
"""

import asyncio
import logging
from typing import Optional

from playwright.async_api import BrowserContext, Page

from config import JOB_PLATFORMS, CITIES
from modules.browser import new_browser_context, safe_goto, accept_cookies
from modules.geo_filter import location_matches
from modules.models import JobListing
from modules.profile_builder import CandidateProfile

logger = logging.getLogger(__name__)

# Maximale Stellen pro Plattform (verhindert endlose Suchläufe)
MAX_RESULTS_PER_PLATFORM = 20


class JobSearcher:
    """Orchestriert die Jobsuche über alle Plattformen."""

    def __init__(self, profile: CandidateProfile):
        self.profile = profile
        # Suchbegriff aus Profil ableiten
        self.search_query = self._build_query()

    def _build_query(self) -> str:
        """Erstellt einen Suchbegriff aus Jobtitel + Top-Skills."""
        parts = [self.profile.current_title] if self.profile.current_title else []
        # Top 3 Skills ergänzen
        parts += self.profile.skills[:3]
        query = " ".join(parts).strip() or "Software Entwickler"
        logger.debug("Suchbegriff: '%s'", query)
        return query

    async def search_all(self) -> list[JobListing]:
        """
        Durchsucht alle konfigurierten Plattformen und gibt
        eine bereinigte, geo-gefilterte Stellenliste zurück.
        """
        results: list[JobListing] = []
        async with new_browser_context() as ctx:
            tasks = [
                self._search_stepstone(ctx),
                self._search_indeed(ctx),
                self._search_xing(ctx),
            ]
            # Plattformen parallel durchsuchen
            platform_results = await asyncio.gather(*tasks, return_exceptions=True)

        for platform_result in platform_results:
            if isinstance(platform_result, Exception):
                logger.error("Plattform-Fehler: %s", platform_result)
            else:
                results.extend(platform_result)

        # Geo-Filter anwenden
        filtered = [j for j in results if location_matches(j.location, j.is_remote, CITIES)]
        logger.info("Gefunden: %d Stellen insgesamt, %d nach Geo-Filter.", len(results), len(filtered))
        return filtered

    # ── StepStone ────────────────────────────────────────────────────────────

    async def _search_stepstone(self, ctx: BrowserContext) -> list[JobListing]:
        jobs: list[JobListing] = []
        page = await ctx.new_page()
        try:
            url = (
                f"{JOB_PLATFORMS['stepstone']}/jobs/"
                f"?q={self.search_query.replace(' ', '+')}&radius=20"
            )
            if not await safe_goto(page, url):
                return jobs

            await accept_cookies(page)
            await page.wait_for_timeout(2_000)

            # Stellenkarten extrahieren
            cards = await page.query_selector_all("[data-at='job-item']")
            logger.info("StepStone: %d Karten gefunden.", len(cards))

            for card in cards[:MAX_RESULTS_PER_PLATFORM]:
                job = await self._parse_stepstone_card(card)
                if job:
                    jobs.append(job)

        except Exception as exc:
            logger.error("StepStone-Suche fehlgeschlagen: %s", exc)
        finally:
            await page.close()

        return jobs

    async def _parse_stepstone_card(self, card) -> Optional[JobListing]:
        """Extrahiert JobListing-Daten aus einer StepStone-Karte."""
        try:
            title_el    = await card.query_selector("[data-at='job-item-title']")
            company_el  = await card.query_selector("[data-at='job-item-company-name']")
            location_el = await card.query_selector("[data-at='job-item-location']")
            link_el     = await card.query_selector("a[data-at='job-item-title']")

            title    = await title_el.inner_text()    if title_el    else ""
            company  = await company_el.inner_text()  if company_el  else ""
            location = await location_el.inner_text() if location_el else ""
            href     = await link_el.get_attribute("href") if link_el else ""
            url      = f"{JOB_PLATFORMS['stepstone']}{href}" if href and href.startswith("/") else href

            # Remote-Erkennung
            is_remote = "remote" in location.lower() or "homeoffice" in location.lower()

            return JobListing(
                title=title.strip(),
                company=company.strip(),
                location=location.strip(),
                url=url,
                platform="stepstone",
                is_remote=is_remote,
            )
        except Exception as exc:
            logger.debug("StepStone-Karten-Parsing fehlgeschlagen: %s", exc)
            return None

    # ── Indeed ───────────────────────────────────────────────────────────────

    async def _search_indeed(self, ctx: BrowserContext) -> list[JobListing]:
        jobs: list[JobListing] = []
        page = await ctx.new_page()
        try:
            city_str = CITIES[0] if CITIES else "Deutschland"
            url = (
                f"{JOB_PLATFORMS['indeed']}/jobs"
                f"?q={self.search_query.replace(' ', '+')}"
                f"&l={city_str.replace(' ', '+')}&radius=20"
            )
            if not await safe_goto(page, url):
                return jobs

            await accept_cookies(page)
            await page.wait_for_timeout(2_000)

            cards = await page.query_selector_all(".job_seen_beacon")
            logger.info("Indeed: %d Karten gefunden.", len(cards))

            for card in cards[:MAX_RESULTS_PER_PLATFORM]:
                job = await self._parse_indeed_card(card)
                if job:
                    jobs.append(job)

        except Exception as exc:
            logger.error("Indeed-Suche fehlgeschlagen: %s", exc)
        finally:
            await page.close()

        return jobs

    async def _parse_indeed_card(self, card) -> Optional[JobListing]:
        try:
            title_el    = await card.query_selector(".jobTitle span[title]")
            company_el  = await card.query_selector("[data-testid='company-name']")
            location_el = await card.query_selector("[data-testid='text-location']")
            link_el     = await card.query_selector(".jobTitle a")

            title    = await title_el.get_attribute("title") if title_el else ""
            company  = await company_el.inner_text()         if company_el  else ""
            location = await location_el.inner_text()        if location_el else ""
            job_id   = await link_el.get_attribute("data-jk") if link_el else ""
            url      = f"{JOB_PLATFORMS['indeed']}/viewjob?jk={job_id}" if job_id else ""

            is_remote = "remote" in location.lower()

            return JobListing(
                title=title.strip(),
                company=company.strip(),
                location=location.strip(),
                url=url,
                platform="indeed",
                is_remote=is_remote,
            )
        except Exception as exc:
            logger.debug("Indeed-Karten-Parsing fehlgeschlagen: %s", exc)
            return None

    # ── XING ─────────────────────────────────────────────────────────────────

    async def _search_xing(self, ctx: BrowserContext) -> list[JobListing]:
        """
        XING erfordert Login für vollständige Suchergebnisse.
        Ohne Login werden nur öffentliche Einträge geparst.
        Für produktiven Einsatz: Login-Daten in .env hinterlegen.
        """
        jobs: list[JobListing] = []
        page = await ctx.new_page()
        try:
            city_str = CITIES[0] if CITIES else "Deutschland"
            url = (
                f"{JOB_PLATFORMS['xing']}"
                f"?keywords={self.search_query.replace(' ', '+')}"
                f"&location={city_str.replace(' ', '+')}"
            )
            if not await safe_goto(page, url):
                return jobs

            await accept_cookies(page)
            await page.wait_for_timeout(2_000)

            cards = await page.query_selector_all("[data-testid='job-posting-preview']")
            logger.info("XING: %d Karten gefunden.", len(cards))

            for card in cards[:MAX_RESULTS_PER_PLATFORM]:
                job = await self._parse_xing_card(card)
                if job:
                    jobs.append(job)

        except Exception as exc:
            logger.error("XING-Suche fehlgeschlagen: %s", exc)
        finally:
            await page.close()

        return jobs

    async def _parse_xing_card(self, card) -> Optional[JobListing]:
        try:
            title_el    = await card.query_selector("[data-testid='job-posting-preview-title']")
            company_el  = await card.query_selector("[data-testid='company-name']")
            location_el = await card.query_selector("[data-testid='job-posting-preview-location']")
            link_el     = await card.query_selector("a")

            title    = await title_el.inner_text()    if title_el    else ""
            company  = await company_el.inner_text()  if company_el  else ""
            location = await location_el.inner_text() if location_el else ""
            href     = await link_el.get_attribute("href") if link_el else ""
            url      = f"https://www.xing.com{href}" if href and href.startswith("/") else href

            is_remote = "remote" in location.lower() or "home" in location.lower()

            return JobListing(
                title=title.strip(),
                company=company.strip(),
                location=location.strip(),
                url=url,
                platform="xing",
                is_remote=is_remote,
            )
        except Exception as exc:
            logger.debug("XING-Karten-Parsing fehlgeschlagen: %s", exc)
            return None
