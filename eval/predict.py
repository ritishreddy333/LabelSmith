"""Re-running the platform's own AI pipeline (app/ai) on evaluation images, with the same
code path the web app uses. Variants for the ablation:

  text           zero-shot: label names / prompts only
  adaptive       text, plus the few-shot classifier for labels whose text prompt failed on the
                 corrected images (the app's default)
  max            max(text, few-shot) for every label (naive combination, for the ablation)
  fewshot        few-shot classifier only
  adaptive-v3    the v3 method (no loose-box negatives, no box-quality head, text rule >= 2 objects)
  v3+...         v3 with one v4 change at a time (ablation)
  v4-score(-soft) box quality multiplied into the score (power 1 / 0.5) instead of only ranking
"""
from __future__ import annotations

import time
from pathlib import Path

from .common import EvalData

# name -> (use_text, use_fewshot, fewshot_mode, probe options)
V3 = {"loose": False, "quality": False, "text_min_objects": 2}     # the method as submitted in v3
V4 = {"loose": True, "quality": True, "text_min_objects": 1, "quality_mode": "rank"}   # current default
VARIANTS = {"text": (True, False, None, None),
            "adaptive": (True, True, "adaptive", V4),
            "max": (True, True, "max", V4),
            "fewshot": (False, True, "max", V4),
            "adaptive-v3": (True, True, "adaptive", V3),
            # ablation: from v3 to v4 one change at a time, and the alternatives that were tried
            "v3+text-rule": (True, True, "adaptive", {**V3, "text_min_objects": 1}),
            "v3+loose": (True, True, "adaptive", {**V3, "text_min_objects": 1, "loose": True}),
            "v3+quality-rank": (True, True, "adaptive", {**V3, "text_min_objects": 1, "quality": True,
                                                          "quality_mode": "rank"}),
            "v4-score": (True, True, "adaptive", {**V4, "quality_mode": "score"}),
            "v4-score-soft": (True, True, "adaptive", {**V4, "quality_mode": "score", "quality_power": 0.5})}
ABLATION = ["text", "adaptive-v3", "v3+text-rule", "v3+loose", "v3+quality-rank", "v4-score", "v4-score-soft",
            "adaptive"]


def get_service():
    from app.ai.service import AIService
    svc = AIService()
    svc.start(blocking=True)
    if svc.state != "ready":
        raise SystemExit(f"AI failed to load: {svc.message}")
    return svc


def labels_for(data: EvalData, prompts: dict | None = None):
    prompts = prompts or {}
    return [{"id": cid, "name": name, "prompt": prompts.get(name, "")} for cid, name in data.categories.items()]


def build_samples(svc, data: EvalData, image_ids, labels=None, threshold=0.25, log=print):
    """{image_id: (X, y, n_objects, text_hits)} few-shot training samples (and whether the text
    prompt alone found each object, for adaptive mode) from the GT of the given images."""
    from app import storage
    from app.ai.exemplars import image_key
    out = {}
    for n, iid in enumerate(image_ids):
        gts = [g for g in data.gt if g["image_id"] == iid and g["category_id"] in data.categories]
        path = Path(data.images[iid]["path"])
        img = storage.load_rgb(path)
        X, y, obj, iou, kind = svc.training_samples(image_key(path), img, [g["bbox"] for g in gts],
                                                    [g["category_id"] for g in gts])
        hits = svc.text_hits(image_key(path), img, [g["bbox"] for g in gts], [g["category_id"] for g in gts],
                             labels, threshold) if labels else []
        out[iid] = {"sample": (X, y, len(set(obj[kind == 0].tolist())), iou, kind), "hits": hits}
        if (n + 1) % 10 == 0:
            log(f"  training samples from {n + 1}/{len(image_ids)} images")
    return out


def train_probe(samples: dict, use_ids, options: dict | None = None):
    from app.ai.fewshot import train
    use = [samples[i] for i in use_ids if i in samples]
    return train([s["sample"] for s in use], text_hits=[s["hits"] for s in use], **(options or V4))


def run(svc, data: EvalData, image_ids, variants, labels, samples=None, polygons=False,
        polygon_threshold=0.25, log=print):
    """Predict every image with every variant. The few-shot classifier for an image is trained
    on all *other* images in `samples` (leave-one-image-out)."""
    from app import storage
    from app.ai.exemplars import image_key
    results = {v: [] for v in variants}
    timing = []
    for n, iid in enumerate(image_ids):
        path = Path(data.images[iid]["path"])
        img = storage.load_rgb(path)
        key = image_key(path)
        probes = {}
        for v in variants:
            use_text, use_fs, fs_mode, opts = VARIANTS[v]
            probe = None
            if use_fs and samples:
                key_o = tuple(sorted(opts.items()))
                if key_o not in probes:
                    probes[key_o] = train_probe(samples, [i for i in samples if i != iid], opts)
                probe = probes[key_o]
            if use_fs and probe is None:
                continue
            t0 = time.time()
            res = svc.predict(key, img, labels, fewshot=probe if use_fs else None, use_text=use_text,
                              fewshot_mode=fs_mode or "adaptive",
                              polygons=polygons, polygon_threshold=polygon_threshold)
            timing.append((v, (time.time() - t0) * 1000))
            for p in res["predictions"]:
                results[v].append({"image_id": iid, "category_id": p["label_id"], "bbox": p["bbox"],
                                   "points": p["points"], "score": p["score"]})
        if (n + 1) % 10 == 0 or n + 1 == len(image_ids):
            log(f"  predicted {n + 1}/{len(image_ids)} images")
    return results, timing
