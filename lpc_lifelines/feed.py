"""Common data-feed objects organized by FEMA Community Lifeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import hashlib


LIFELINES = {
    "safety_security": "Safety & Security",
    "food_hydration_shelter": "Food, Hydration & Shelter",
    "health_medical": "Health & Medical",
    "energy": "Energy",
    "communications": "Communications",
    "transportation": "Transportation",
    "hazardous_materials": "Hazardous Materials",
    "water_systems": "Water Systems",
}

ALERT_RANK = {None: 0, "tracking": 1, "monitor": 2}


@dataclass(frozen=True)
class FeedItem:
    key: str
    lifeline: str
    title: str
    summary: str
    source: str
    updated: datetime | None = None
    alert_class: str | None = None
    details: tuple[str, ...] = field(default_factory=tuple)
    magnitude: float | None = None

    def __post_init__(self):
        if self.lifeline not in LIFELINES:
            raise ValueError(f"Unknown lifeline: {self.lifeline}")
        if self.alert_class not in ALERT_RANK:
            raise ValueError(f"Invalid alert class: {self.alert_class}")

    @property
    def fingerprint(self) -> str:
        raw = "|".join(
            [self.key, self.summary, self.alert_class or "none", *self.details]
        ).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:16]


@dataclass(frozen=True)
class FeedResult:
    lifeline: str
    summary: str
    items: tuple[FeedItem, ...] = field(default_factory=tuple)
    source: str = ""
    updated: datetime | None = None
    available: bool = True
    coverage: str = "automated"
    error: str | None = None
