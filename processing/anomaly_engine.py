# processing/anomaly_engine.py
"""Baseline anomaly detection engine.

Learns per-location, per-hour baseline patterns from patrol
observations. Flags novel entities or visual scenes that deviate
significantly from established baselines.

The novelty score combines label novelty (entities never seen
at this location/hour) and embedding novelty (visual dissimilarity
from the location's centroid embedding). Alerts fire when the
combined score exceeds a configurable threshold.

Cold-start handling: with fewer than 3 baseline samples, novelty
defaults to 0.5 (below threshold) to avoid false positives during
the first few patrols.
"""
import json
import math
import struct
from datetime import datetime
from typing import List, Optional
from storage.frame_index import FrameIndex
from processing.alert_engine import Alert

class AnomalyEngine:
    def __init__(self, frame_index: FrameIndex, novelty_threshold: float = 0.7):
        self.index = frame_index
        self.novelty_threshold = novelty_threshold
        self.recent_anomaly_alerts = {}
        self.cooldown_seconds = 300  # 5 min cooldown for anomaly alerts

    def update_baseline(self, location: str, timestamp: datetime,
                        entities: List[dict], frame_embedding: list = None):
        """Update the running baseline for this location + hour."""
        hour_bucket = timestamp.hour
        row = self.index.conn.execute(
            "SELECT * FROM baselines WHERE location = ? AND hour_bucket = ?",
            (location, hour_bucket)
        ).fetchone()

        # Build label histogram from current entities
        current_labels = {}
        for e in entities:
            label = e.get("short_label", "unknown").lower()
            current_labels[label] = current_labels.get(label, 0) + 1

        if row:
            # Update existing baseline
            existing_labels = json.loads(row["typical_labels_json"] or "{}")
            for label, count in current_labels.items():
                existing_labels[label] = existing_labels.get(label, 0) + count
            sample_count = row["sample_count"] + 1

            # Update centroid embedding (running average)
            centroid_blob = None
            if frame_embedding and row["centroid_embedding"]:
                n = len(row["centroid_embedding"]) // 4
                old_centroid = list(struct.unpack(f'{n}f', row["centroid_embedding"]))
                new_centroid = [
                    (o * (sample_count - 1) + e) / sample_count
                    for o, e in zip(old_centroid, frame_embedding)
                ]
                centroid_blob = struct.pack(f'{len(new_centroid)}f', *new_centroid)
            elif frame_embedding:
                centroid_blob = struct.pack(f'{len(frame_embedding)}f', *frame_embedding)

            self.index.conn.execute(
                "UPDATE baselines SET sample_count = ?, typical_labels_json = ?, centroid_embedding = ? WHERE location = ? AND hour_bucket = ?",
                (sample_count, json.dumps(existing_labels), centroid_blob, location, hour_bucket)
            )
        else:
            # Create new baseline
            centroid_blob = struct.pack(f'{len(frame_embedding)}f', *frame_embedding) if frame_embedding else None
            self.index.conn.execute(
                "INSERT INTO baselines (location, hour_bucket, centroid_embedding, sample_count, typical_labels_json) VALUES (?, ?, ?, 1, ?)",
                (location, hour_bucket, centroid_blob, json.dumps(current_labels))
            )
        self.index.conn.commit()

    def compute_novelty(self, location: str, timestamp: datetime,
                        entities: List[dict], frame_embedding: list = None) -> float:
        """Score how novel this observation is vs baseline. 0 = normal, 1 = completely new."""
        hour_bucket = timestamp.hour
        row = self.index.conn.execute(
            "SELECT * FROM baselines WHERE location = ? AND hour_bucket = ?",
            (location, hour_bucket)
        ).fetchone()

        if not row or row["sample_count"] < 3:
            # Not enough data for baseline — everything is novel
            return 0.5

        novelty_scores = []

        # Score 1: Label novelty — are we seeing things never seen here at this hour?
        typical_labels = json.loads(row["typical_labels_json"] or "{}")
        for e in entities:
            label = e.get("short_label", "unknown").lower()
            if label not in typical_labels:
                novelty_scores.append(1.0)  # never seen before
            else:
                # Seen before — lower novelty
                frequency = typical_labels[label] / max(row["sample_count"], 1)
                novelty_scores.append(max(0, 1.0 - frequency))

        # Score 2: Embedding novelty — how visually different is this from the centroid?
        if frame_embedding and row["centroid_embedding"]:
            n = len(row["centroid_embedding"]) // 4
            centroid = list(struct.unpack(f'{n}f', row["centroid_embedding"]))
            sim = self._cosine_sim(frame_embedding, centroid)
            embedding_novelty = 1.0 - max(0, sim)
            novelty_scores.append(embedding_novelty)

        if not novelty_scores:
            return 0.0

        return sum(novelty_scores) / len(novelty_scores)

    def check_anomalies(self, frame_id: int, timestamp: datetime,
                        location: str, entities: List[dict],
                        frame_embedding: list = None) -> List[Alert]:
        """Check for anomalies and return alerts if novelty exceeds threshold."""
        novelty = self.compute_novelty(location, timestamp, entities, frame_embedding)

        # Update baseline with current observation
        self.update_baseline(location, timestamp, entities, frame_embedding)

        if novelty < self.novelty_threshold:
            return []

        # Dedup
        key = f"anomaly:{location}"
        if key in self.recent_anomaly_alerts:
            diff = (timestamp - self.recent_anomaly_alerts[key]).total_seconds()
            if diff < self.cooldown_seconds:
                return []
        self.recent_anomaly_alerts[key] = timestamp

        entity_labels = ", ".join(e.get("short_label", "?") for e in entities)
        severity = "HIGH" if novelty > 0.85 else "MEDIUM"

        return [Alert(
            frame_id=frame_id,
            source="anomaly",
            source_ref=f"novelty:{novelty:.2f}",
            severity=severity,
            message=f"Unusual activity at {location}: {entity_labels} (novelty: {novelty:.2f})",
            timestamp=timestamp,
            location=location,
            reasoning=f"Novelty score {novelty:.2f} exceeds threshold {self.novelty_threshold}. Entities not typical for {location} at hour {timestamp.hour}.",
        )]

    def _cosine_sim(self, a, b):
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0