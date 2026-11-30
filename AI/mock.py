"""Deterministic stand-ins for the real models, used ONLY by the automated tests
(AI_BACKEND=mock). They let the test-suite exercise the complete server pipeline without
downloading ~1 GB of weights. They are not used in the demo or any reported metric."""
from __future__ import annotations

import hashlib

import numpy as np

from .base import Detector, ImageEncoding, Segmenter


def _seed(*parts) -> int:
    return int(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


class MockDetector(Detector):
    name = "mock-detector"
    has_objectness = True
    D = 32

    def encode(self, image):
        w, h = image.size
        arr = np.asarray(image.convert("L").resize((16, 16)), dtype=np.float32)
        rng = np.random.default_rng(_seed(arr.tobytes()))
        g = 6
        boxes = []
        for i in range(g):
            for j in range(g):
                boxes.append([j * w / g, i * h / g, w / g, h / g])
        boxes = np.asarray(boxes, dtype=np.float64)
        emb = rng.normal(size=(len(boxes), self.D)).astype(np.float32)
        emb /= np.linalg.norm(emb, axis=1, keepdims=True)
        obj = rng.uniform(0, 1, size=len(boxes)).astype(np.float32)
        return ImageEncoding(boxes, obj, emb, w, h)

    def score_text(self, enc, queries):
        out = np.zeros((len(enc.boxes), len(queries)), dtype=np.float32)
        for q, text in enumerate(queries):
            rng = np.random.default_rng(_seed(text))
            out[:, q] = rng.uniform(0, 1, size=len(enc.boxes)) ** 3
        return out

    def score_embeddings(self, enc, embeds):
        if embeds is None or len(embeds) == 0:
            return np.zeros((len(enc.boxes), 0), dtype=np.float32)
        sim = enc.class_embeds @ np.asarray(embeds, dtype=np.float32).T
        return 1 / (1 + np.exp(-(sim - 0.6) * 12))


class MockSegmenter(Segmenter):
    name = "mock-segmenter"

    @staticmethod
    def _ellipse(h, w, x0, y0, x1, y1):
        yy, xx = np.mgrid[0:h, 0:w]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = max((x1 - x0) / 2, 1), max((y1 - y0) / 2, 1)
        return ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1

    def masks_from_boxes(self, key, image, boxes_xyxy):
        w, h = image.size
        return [(self._ellipse(h, w, *b), 0.9) for b in boxes_xyxy]

    def mask_from_points(self, key, image, points, labels, box_xyxy=None):
        w, h = image.size
        if box_xyxy is not None:
            return self._ellipse(h, w, *box_xyxy), 0.9
        pos = [p for p, l in zip(points, labels) if l == 1] or points
        x, y = pos[0]
        r = max(8, min(w, h) // 10)
        return self._ellipse(h, w, x - r, y - r, x + r, y + r), 0.8
