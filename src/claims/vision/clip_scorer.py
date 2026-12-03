"""CLIP (ViT) zero-shot severity scoring. Real inference, no training required."""

from PIL import Image

from .base import SEVERITIES

# One prompt per severity level, ordered to match SEVERITIES.
PROMPTS = {
    "none": "a photo of an undamaged roof and windows",
    "minor": "a photo with minor cosmetic damage to a roof or window",
    "moderate": "a photo with moderate damage, cracked or dented roof and windows",
    "severe": "a photo with severe destruction, shattered windows and collapsed roof",
}


class ClipSeverityScorer:
    def __init__(self, model_id: str = "openai/clip-vit-base-patch32"):
        self.model_id = model_id
        self._model = None
        self._processor = None

    def _load(self):
        if self._model is None:
            from transformers import CLIPModel, CLIPProcessor

            self._model = CLIPModel.from_pretrained(self.model_id)
            self._processor = CLIPProcessor.from_pretrained(self.model_id)
        return self._model, self._processor

    def score(self, crop: Image.Image) -> tuple[str, float]:
        """Return ``(severity, confidence)`` for one crop."""
        import torch

        model, processor = self._load()
        labels = list(SEVERITIES)
        inputs = processor(
            text=[PROMPTS[s] for s in labels],
            images=crop.convert("RGB"),
            return_tensors="pt",
            padding=True,
        )
        with torch.no_grad():
            logits = model(**inputs).logits_per_image[0]
        probs = logits.softmax(dim=-1)
        best = int(probs.argmax().item())
        return labels[best], float(probs[best].item())
