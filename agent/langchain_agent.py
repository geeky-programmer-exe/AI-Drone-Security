# agent/langchain_agent.py
"""LangChain ReAct agent for interactive security analysis.

Provides a conversational interface to the drone security system
with 14 tools covering observation queries, entity tracking,
alert management, semantic search, interest definition, retroactive
scanning, anomaly review, and custom SQL execution.

The agent uses GPT-4o-mini with a security-focused system prompt
that instructs it to try keyword search before semantic search,
and to proactively flag concerning patterns.

Chat history is maintained for multi-turn follow-up questions.
"""
import os
import json
from typing import List
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent
from storage.frame_index import FrameIndex

_frame_index: FrameIndex = None
_vlm_text_embed = None

def init_index(db_path: str = "frames.db"):
    global _frame_index
    _frame_index = FrameIndex(db_path)

def init_vlm():
    global _vlm_text_embed
    try:
        from vlm.modal_blip import get_text_embedding
        _vlm_text_embed = get_text_embedding
    except Exception:
        _vlm_text_embed = None

@tool
def query_observations(label_query: str) -> str:
    """Search observations by label substring. Works for any entity type — 'truck', 'person', 'horse cart', 'boat', anything. Open vocabulary."""
    results = _frame_index.query_observations(label_query)
    if not results:
        return f"No observations matching '{label_query}'. Try search_similar_frames for semantic search."
    lines = []
    for r in results[:20]:
        lines.append(
            f"Frame {r['frame_id']} | Entity #{r['entity_id']} | {r['short_label']} | "
            f"Activity: {r.get('activity', 'N/A')} | {r['timestamp']} | {r['location']}"
        )
    return f"Found {len(results)} observations:\n" + "\n".join(lines)

@tool
def list_entities() -> str:
    """List all unique entities tracked across the patrol. Shows each entity with sighting count and time range."""
    entities = _frame_index.get_all_entities()
    if not entities:
        return "No entities tracked."
    lines = []
    for e in entities:
        lines.append(
            f"Entity #{e['entity_id']} | {e['short_label']} | "
            f"Seen {e['sighting_count']}x | First: {e['first_seen']} | Last: {e['last_seen']} | "
            f"Appearance: {e.get('appearance', 'N/A')}"
        )
    return f"Total entities: {len(entities)}\n" + "\n".join(lines)

@tool
def get_entity_history(entity_id: int) -> str:
    """Get the full timeline of a tracked entity — every frame it appeared in, with location and activity."""
    history = _frame_index.get_entity_history(entity_id)
    if not history:
        return f"No history found for entity #{entity_id}."
    lines = []
    for h in history:
        lines.append(
            f"Frame {h['frame_id']} | {h['timestamp']} | {h['location']} | "
            f"Activity: {h.get('activity', 'N/A')} | {h.get('vlm_description', '')}"
        )
    return f"Entity #{entity_id} history ({len(history)} sightings):\n" + "\n".join(lines)

@tool
def query_frames_by_location(location: str) -> str:
    """Search for frames at a specific location."""
    results = _frame_index.query_by_location(location)
    if not results:
        return f"No frames found at '{location}'."
    lines = []
    for r in results[:20]:
        lines.append(
            f"Frame {r['frame_id']} | {r['timestamp']} | "
            f"{r.get('scene_summary') or r.get('vlm_description', '')}"
        )
    return f"Found {len(results)} frames at {location}:\n" + "\n".join(lines)

@tool
def get_all_alerts(source: str = None, severity: str = None) -> str:
    """Get security alerts. Optionally filter by source ('rule', 'interest', 'anomaly') or severity ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')."""
    alerts = _frame_index.get_all_alerts(source=source, severity=severity)
    if not alerts:
        return "No alerts recorded."
    lines = []
    for a in alerts[:20]:
        lines.append(
            f"[{a['severity']}] {a['source']}:{a.get('source_ref', '')} | "
            f"{a['timestamp']} | {a['message']}"
        )
    return f"Total alerts: {len(alerts)}\n" + "\n".join(lines)

