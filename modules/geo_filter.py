"""
modules/geo_filter.py – Überprüft ob ein Stellenstandort die Ortskriterien erfüllt.
Nutzt die Haversine-Formel für Distanzberechnung.
Geocoding über die öffentliche Nominatim-API (kein API-Key nötig).
"""

import logging
import time
from math import radians, sin, cos, sqrt, atan2
from functools import lru_cache

import httpx

from config import CITIES, MAX_RADIUS_M

logger = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_DELAY_S = 1.0   # Nominatim-Policy: max. 1 Request/Sekunde


@lru_cache(maxsize=256)
def _geocode(location_str: str) -> tuple[float, float] | None:
    """
    Gibt (lat, lon) für einen Ortsstring zurück oder None.
    Ergebnisse werden gecacht (lru_cache) um Wiederholungsanfragen zu vermeiden.
    """
    time.sleep(NOMINATIM_DELAY_S)   # Rate-Limit einhalten
    try:
        resp = httpx.get(
            NOMINATIM_URL,
            params={"q": location_str, "format": "json", "limit": 1},
            headers={"User-Agent": "JobAgent/1.0 (jobagent@example.com)"},
            timeout=10,
        )
        resp.raise_for_status()
        results = resp.json()
        if results:
            return float(results[0]["lat"]), float(results[0]["lon"])
    except Exception as exc:
        logger.warning("Geocoding fehlgeschlagen für '%s': %s", location_str, exc)
    return None


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Berechnet die Luftliniendistanz in Metern (Haversine-Formel)."""
    R = 6_371_000   # Erdradius in Metern
    φ1, φ2 = radians(lat1), radians(lat2)
    Δφ = radians(lat2 - lat1)
    Δλ = radians(lon2 - lon1)
    a = sin(Δφ / 2) ** 2 + cos(φ1) * cos(φ2) * sin(Δλ / 2) ** 2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))


def location_matches(
    job_location: str,
    is_remote: bool,
    cities: list[str] = CITIES,
    max_radius_m: int = MAX_RADIUS_M,
) -> bool:
    """
    Gibt True zurück wenn:
    - Die Stelle remote ist, ODER
    - Der Standort in einer der Zielstädte liegt oder
      innerhalb des konfigurierten Radius davon.
    """
    # ── Remote-Check ─────────────────────────────────────────────────────────
    if is_remote:
        logger.debug("Stelle als Remote markiert – akzeptiert.")
        return True

    # ── Grobe String-Prüfung (ohne Geocoding) ────────────────────────────────
    job_loc_lower = job_location.lower()
    for city in cities:
        if city.lower() in job_loc_lower:
            logger.debug("Standort '%s' enthält Zielstadt '%s' – akzeptiert.", job_location, city)
            return True

    # ── Geocoding + Distanz ───────────────────────────────────────────────────
    job_coords = _geocode(job_location)
    if not job_coords:
        # Geocoding fehlgeschlagen → vorsichtshalber ablehnen
        logger.debug("Geocoding für '%s' fehlgeschlagen – abgelehnt.", job_location)
        return False

    for city in cities:
        city_coords = _geocode(city + ", Deutschland")
        if not city_coords:
            continue
        dist = _haversine_m(*job_coords, *city_coords)
        if dist <= max_radius_m:
            logger.debug(
                "Standort '%s' ist %.1f km von '%s' entfernt – akzeptiert.",
                job_location, dist / 1000, city,
            )
            return True

    logger.debug("Standort '%s' erfüllt keine Ortskriterien – abgelehnt.", job_location)
    return False
