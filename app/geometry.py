"""Small geometry helpers shared by the server, the AI module and the evaluation scripts."""
from __future__ import annotations

import numpy as np


def polygon_area(points) -> float:
    """Shoelace formula. points = [[x, y], ...]"""
    if not points or len(points) < 3:
        return 0.0
    p = np.asarray(points, dtype=np.float64)
    x, y = p[:, 0], p[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2.0)


def polygon_bbox(points):
    p = np.asarray(points, dtype=np.float64)
    x0, y0 = p.min(axis=0)
    x1, y1 = p.max(axis=0)
    return [float(x0), float(y0), float(x1 - x0), float(y1 - y0)]


def xywh_to_xyxy(b):
    return [b[0], b[1], b[0] + b[2], b[1] + b[3]]


def box_iou_matrix(a, b) -> np.ndarray:
    """IoU between two sets of [x, y, w, h] boxes -> (len(a), len(b))."""
    a = np.asarray(a, dtype=np.float64).reshape(-1, 4)
    b = np.asarray(b, dtype=np.float64).reshape(-1, 4)
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    ax0, ay0, ax1, ay1 = a[:, 0], a[:, 1], a[:, 0] + a[:, 2], a[:, 1] + a[:, 3]
    bx0, by0, bx1, by1 = b[:, 0], b[:, 1], b[:, 0] + b[:, 2], b[:, 1] + b[:, 3]
    iw = np.clip(np.minimum(ax1[:, None], bx1[None]) - np.maximum(ax0[:, None], bx0[None]), 0, None)
    ih = np.clip(np.minimum(ay1[:, None], by1[None]) - np.maximum(ay0[:, None], by0[None]), 0, None)
    inter = iw * ih
    union = (a[:, 2] * a[:, 3])[:, None] + (b[:, 2] * b[:, 3])[None] - inter
    return np.where(union > 0, inter / np.maximum(union, 1e-12), 0.0)


def nms(boxes_xywh, scores, iou_thr: float, contain_thr: float | None = None, prefer_outer: float = 0.8) -> list[int]:
    """Greedy non-maximum suppression; returns kept indices sorted by score.

    contain_thr: additionally suppress a box when the intersection covers at least this share
    of the *smaller* of the two boxes (intersection over minimum). Plain IoU misses nested
    duplicates, e.g. a box on part of a cell inside the box of the whole cell. Of such a nested
    pair the *enclosing* box is kept when its score is at least `prefer_outer` times the
    inner box's score (annotators want the whole object, not a part of it)."""
    scores = np.asarray(scores, dtype=np.float64)
    order = list(np.argsort(-scores))
    boxes = np.asarray(boxes_xywh, dtype=np.float64).reshape(-1, 4)
    areas = boxes[:, 2] * boxes[:, 3]

    def inter(i, js):
        r = boxes[js]
        iw = np.clip(np.minimum(boxes[i, 0] + boxes[i, 2], r[:, 0] + r[:, 2]) - np.maximum(boxes[i, 0], r[:, 0]), 0, None)
        ih = np.clip(np.minimum(boxes[i, 1] + boxes[i, 3], r[:, 1] + r[:, 3]) - np.maximum(boxes[i, 1], r[:, 1]), 0, None)
        return iw * ih

    keep = []
    while order:
        i = order.pop(0)
        if contain_thr is not None and order:
            # is the best box itself a part of a larger, nearly as confident box?
            covers = inter(i, order) / max(areas[i], 1e-9)
            outer = [j for j, cv in zip(order, covers)
                     if cv >= contain_thr and areas[j] > areas[i] and scores[j] >= prefer_outer * scores[i]]
            if outer:
                j = max(outer, key=lambda k: areas[k])
                order.remove(j)
                order.insert(0, i)  # i will now be suppressed as nested inside j
                i = j
        keep.append(int(i))
        if not order:
            break
        rest = boxes[order]
        ious = box_iou_matrix(boxes[[i]], rest)[0]
        drop = ious > iou_thr
        if contain_thr is not None:
            iomin = inter(i, order) / np.maximum(np.minimum(areas[i], areas[order]), 1e-9)
            drop |= iomin >= contain_thr
        order = [j for j, d in zip(order, drop) if not d]
    return keep


def mask_to_polygon(mask: np.ndarray, tolerance: float | None = None):
    """Largest external contour of a binary mask as [[x, y], ...] (pixel coords), or None.

    tolerance: Douglas-Peucker epsilon in pixels; default scales with object size so that
    small objects keep their detail and large ones don't produce thousands of vertices.
    """
    import cv2

    m = (mask > 0).astype(np.uint8)
    if m.sum() == 0:
        return None
    contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    c = max(contours, key=cv2.contourArea)
    if tolerance is None:
        peri = cv2.arcLength(c, True)
        tolerance = float(np.clip(peri * 0.004, 0.75, 4.0))
    approx = cv2.approxPolyDP(c, tolerance, True).reshape(-1, 2)
    if len(approx) < 3:
        return None
    return [[float(x), float(y)] for x, y in approx]


def clip_box(b, w, h):
    x0 = min(max(b[0], 0.0), w)
    y0 = min(max(b[1], 0.0), h)
    x1 = min(max(b[0] + b[2], 0.0), w)
    y1 = min(max(b[1] + b[3], 0.0), h)
    return [x0, y0, x1 - x0, y1 - y0]