@tool
def get_session_summary() -> str:
    """Get a summary of the entire monitoring session."""
    summary = _frame_index.get_summary()
    return (
        f"Session Summary:\n"
        f"Total frames processed: {summary['total_frames']}\n"
        f"Total observations: {summary['total_observations']}\n"
        f"Unique entities tracked: {summary['total_entities']}\n"
        f"Total alerts: {summary['total_alerts']}\n"
        f"Unique labels: {', '.join(summary['unique_labels'])}"
    )

@tool
def search_similar_frames(query: str) -> str:
    """Semantic search — find frames visually similar to a text description using CLIP embeddings. Use when keyword search fails. Works for anything: 'red truck', 'person near fence', 'boat on water'."""
    if _vlm_text_embed is None:
        return "Similarity search unavailable — VLM service not connected."
    try:
        query_embedding = _vlm_text_embed(query)
        results = _frame_index.search_by_similarity(query_embedding, top_k=5)
        if not results:
            return "No frames with embeddings found."
        lines = []
        for r in results:
            lines.append(
                f"Frame {r['frame_id']} | Similarity: {r['similarity']} | "
                f"{r['timestamp']} | {r['location']} | "
                f"{r.get('scene_summary') or r.get('vlm_description', '')}"
            )
        return f"Top {len(results)} similar frames:\n" + "\n".join(lines)
    except Exception as e:
        return f"Similarity search error: {e}"

@tool
def find_entity_by_description(description: str) -> str:
    """Find a tracked entity by visual description using CLIP embeddings. Use for 'find the blue truck' or 'which vehicle was at the gate'."""
    if _vlm_text_embed is None:
        return "Entity search unavailable — VLM service not connected."
    try:
        query_embedding = _vlm_text_embed(description)
        match = _frame_index.find_entity_by_embedding(query_embedding, threshold=0.5)
        if not match:
            return f"No entity matching '{description}' found."
        return (
            f"Best match: Entity #{match['entity_id']} | {match['short_label']} | "
            f"Similarity: {match['similarity']} | Seen {match['sighting_count']}x"
        )
    except Exception as e:
        return f"Entity search error: {e}"

@tool
def add_interest(description: str, severity: str = "MEDIUM", conditions: str = None) -> str:
    """Add a new alert interest. The system will alert when it sees something matching this description.
    
    Examples:
    - 'any vehicle at loading dock after 10pm' 
    - 'person carrying a package'
    - 'animal on the property'
    
    For time/location conditions, pass a JSON string like: '{"time_after": "22:00", "location": "Loading Dock"}'
    Severity: LOW, MEDIUM, HIGH, CRITICAL."""
    if _vlm_text_embed is None:
        return "Cannot add interest — VLM service not connected for embedding."
    try:
        embedding = _vlm_text_embed(description)
        
        # Auto-parse conditions from natural language
        parsed_conditions = conditions
        if not conditions:
            desc_lower = description.lower()
            auto_conditions = {}
            # Extract time
            import re
            time_match = re.search(r'after (\d{1,2}(?::\d{2})?\s*(?:am|pm)?)', desc_lower)
            if time_match:
                time_str = time_match.group(1).strip()
                if 'pm' in time_str:
                    hour = int(re.search(r'\d+', time_str).group()) + 12
                elif 'am' in time_str:
                    hour = int(re.search(r'\d+', time_str).group())
                else:
                    hour = int(re.search(r'\d+', time_str).group())
                auto_conditions["time_after"] = f"{hour}:00"
            
            time_match = re.search(r'before (\d{1,2}(?::\d{2})?\s*(?:am|pm)?)', desc_lower)
            if time_match:
                time_str = time_match.group(1).strip()
                if 'pm' in time_str:
                    hour = int(re.search(r'\d+', time_str).group()) + 12
                elif 'am' in time_str:
                    hour = int(re.search(r'\d+', time_str).group())
                else:
                    hour = int(re.search(r'\d+', time_str).group())
                auto_conditions["time_before"] = f"{hour}:00"
            
            # Extract location
            locations = ["main gate", "parking lot", "warehouse", "loading dock", "perimeter", "fence"]
            for loc in locations:
                if loc in desc_lower:
                    auto_conditions["location"] = loc.title()
                    break
            
            if auto_conditions:
                parsed_conditions = json.dumps(auto_conditions)

        interest_id = _frame_index.add_interest(
            description=description,
            embedding=embedding,
            conditions_json=parsed_conditions,
            severity=severity,
        )
        msg = f"Interest #{interest_id} added: '{description}' (severity: {severity})"
        if parsed_conditions:
            msg += f"\nParsed conditions: {parsed_conditions}"
        return msg
    except Exception as e:
        return f"Error adding interest: {e}"

