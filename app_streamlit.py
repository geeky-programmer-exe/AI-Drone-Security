
"""Streamlit dashboard for the Drone Security Analyst Agent.

Provides a web-based UI with five tabs:
- Frames: Visual grid of sampled frames with entity annotations.
- Entities: Tracked entities with sighting counts and timelines.
- Alerts: Filterable alert list by source and severity.
- Agent Chat: Conversational interface to the LangChain agent.
- Interests: Operator-defined alert interests with condition forms.

Supports video upload with configurable adaptive sampling parameters,
simulated patrol generation, and full data clearing between sessions.

Launch:
    streamlit run dashboard.py --logger.level error
"""
# dashboard.py
import os
os.environ["TRANSFORMERS_NO_ADVISORY_WARNINGS"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import warnings
warnings.filterwarnings("ignore")

import streamlit as st
import cv2
import glob
import gc
import json
import time
import tempfile
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="Drone Security Analyst", layout="wide")
st.title("🛡️ Drone Security Analyst Agent")

DB_PATH = "frames.db"


def close_all_db():
    gc.collect()
    for key in ["index", "agent", "messages"]:
        if key in st.session_state:
            if key == "index":
                try:
                    st.session_state.index.close()
                except Exception:
                    pass
            del st.session_state[key]


def clear_frame_dirs():
    for d in ["output/frames", "output/video_frames"]:
        if os.path.exists(d):
            for f in glob.glob(os.path.join(d, "*.jpg")):
                os.remove(f)


def delete_db():
    close_all_db()
    clear_frame_dirs()
    for _ in range(5):
        try:
            if os.path.exists(DB_PATH):
                os.remove(DB_PATH)
            return True
        except PermissionError:
            time.sleep(0.5)
    return False


# --- Sidebar ---
st.sidebar.header("📹 Video Input")
uploaded_video = st.sidebar.file_uploader("Upload security footage", type=["mp4", "avi", "mov", "mkv"])
use_vlm = st.sidebar.checkbox("Enable VLM (Modal GPU)", value=False)
num_frames_sim = st.sidebar.slider("Simulated frames", 4, 20, 8)

st.sidebar.header("⚙️ Adaptive Sampling")
high_interval = st.sidebar.slider("High motion interval", 1, 20, 5)
low_interval = st.sidebar.slider("Low motion interval", 10, 60, 30)
motion_threshold = st.sidebar.slider("Motion threshold", 5.0, 50.0, 25.0)

# --- Process Video ---
if st.sidebar.button("🚀 Process Video", type="primary"):
    if uploaded_video:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
            tmp.write(uploaded_video.read())
            video_path = tmp.name

        delete_db()

        with st.spinner("Processing video..."):
            from simulator.adaptive_sampler import AdaptiveFrameSampler
            from processing.event_processor import EventProcessor

            sampler = AdaptiveFrameSampler(
                high_motion_interval=high_interval,
                low_motion_interval=low_interval,
                motion_threshold=motion_threshold,
            )
            sampled = sampler.sample_video(video_path)

            os.makedirs("output/video_frames", exist_ok=True)
            for sf in sampled:
                cv2.imwrite(f"output/video_frames/frame_{sf.frame_id:04d}.jpg", sf.image)

            st.sidebar.success(f"Sampled {len(sampled)} frames")

            api_key = os.getenv("OPENAI_API_KEY")
            processor = EventProcessor(db_path=DB_PATH, use_vlm=use_vlm, api_key=api_key)

            progress = st.progress(0)
            for i, sf in enumerate(sampled):
                processor.process_frame(
                    frame_id=sf.frame_id, image=sf.image,
                    timestamp=sf.timestamp, location="Patrol Area",
                    text_description="", motion_score=sf.motion_score,
                )
                progress.progress((i + 1) / len(sampled))

            processor.close()

        os.unlink(video_path)
        close_all_db()
        st.rerun()
    else:
        st.sidebar.warning("Upload a video first")

