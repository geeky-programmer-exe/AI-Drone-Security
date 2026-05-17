
"""CLI entry point for the Drone Security Analyst Agent.

Supports three operational modes:
- ``simulated``: Generates synthetic frames and telemetry for testing.
- ``video``: Processes a real video file with adaptive frame sampling.
- ``agent``: Launches the interactive agent against an existing database.

After pipeline processing, automatically launches the agent in
interactive mode for querying results.

Usage:
    python main.py --mode simulated --frames 8
    python main.py --mode video --video footage.mp4
    python main.py --mode agent --db frames.db
"""
# main.py
import os
import cv2
import argparse
from datetime import datetime
from dotenv import load_dotenv
from simulator.telemetry_generator import generate_telemetry
from simulator.frame_generator import generate_frames
from simulator.adaptive_sampler import AdaptiveFrameSampler
from processing.event_processor import EventProcessor
from agent.langchain_agent import SecurityAgent

load_dotenv()

def save_frames(frames, output_dir="output/frames"):
    os.makedirs(output_dir, exist_ok=True)
    for i, f in enumerate(frames):
        img = f.image if hasattr(f, 'image') else f
        frame_id = f.frame_id if hasattr(f, 'frame_id') else i
        path = os.path.join(output_dir, f"frame_{frame_id:04d}.jpg")
        cv2.imwrite(path, img)
    print(f"Saved {len(frames)} frames to {output_dir}/")

def run_simulated(num_frames=8, use_vlm=True, db_path="frames.db", api_key=None):
    print("=" * 60)
    print("MODE: SIMULATED PATROL")
    print("=" * 60)

    print("\n[1/4] Generating telemetry...")
    start_time = datetime.now().replace(hour=22, minute=0, second=0)
    telemetry = generate_telemetry(num_frames, start_time=start_time, interval_seconds=900)
    for t in telemetry:
        print(f"  {t.timestamp.strftime('%H:%M')} | {t.location_name} | Alt: {t.altitude}m | Bat: {t.battery}%")

    print("\n[2/4] Generating frames...")
    timestamps = [t.timestamp for t in telemetry]
    locations = [t.location_name for t in telemetry]
    frames = generate_frames(timestamps, locations)
    save_frames(frames)

    print("\n[3/4] Processing frames...")
    processor = EventProcessor(db_path=db_path, use_vlm=use_vlm, api_key=api_key)
    results = processor.process_simulated(frames, telemetry)

    _print_summary(processor)
    processor.close()
    return results

def run_video(video_path: str, use_vlm=True, db_path="frames.db", api_key=None,
              high_interval=5, low_interval=30, motion_threshold=25.0):
    print("=" * 60)
    print(f"MODE: REAL VIDEO — {video_path}")
    print("=" * 60)

    print("\n[1/3] Adaptive frame sampling...")
    sampler = AdaptiveFrameSampler(
        high_motion_interval=high_interval,
        low_motion_interval=low_interval,
        motion_threshold=motion_threshold,
    )
    sampled = sampler.sample_video(video_path)
    save_frames(sampled, output_dir="output/video_frames")

    print(f"\n[2/3] Processing {len(sampled)} sampled frames...")
    processor = EventProcessor(db_path=db_path, use_vlm=use_vlm, api_key=api_key)
    results = processor.process_video_frames(sampled)

    _print_summary(processor)
    processor.close()
    return results

def _print_summary(processor):
    summary = processor.get_summary()
    print(f"\n{'=' * 60}")
    print("PATROL SUMMARY")
    print(f"{'=' * 60}")
    print(f"Frames processed: {summary['total_frames']}")
    print(f"Observations: {summary['total_observations']}")
    print(f"Unique entities tracked: {summary['total_entities']}")
    print(f"Alerts triggered: {summary['total_alerts']}")
    print(f"Labels seen: {', '.join(summary['unique_labels'])}")

    if processor.all_alerts:
        print(f"\n{'=' * 60}")
        print("SECURITY ALERTS")
        print(f"{'=' * 60}")
        for alert in processor.all_alerts:
            print(f"  [{alert.severity}] {alert.source}:{alert.source_ref} — {alert.message}")

def run_agent(db_path="frames.db", enable_vlm=False):
    print(f"\n{'=' * 60}")
    print("SECURITY ANALYST AGENT — Interactive Mode")
    print("Commands: 'quit' to exit, 'reset' to clear history, 'demo' for demo queries")
    print(f"{'=' * 60}")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("Error: Set OPENAI_API_KEY in .env file")
        return

    agent = SecurityAgent(db_path=db_path, openai_api_key=api_key, enable_vlm=enable_vlm)

    demo_queries = [
        "Give me a summary of today's patrol.",
        "List all entities tracked.",
        "Were there any security alerts?",
        "Give me a one-sentence video summary.",
    ]

    print("\nRunning demo queries...\n")
    for q in demo_queries:
        print(f"Q: {q}")
        answer = agent.ask(q)
        print(f"A: {answer}\n")

    agent.reset_history()
    while True:
        try:
            question = input("\nYou: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break
        if question.lower() == "quit":
            break
        if question.lower() == "reset":
            agent.reset_history()
            print("History cleared.")
            continue
        if question.lower() == "demo":
            for q in demo_queries:
                print(f"Q: {q}")
                print(f"A: {agent.ask(q)}\n")
            continue
        if not question:
            continue
        answer = agent.ask(question)
        print(f"Agent: {answer}")

def main():
    parser = argparse.ArgumentParser(description="Drone Security Analyst Agent")
    parser.add_argument("--mode", choices=["simulated", "video", "agent"], default="simulated")
    parser.add_argument("--frames", type=int, default=8)
    parser.add_argument("--video", type=str)
    parser.add_argument("--no-vlm", action="store_true")
    parser.add_argument("--db", type=str, default="frames.db")
    parser.add_argument("--high-interval", type=int, default=5)
    parser.add_argument("--low-interval", type=int, default=30)
    parser.add_argument("--motion-threshold", type=float, default=25.0)
    args = parser.parse_args()

    if args.mode != "agent" and os.path.exists(args.db):
        os.remove(args.db)

    api_key = os.getenv("OPENAI_API_KEY")
    use_vlm = not args.no_vlm

    if args.mode == "simulated":
        run_simulated(num_frames=args.frames, use_vlm=use_vlm, db_path=args.db, api_key=api_key)
        run_agent(db_path=args.db, enable_vlm=use_vlm)

    elif args.mode == "video":
        if not args.video:
            print("Error: --video path required")
            return
        run_video(
            video_path=args.video, use_vlm=use_vlm, db_path=args.db, api_key=api_key,
            high_interval=args.high_interval, low_interval=args.low_interval,
            motion_threshold=args.motion_threshold,
        )
        run_agent(db_path=args.db, enable_vlm=use_vlm)

    elif args.mode == "agent":
        run_agent(db_path=args.db, enable_vlm=use_vlm)

if __name__ == "__main__":
    main()