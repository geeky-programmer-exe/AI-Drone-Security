# simulator/frame_generator.py
"""Synthetic video frame generator for testing.

Creates OpenCV images with colored rectangles representing vehicles
and people at patrol locations. Supports day/night rendering."""
import cv2
import numpy as np
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime

@dataclass
class FrameData:
    frame_id: int
    image: np.ndarray
    text_description: str
    timestamp: datetime
    location_name: str

SCENARIOS = [
    {
        "description": "Blue Ford F150 entering through main gate",
        "objects": [{"type": "truck", "color": (255, 100, 0), "rect": (150, 200, 300, 150), "label": "Blue Ford F150"}],
        "location": "Main Gate",
    },
    {
        "description": "Person walking near parking lot",
        "objects": [{"type": "person", "color": (0, 255, 0), "rect": (300, 150, 60, 150), "label": "Person"}],
        "location": "Parking Lot",
    },
    {
        "description": "Person loitering at main gate at night",
        "objects": [{"type": "person", "color": (0, 200, 0), "rect": (320, 180, 50, 140), "label": "Person loitering"}],
        "location": "Main Gate",
        "night": True,
    },
    {
        "description": "White sedan parked at loading dock",
        "objects": [{"type": "car", "color": (255, 255, 255), "rect": (100, 250, 250, 100), "label": "White Sedan"}],
        "location": "Loading Dock",
    },
    {
        "description": "Two people near warehouse entrance",
        "objects": [
            {"type": "person", "color": (0, 255, 0), "rect": (200, 160, 50, 140), "label": "Person 1"},
            {"type": "person", "color": (0, 200, 50), "rect": (280, 170, 50, 130), "label": "Person 2"},
        ],
        "location": "Warehouse",
    },
    {
        "description": "Blue Ford F150 parked at warehouse",
        "objects": [{"type": "truck", "color": (255, 100, 0), "rect": (120, 220, 300, 150), "label": "Blue Ford F150"}],
        "location": "Warehouse",
    },
    {
        "description": "Delivery van at loading dock",
        "objects": [{"type": "van", "color": (200, 200, 0), "rect": (80, 200, 350, 160), "label": "Delivery Van"}],
        "location": "Loading Dock",
    },
    {
        "description": "Person climbing the perimeter fence",
        "objects": [{"type": "person", "color": (0, 200, 0), "rect": (310, 170, 50, 150), "label": "Intruder at fence"}],
        "location": "Perimeter Fence North",
    },
    {
        "description": "Empty perimeter fence area",
        "objects": [],
        "location": "Perimeter Fence North",
    },
]

def _draw_frame(scenario: dict, width=640, height=480) -> np.ndarray:
    is_night = scenario.get("night", False)
    bg_color = (30, 30, 40) if is_night else (180, 220, 180)
    img = np.full((height, width, 3), bg_color, dtype=np.uint8)

    # ground
    ground_color = (50, 50, 50) if is_night else (140, 140, 140)
    cv2.rectangle(img, (0, height // 2), (width, height), ground_color, -1)

    # objects
    for obj in scenario.get("objects", []):
        x, y, w, h = obj["rect"]
        cv2.rectangle(img, (x, y), (x + w, y + h), obj["color"], -1)
        cv2.rectangle(img, (x, y), (x + w, y + h), (0, 0, 0), 2)
        cv2.putText(img, obj["label"], (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    return img

def generate_frames(timestamps: list, locations: list) -> List[FrameData]:
    """Generate one synthetic frame per (timestamp, location) pair.

    Scenario selection is per-location: each location keeps its own visit
    counter, and the n-th visit picks the n-th scenario tagged for that
    location (modulo the number of scenarios). This makes the simulator
    deterministic in the small-N regime — e.g. the first visit to
    "Perimeter Fence North" reliably shows the intruder scenario, the
    second reliably shows an empty fence, regardless of how many other
    locations the drone visits in between.
    """
    # Pre-bucket scenarios by location once.
    by_location: dict = {}
    for s in SCENARIOS:
        by_location.setdefault(s["location"], []).append(s)

    visit_count: dict = {}
    frames = []
    for i, (ts, loc) in enumerate(zip(timestamps, locations)):
        matching = by_location.get(loc)
        if matching:
            v = visit_count.get(loc, 0)
            scenario = matching[v % len(matching)]
            visit_count[loc] = v + 1
        else:
            # Unknown location: fall back to round-robin across all scenarios.
            scenario = SCENARIOS[i % len(SCENARIOS)]

        # Night override based on hour-of-day.
        if ts.hour >= 22 or ts.hour < 5:
            scenario = {**scenario, "night": True}

        img = _draw_frame(scenario)
        frames.append(FrameData(
            frame_id=i,
            image=img,
            text_description=scenario["description"],
            timestamp=ts,
            location_name=loc,
        ))
    return frames