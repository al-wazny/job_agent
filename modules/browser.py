"""
modules/browser.py – Playwright-Browser-Wrapper.
Stellt einen konfigurierten Browser-Kontext bereit,
den alle Scraper-Module gemeinsam nutzen können.
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from playwright.async_api import async_playwright, Browser, BrowserContext, Page

from config import BROWSER_HEADLESS, BROWSER_TIMEOUT_MS, BROWSER_SLOW_MO_MS

logger = logging.getLogger(__name__)

# User-Agent – realer Browser, um Blockierungen zu reduzieren
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


@asynccontextmanager
async def new_browser_context() -> AsyncGenerator[BrowserContext, None]:
    """
    Async Context Manager: Startet Browser und gibt einen frischen Kontext zurück.
    Schließt alles automatisch beim Verlassen.

    Verwendung:
        async with new_browser_context() as ctx:
            page = await ctx.new_page()
    """
    async with async_playwright() as pw:
        browser: Browser = await pw.chromium.launch(
            headless=BROWSER_HEADLESS,
            slow_mo=BROWSER_SLOW_MO_MS,     # Menschlichere Interaktion
            args=[
                "--disable-blink-features=AutomationControlled",  # Anti-Bot
                "--no-sandbox",
            ],
        )
        context: BrowserContext = await browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1366, "height": 768},
            locale="de-DE",
            timezone_id="Europe/Berlin",
        )
        context.set_default_timeout(BROWSER_TIMEOUT_MS)

        logger.debug("Browser-Kontext gestartet (headless=%s)", BROWSER_HEADLESS)
        try:
            yield context
        finally:
            await browser.close()
            logger.debug("Browser-Kontext geschlossen.")


async def safe_goto(page: Page, url: str, wait_until: str = "domcontentloaded") -> bool:
    """
    Navigiert zu einer URL mit Fehlerbehandlung.
    Gibt True zurück wenn erfolgreich, False bei Fehler.
    """
    try:
        await page.goto(url, wait_until=wait_until)
        logger.debug("Navigiert zu: %s", url)
        return True
    except Exception as exc:
        logger.error("Navigation fehlgeschlagen (%s): %s", url, exc)
        return False


async def accept_cookies(page: Page) -> None:
    """
    Versucht, gängige Cookie-Banner zu schließen.
    Ignoriert Fehler wenn kein Banner vorhanden.
    """
    # Gängige Selektoren für Cookie-Akzeptieren-Buttons
    selectors = [
        "button:has-text('Alle akzeptieren')",
        "button:has-text('Accept all')",
        "button:has-text('Akzeptieren')",
        "button:has-text('Zustimmen')",
        "[id*='accept'] button",
        "[class*='cookie'] button",
        "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
    ]
    for sel in selectors:
        try:
            btn = page.locator(sel).first
            if await btn.is_visible(timeout=2_000):
                await btn.click()
                logger.debug("Cookie-Banner geschlossen via: %s", sel)
                await page.wait_for_timeout(800)
                return
        except Exception:
            continue
