"""Promptable segmentation with SAM (Kirillov et al., 2023), run locally with transformers.

Used for (1) turning detector boxes into polygons and (2) the interactive "magic" tool where
the user clicks positive / negative points. The image embedding (the expensive part) is
cached per image, so every further click only runs the light mask decoder (~50 ms on CPU).
"""
from __future__ import annotations

from collections import OrderedDict

import numpy as np

from .base import Segmenter


class SamSegmenter(Segmenter):
    def __init__(self, model_id: str, device: str, cache_size: int = 4):
        import torch
        from transformers import SamModel, SamProcessor

        self.torch = torch
        self.name = model_id
        self.device = device
        self.model = SamModel.from_pretrained(model_id).to(device).eval()
        self.processor = SamProcessor.from_pretrained(model_id)
        self._cache: OrderedDict = OrderedDict()
        self._cache_size = cache_size

    def _embedding(self, key, image):
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        inputs = self.processor(images=image.convert("RGB"), return_tensors="pt")
        with self.torch.no_grad():
            emb = self.model.get_image_embeddings(inputs["pixel_values"].to(self.device))
        entry = (emb, inputs["original_sizes"], inputs["reshaped_input_sizes"])
        self._cache[key] = entry
        while len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)
        return entry

    @staticmethod
    def _scale(orig, resh):
        (oh, ow), (rh, rw) = orig[0].tolist(), resh[0].tolist()
        return rw / ow, rh / oh

    def _post(self, pred_masks, orig, resh):
        return self.processor.image_processor.post_process_masks(pred_masks.cpu(), orig, resh)[0]

    def masks_from_boxes(self, key, image, boxes_xyxy, chunk: int = 8):
        if not boxes_xyxy:
            return []
        emb, orig, resh = self._embedding(key, image)
        sx, sy = self._scale(orig, resh)
        out = []
        for i in range(0, len(boxes_xyxy), chunk):
            part = np.asarray(boxes_xyxy[i:i + chunk], dtype=np.float32) * np.array([sx, sy, sx, sy], np.float32)
            boxes = self.torch.from_numpy(part)[None].to(self.device)  # (1, K, 4)
            with self.torch.no_grad():
                res = self.model(image_embeddings=emb, input_boxes=boxes, multimask_output=False)
            masks = self._post(res.pred_masks, orig, resh)  # (K, 1, H, W) bool
            ious = res.iou_scores[0, :, 0].cpu().numpy()
            for k in range(masks.shape[0]):
                out.append((masks[k, 0].numpy(), float(ious[k])))
        return out

    def mask_from_points(self, key, image, points, labels, box_xyxy=None):
        emb, orig, resh = self._embedding(key, image)
        sx, sy = self._scale(orig, resh)
        kw = {}
        if points:
            pts = np.asarray(points, np.float32) * np.array([sx, sy], np.float32)
            kw["input_points"] = self.torch.from_numpy(pts)[None, None].to(self.device)          # (1,1,P,2)
            kw["input_labels"] = self.torch.tensor(labels, dtype=self.torch.long)[None, None].to(self.device)
        if box_xyxy is not None:
            b = np.asarray(box_xyxy, np.float32) * np.array([sx, sy, sx, sy], np.float32)
            kw["input_boxes"] = self.torch.from_numpy(b)[None, None].to(self.device)             # (1,1,4)
        # A single click is ambiguous (part vs whole): ask for 3 masks and keep the best.
        multi = box_xyxy is None and len(points) == 1
        with self.torch.no_grad():
            res = self.model(image_embeddings=emb, multimask_output=multi, **kw)
        masks = self._post(res.pred_masks, orig, resh)[0]  # (M, H, W)
        ious = res.iou_scores[0, 0].cpu().numpy()
        best = int(np.argmax(ious))
        return masks[best].numpy(), float(ious[best])