# --- Simulated Patrol ---
if st.sidebar.button("🎯 Run Simulated Patrol"):
    delete_db()

    with st.spinner("Running simulated patrol..."):
        from simulator.telemetry_generator import generate_telemetry
        from simulator.frame_generator import generate_frames
        from processing.event_processor import EventProcessor

        start_time = datetime.now().replace(hour=22, minute=0, second=0)
        telemetry = generate_telemetry(num_frames_sim, start_time=start_time, interval_seconds=900)
        timestamps = [t.timestamp for t in telemetry]
        locations = [t.location_name for t in telemetry]
        frames = generate_frames(timestamps, locations)

        os.makedirs("output/frames", exist_ok=True)
        for f in frames:
            cv2.imwrite(f"output/frames/frame_{f.frame_id:04d}.jpg", f.image)

        api_key = os.getenv("OPENAI_API_KEY")
        processor = EventProcessor(db_path=DB_PATH, use_vlm=use_vlm, api_key=api_key)
        processor.process_simulated(frames, telemetry)
        processor.close()

    close_all_db()
    st.rerun()

# --- Clear ---
if st.sidebar.button("🗑️ Clear All Data"):
    delete_db()
    st.rerun()

# --- Main Content ---
# --- Main Content ---
if not os.path.exists(DB_PATH):
    # Force clear any stale state
    for key in ["index", "agent", "messages"]:
        if key in st.session_state:
            if key == "index":
                try:
                    st.session_state.index.close()
                except Exception:
                    pass
            del st.session_state[key]
    st.info("👆 Upload a video or run a simulated patrol to get started.")
    st.stop()

from storage.frame_index import FrameIndex
from agent.langchain_agent import SecurityAgent

if "index" not in st.session_state:
    st.session_state.index = FrameIndex(DB_PATH)

index = st.session_state.index
summary = index.get_summary()

# Metrics
m1, m2, m3, m4 = st.columns(4)
m1.metric("📷 Frames", summary["total_frames"])
m2.metric("👁️ Observations", summary["total_observations"])
m3.metric("🏷️ Entities", summary["total_entities"])
m4.metric("🚨 Alerts", summary["total_alerts"])

st.divider()

# Tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs(["📷 Frames", "🔍 Entities", "🚨 Alerts", "💬 Agent Chat", "⭐ Interests"])

# --- Tab 1: Frames ---
with tab1:
    st.subheader("Sampled Frames")
    vid_frames = sorted(glob.glob("output/video_frames/*.jpg"))
    sim_frames = sorted(glob.glob("output/frames/*.jpg"))
    frame_files = vid_frames if vid_frames else sim_frames

    if frame_files:
        cols = st.columns(4)
        for i, fpath in enumerate(frame_files):
            with cols[i % 4]:
                img = cv2.imread(fpath)
                if img is not None:
                    st.image(cv2.cvtColor(img, cv2.COLOR_BGR2RGB),
                             caption=os.path.basename(fpath), use_container_width=True)
                    try:
                        obs = index.raw_query(
                            "SELECT short_label, activity FROM observations WHERE frame_id = ?", (i,)
                        )
                        for o in obs:
                            st.caption(f"• {o['short_label']}: {o.get('activity') or 'N/A'}")
                    except Exception:
                        pass
    else:
        st.info("No frames found.")

# --- Tab 2: Entities ---
with tab2:
    st.subheader("Tracked Entities")
    entities = index.get_all_entities()
    if entities:
        for e in entities:
            with st.expander(f"Entity #{e['entity_id']}: {e['short_label']} (seen {e['sighting_count']}x)"):
                col_a, col_b = st.columns(2)
                col_a.write(f"**Appearance:** {e.get('appearance') or 'N/A'}")
                col_b.write(f"**Sightings:** {e['sighting_count']}")
                st.write(f"**First seen:** {e['first_seen']}")
                st.write(f"**Last seen:** {e['last_seen']}")
                history = index.get_entity_history(e['entity_id'])
                if history:
                    st.write("**Timeline:**")
                    for h in history:
                        st.caption(
                            f"Frame {h['frame_id']} | {h['timestamp']} | "
                            f"{h['location']} | {h.get('activity') or 'N/A'}"
                        )
    else:
        st.info("No entities tracked.")

