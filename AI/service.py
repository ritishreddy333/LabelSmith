"""The AI service that the web server calls. Loads models in the background on start-up,
serialises inference behind a lock, caches per-image encodings and implements the
prediction pipeline:

  encode image (cached) -> score every candidate box against
      (a) the text prompts of the project's labels  and
      (b) a few-shot classifier trained on the images already corrected in this project
  -> per box: best label, score = max(text, few-shot) -> class-wise NMS -> top-K
  -> optionally refine boxes into polygons with SAM.
"""
from __future__ import annotations

import logging
import threading
import time
import traceback
from collections import OrderedDict

import numpy as np

from .. import config
from ..geometry import clip_box, mask_to_polygon, nms, polygon_bbox
from .base import Detector, Segmenter

log = logging.getLogger("labelsmith.ai")


class AINotReady(RuntimeError):
    pass


def label_queries(label: dict) -> list[str]:
    """The texts sent to the detector for one label. A label's optional 'AI prompt' (comma
    separated synonyms / descriptions) replaces its name, e.g. name 'RBC' -> 'red blood cell'."""
    prompt = (label.get("prompt") or "").replace(";", ",")
    terms = [t.strip() for t in prompt.split(",") if t.strip()]
    return terms or [label["name"].replace("_", " ").replace("-", " ").strip()]


