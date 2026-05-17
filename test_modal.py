
"""Quick test script for the Modal VLM service.

Sends a sample frame to the deployed Modal service and prints
the Qwen2-VL description and CLIP embedding length. Used to
verify the service is running and accessible.

Usage:
    python test_modal.py
"""
# test_modal.py
import modal

VLMService = modal.Cls.from_name("drone-vlm", "VLMService")
service = VLMService()

# Test with a simple image
from PIL import Image
import io

img = Image.new("RGB", (100, 100), (255, 0, 0))
buf = io.BytesIO()
img.save(buf, format="JPEG")
image_bytes = buf.getvalue()

# Try calling directly
result = service.describe_frame.remote(image_bytes)
print("Result:", result)
print("Type:", type(result))