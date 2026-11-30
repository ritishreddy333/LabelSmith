"""Interfaces the rest of the app relies on. The real (OWLv2 / SAM) and mock implementations
both satisfy them, so the whole pipeline (NMS, exemplars, polygons) is exercised by tests."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np


@dataclass
class ImageEncoding:
    """Per-image detector output that does not depend on the label set, cached per image.

    boxes:         (N, 4) candidate boxes [x, y, w, h] in original image pixels (one per patch)
    objectness:    (N,) class-agnostic "is this an object" probability, or None
    class_embeds:  (N, D) L2-normalised per-box embedding in the text/query space
    """
    boxes: np.ndarray
    objectness: Optional[np.ndarray]
    class_embeds: np.ndarray
    width: int
    height: int
    extra: dict = field(default_factory=dict)  # backend-specific tensors (e.g. OWL image_feats)


class Detector:
    name: str = "detector"
    has_objectness: bool = False

    def encode(self, image) -> ImageEncoding: ...

    def score_text(self, enc: ImageEncoding, queries: list[str]) -> np.ndarray:
        """(N, Q) probabilities that box n shows query q."""

    def score_embeddings(self, enc: ImageEncoding, embeds: np.ndarray) -> np.ndarray:
        """(N, M) probabilities that box n matches visual exemplar m."""

    def embed_box(self, enc: ImageEncoding, box_xywh) -> Optional[np.ndarray]:
        """Embedding (D,) of the candidate box that best matches a user-drawn box."""
        from ..geometry import box_iou_matrix
        ious = box_iou_matrix([box_xywh], enc.boxes)[0]
        if ious.max() <= 0.05:
            return None
        cand = np.where(ious >= 0.8 * ious.max())[0]
        if enc.objectness is not None:
            best = cand[np.argmax(enc.objectness[cand])]
        else:
            best = cand[np.argmax(ious[cand])]
        return enc.class_embeds[best].astype(np.float32)


class Segmenter:
    name: str = "segmenter"

    def masks_from_boxes(self, key: str, image, boxes_xyxy: list) -> list[tuple[np.ndarray, float]]: ...

    def mask_from_points(self, key: str, image, points: list, labels: list,
                         box_xyxy: Any = None) -> tuple[np.ndarray, float]: ...
