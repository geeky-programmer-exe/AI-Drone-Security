# processing/event_processor.py
"""Central pipeline orchestrator for frame processing.

Coordinates the 7-step processing pipeline for each video frame:
1. VLM captioning + CLIP embedding (Modal GPU)
2. LLM structured entity extraction (GPT-4o-mini vision)
3. Frame persistence to SQLite
4. Entity re-identification via exact label matching
5. Rule-based alert evaluation
6. Interest-based alert matching (operator-defined)
7. Anomaly detection against learned baselines

This module is the single integration point — it imports and
orchestrates all other processing, storage, and VLM modules.
"""
import cv2
from datetime import datetime
from typing import List, Optional
from storage.frame_index import FrameIndex
from processing.alert_engine import AlertEngine
from processing.llm_extractor import LLMExtractor
from processing.interest_engine import InterestEngine
from processing.anomaly_engine import AnomalyEngine

class EventProcessor:
    def __init__(self, db_path: str = "frames.db", use_vlm: bool = True, api_key: str = None):
        self.index = FrameIndex(db_path)
        self.alert_engine = AlertEngine()
        self.interest_engine = InterestEngine(self.index)
        self.anomaly_engine = AnomalyEngine(self.index)
        self.use_vlm = use_vlm
        self.vlm_func = None
        self.extractor = LLMExtractor(api_key=api_key)
        self.all_alerts = []

        if use_vlm:
            try:
                from vlm.modal_blip import process_frame_full
                self.vlm_func = process_frame_full
                print("[VLM] Connected to Modal VLM service")
            except Exception as e:
                print(f"[VLM] Not available, using text descriptions: {e}")
                self.use_vlm = False

    def _get_image_bytes(self, image) -> bytes:
        _, img_bytes = cv2.imencode(".jpg", image)
        return img_bytes.tobytes()

    def process_frame(self, frame_id: int, image, timestamp: datetime,
                      location: str, text_description: str = "",
                      drone_lat: float = None, drone_lon: float = None,
                      altitude: float = None, motion_score: float = None) -> dict:

        vlm_description = None
        frame_embedding = None

        # Step 1: VLM pass (LLaVA + CLIP on Modal)
        image_bytes = self._get_image_bytes(image)
        if self.use_vlm and self.vlm_func:
            try:
                result = self.vlm_func(image_bytes)
                vlm_description = result.get("description")
                frame_embedding = result.get("embedding")
                print(f"  [VLM] Frame {frame_id}: {vlm_description[:100]}")
            except Exception as e:
                print(f"  [VLM] Error frame {frame_id}: {e}")

        active_description = vlm_description or text_description

        # Step 2: GPT-4o-mini structured extraction (with image)
        analysis = self.extractor.extract(
            vlm_description=active_description,
            location=location,
            timestamp=timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            image_bytes=image_bytes,
        )
        labels = [e.short_label for e in analysis.entities]
        print(f"  [LLM] Frame {frame_id}: {analysis.scene_summary} | Entities: {labels}")

        # Step 3: Persist frame
        self.index.insert_frame(
            frame_id=frame_id, timestamp=timestamp, location=location,
            vlm_description=vlm_description, scene_summary=analysis.scene_summary,
            drone_lat=drone_lat, drone_lon=drone_lon,
            altitude=altitude, motion_score=motion_score,
        )
        if frame_embedding:
            self.index.insert_frame_embedding(frame_id, frame_embedding)

        # Step 4: Entity re-ID + store observations
        entities_in_frame = []
        for entity in analysis.entities:
            entity_id = self.index.find_entity_by_label(entity.short_label)

            if entity_id:
                self.index.update_entity_sighting(entity_id, timestamp, frame_embedding)
            else:
                entity_id = self.index.create_entity(
                    short_label=entity.short_label,
                    timestamp=timestamp,
                    appearance=entity.appearance,
                    embedding=frame_embedding,
                )

            self.index.insert_observation(
                frame_id=frame_id, entity_id=entity_id,
                short_label=entity.short_label,
                appearance=entity.appearance,
                activity=entity.activity,
                distinguishing_marks=entity.distinguishing_marks,
            )

            entities_in_frame.append({
                "entity_id": entity_id,
                "short_label": entity.short_label,
                "entity_category": entity.entity_category,
                "activity": entity.activity,
            })

        # Step 5: Rule-based alerts
        alerts = self.alert_engine.process_event(
            frame_id=frame_id, timestamp=timestamp,
            location=location, entities=entities_in_frame,
        )

        # Step 6: Interest-based alerts
        interest_alerts = self.interest_engine.check_interests(
            frame_id=frame_id, timestamp=timestamp,
            location=location, entities=entities_in_frame,
            frame_embedding=frame_embedding,
        )
        alerts.extend(interest_alerts)

        # Step 7: Anomaly detection
        anomaly_alerts = self.anomaly_engine.check_anomalies(
            frame_id=frame_id, timestamp=timestamp,
            location=location, entities=entities_in_frame,
            frame_embedding=frame_embedding,
        )
        alerts.extend(anomaly_alerts)

        # Store all alerts
        for alert in alerts:
            self.index.insert_alert(
                frame_id=alert.frame_id, source=alert.source,
                severity=alert.severity, message=alert.message,
                timestamp=alert.timestamp, source_ref=alert.source_ref,
                reasoning=alert.reasoning,
            )
            self.all_alerts.append(alert)

        # Log
        log_line = f"[Frame {frame_id}] {timestamp.strftime('%H:%M:%S')} @ {location}"
        if entities_in_frame:
            log_line += f" | Entities: {', '.join(e['short_label'] for e in entities_in_frame)}"
        if alerts:
            log_line += f" | ALERTS: {', '.join(a.message for a in alerts)}"
        if motion_score is not None:
            log_line += f" | Motion: {motion_score:.1f}"
        print(log_line)

        return {
            "frame_id": frame_id,
            "description": active_description,
            "scene_summary": analysis.scene_summary,
            "entities": entities_in_frame,
            "alerts": alerts,
            "motion_score": motion_score,
        }
    
    def process_simulated(self, frames, telemetry) -> List[dict]:
        results = []
        for frame, telem in zip(frames, telemetry):
            result = self.process_frame(
                frame_id=frame.frame_id, image=frame.image,
                timestamp=telem.timestamp, location=telem.location_name,
                text_description=frame.text_description,
                drone_lat=telem.drone_lat, drone_lon=telem.drone_lon,
                altitude=telem.altitude,
            )
            results.append(result)
        return results

    def process_video_frames(self, sampled_frames) -> List[dict]:
        results = []
        for sf in sampled_frames:
            result = self.process_frame(
                frame_id=sf.frame_id, image=sf.image,
                timestamp=sf.timestamp, location="Patrol Area",
                text_description="", motion_score=sf.motion_score,
            )
            results.append(result)
        return results

    def get_summary(self) -> dict:
        return self.index.get_summary()

    def close(self):
        self.index.close()