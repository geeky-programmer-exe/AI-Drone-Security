# processing/interest_engine.py
"""Natural-language interest matching engine.

Allows operators to define alert rules in plain English
(e.g., "person near vehicle after 10pm"). Interests are stored
with CLIP embeddings and matched against observations using
a combination of embedding similarity, keyword overlap,
and optional time/location conditions.

This is the primary extensibility mechanism — new alert types
require no code changes, only a natural-language description.
"""
import json
import math
from datetime import datetime
from typing import List, Optional
from storage.frame_index import FrameIndex
from processing.alert_engine import Alert

class InterestEngine:
    def __init__(self, frame_index: FrameIndex):
        self.index = frame_index
        self.recent_interest_alerts = {}
        self.cooldown_seconds = 120

    def check_interests(self, frame_id: int, timestamp: datetime,
                        location: str, entities: List[dict],
                        frame_embedding: list = None) -> List[Alert]:
        interests = self.index.get_active_interests()
        if not interests:
            return []

        alerts = []
        for interest in interests:
            interest_id = interest["interest_id"]
            
            # Dedup check
            key = f"interest:{interest_id}:{location}"
            if key in self.recent_interest_alerts:
                diff = (timestamp - self.recent_interest_alerts[key]).total_seconds()
                if diff < self.cooldown_seconds:
                    continue

            matched = False
            reasoning = None

            # Check 1: Embedding similarity
            if frame_embedding and interest.get("embedding"):
                sim = self._cosine_sim(frame_embedding, interest["embedding"])
                if sim > 0.25:
                    matched = True
                    reasoning = f"Frame visually matches interest (similarity: {sim:.3f})"

            # Check 2: Label keyword overlap
            if not matched:
                interest_words = set(interest["description"].lower().split())
                for e in entities:
                    label_words = set(e.get("short_label", "").lower().split())
                    activity_words = set((e.get("activity") or "").lower().split())
                    all_words = label_words | activity_words
                    overlap = interest_words & all_words
                    if len(overlap) >= 1 and any(len(w) > 3 for w in overlap):
                        matched = True
                        reasoning = f"Entity '{e['short_label']}' matches interest keywords: {overlap}"
                        break

            # Check 3: Conditions
            if matched and interest.get("conditions_json"):
                try:
                    conditions = json.loads(interest["conditions_json"])
                    matched = self._check_conditions(conditions, timestamp, location)
                    if not matched:
                        reasoning = None
                except json.JSONDecodeError:
                    pass

            if matched:
                self.recent_interest_alerts[key] = timestamp
                alerts.append(Alert(
                    frame_id=frame_id,
                    source="interest",
                    source_ref=str(interest_id),
                    severity=interest.get("severity", "MEDIUM"),
                    message=f"Interest match: '{interest['description']}'",
                    timestamp=timestamp,
                    location=location,
                    reasoning=reasoning,
                ))

        return alerts

    def _check_conditions(self, conditions: dict, timestamp: datetime, location: str) -> bool:
        if "time_after" in conditions:
            hour = int(conditions["time_after"].split(":")[0])
            if timestamp.hour < hour:
                return False
        if "time_before" in conditions:
            hour = int(conditions["time_before"].split(":")[0])
            if timestamp.hour >= hour:
                return False
        if "location" in conditions:
            if conditions["location"].lower() not in location.lower():
                return False
        return True

    def _cosine_sim(self, a, b):
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0