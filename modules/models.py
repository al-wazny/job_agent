"""
modules/models.py – Gemeinsame Datenmodelle (Dataclasses).
"""

from dataclasses import dataclass, field


@dataclass
class JobListing:
    """Repräsentiert ein gefundenes Stellenangebot."""

    title: str
    company: str
    location: str
    url: str
    platform: str                    # "stepstone" | "indeed" | "xing"
    description: str = ""
    salary_range: str = ""
    contact_name: str = ""
    contact_email: str = ""
    is_remote: bool = False
    already_applied: bool = False    # Duplikat-Schutz

    def __str__(self) -> str:
        remote_tag = " [REMOTE]" if self.is_remote else ""
        return f"{self.title} @ {self.company} ({self.location}{remote_tag}) – {self.platform}"