class AIService:
    def __init__(self, backend: str | None = None):
        self.backend = backend or config.AI_BACKEND
        self.detector: Detector | None = None
        self.segmenter: Segmenter | None = None
        self.state = "idle"
        self.message = ""
        self.device = "cpu"
        self.lock = threading.RLock()
        self._enc_cache: OrderedDict = OrderedDict()
        self._thread = None

    # ------------------------------------------------------------------ lifecycle
    def start(self, blocking: bool = False):
        if self.state in ("loading", "ready"):
            return
        self.state = "loading"
        self.message = "starting"
        if blocking:
            self._load()
        else:
            self._thread = threading.Thread(target=self._load, daemon=True)
            self._thread.start()

    def _load(self):
        try:
            if self.backend == "mock":
                from .mock import MockDetector, MockSegmenter
                self.detector, self.segmenter = MockDetector(), MockSegmenter()
            else:
                import torch
                if config.TORCH_THREADS > 0:
                    torch.set_num_threads(config.TORCH_THREADS)
                dev = config.DEVICE
                if dev == "auto":
                    dev = "cuda" if torch.cuda.is_available() else "cpu"
                self.device = dev
                from .owl import OwlDetector
                from .sam import SamSegmenter
                self.message = f"loading detector {config.DETECTOR_MODEL} (first start downloads the weights)"
                log.info(self.message)
                self.detector = OwlDetector(config.DETECTOR_MODEL, dev)
                self.message = f"loading segmenter {config.SAM_MODEL}"
                log.info(self.message)
                self.segmenter = SamSegmenter(config.SAM_MODEL, dev)
            self.state, self.message = "ready", "models loaded"
            log.info("AI ready on %s", self.device)
        except Exception as e:  # keep the app usable for manual annotation
            self.state, self.message = "error", f"{type(e).__name__}: {e}"
            log.error("AI failed to load:\n%s", traceback.format_exc())

    def status(self) -> dict:
        return {"state": self.state, "message": self.message, "device": self.device,
                "backend": self.backend,
                "detector": getattr(self.detector, "name", config.DETECTOR_MODEL),
                "segmenter": getattr(self.segmenter, "name", config.SAM_MODEL),
                "objectness": bool(getattr(self.detector, "has_objectness", False))}

    def _require(self):
        if self.state != "ready":
            raise AINotReady(f"AI is {self.state}: {self.message}")

    # ------------------------------------------------------------------ encodings
    def encode(self, key: str, image):
        self._require()
        with self.lock:
            if key in self._enc_cache:
                self._enc_cache.move_to_end(key)
                return self._enc_cache[key]
            enc = self.detector.encode(image)
            self._enc_cache[key] = enc
            while len(self._enc_cache) > 6:
                self._enc_cache.popitem(last=False)
            return enc

    def embed_boxes(self, key, image, boxes_xywh) -> list:
        enc = self.encode(key, image)
        with self.lock:
            return [self.detector.embed_box(enc, b) for b in boxes_xywh]

    def training_samples(self, key, image, boxes_xywh, label_ids):
        """Few-shot training samples (positives + background) for one corrected image."""
        from .fewshot import training_samples
        enc = self.encode(key, image)
        return training_samples(enc, boxes_xywh, label_ids)

    def text_hits(self, key, image, boxes_xywh, label_ids, labels, threshold):
        """For each verified object: would the text prompt of its label alone have found it?
        (some candidate box with IoU >= 0.5 has a text score >= threshold for that label)."""
        from ..geometry import box_iou_matrix
        if not boxes_xywh:
            return []
        enc = self.encode(key, image)
        lab = {l["id"]: l for l in labels}
        with self.lock:
            out = []
            ious = box_iou_matrix(boxes_xywh, enc.boxes)
            cache = {}
            for g, lid in enumerate(label_ids):
                if lid not in lab:
                    continue
                if lid not in cache:
                    cache[lid] = self.detector.score_text(enc, label_queries(lab[lid])).max(axis=1)
                near = ious[g] >= 0.5
                out.append((lid, bool(near.any() and cache[lid][near].max() >= threshold)))
            return out

    # ------------------------------------------------------------------ detection
    def predict(self, key: str, image, labels: list[dict], *, mode: str = "text",
                fewshot=None, fewshot_mode: str = "adaptive", target_label_id: int | None = None,
                polygons: bool = False, polygon_threshold: float = 0.25,
                floor: float | None = None, max_det: int | None = None,
                use_text: bool = True) -> dict:
        """Returns {"predictions": [...], "n_exemplars": int, "duration_ms": float}.

        mode "text":    classify every candidate with the project's labels: text prompts and,
                        if given, the few-shot probe trained on corrected images (fewshot.py)
        mode "objects": class-agnostic proposals from OWLv2's objectness head, all assigned
                        to target_label_id (useful for domains where no prompt works yet)
        """
        t0 = time.time()
        floor = config.PREDICTION_FLOOR if floor is None else floor
        max_det = max_det or config.MAX_DETECTIONS
        enc = self.encode(key, image)
        W, H = enc.width, enc.height
        n_ex = 0
        qf = None
        with self.lock:
            fs_labels = []
            if mode == "objects":
                if enc.objectness is None:
                    raise ValueError("this detector has no objectness head")
                lab = target_label_id if target_label_id is not None else labels[0]["id"]
                scores = enc.objectness.astype(np.float64)
                label_ids = np.full(len(scores), lab)
                text_s = np.full(len(scores), np.nan)
                ex_s = np.full(len(scores), np.nan)
            else:
                if not labels:
                    return {"predictions": [], "n_exemplars": 0, "fewshot_labels": [], "duration_ms": 0.0}
                N, L = len(enc.boxes), len(labels)
                text_scores = np.zeros((N, L))
                ex_scores = np.zeros((N, L))
                if use_text:
                    queries, owner = [], []
                    for li, l in enumerate(labels):
                        for q in label_queries(l):
                            queries.append(q)
                            owner.append(li)
                    s = self.detector.score_text(enc, queries)
                    for qi, li in enumerate(owner):
                        text_scores[:, li] = np.maximum(text_scores[:, li], s[:, qi])
                fs_labels = []
                if fewshot is not None:
                    n_ex = fewshot.n_objects
                    ex_scores = fewshot.label_scores(enc.class_embeds, [l["id"] for l in labels]).astype(np.float64)
                    qf = fewshot.quality_factor(enc.class_embeds)   # v4 box quality (None if off)
                    if qf is not None and fewshot.quality_mode == "score":
                        ex_scores *= qf[:, None]
                        qf = None
                    for li, l in enumerate(labels):
                        # adaptive: keep text only for labels whose prompt already works (measured on corrections)
                        if use_text and fewshot_mode == "adaptive" and fewshot.text_works(l["id"]):
                            ex_scores[:, li] = 0.0
                        elif ex_scores[:, li].any():
                            fs_labels.append(l["id"])
                combined = np.maximum(text_scores, ex_scores)
                best = combined.argmax(axis=1)
                idx = np.arange(N)
                scores = combined[idx, best]
                label_ids = np.array([labels[b]["id"] for b in best])
                text_s = text_scores[idx, best]
                ex_s = ex_scores[idx, best] if n_ex else np.full(N, np.nan)
            # ranking for NMS: in "rank" mode the box-quality factor decides which of several
            # overlapping boxes survives (where the score comes from the few-shot classifier),
            # but the surviving box keeps its classifier score
            rank = scores.copy()
            if qf is not None:
                from_fs = ~np.isnan(ex_s) & (ex_s >= np.nan_to_num(text_s)) & (ex_s > 0)
                rank = np.where(from_fs, scores * qf, scores)

            keep = np.where(scores >= floor)[0]
            keep = keep[np.argsort(-rank[keep])][: max(300, max_det)]
            boxes = [clip_box(enc.boxes[i].tolist(), W, H) for i in keep]
            final = []
            for lab in set(label_ids[keep].tolist()):
                sel = [k for k, i in enumerate(keep) if label_ids[i] == lab and boxes[k][2] > 1 and boxes[k][3] > 1]
                if not sel:
                    continue
                kept = nms([boxes[k] for k in sel], [rank[keep[k]] for k in sel], 0.5, config.CONTAIN_THR)
                final.extend(sel[k] for k in kept)
            final.sort(key=lambda k: -scores[keep[k]])
            final = final[:max_det]

            preds = []
            for k in final:
                i = keep[k]
                preds.append({"label_id": int(label_ids[i]), "bbox": [round(v, 2) for v in boxes[k]],
                              "points": None, "score": round(float(scores[i]), 4),
                              "text_score": None if np.isnan(text_s[i]) else round(float(text_s[i]), 4),
                              "exemplar_score": None if np.isnan(ex_s[i]) else round(float(ex_s[i]), 4)})

            if polygons and self.segmenter is not None:
                todo = [p for p in preds if p["score"] >= polygon_threshold]
                if todo:
                    xyxy = [[p["bbox"][0], p["bbox"][1], p["bbox"][0] + p["bbox"][2], p["bbox"][1] + p["bbox"][3]]
                            for p in todo]
                    for p, (mask, _) in zip(todo, self.segmenter.masks_from_boxes(key, image, xyxy)):
                        poly = mask_to_polygon(mask)
                        if poly:
                            p["points"] = poly
        return {"predictions": preds, "n_exemplars": n_ex, "fewshot_labels": fs_labels if mode != "objects" else [],
                "duration_ms": round((time.time() - t0) * 1000, 1)}

    # ------------------------------------------------------------------ segmentation
    def segment(self, key, image, points=None, point_labels=None, box_xyxy=None) -> dict | None:
        self._require()
        with self.lock:
            mask, score = self.segmenter.mask_from_points(key, image, points or [], point_labels or [], box_xyxy)
        poly = mask_to_polygon(mask)
        if not poly:
            return None
        return {"points": poly, "bbox": polygon_bbox(poly), "score": round(score, 4)}

    def boxes_to_polygons(self, key, image, boxes_xywh) -> list:
        self._require()
        xyxy = [[b[0], b[1], b[0] + b[2], b[1] + b[3]] for b in boxes_xywh]
        with self.lock:
            res = self.segmenter.masks_from_boxes(key, image, xyxy)
        return [mask_to_polygon(m) for m, _ in res]


_service: AIService | None = None


def get_service() -> AIService:
    global _service
    if _service is None:
        _service = AIService()
    return _service
