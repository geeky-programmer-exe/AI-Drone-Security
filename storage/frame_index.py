# storage/frame_index.py
"""SQLite persistence layer with embedding-based search.

Manages 7 tables: frames, entities, observations, frame_embeddings,
interests, alerts, and baselines. Provides both keyword-based
(SQL LIKE) and semantic (cosine similarity on CLIP embeddings)
search capabilities.

Entity re-identification uses exact label matching. Centroid
embeddings for entities are updated via running average as new
sightings are recorded. Frame embeddings enable visual similarity
search across the entire patrol history.

All connections use ``check_same_thread=False`` for Streamlit
compatibility where the DB may be accessed from multiple threads.
"""
import sqlite3
import struct
import math
from datetime import datetime
from typing import List, Optional

class FrameIndex:
    def __init__(self, db_path: str = "frames.db"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS frames (
                frame_id INTEGER PRIMARY KEY,
                timestamp TEXT NOT NULL,
                location TEXT NOT NULL,
                vlm_description TEXT,
                scene_summary TEXT,
                drone_lat REAL,
                drone_lon REAL,
                altitude REAL,
                motion_score REAL
            );

            CREATE TABLE IF NOT EXISTS entities (
                entity_id INTEGER PRIMARY KEY AUTOINCREMENT,
                short_label TEXT NOT NULL,
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                sighting_count INTEGER DEFAULT 1,
                appearance TEXT,
                centroid_embedding BLOB
            );

            CREATE TABLE IF NOT EXISTS observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                frame_id INTEGER NOT NULL,
                entity_id INTEGER,
                short_label TEXT NOT NULL,
                appearance TEXT,
                activity TEXT,
                distinguishing_marks TEXT,
                confidence REAL,
                embedding BLOB,
                FOREIGN KEY (frame_id) REFERENCES frames(frame_id),
                FOREIGN KEY (entity_id) REFERENCES entities(entity_id)
            );

            CREATE TABLE IF NOT EXISTS frame_embeddings (
                frame_id INTEGER PRIMARY KEY,
                embedding BLOB NOT NULL,
                FOREIGN KEY (frame_id) REFERENCES frames(frame_id)
            );

            CREATE TABLE IF NOT EXISTS interests (
                interest_id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL,
                embedding BLOB NOT NULL,
                conditions_json TEXT,
                severity TEXT DEFAULT 'MEDIUM',
                active BOOLEAN DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                frame_id INTEGER NOT NULL,
                source TEXT NOT NULL,
                source_ref TEXT,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                reasoning TEXT,
                timestamp TEXT NOT NULL,
                FOREIGN KEY (frame_id) REFERENCES frames(frame_id)
            );
                                
            CREATE TABLE IF NOT EXISTS baselines (
                location TEXT NOT NULL,
                hour_bucket INTEGER NOT NULL,
                centroid_embedding BLOB,
                sample_count INTEGER DEFAULT 0,
                typical_labels_json TEXT,
                PRIMARY KEY (location, hour_bucket)
            );

            CREATE INDEX IF NOT EXISTS idx_frames_timestamp ON frames(timestamp);
            CREATE INDEX IF NOT EXISTS idx_frames_location ON frames(location);
            CREATE INDEX IF NOT EXISTS idx_observations_entity ON observations(entity_id);
            CREATE INDEX IF NOT EXISTS idx_observations_label ON observations(short_label);
            CREATE INDEX IF NOT EXISTS idx_alerts_source ON alerts(source);
        """)
        self.conn.commit()

    # --- Frame operations ---
    def insert_frame(self, frame_id, timestamp, location, vlm_description=None,
                     scene_summary=None, drone_lat=None, drone_lon=None,
                     altitude=None, motion_score=None):
        self.conn.execute(
            "INSERT OR REPLACE INTO frames VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (frame_id, timestamp.isoformat(), location, vlm_description,
             scene_summary, drone_lat, drone_lon, altitude, motion_score)
        )
        self.conn.commit()

    def insert_frame_embedding(self, frame_id: int, embedding: list):
        blob = struct.pack(f'{len(embedding)}f', *embedding)
        self.conn.execute(
            "INSERT OR REPLACE INTO frame_embeddings VALUES (?, ?)",
            (frame_id, blob)
        )
        self.conn.commit()
    
    def find_entity_by_label(self, short_label: str) -> int | None:
        normalized = short_label.lower().strip()
        rows = self.conn.execute(
            "SELECT entity_id, short_label FROM entities"
        ).fetchall()

        for row in rows:
            existing = row["short_label"].lower().strip()
            
            # Exact match only
            if normalized == existing:
                return row["entity_id"]
        
        return None

    # --- Entity operations ---
    def find_entity_by_embedding(self, embedding: list, threshold: float = 0.85) -> Optional[dict]:
        rows = self.conn.execute(
            "SELECT entity_id, short_label, centroid_embedding, sighting_count FROM entities WHERE centroid_embedding IS NOT NULL"
        ).fetchall()
        best_match = None
        best_score = -1
        for row in rows:
            row_dict = dict(row)
            blob = row_dict["centroid_embedding"]
            n = len(blob) // 4
            stored_emb = list(struct.unpack(f'{n}f', blob))
            score = self._cosine_sim(embedding, stored_emb)
            if score > best_score:
                best_score = score
                best_match = row_dict
                best_match["similarity"] = round(score, 4)
        if best_match and best_score >= threshold:
            return best_match
        return None

    def create_entity(self, short_label: str, timestamp: datetime,
                      appearance: str = None, embedding: list = None) -> int:
        blob = struct.pack(f'{len(embedding)}f', *embedding) if embedding else None
        cursor = self.conn.execute(
            "INSERT INTO entities (short_label, first_seen, last_seen, sighting_count, appearance, centroid_embedding) VALUES (?, ?, ?, 1, ?, ?)",
            (short_label, timestamp.isoformat(), timestamp.isoformat(), appearance, blob)
        )
        self.conn.commit()
        return cursor.lastrowid

    def update_entity_sighting(self, entity_id: int, timestamp: datetime, embedding: list = None):
        self.conn.execute(
            "UPDATE entities SET last_seen = ?, sighting_count = sighting_count + 1 WHERE entity_id = ?",
            (timestamp.isoformat(), entity_id)
        )
        # Update centroid with running average
        if embedding:
            row = self.conn.execute(
                "SELECT centroid_embedding, sighting_count FROM entities WHERE entity_id = ?",
                (entity_id,)
            ).fetchone()
            if row and row["centroid_embedding"]:
                n = len(row["centroid_embedding"]) // 4
                old_emb = list(struct.unpack(f'{n}f', row["centroid_embedding"]))
                count = row["sighting_count"]
                # Running average
                new_centroid = [(o * (count - 1) + e) / count for o, e in zip(old_emb, embedding)]
                blob = struct.pack(f'{len(new_centroid)}f', *new_centroid)
                self.conn.execute(
                    "UPDATE entities SET centroid_embedding = ? WHERE entity_id = ?",
                    (blob, entity_id)
                )
        self.conn.commit()

    def get_entity_history(self, entity_id: int) -> List[dict]:
        rows = self.conn.execute("""
            SELECT o.*, f.timestamp, f.location, f.vlm_description
            FROM observations o JOIN frames f ON o.frame_id = f.frame_id
            WHERE o.entity_id = ? ORDER BY f.timestamp
        """, (entity_id,)).fetchall()
        return [dict(r) for r in rows]

    # --- Observation operations ---
    def insert_observation(self, frame_id: int, entity_id: int, short_label: str,
                           appearance: str = None, activity: str = None,
                           distinguishing_marks: str = None, confidence: float = None,
                           embedding: list = None):
        blob = struct.pack(f'{len(embedding)}f', *embedding) if embedding else None
        self.conn.execute(
            "INSERT INTO observations (frame_id, entity_id, short_label, appearance, activity, distinguishing_marks, confidence, embedding) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (frame_id, entity_id, short_label, appearance, activity, distinguishing_marks, confidence, blob)
        )
        self.conn.commit()

    # --- Alert operations ---
    def insert_alert(self, frame_id: int, source: str, severity: str, message: str,
                     timestamp: datetime, source_ref: str = None, reasoning: str = None):
        self.conn.execute(
            "INSERT INTO alerts (frame_id, source, source_ref, severity, message, reasoning, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (frame_id, source, source_ref, severity, message, reasoning, timestamp.isoformat())
        )
        self.conn.commit()

    # --- Interest operations ---
    def add_interest(self, description: str, embedding: list, conditions_json: str = None,
                     severity: str = "MEDIUM") -> int:
        blob = struct.pack(f'{len(embedding)}f', *embedding)
        cursor = self.conn.execute(
            "INSERT INTO interests (description, embedding, conditions_json, severity, active) VALUES (?, ?, ?, ?, 1)",
            (description, blob, conditions_json, severity)
        )
        self.conn.commit()
        return cursor.lastrowid

    def get_active_interests(self) -> List[dict]:
        rows = self.conn.execute("SELECT * FROM interests WHERE active = 1").fetchall()
        results = []
        for r in rows:
            d = dict(r)
            if d["embedding"]:
                n = len(d["embedding"]) // 4
                d["embedding"] = list(struct.unpack(f'{n}f', d["embedding"]))
            results.append(d)
        return results

    def list_interests(self) -> List[dict]:
        rows = self.conn.execute("SELECT interest_id, description, conditions_json, severity, active FROM interests").fetchall()
        return [dict(r) for r in rows]

    # --- Query operations ---
    def query_observations(self, label_substring: str) -> List[dict]:
        rows = self.conn.execute("""
            SELECT o.*, f.timestamp, f.location, f.vlm_description
            FROM observations o JOIN frames f ON o.frame_id = f.frame_id
            WHERE o.short_label LIKE ?
            ORDER BY f.timestamp
        """, (f"%{label_substring}%",)).fetchall()
        return [dict(r) for r in rows]

    def query_by_location(self, location: str) -> List[dict]:
        rows = self.conn.execute(
            "SELECT * FROM frames WHERE location LIKE ?",
            (f"%{location}%",)
        ).fetchall()
        return [dict(r) for r in rows]

    def get_all_alerts(self, source: str = None, severity: str = None) -> List[dict]:
        query = "SELECT * FROM alerts WHERE 1=1"
        params = []
        if source:
            query += " AND source = ?"
            params.append(source)
        if severity:
            query += " AND severity = ?"
            params.append(severity)
        query += " ORDER BY timestamp DESC"
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_all_entities(self) -> List[dict]:
        rows = self.conn.execute(
            "SELECT entity_id, short_label, first_seen, last_seen, sighting_count, appearance FROM entities ORDER BY last_seen DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_summary(self) -> dict:
        frames = self.conn.execute("SELECT COUNT(*) FROM frames").fetchone()[0]
        observations = self.conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        entities = self.conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
        alerts = self.conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
        unique_labels = self.conn.execute("SELECT DISTINCT short_label FROM observations").fetchall()
        return {
            "total_frames": frames,
            "total_observations": observations,
            "total_entities": entities,
            "total_alerts": alerts,
            "unique_labels": [r[0] for r in unique_labels],
        }

    def search_by_similarity(self, query_embedding: list, top_k: int = 5) -> List[dict]:
        rows = self.conn.execute(
            "SELECT e.frame_id, e.embedding, f.* FROM frame_embeddings e JOIN frames f ON e.frame_id = f.frame_id"
        ).fetchall()
        results = []
        for row in rows:
            row_dict = dict(row)
            blob = row_dict.pop("embedding")
            n = len(blob) // 4
            emb = list(struct.unpack(f'{n}f', blob))
            score = self._cosine_sim(query_embedding, emb)
            row_dict["similarity"] = round(score, 4)
            results.append(row_dict)
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]

    def raw_query(self, sql: str, params: tuple = ()) -> List[dict]:
        if not sql.strip().upper().startswith("SELECT"):
            raise ValueError("Only SELECT queries allowed")
        rows = self.conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def get_schema(self) -> str:
        tables = self.conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table'"
        ).fetchall()
        return "\n".join(r[0] for r in tables if r[0])

    def _cosine_sim(self, a, b):
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0
    
    def get_anomalies(self, location: str = None, min_novelty: float = 0.5) -> List[dict]:
        query = "SELECT * FROM alerts WHERE source = 'anomaly'"
        params = []
        if location:
            query += " AND message LIKE ?"
            params.append(f"%{location}%")
        query += " ORDER BY timestamp DESC"
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_baselines(self) -> List[dict]:
        rows = self.conn.execute(
            "SELECT location, hour_bucket, sample_count, typical_labels_json FROM baselines ORDER BY location, hour_bucket"
        ).fetchall()
        return [dict(r) for r in rows]

    def close(self):
        self.conn.close()