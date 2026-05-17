# processing/alert_engine.py
"""Minimal rule-based alert engine.

Contains only two universal security rules: after-hours person
detection and perimeter breach. All other alerting is delegated
to the InterestEngine (operator-defined) and AnomalyEngine (learned)."""
from datetime import datetime
from dataclasses import dataclass
from typing import List

@dataclass
class Alert:
    frame_id: int
    source: str
    source_ref: str
    severity: str
    message: str
    timestamp: datetime
    location: str
    reasoning: str = None

class AlertEngine:
    def __init__(self):
        self.recent_alerts = {}
        self.alert_cooldown_seconds = 120

    def _is_duplicate(self, key: str, timestamp: datetime) -> bool:
        if key in self.recent_alerts:
            diff = (timestamp - self.recent_alerts[key]).total_seconds()
            if diff < self.alert_cooldown_seconds:
                return True
        self.recent_alerts[key] = timestamp
        return False

    def _is_after_hours(self, ts: datetime) -> bool:
        return ts.hour >= 22 or ts.hour < 6

    def process_event(self, frame_id: int, timestamp: datetime,
                      location: str, entities: List[dict]) -> List[Alert]:
        alerts = []

        for e in entities:
            category = e.get("entity_category", "other")
            label = e.get("short_label", "unknown")

            # Rule 1: After-hours person
            if category == "person" and self._is_after_hours(timestamp):
                key = f"after_hours_person:{location}"
                if not self._is_duplicate(key, timestamp):
                    alerts.append(Alert(
                        frame_id=frame_id, source="rule",
                        source_ref="after_hours_person", severity="HIGH",
                        message=f"{label} detected at {location} during off-hours, {timestamp.strftime('%H:%M')}",
                        timestamp=timestamp, location=location,
                    ))

            # Rule 2: Perimeter breach
            if category == "person" and ("perimeter" in location.lower() or "fence" in location.lower()):
                key = f"perimeter_breach:{location}"
                if not self._is_duplicate(key, timestamp):
                    alerts.append(Alert(
                        frame_id=frame_id, source="rule",
                        source_ref="perimeter_breach", severity="CRITICAL",
                        message=f"{label} at perimeter: {location}, {timestamp.strftime('%H:%M')}",
                        timestamp=timestamp, location=location,
                    ))

        return alerts