"""COCO-style detection metrics, implemented from the definition (Lin et al., 2014; the
pycocotools reference). Cross-checked against pycocotools in tests/test_metrics.py.

Objects are plain dicts:
  GT:  {"image_id", "category_id", "bbox": [x, y, w, h], "points": [[x, y], ...] | None, "area"?}
  DT:  same + "score"
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
from PIL import Image, ImageDraw

# built exactly like pycocotools (not rounded: its 0.9 threshold is 0.8999999999999999)
IOU_THRS = np.linspace(0.5, 0.95, int(np.round((0.95 - 0.5) / 0.05)) + 1)
REC_THRS = np.linspace(0.0, 1.0, 101)
AREA_RNG = {"all": (0, 1e10), "small": (0, 32 ** 2), "medium": (32 ** 2, 96 ** 2), "large": (96 ** 2, 1e10)}


# ------------------------------------------------------------------ IoU
def box_iou(a, b) -> np.ndarray:
    a = np.asarray(a, np.float64).reshape(-1, 4)
    b = np.asarray(b, np.float64).reshape(-1, 4)
    if not len(a) or not len(b):
        return np.zeros((len(a), len(b)))
    iw = np.clip(np.minimum(a[:, None, 0] + a[:, None, 2], b[None, :, 0] + b[None, :, 2]) -
                 np.maximum(a[:, None, 0], b[None, :, 0]), 0, None)
    ih = np.clip(np.minimum(a[:, None, 1] + a[:, None, 3], b[None, :, 1] + b[None, :, 3]) -
                 np.maximum(a[:, None, 1], b[None, :, 1]), 0, None)
    inter = iw * ih
    union = a[:, None, 2] * a[:, None, 3] + b[None, :, 2] * b[None, :, 3] - inter
    return np.where(union > 0, inter / np.maximum(union, 1e-12), 0.0)


def _shape(o):
    if o.get("points"):
        return o["points"]
    x, y, w, h = o["bbox"]
    return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]


def polygon_iou(p, q, max_side: int = 768) -> float:
    """IoU of two polygons by rasterisation inside their joint bounding box."""
    pts = np.asarray(p + q, np.float64)
    x0, y0 = pts.min(0)
    x1, y1 = pts.max(0)
    W, H = x1 - x0, y1 - y0
    if W <= 0 or H <= 0:
        return 0.0
    s = min(1.0, max_side / max(W, H)) if max(W, H) > max_side else 1.0
    size = (int(np.ceil(W * s)) + 2, int(np.ceil(H * s)) + 2)

    def raster(poly):
        im = Image.new("1", size, 0)
        ImageDraw.Draw(im).polygon([((x - x0) * s + 1, (y - y0) * s + 1) for x, y in poly], fill=1)
        return np.asarray(im, bool)
    a, b = raster(p), raster(q)
    u = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / u) if u else 0.0


def segm_iou(dts, gts) -> np.ndarray:
    out = np.zeros((len(dts), len(gts)))
    if not len(dts) or not len(gts):
        return out
    pre = box_iou([d["bbox"] for d in dts], [g["bbox"] for g in gts])  # cheap pre-filter
    for i, d in enumerate(dts):
        for j, g in enumerate(gts):
            if pre[i, j] > 0:
                out[i, j] = polygon_iou(_shape(d), _shape(g))
    return out


def area_of(o, iou_type="bbox"):
    if "area" in o and o["area"] is not None:
        return float(o["area"])
    if iou_type == "segm" and o.get("points"):
        p = np.asarray(o["points"], np.float64)
        return float(abs(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1))) / 2)
    return float(o["bbox"][2] * o["bbox"][3])


# ------------------------------------------------------------------ COCO evaluation
def _evaluate_img(gts, dts, ious, a_rng, max_det):
    """Port of COCOeval.evaluateImg for one (image, category)."""
    g_ignore = np.array([not (a_rng[0] <= g["_area"] <= a_rng[1]) for g in gts], bool)
    gind = np.argsort(g_ignore, kind="mergesort")
    gts = [gts[i] for i in gind]
    g_ignore = g_ignore[gind]
    dind = np.argsort([-d["score"] for d in dts], kind="mergesort")[:max_det]
    dts = [dts[i] for i in dind]
    ious = ious[dind][:, gind] if len(ious) and len(gts) else np.zeros((len(dts), len(gts)))
    T, G, D = len(IOU_THRS), len(gts), len(dts)
    gtm = np.zeros((T, G))
    dtm = np.zeros((T, D))
    dt_ig = np.zeros((T, D), bool)
    for ti, t in enumerate(IOU_THRS):
        for di in range(D):
            iou = min(t, 1 - 1e-10)
            m = -1
            for gi in range(G):
                if gtm[ti, gi] > 0:
                    continue
                if m > -1 and not g_ignore[m] and g_ignore[gi]:
                    break
                if ious[di, gi] < iou:
                    continue
                iou = ious[di, gi]
                m = gi
            if m == -1:
                continue
            dt_ig[ti, di] = g_ignore[m]
            dtm[ti, di] = 1
            gtm[ti, m] = 1
    d_area_ig = np.array([not (a_rng[0] <= d["_area"] <= a_rng[1]) for d in dts], bool).reshape(1, D)
    dt_ig = np.logical_or(dt_ig, np.logical_and(dtm == 0, np.repeat(d_area_ig, T, 0)))
    return {"scores": np.array([d["score"] for d in dts]), "dtm": dtm, "dt_ig": dt_ig,
            "n_gt": int((~g_ignore).sum())}


def coco_evaluate(gt: list, dt: list, iou_type: str = "bbox", max_det: int = 100, cat_names: dict | None = None) -> dict:
    """Returns AP/AR summary + per-class AP, using exactly the COCO protocol
    (101-point interpolated AP averaged over IoU 0.50:0.05:0.95)."""
    for o in gt:
        o["_area"] = area_of(o, iou_type)
    for o in dt:
        o["_area"] = area_of(o, iou_type)
    G = defaultdict(list)
    D = defaultdict(list)
    for g in gt:
        G[(g["image_id"], g["category_id"])].append(g)
    for d in dt:
        D[(d["image_id"], d["category_id"])].append(d)
    cats = sorted({g["category_id"] for g in gt})
    imgs = sorted({g["image_id"] for g in gt} | {d["image_id"] for d in dt})

    ious = {}
    for key in set(G) | set(D):
        gs, ds = G.get(key, []), D.get(key, [])
        if not gs or not ds:
            ious[key] = np.zeros((len(ds), len(gs)))
        elif iou_type == "segm":
            ious[key] = segm_iou(ds, gs)
        else:
            ious[key] = box_iou([d["bbox"] for d in ds], [g["bbox"] for g in gs])

    T, R, K = len(IOU_THRS), len(REC_THRS), len(cats)
    out = {}
    for aname, a_rng in AREA_RNG.items():
        precision = -np.ones((T, R, K))
        recall = -np.ones((T, K))
        for k, c in enumerate(cats):
            E = [_evaluate_img(G.get((i, c), []), D.get((i, c), []), ious.get((i, c), np.zeros((0, 0))), a_rng, max_det)
                 for i in imgs if (i, c) in G or (i, c) in D]
            npig = sum(e["n_gt"] for e in E)
            if npig == 0:
                continue
            scores = np.concatenate([e["scores"] for e in E]) if E else np.zeros(0)
            inds = np.argsort(-scores, kind="mergesort")
            dtm = np.concatenate([e["dtm"] for e in E], axis=1)[:, inds] if E else np.zeros((T, 0))
            dt_ig = np.concatenate([e["dt_ig"] for e in E], axis=1)[:, inds] if E else np.zeros((T, 0), bool)
            tps = np.logical_and(dtm, ~dt_ig)
            fps = np.logical_and(~dtm.astype(bool), ~dt_ig)
            tp_sum = np.cumsum(tps, axis=1).astype(float)
            fp_sum = np.cumsum(fps, axis=1).astype(float)
            for t in range(T):
                tp, fp = tp_sum[t], fp_sum[t]
                nd = len(tp)
                rc = tp / npig
                pr = tp / (fp + tp + np.spacing(1))
                recall[t, k] = rc[-1] if nd else 0
                pr = pr.tolist()
                for i in range(nd - 1, 0, -1):
                    if pr[i] > pr[i - 1]:
                        pr[i - 1] = pr[i]
                q = np.zeros(R)
                idx = np.searchsorted(rc, REC_THRS, side="left")
                for ri, pi in enumerate(idx):
                    if pi < nd:
                        q[ri] = pr[pi]
                precision[t, :, k] = q
        out[aname] = (precision, recall)

    def ap(prec, t=None):
        p = prec if t is None else prec[[int(np.argmin(np.abs(IOU_THRS - t)))]]
        v = p[p > -1]
        return float(v.mean()) if v.size else float("nan")

    def ar(rec):
        v = rec[rec > -1]
        return float(v.mean()) if v.size else float("nan")

    P, Rc = out["all"]
    per_class = {}
    for k, c in enumerate(cats):
        pk, rk = P[:, :, k], Rc[:, k]
        name = (cat_names or {}).get(c, str(c))
        per_class[name] = {"AP": ap(pk), "AP50": ap(pk[[0]]), "AR": ar(rk),
                           "n_gt": sum(1 for g in gt if g["category_id"] == c)}
    return {
        "iou_type": iou_type,
        "AP": ap(P), "AP50": ap(P, 0.5), "AP75": ap(P, 0.75),
        "AP_small": ap(out["small"][0]), "AP_medium": ap(out["medium"][0]), "AP_large": ap(out["large"][0]),
        "AR100": ar(Rc),
        "n_images": len(imgs), "n_gt": len(gt), "n_dt": len(dt),
        "per_class": per_class,
        "_pr_curve_iou50": {(cat_names or {}).get(c, str(c)): P[0, :, k].tolist() for k, c in enumerate(cats)},
    }


# ------------------------------------------------------------------ operating-point metrics
def greedy_match(gts, dts, thr=0.5, class_aware=True):
    """Greedy score-ordered matching for one image. Returns (pairs [(di, gi, iou)], iou matrix)."""
    ious = box_iou([d["bbox"] for d in dts], [g["bbox"] for g in gts])
    order = np.argsort([-d["score"] for d in dts], kind="mergesort")
    used, pairs = set(), []
    for di in order:
        best, bj = thr, -1
        for gi in range(len(gts)):
            if gi in used or (class_aware and gts[gi]["category_id"] != dts[di]["category_id"]):
                continue
            if ious[di, gi] >= best:
                best, bj = ious[di, gi], gi
        if bj >= 0:
            used.add(bj)
            pairs.append((int(di), bj, float(ious[di, bj])))
    return pairs, ious


def operating_point(gt, dt, score_thr: float, iou_thr: float = 0.5) -> dict:
    """Precision / recall / F1 and IoU statistics of the suggestions a user actually sees."""
    by_img_g, by_img_d = defaultdict(list), defaultdict(list)
    for g in gt:
        by_img_g[g["image_id"]].append(g)
    for d in dt:
        if d["score"] >= score_thr:
            by_img_d[d["image_id"]].append(d)
    tp = fp = 0
    matched_ious, best_ious = [], []
    for img in set(by_img_g) | set(by_img_d):
        gs, ds = by_img_g.get(img, []), by_img_d.get(img, [])
        pairs, ious = greedy_match(gs, ds, iou_thr)
        tp += len(pairs)
        fp += len(ds) - len(pairs)
        matched_ious += [p[2] for p in pairs]
        for gi, g in enumerate(gs):  # best same-class IoU per GT (0 if nothing overlaps)
            same = [di for di, d in enumerate(ds) if d["category_id"] == g["category_id"]]
            best_ious.append(float(ious[same, gi].max()) if same else 0.0)
    n_gt = len(gt)
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / n_gt if n_gt else float("nan")
    return {"score_threshold": score_thr, "iou_threshold": iou_thr, "TP": tp, "FP": fp, "FN": n_gt - tp,
            "precision": p, "recall": r, "F1": 2 * p * r / (p + r) if tp else 0.0,
            "mean_IoU_of_TP": float(np.mean(matched_ious)) if matched_ious else float("nan"),
            "mean_best_IoU_per_GT": float(np.mean(best_ious)) if best_ious else float("nan")}
