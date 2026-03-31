"""
modules/xing_auth.py – Optionaler XING-Login für erweiterte Suchergebnisse.
Credentials werden aus Umgebungsvariablen gelesen (niemals hardcoded).
"""

import logging
import os

from playwright.async_api import BrowserContext, Page

from modules.browser import safe_goto

logger = logging.getLogger(__name__)

XING_LOGIN_URL = "https://login.xing.com"


async def xing_login(ctx: BrowserContext) -> Page | None:
    """
    Versucht sich bei XING einzuloggen.
    Gibt die eingeloggte Page zurück oder None bei Fehler / fehlenden Credentials.
    """
    email    = os.environ.get("XING_EMAIL", "").strip()
    password = os.environ.get("XING_PASSWORD", "").strip()

    if not email or not password:
        logger.info("XING-Credentials nicht gesetzt – überspringe Login.")
        return None

    page = await ctx.new_page()
    try:
        if not await safe_goto(page, XING_LOGIN_URL):
            await page.close()
            return None

        await page.wait_for_timeout(2_000)

        # E-Mail eintragen
        email_field = page.locator("input[name='email'], input[type='email']").first
        await email_field.fill(email)

        # Passwort eintragen
        pw_field = page.locator("input[name='password'], input[type='password']").first
        await pw_field.fill(password)

        # Login absenden
        submit_btn = page.locator("button[type='submit']").first
        await submit_btn.click()
        await page.wait_for_timeout(3_000)

        # Login-Erfolg prüfen (Weiterleitung auf Dashboard)
        if "xing.com/dashboard" in page.url or "xing.com/jobs" in page.url:
            logger.info("XING-Login erfolgreich.")
            return page
        else:
            logger.warning("XING-Login fehlgeschlagen (URL: %s).", page.url)
            await page.close()
            return None

    except Exception as exc:
        logger.error("XING-Login-Fehler: %s", exc)
        await page.close()
        return None