# --- Tab 3: Alerts ---
with tab3:
    st.subheader("Security Alerts")
    c1, c2 = st.columns(2)
    src = c1.selectbox("Source", ["All", "rule", "interest", "anomaly"])
    sev = c2.selectbox("Severity", ["All", "CRITICAL", "HIGH", "MEDIUM", "LOW"])

    alerts = index.get_all_alerts(
        source=None if src == "All" else src,
        severity=None if sev == "All" else sev,
    )

    if alerts:
        for a in alerts:
            icons = {"CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🟡", "LOW": "🟢"}
            icon = icons.get(a["severity"], "⚪")
            st.markdown(f"{icon} **[{a['severity']}] {a['source']}:{a.get('source_ref', '')}**")
            st.caption(f"{a['timestamp']} | {a['message']}")
            if a.get("reasoning"):
                st.caption(f"💡 {a['reasoning']}")
            st.divider()
    else:
        st.info("No alerts.")

# --- Tab 4: Agent Chat ---
with tab4:
    st.subheader("Ask the Security Agent")

    if "agent" not in st.session_state:
        api_key = os.getenv("OPENAI_API_KEY")
        if api_key:
            st.session_state.agent = SecurityAgent(
                db_path=DB_PATH, openai_api_key=api_key, enable_vlm=False
            )
            st.session_state.messages = []
        else:
            st.error("Set OPENAI_API_KEY in .env")

    if "agent" in st.session_state:
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.write(msg["content"])

        if prompt := st.chat_input("Ask about the patrol..."):
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.write(prompt)
            with st.chat_message("assistant"):
                with st.spinner("Analyzing..."):
                    answer = st.session_state.agent.ask(prompt)
                st.write(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})

# --- Tab 5: Interests ---
with tab5:
    st.subheader("Alert Interests")
    st.caption("Define what the system should watch for. Matched via embedding similarity + conditions.")

    with st.form("add_interest_form"):
        desc = st.text_input("Description", placeholder="e.g., person near vehicle after 10pm")
        fa, fb = st.columns(2)
        severity = fa.selectbox("Severity", ["LOW", "MEDIUM", "HIGH", "CRITICAL"], index=2)
        location_cond = fb.text_input("Location (optional)", placeholder="e.g., Main Gate")
        fc, fd = st.columns(2)
        time_after = fc.text_input("After hour (optional)", placeholder="e.g., 22:00")
        time_before = fd.text_input("Before hour (optional)", placeholder="e.g., 06:00")
        submitted = st.form_submit_button("➕ Add Interest")

        if submitted and desc:
            conditions = {}
            if time_after:
                conditions["time_after"] = time_after
            if time_before:
                conditions["time_before"] = time_before
            if location_cond:
                conditions["location"] = location_cond

            try:
                from vlm.modal_blip import get_text_embedding
                embedding = get_text_embedding(desc)
            except Exception:
                embedding = [0.0] * 768

            interest_id = index.add_interest(
                description=desc,
                embedding=embedding,
                conditions_json=json.dumps(conditions) if conditions else None,
                severity=severity,
            )
            st.success(f"Interest #{interest_id} added: '{desc}'")
            st.rerun()

    st.divider()
    interests = index.list_interests()
    if interests:
        for i in interests:
            status = "✅" if i["active"] else "❌"
            cond = i.get("conditions_json") or "None"
            st.markdown(f"{status} **#{i['interest_id']}** | {i['description']} | {i['severity']} | Conditions: {cond}")
    else:
        st.info("No interests defined yet. Add one above or use Agent Chat.")