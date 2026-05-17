# vlm/modal_blip.py
"""Vision Language Model service on Modal GPU.

Deploys Qwen2-VL-7B (captioning) and CLIP ViT-L-14 (embeddings)
on an A100 GPU. Models load once via @modal.enter() and persist
across requests within the 300s scaledown window.

Deployment: modal deploy vlm/modal_blip.py"""
import modal

app = modal.App("drone-vlm")

vlm_image = modal.Image.debian_slim(python_version="3.10").pip_install(
    "torch", "transformers", "Pillow", "open-clip-torch", "accelerate", "qwen-vl-utils"
)

@app.cls(image=vlm_image, gpu="A100", scaledown_window=300)
class VLMService:
    @modal.enter()
    def load_models(self):
        from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
        import open_clip
        import torch

        self.device = "cuda"
        self.processor = AutoProcessor.from_pretrained("Qwen/Qwen2-VL-7B-Instruct")
        self.model = Qwen2VLForConditionalGeneration.from_pretrained(
            "Qwen/Qwen2-VL-7B-Instruct",
            torch_dtype=torch.float16,
            device_map="auto",
        )
        self.clip_model, _, self.clip_preprocess = open_clip.create_model_and_transforms(
            "ViT-L-14", pretrained="laion2b_s32b_b82k"
        )
        self.clip_model = self.clip_model.to(self.device)
        self.clip_tokenizer = open_clip.get_tokenizer("ViT-L-14")

    @modal.method()
    def process_frame(self, image_bytes: bytes) -> dict:
        from PIL import Image
        from qwen_vl_utils import process_vision_info
        import torch, io

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")

        messages = [
            {"role": "user", "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": "Describe this security camera frame in one brief sentence. Be specific about colors, counts, and distinguishing details of every entity visible."},
            ]}
        ]

        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        image_inputs, video_inputs = process_vision_info(messages)
        inputs = self.processor(
            text=[text], images=image_inputs, videos=video_inputs,
            padding=True, return_tensors="pt"
        ).to(self.device)

        with torch.no_grad():
            output = self.model.generate(**inputs, max_new_tokens=100)
        
        decoded = self.processor.batch_decode(
            output[:, inputs.input_ids.shape[1]:], skip_special_tokens=True
        )[0]

        # CLIP embedding
        image_input = self.clip_preprocess(image).unsqueeze(0).to(self.device)
        with torch.no_grad():
            embedding = self.clip_model.encode_image(image_input)
            embedding /= embedding.norm(dim=-1, keepdim=True)

        return {
            "description": decoded,
            "embedding": embedding.cpu().squeeze().tolist(),
        }

    @modal.method()
    def embed_text(self, text: str) -> list:
        import torch

        tokens = self.clip_tokenizer([text]).to(self.device)
        with torch.no_grad():
            embedding = self.clip_model.encode_text(tokens)
            embedding /= embedding.norm(dim=-1, keepdim=True)
        return embedding.cpu().squeeze().tolist()


# Local helpers
def process_frame_full(image_bytes: bytes) -> dict:
    VLMService = modal.Cls.from_name("drone-vlm", "VLMService")
    return VLMService().process_frame.remote(image_bytes)

def get_text_embedding(text: str) -> list:
    VLMService = modal.Cls.from_name("drone-vlm", "VLMService")
    return VLMService().embed_text.remote(text)