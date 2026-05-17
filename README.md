# 🛡️ Drone Security Analyst Agent

> AI-powered drone security monitoring system with open-vocabulary entity detection, natural-language alerting, and conversational analysis.

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://python.org)
[![Modal](https://img.shields.io/badge/GPU-Modal-purple.svg)](https://modal.com)
[![LangChain](https://img.shields.io/badge/agent-LangChain-green.svg)](https://langchain.com)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-red.svg)](https://streamlit.io)

---

## 📋 Overview

An end-to-end system that processes drone video feeds to detect, track, and analyze security events. Built on an **open-vocabulary, embedding-driven architecture** — no hardcoded object categories, no regex-based detection, no enum constraints anywhere.

**Key capabilities:**
- 🎥 **Adaptive frame sampling** — motion-based variable-rate sampling concentrates analysis on high-action segments
- 🧠 **Dual VLM pipeline** — Qwen2-VL (captioning) + CLIP ViT-L-14 (embeddings) on Modal GPU
- 🔍 **LLM structured extraction** — GPT-4o-mini with vision extracts entities using Pydantic schemas with open strings
- 🏷️ **Entity tracking** — cross-frame re-identification via label consistency + embedding centroids
- 🚨 **Three-tier alerting** — minimal rules + natural-language interests + anomaly detection
- 💬 **Conversational agent** — 14-tool LangChain ReAct agent for interactive querying
- 📊 **Streamlit dashboard** — visual frames, entities, alerts, chat, and interest management

---

## 🏗️ Architecture

```
Video Input → Adaptive Frame Sampler (motion-based)
    → Modal GPU (Qwen2-VL caption + CLIP embedding)
    → GPT-4o-mini (structured entity extraction with image)
    → Entity Re-ID (exact label matching)
    → Alert Pipeline:
        ├── Rule Engine (2 minimal rules)
        ├── Interest Engine (operator-defined, CLIP similarity)
        └── Anomaly Engine (baseline novelty scoring)
    → SQLite (7 tables, keyword + semantic search)
    → LangChain Agent (14 tools, conversational)
    → Streamlit Dashboard (5 tabs)
```

---

## 📁 Project Structure

```
├── 📂 simulator/
│   ├── telemetry_generator.py    # Simulated drone GPS/altitude/battery
│   ├── frame_generator.py        # Synthetic video frames with OpenCV
│   └── adaptive_sampler.py       # Motion-based adaptive frame sampling
├── 📂 vlm/
│   └── modal_blip.py             # Qwen2-VL + CLIP on Modal A100 GPU
├── 📂 processing/
│   ├── llm_extractor.py          # GPT-4o-mini structured extraction
│   ├── event_processor.py        # 7-step pipeline orchestrator
│   ├── alert_engine.py           # 2 minimal hardcoded rules
│   ├── interest_engine.py        # Natural-language interest matching
│   └── anomaly_engine.py         # Baseline anomaly detection
├── 📂 storage/
│   └── frame_index.py            # SQLite with embedding search
├── 📂 agent/
│   └── langchain_agent.py        # LangChain ReAct agent, 14 tools
├── main.py                       # CLI entry point
├── dashboard.py                  # Streamlit web dashboard
├── test_modal.py                 # Modal service test script
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## 🚀 Setup & Installation

### Prerequisites

- **Python 3.12** (3.13+ not recommended due to package compatibility)
- **Modal account** — free tier includes $30 GPU credits ([modal.com](https://modal.com))
- **OpenAI API key** — for GPT-4o-mini extraction and agent ([platform.openai.com](https://platform.openai.com))

### 1️⃣ Clone & Create Environment

```bash
git clone https://github.com/YOUR_USERNAME/AI-Drone-Security.git
cd AI-Drone-Security

# Create virtual environment with Python 3.12
py -3.12 -m venv venv          # Windows
# python3.12 -m venv venv      # Linux/Mac

# Activate
venv\Scripts\activate          # Windows
# source venv/bin/activate      # Linux/Mac
```

### 2️⃣ Install Dependencies

```bash
pip install -r requirements.txt
```

**Core dependencies:**
- `langchain`, `langchain-openai`, `langgraph` — Agent framework
- `opencv-python` — Video processing and frame rendering
- `modal` — Serverless GPU compute
- `streamlit` — Web dashboard
- `python-dotenv` — Environment variable management
- `pydantic` — Structured LLM output schemas

### 3️⃣ Configure Environment Variables

Create a `.env` file in the project root:

```bash
# .env
OPENAI_API_KEY=sk-your-openai-api-key-here
```

> ⚠️ Never commit `.env` to git. It's already in `.gitignore`.

### 4️⃣ Setup Modal (GPU Compute)

```bash
# Install Modal CLI (included in requirements.txt)
modal token new
# This opens your browser — log in to authenticate

# Deploy the VLM service
modal deploy vlm/modal_blip.py
```

**What gets deployed:**
- Qwen2-VL-7B-Instruct (scene captioning)
- CLIP ViT-L-14 (768-dim embeddings)
- Runs on A100 GPU, auto-scales to zero when idle
- First cold start downloads models (~5 min), cached after

**Cost:** ~$0.02/frame processed. $30 free credits cover ~1500 frames.

### 5️⃣ Create __init__.py Files

```bash
# Windows
type nul > simulator\__init__.py
type nul > processing\__init__.py
type nul > storage\__init__.py
type nul > agent\__init__.py
type nul > vlm\__init__.py

# Linux/Mac
touch simulator/__init__.py processing/__init__.py storage/__init__.py agent/__init__.py vlm/__init__.py
```

---

## 🎮 Usage

### CLI — Simulated Patrol (No Video Needed)

```bash
# Without VLM (uses text descriptions — fast, free)
python main.py --mode simulated --frames 8 --no-vlm

# With VLM (sends synthetic frames to Modal)
python main.py --mode simulated --frames 8
```

### CLI — Real Video Analysis

```bash
# Basic
python main.py --mode video --video footage.mp4

# Custom adaptive sampling
python main.py --mode video --video footage.mp4 \
    --high-interval 5 --low-interval 30 --motion-threshold 25

# Without VLM (uses GPT-4o-mini vision only)
python main.py --mode video --video footage.mp4 --no-vlm
```

### CLI — Agent Only (Reuse Existing DB)

```bash
python main.py --mode agent --db frames.db
```

### Streamlit Dashboard

```bash
streamlit run dashboard.py --logger.level error
```

Then open `http://localhost:8501` in your browser. Upload a video, configure sampling, and process.

---

## 🔧 CLI Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `--mode` | `simulated`, `video`, or `agent` | `simulated` |
| `--frames` | Number of simulated frames | `8` |
| `--video` | Path to video file | — |
| `--no-vlm` | Skip Modal VLM, use text/GPT-4o-mini only | `False` |
| `--db` | SQLite database path | `frames.db` |
| `--high-interval` | Frames between samples during high motion | `5` |
| `--low-interval` | Frames between samples during low motion | `30` |
| `--motion-threshold` | Pixel diff threshold for motion detection | `25.0` |

---

## 🗄️ Database Schema

| Table | Purpose |
|-------|---------|
| `frames` | Per-frame metadata, VLM descriptions, GPS, motion score |
| `entities` | Unique tracked entities with sighting counts and centroid embeddings |
| `observations` | Per-frame entity sightings with activity and appearance |
| `frame_embeddings` | CLIP 768-dim vectors for semantic frame search |
| `interests` | Operator-defined alert rules with embeddings and conditions |
| `alerts` | All generated alerts (rule, interest, anomaly) |
| `baselines` | Learned per-location per-hour normal patterns |

---

## 🤖 Agent Tools

The LangChain agent has 14 tools:

| Tool | Description |
|------|-------------|
| `query_observations` | Search observations by label substring |
| `list_entities` | List all tracked entities with sighting counts |
| `get_entity_history` | Full timeline of a specific entity |
| `query_frames_by_location` | Find frames at a location |
| `get_all_alerts` | Retrieve alerts with optional filters |
| `get_session_summary` | Aggregate patrol statistics |
| `search_similar_frames` | CLIP semantic search for visually similar frames |
| `find_entity_by_description` | Find entity by visual description |
| `add_interest` | Define new alert interest in natural language |
| `list_interests` | List operator-defined interests |
| `scan_for_interest` | Retroactively scan past frames for a new interest |
| `get_video_summary` | One-sentence session summary |
| `run_custom_query` | Execute arbitrary SELECT SQL |
| `get_database_schema` | Get full SQLite schema |

---

## 🔑 Design Decisions

### Why Open Vocabulary Over Enums
Drone security faces unknown unknowns. An enum-based system has zero recall on anything outside its predefined schema. Our system uses free-form LLM extraction — it handles forklifts, horse carts, delivery drones, or any novel entity without code changes.

### Why Dual VLM + LLM Pipeline
Qwen2-VL provides fast captions and CLIP provides embeddings for search. GPT-4o-mini sees the actual frame image for accurate structured extraction. Each model compensates for the others' weaknesses.

### Why Natural-Language Interests
Operators define alert rules in plain English without engineering support. The system matches using CLIP embedding similarity — no keyword lists, no regex.

### Why Minimal Hardcoded Rules
Only 2 rules exist (after-hours, perimeter). Everything else is operator-configurable via interests. This avoids rule proliferation and makes the system adaptable to any property.

### Why Modal for GPU
Serverless GPU-on-demand with auto-scaling to zero. No GPU procurement, no idle costs. Cold starts are ~2 min, then each frame processes in seconds.

---

## ⚠️ Known Limitations

- **Label-based re-ID** merges visually similar entities (two men in dark clothing). Fix: per-entity crop embeddings with DINOv2.
- **Python-side cosine similarity** is O(N) — doesn't scale past ~10K frames. Fix: pgvector or Qdrant.
- **VLM color inconsistency** — same car may be described as "white" or "silver" across frames. Mitigated by the known_entities prompt context.
- **Anomaly baselines** need multiple patrols to be meaningful. First patrol marks everything as novel.

---

## 🔮 Future Work

- Per-entity crop embeddings with DINOv2/OSNet for fine-grained re-ID
- OWLv2/GroundingDINO for open-vocab bounding box detection
- ByteTrack integration for motion-based tracking within video
- Multi-camera fusion across multiple drone feeds
- Video-level patrol report generation
- Active learning from operator confirmations
- Vector database (pgvector/Qdrant) for production-scale search

---

## 💰 Cost Estimates

| Component | Cost | Notes |
|-----------|------|-------|
| Modal VLM (A100) | ~$0.02/frame | Qwen2-VL + CLIP |
| GPT-4o-mini extraction | ~$0.005/frame | With detail=high image |
| GPT-4o-mini agent | ~$0.001/query | Text only |
| **Total (20-frame video)** | **~$0.50** | All-inclusive |

---

## 📄 Generating Documentation

```bash
pip install pdoc
pdoc simulator processing storage vlm agent -o docs/
```

This generates HTML documentation from the docstrings in each module.

---

## 🧪 Running Tests

```bash
python -m pytest tests/ -v
```

---

## 📝 License

This project was developed as part of an AI Engineer assignment. All rights reserved.

---

## 🛠️ AI Tools Used

- **Claude** (Anthropic) — Architecture design, code generation, debugging, documentation
- **GPT-4o-mini** (OpenAI) — Entity extraction within the pipeline
- **Qwen2-VL** (Alibaba) — Scene captioning on Modal GPU
- **CLIP ViT-L-14** (OpenAI/LAION) — Embedding generation for semantic search
