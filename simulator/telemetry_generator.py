
"""Simulated drone telemetry data generator.

Generates realistic GPS, altitude, and battery data for a drone
patrolling fixed waypoints. Used in simulated mode for pipeline testing."""
import random
from datetime import datetime, timedelta
from dataclasses import dataclass

@dataclass
class TelemetryData:
    timestamp: datetime
    drone_lat: float
    drone_lon: float
    altitude: float  # meters
    battery: float   # percentage
    location_name: str

PATROL_POINTS = [
    {"name": "Main Gate", "lat": 37.7749, "lon": -122.4194},
    {"name": "Parking Lot", "lat": 37.7751, "lon": -122.4180},
    {"name": "Warehouse", "lat": 37.7745, "lon": -122.4170},
    {"name": "Perimeter Fence North", "lat": 37.7760, "lon": -122.4185},
    {"name": "Loading Dock", "lat": 37.7742, "lon": -122.4190},
]

def generate_telemetry(num_frames: int, start_time: datetime = None, interval_seconds: int = 30):
    if start_time is None:
        start_time = datetime.now().replace(hour=0, minute=0, second=0)
    
    telemetry = []
    for i in range(num_frames):
        point = PATROL_POINTS[i % len(PATROL_POINTS)]
        t = TelemetryData(
            timestamp=start_time + timedelta(seconds=i * interval_seconds),
            drone_lat=point["lat"] + random.uniform(-0.0001, 0.0001),
            drone_lon=point["lon"] + random.uniform(-0.0001, 0.0001),
            altitude=round(random.uniform(15, 30), 1),
            battery=round(100 - (i * 0.5) + random.uniform(-1, 1), 1),
            location_name=point["name"],
        )
        telemetry.append(t)
    return telemetry