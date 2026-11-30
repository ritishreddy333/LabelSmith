"""Open-vocabulary detector: OWLv2 (Minderer et al., 2023), run locally with Hugging Face
transformers. Weights are downloaded once from the Hugging Face Hub and executed in-process.

Why the model is split into encode() + score_*():
  OWL predicts one box + one embedding per image patch, independently of the query. The
  queries (label names, or visual exemplars from earlier corrected annotations) only decide
  the class scores. We therefore run the expensive ViT once per image, cache the result, and
  re-score cheaply whenever the user edits labels, prompts or the exemplar bank changes.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from .base import Detector, ImageEncoding

CLIP_MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
CLIP_STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)


class OwlDetector(Detector):
    def __init__(self, model_id: str, device: str):
        import torch
        from transformers import AutoTokenizer, Owlv2ForObjectDetection, OwlViTForObjectDetection

        self.torch = torch
        self.name = model_id
        self.device = device
        is_v2 = "owlv2" in model_id.lower()
        cls = Owlv2ForObjectDetection if is_v2 else OwlViTForObjectDetection
        self.model = cls.from_pretrained(model_id).to(device).eval()
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)  # images are preprocessed by us (below)
        self.base = self.model.owlv2 if is_v2 else self.model.owlvit
        self.has_objectness = is_v2
        self.size = int(self.model.config.vision_config.image_size)  # 960 for OWLv2-B/16
        self._text_cache: dict[str, "torch.Tensor"] = {}

    # ---------------------------------------------------------------- preprocessing
    def _pixel_values(self, image: Image.Image):
        """Pad to a square (bottom/right, grey) then resize: the same geometry OWLv2 was
        trained with. Boxes come back relative to the padded square."""
        w, h = image.size
        s = max(w, h)
        canvas = Image.new("RGB", (s, s), (128, 128, 128))
        canvas.paste(image.convert("RGB"), (0, 0))
        canvas = canvas.resize((self.size, self.size), Image.BICUBIC)
        arr = (np.asarray(canvas, dtype=np.float32) / 255.0 - CLIP_MEAN) / CLIP_STD
        t = self.torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)
        return t.to(self.device), s

    # ---------------------------------------------------------------- Detector API
    def encode(self, image: Image.Image) -> ImageEncoding:
        torch = self.torch
        pixel_values, side = self._pixel_values(image)
        with torch.no_grad():
            feature_map, _ = self.model.image_embedder(pixel_values=pixel_values)
            b, gh, gw, d = feature_map.shape
            image_feats = torch.reshape(feature_map, (b, gh * gw, d))
            pred_boxes = self.model.box_predictor(image_feats, feature_map)[0]  # (N, 4) cx cy w h in [0,1]
            _, class_embeds = self.model.class_predictor(image_feats)              # unnormalised (1, N, D)
            class_embeds = class_embeds[0]
            class_embeds = class_embeds / (class_embeds.norm(dim=-1, keepdim=True) + 1e-6)
            objectness = None
            if self.has_objectness:
                objectness = torch.sigmoid(self.model.objectness_predictor(image_feats)[0]).cpu().numpy()

        cxcywh = pred_boxes.cpu().numpy().astype(np.float64) * side
        boxes = np.stack([cxcywh[:, 0] - cxcywh[:, 2] / 2, cxcywh[:, 1] - cxcywh[:, 3] / 2,
                          cxcywh[:, 2], cxcywh[:, 3]], axis=1)
        return ImageEncoding(boxes=boxes, objectness=objectness,
                             class_embeds=class_embeds.cpu().numpy().astype(np.float32),
                             width=image.width, height=image.height,
                             extra={"image_feats": image_feats})

    def _text_embeds(self, queries: list[str]):
        torch = self.torch
        missing = [q for q in dict.fromkeys(queries) if q not in self._text_cache]
        if missing:
            tok = self.tokenizer(missing, padding="max_length", max_length=16, truncation=True,
                                 return_tensors="pt")
            with torch.no_grad():
                emb = self.base.get_text_features(input_ids=tok["input_ids"].to(self.device),
                                                  attention_mask=tok["attention_mask"].to(self.device))
            for q, e in zip(missing, emb):
                self._text_cache[q] = e
        return torch.stack([self._text_cache[q] for q in queries])

    def _score_queries(self, enc: ImageEncoding, query_embeds) -> np.ndarray:
        torch = self.torch
        with torch.no_grad():
            q = query_embeds.to(self.device, dtype=enc.extra["image_feats"].dtype)[None]
            mask = torch.ones(q.shape[:2], dtype=torch.bool, device=self.device)
            logits, _ = self.model.class_predictor(enc.extra["image_feats"], q, mask)
        return torch.sigmoid(logits[0]).cpu().numpy()

    def score_text(self, enc, queries):
        if not queries:
            return np.zeros((len(enc.boxes), 0), dtype=np.float32)
        return self._score_queries(enc, self._text_embeds(queries))

    def score_embeddings(self, enc, embeds):
        if embeds is None or len(embeds) == 0:
            return np.zeros((len(enc.boxes), 0), dtype=np.float32)
        return self._score_queries(enc, self.torch.from_numpy(np.asarray(embeds, dtype=np.float32)))