@tool
def list_interests() -> str:
    """List all active alert interests defined by the operator."""
    interests = _frame_index.list_interests()
    if not interests:
        return "No interests defined. Use add_interest to create one."
    lines = []
    for i in interests:
        status = "ACTIVE" if i['active'] else "INACTIVE"
        lines.append(
            f"Interest #{i['interest_id']} | {i['description']} | "
            f"Severity: {i['severity']} | {status}"
        )
    return "\n".join(lines)

@tool
def get_video_summary() -> str:
    """Generate a one-sentence summary of the monitoring session."""
    summary = _frame_index.get_summary()
    alerts = _frame_index.get_all_alerts()
    high_alerts = [a for a in alerts if a['severity'] in ('HIGH', 'CRITICAL')]
    labels = summary['unique_labels']
    parts = [f"{summary['total_frames']} frames processed"]
    if labels:
        parts.append(f"detected {', '.join(labels[:5])}")
    if summary['total_entities'] > 0:
        parts.append(f"{summary['total_entities']} unique entities tracked")
    if high_alerts:
        parts.append(f"{len(high_alerts)} high-priority alerts")
    else:
        parts.append("no significant alerts")
    return f"Video Summary: {'; '.join(parts)}."

@tool
def run_custom_query(sql_query: str) -> str:
    """Run a custom SQL SELECT query. Tables: frames (frame_id, timestamp, location, vlm_description, scene_summary, drone_lat, drone_lon, altitude, motion_score), entities (entity_id, short_label, first_seen, last_seen, sighting_count, appearance), observations (id, frame_id, entity_id, short_label, appearance, activity, distinguishing_marks), alerts (id, frame_id, source, source_ref, severity, message, reasoning, timestamp), interests (interest_id, description, severity, active)."""
    try:
        results = _frame_index.raw_query(sql_query)
        if not results:
            return "Query returned no results."
        lines = [str(dict(r)) for r in results[:20]]
        return f"Results ({len(results)} rows):\n" + "\n".join(lines)
    except Exception as e:
        return f"Query error: {e}"

@tool
def get_database_schema() -> str:
    """Get the full database schema."""
    return _frame_index.get_schema()

@tool
def scan_for_interest(interest_id: int) -> str:
    """Retroactively scan all existing frames against a specific interest. Use after adding a new interest to check if any past frames match."""
    if _vlm_text_embed is None:
        return "Cannot scan — VLM service not connected."
    try:
        interests = _frame_index.get_active_interests()
        interest = None
        for i in interests:
            if i["interest_id"] == interest_id:
                interest = i
                break
        if not interest:
            return f"Interest #{interest_id} not found."

        from processing.interest_engine import InterestEngine
        engine = InterestEngine(_frame_index)

        # Get all frames with their observations
        frames = _frame_index.raw_query("SELECT * FROM frames ORDER BY timestamp")
        matches = []

        for frame in frames:
            frame_id = frame["frame_id"]
            timestamp_str = frame["timestamp"]
            location = frame["location"]

            # Get observations for this frame
            obs = _frame_index.raw_query(
                "SELECT short_label, activity FROM observations WHERE frame_id = ?",
                (frame_id,)
            )
            entities = [{"short_label": o["short_label"], "activity": o.get("activity"), "entity_category": "unknown"} for o in obs]

            # Get frame embedding
            import struct
            emb_row = _frame_index.raw_query(
                "SELECT embedding FROM frame_embeddings WHERE frame_id = ?",
                (frame_id,)
            )
            frame_embedding = None
            if emb_row and emb_row[0].get("embedding"):
                blob = emb_row[0]["embedding"]
                n = len(blob) // 4
                frame_embedding = list(struct.unpack(f'{n}f', blob))

            from datetime import datetime
            ts = datetime.fromisoformat(timestamp_str)

            alerts = engine.check_interests(
                frame_id=frame_id, timestamp=ts,
                location=location, entities=entities,
                frame_embedding=frame_embedding,
            )

            for alert in alerts:
                if alert.source_ref == str(interest_id):
                    matches.append(
                        f"Frame {frame_id} | {timestamp_str} | {location} | "
                        f"Entities: {', '.join(e['short_label'] for e in entities)} | "
                        f"{alert.reasoning}"
                    )
                    # Store the alert
                    _frame_index.insert_alert(
                        frame_id=frame_id, source=alert.source,
                        severity=alert.severity, message=alert.message,
                        timestamp=ts, source_ref=alert.source_ref,
                        reasoning=alert.reasoning,
                    )

        if not matches:
            return f"No past frames match interest #{interest_id}: '{interest['description']}'"
        return f"Found {len(matches)} matches for interest #{interest_id}:\n" + "\n".join(matches)
    except Exception as e:
        return f"Scan error: {e}"


