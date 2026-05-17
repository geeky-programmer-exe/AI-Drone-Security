
"""Motion-based adaptive frame sampler for real video files.

Samples frames at variable rates based on inter-frame motion.
High-motion segments are sampled densely, static scenes sparsely.
This reduces VLM compute cost while preserving event coverage."""
import cv2
import numpy as np
from dataclasses import dataclass
from typing import List, Tuple
from datetime import datetime, timedelta

@dataclass
class SampledFrame:
    frame_id: int
    image: np.ndarray
    timestamp: datetime
    motion_score: float
    original_frame_num: int

class AdaptiveFrameSampler:
    def __init__(self, high_motion_interval=5, low_motion_interval=30, motion_threshold=25.0):
        self.high_motion_interval = high_motion_interval
        self.low_motion_interval = low_motion_interval
        self.motion_threshold = motion_threshold

    def _compute_motion(self, prev_frame: np.ndarray, curr_frame: np.ndarray) -> float:
        prev_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
        curr_gray = cv2.cvtColor(curr_frame, cv2.COLOR_BGR2GRAY)
        diff = cv2.absdiff(prev_gray, curr_gray)
        return float(np.mean(diff))

    def sample_video(self, video_path: str, start_time: datetime = None) -> List[SampledFrame]:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        if start_time is None:
            start_time = datetime.now().replace(hour=22, minute=0, second=0)

        sampled = []
        prev_frame = None
        frame_num = 0
        sample_id = 0
        frames_since_sample = 0
        current_interval = self.low_motion_interval

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if prev_frame is not None:
                motion = self._compute_motion(prev_frame, frame)
                current_interval = (
                    self.high_motion_interval if motion > self.motion_threshold
                    else self.low_motion_interval
                )
            else:
                motion = 0.0

            if frames_since_sample >= current_interval or frame_num == 0:
                timestamp = start_time + timedelta(seconds=frame_num / fps)
                sampled.append(SampledFrame(
                    frame_id=sample_id,
                    image=frame,
                    timestamp=timestamp,
                    motion_score=motion,
                    original_frame_num=frame_num,
                ))
                sample_id += 1
                frames_since_sample = 0

            prev_frame = frame.copy()
            frame_num += 1
            frames_since_sample += 1

        cap.release()
        print(f"Sampled {len(sampled)} frames from {frame_num} total (ratio: {len(sampled)/max(frame_num,1):.2%})")
        return sampled