# processing/llm_extractor.py
"""LLM-based structured entity extraction from video frames.

Uses GPT-4o-mini with vision to extract entities with open-vocabulary
labels, categories, and activities. All fields are free-form strings
assigned by the LLM. Maintains cross-frame label consistency via a
known_entities context list."""
import os
import base64
from typing import List, Optional
from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

class ObservedEntity(BaseModel):
    short_label: str          # "white BMW Z4", "person in gray hoodie"
    entity_category: str      # LLM decides freely
    appearance: str
    activity: Optional[str] = None
    distinguishing_marks: Optional[str] = None

class FrameAnalysis(BaseModel):
    entities: List[ObservedEntity]
    scene_summary: str

SYSTEM_MSG = """You are a security camera analysis system. Extract all distinct entities visible in a drone security frame.

- One entry per real entity, no duplicates within a frame
- Assign each entity a category that best describes what it is
- Use the IMAGE as ground truth for colors and details
- Only extract entities you are confident about from the image
- If a VLM caption is provided, use it as a hint but trust the image over the caption
- Labels must be short noun phrases (2-5 words), no numbering, no parentheses
- Every label must be distinguishable from other entities of the same category
- Scene summary: one sentence"""

class LLMExtractor:
    def __init__(self, api_key: str = None):
        if api_key:
            os.environ["OPENAI_API_KEY"] = api_key
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0).with_structured_output(FrameAnalysis)
        self.known_entities = []

    def extract(self, vlm_description: str, location: str = "",
                timestamp: str = "", image_bytes: bytes = None) -> FrameAnalysis:
        try:
            content = []

            if image_bytes:
                b64 = base64.b64encode(image_bytes).decode("utf-8")
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "low"},
                })

            text = f"Location: {location}\nTime: {timestamp}\n"
            if vlm_description:
                text += f"VLM caption: {vlm_description}\n"
            if self.known_entities:
                text += f"\nAlready tracked entities: {', '.join(self.known_entities)}\n"
                text += "CRITICAL: If an entity in this frame matches one above, reuse the EXACT label even if the color appears slightly different due to lighting. Same physical object = same label.\n"
            text += "\nExtract all entities visible in this frame."
            content.append({"type": "text", "text": text})

            messages = [
                SystemMessage(content=SYSTEM_MSG),
                HumanMessage(content=content),
            ]

            result = self.llm.invoke(messages)

            for e in result.entities:
                if e.short_label not in self.known_entities:
                    self.known_entities.append(e.short_label)

            return result
        except Exception as e:
            print(f"  [LLM Extractor] Error: {e}")
            return FrameAnalysis(entities=[], scene_summary=vlm_description or "Analysis failed")