@tool
def get_anomalies(location: str = None) -> str:
    """Get anomaly-based alerts — unusual activity detected by comparing against baseline patterns."""
    results = _frame_index.get_anomalies(location=location)
    if not results:
        return "No anomalies detected."
    lines = []
    for r in results[:20]:
        lines.append(
            f"[{r['severity']}] {r['timestamp']} | {r['message']} | Reasoning: {r.get('reasoning', 'N/A')}"
        )
    return f"Anomalies ({len(results)}):\n" + "\n".join(lines)

@tool
def get_baselines() -> str:
    """Show learned baseline patterns for each location and hour. These are built up over patrols."""
    baselines = _frame_index.get_baselines()
    if not baselines:
        return "No baselines established yet. Baselines build up over multiple patrols."
    lines = []
    for b in baselines:
        lines.append(
            f"{b['location']} | Hour: {b['hour_bucket']}:00 | "
            f"Samples: {b['sample_count']} | Typical: {b['typical_labels_json']}"
        )
    return "\n".join(lines)


SYSTEM_PROMPT = """You are a Drone Security Analyst Agent. You monitor a property using an automated drone that patrols daily. You have access to a database of video frames, tracked entities, observations, and security alerts.

Your capabilities:
- Track entities across frames (same vehicle/person gets a unique entity ID)
- Search by keyword (query_observations) or by visual similarity (search_similar_frames, find_entity_by_description)
- Review alerts from rules and operator-defined interests
- Let operators define new alert interests in natural language (add_interest)
- Answer follow-up questions using conversation history

SEARCH STRATEGY:
1. Try keyword search first (query_observations)
2. If no results, try semantic search (search_similar_frames or find_entity_by_description)
3. Never say "not found" until you've tried both approaches
4. Use list_entities to see all tracked entities

Be concise, factual, and security-focused. Always include timestamps and locations. Proactively mention concerning patterns."""

def create_agent(openai_api_key: str = None):
    if openai_api_key:
        os.environ["OPENAI_API_KEY"] = openai_api_key
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    tools = [
        query_observations,
        list_entities,
        get_entity_history,
        query_frames_by_location,
        get_all_alerts,
        get_session_summary,
        search_similar_frames,
        find_entity_by_description,
        add_interest,
        list_interests,
        scan_for_interest,
        get_video_summary,
        run_custom_query,
        get_database_schema,
    ]
    return create_react_agent(llm, tools, prompt=SYSTEM_PROMPT)

class SecurityAgent:
    def __init__(self, db_path: str = "frames.db", openai_api_key: str = None, enable_vlm: bool = False):
        init_index(db_path)
        if enable_vlm:
            init_vlm()
        self.agent = create_agent(openai_api_key)
        self.chat_history = []

    def ask(self, question: str) -> str:
        self.chat_history.append({"role": "user", "content": question})
        result = self.agent.invoke({"messages": self.chat_history})
        answer = result["messages"][-1].content
        self.chat_history.append({"role": "assistant", "content": answer})
        return answer

    def reset_history(self):
        self.chat_history = []