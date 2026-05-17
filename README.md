# 🛡️ Drone Security Analyst Agent

An AI-powered drone security monitoring system with open-vocabulary entity detection, natural-language alerting, and conversational analysis.

## 🎯 What It Does

Processes drone video feeds to detect, track, and analyze security events — people, vehicles, activities — without any hardcoded object categories. Operators define alert rules in plain English through a chat interface.

## 🏗️ Architecture

```
Video → Adaptive Frame Sampler (motion-based)
  → Qwen2-VL (captions) + CLIP ViT-L-14 (embeddings) on Modal A100
  → GPT-4o-mini (structured entity extraction with Pydantic)
  → Entity Re-ID (exact label matching)
  → Alerts: Rule engine (2 rules) + Interest engine (NL) + Anomaly engine
  → SQLite (7 tables, keyword + semantic search)
  → LangChain Agent (14 tools, conversational)
  → Streamlit Dashboard
```

## 📁 Project Structure

```
├── simulator/
│   ├── telemetry_generator.py     # Simulated drone telemetry
│   ├── frame_generator.py         # Synthetic video frames
│   └── adaptive_sampler.py        # Motion-based adaptive sampling
├── vlm/
│   └── modal_blip.py              # Qwen2-VL + CLIP on Modal GPU
├── processing/
│   ├── llm_extractor.py           # GPT-4o-mini structured extraction
│   ├── event_processor.py         # 7-step pipeline orchestrator
│   ├── alert_engine.py            # 2 minimal hardcoded rules
│   ├── interest_engine.py         # Natural-language interest matching
│   └── anomaly_engine.py          # Baseline anomaly detection
├── storage/
│   └── frame_index.py             # SQLite with embedding search
├── agent/
│   └── langchain_agent.py         # LangChain agent, 14 tools
├── main.py                        # CLI entry point
├── dashboard.py                   # Streamlit web UI
└── requirements.txt
```

## 🚀 Setup

### Prerequisites
- Python 3.12
- Modal account (free, $30 GPU credits) — [modal.com](https://modal.com)
- OpenAI API key — [platform.openai.com](https://platform.openai.com)

### Installation

```bash
# Clone and create environment
git clone https://github.com/YOUR_USERNAME/AI-Drone-Security.git
cd AI-Drone-Security
py -3.12 -m venv venv
venv\Scripts\activate            # Windows
# source venv/bin/activate       # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Create __init__.py files
type nul > simulator\__init__.py
type nul > processing\__init__.py
type nul > storage\__init__.py
type nul > agent\__init__.py
type nul > vlm\__init__.py
```

### ⚙️ Configure API Keys

Create a `.env` file in the project root:
```
OPENAI_API_KEY=sk-your-key-here
```

### ☁️ Deploy VLM to Modal

```bash
modal token new                    # Authenticate (opens browser)
modal deploy vlm/modal_blip.py     # Deploy Qwen2-VL + CLIP
```

First cold start downloads models (~5 min). After that, each frame processes in 1-3 seconds. Container auto-scales to zero when idle.

## 🎮 Usage

### Simulated Patrol (no GPU needed)
```bash
python main.py --mode simulated --frames 8 --no-vlm
```

### Real Video
```bash
python main.py --mode video --video footage.mp4
```

### Custom Adaptive Sampling
```bash
python main.py --mode video --video footage.mp4 --high-interval 5 --low-interval 30 --motion-threshold 25
```

### Agent Only (reuse existing DB)
```bash
python main.py --mode agent
```

### Streamlit Dashboard
```bash
streamlit run dashboard.py --logger.level error
```

## 🔧 CLI Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `--mode` | `simulated`, `video`, or `agent` | `simulated` |
| `--frames` | Simulated frame count | `8` |
| `--video` | Path to video file | — |
| `--no-vlm` | Skip Modal VLM | `False` |
| `--db` | Database path | `frames.db` |
| `--high-interval` | High motion sample interval | `5` |
| `--low-interval` | Low motion sample interval | `30` |
| `--motion-threshold` | Motion detection threshold | `25.0` |

## 🤖 Agent Tools

The agent has 14 tools including: observation search, entity listing/history, location queries, alert filtering, semantic frame search, entity search by description, interest definition/listing/scanning, video summary, custom SQL, and schema inspection.

## 💰 Cost

| Component | Cost |
|-----------|------|
| Modal VLM (A100) | ~$0.02/frame |
| GPT-4o-mini extraction | ~$0.005/frame |
| GPT-4o-mini agent | ~$0.001/query |
| **Total (20-frame video)** | **~$0.50** |

## 📄 Documentation

Generate HTML docs from docstrings:
```bash
pip install pdoc
pdoc simulator processing storage vlm agent -o docs/
```

## 🛠️ AI Tools Used

- **Claude** (Anthropic) — Code boilerplates, modularization, debugging, documentation
- **GPT-4o-mini** (OpenAI) — Entity extraction in the pipeline
- **Qwen2-VL** (Alibaba) — Scene captioning on Modal GPU
- **CLIP ViT-L-14** (OpenAI/LAION) — Embedding generation
