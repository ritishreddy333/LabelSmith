"""Few-shot adaptation: a small linear classifier ("probe") on OWLv2's per-box embeddings,
trained on the images the user has already corrected. Pure NumPy, < 1 s on CPU.

v4 adds two things aimed at the largest failure class (localisation errors on touching
objects): badly placed boxes are shown to the classifier as background (LOOSE samples), and a
box-quality head re-ranks candidates by how well their box fits (QualityHead).

Why not plain nearest-exemplar similarity? We tried that first (v1): taking the max cosine
similarity to stored example embeddings scored almost every patch highly (background in a
microscopy image is similar to *some* cell), so precision collapsed and more examples made it
worse. A classifier that also sees *background* samples from the same images learns what is
NOT an object of each class and gives calibrated probabilities. See docs/REPORT_DRAFT.md.

Training samples per corrected image (all embeddings come from the cached image encoding):
  positive  candidate boxes with IoU >= 0.6 to a verified annotation (up to 6 per object,
            each patch assigned to its best-matching object), labelled with that object's label
  negative  candidate boxes with IoU < 0.4 to every annotation: half the most "object-like"
            ones (hard negatives, by objectness) and half random, labelled background (0)
  (0.4 - 0.6 is ambiguous and ignored)
"""
from __future__ import annotations

import numpy as np

from ..geometry import box_iou_matrix

BACKGROUND = 0


# sample kinds (stored with each training sample)
POS, NEG, LOOSE, QUALITY = 0, 1, 2, 3


def training_samples(enc, gt_boxes, gt_label_ids, pos_iou=0.6, neg_iou=0.4, max_pos_per_obj=6,
                     n_neg=200, loose_per_obj=4, loose_range=(0.1, 0.45), quality_per_obj=4, seed=0):
    """Training samples from one corrected image.

    Returns (X float16 (M, D), y (M,), obj (M,), iou float32 (M,), kind int8 (M,)):
      y     label id; 0 = background; -1 = not used by the classifier (QUALITY rows)
      obj   index of the object the sample belongs to, -1 for plain background
      iou   IoU of the candidate box with its best-matching object
      kind  POS   candidate with IoU >= pos_iou                   -> that object's label
            NEG   IoU < neg_iou with every object (hard + random) -> background      (v1-v3)
            LOOSE overlaps an object but badly (IoU in loose_range: a box around two
                  touching cells, or half a cell), the most object-like ones
                                                              -> background      (v4)
            QUALITY IoU in [neg_iou, pos_iou): too ambiguous for the classifier, used only
                  to teach the box-quality head what a mediocre box looks like  (v4)
    """
    N = len(enc.boxes)
    rng = np.random.default_rng(seed)
    G = len(gt_boxes)
    ious = box_iou_matrix(enc.boxes, gt_boxes) if G else np.zeros((N, 0))
    best_obj = ious.argmax(1) if G else np.full(N, -1)
    best_iou = ious.max(1) if G else np.zeros(N)
    obness = enc.objectness if enc.objectness is not None else np.zeros(N)
    idx, ys, objs, kinds = [], [], [], []

    def add(cands, label, obj, kind):
        idx.extend(int(i) for i in cands)
        ys.extend([label] * len(cands))
        objs.extend([obj] * len(cands))
        kinds.extend([kind] * len(cands))

    for g in range(G):
        mine = best_obj == g
        cand = np.where((ious[:, g] >= pos_iou) & mine)[0]
        add(cand[np.argsort(-ious[cand, g])][:max_pos_per_obj], gt_label_ids[g], g, POS)
    bg = np.where(best_iou < neg_iou)[0]
    neg = np.array([], dtype=int)
    if len(bg):
        k = min(n_neg, len(bg))
        hard = bg[np.argsort(-obness[bg])][: k // 2] if enc.objectness is not None else np.array([], dtype=int)
        rest = np.setdiff1d(bg, hard)
        rand = rng.choice(rest, size=min(k - len(hard), len(rest)), replace=False) if len(rest) else np.array([], dtype=int)
        neg = np.concatenate([hard, rand]).astype(int)
        add(neg, BACKGROUND, -1, NEG)
    free = np.ones(N, bool)
    free[np.asarray(idx, dtype=int)] = False
    for g in range(G):
        mine = (best_obj == g) & free
        lo, hi = loose_range
        cand = np.where(mine & (best_iou >= lo) & (best_iou < hi))[0]
        add(cand[np.argsort(-obness[cand])][:loose_per_obj], BACKGROUND, g, LOOSE)
        cand = np.where(mine & (best_iou >= neg_iou) & (best_iou < pos_iou))[0]
        add(cand[np.argsort(-obness[cand])][:quality_per_obj], -1, g, QUALITY)
    ii = np.asarray(idx, dtype=int)
    D = enc.class_embeds.shape[1]
    X = enc.class_embeds[ii].astype(np.float16) if len(ii) else np.zeros((0, D), np.float16)
    return (X, np.asarray(ys, dtype=np.int64), np.asarray(objs, dtype=np.int64),
            best_iou[ii].astype(np.float32) if len(ii) else np.zeros(0, np.float32),
            np.asarray(kinds, dtype=np.int8))


class LinearProbe:
    """Multinomial logistic regression (softmax) over {background} ∪ labels, trained with Adam.
    Foreground classes are re-weighted to be balanced among themselves (rare classes such as
    a single WBC per image still count); background keeps its natural weight."""

    def __init__(self, iters: int = 250, lr: float = 0.05, l2: float = 1e-4):
        self.iters, self.lr, self.l2 = iters, lr, l2
        self.classes = None
        self.W = self.b = None
        self.n_objects = 0
        self.text_recall: dict = {}   # label_id -> (objects found by text alone, objects checked)
        self.text_min_objects = None  # None = config.ADAPTIVE_MIN_OBJECTS
        self.quality = None           # optional QualityHead (box-quality rescoring, v4)
        self.quality_mode = "rank"    # "rank": decides which overlapping box survives NMS, scores unchanged
                                      # "score": multiplies the few-shot score (also lowers recall @thr)

    def text_works(self, label_id) -> bool:
        from .. import config
        hits, n = self.text_recall.get(label_id, (0, 0))
        m = config.ADAPTIVE_MIN_OBJECTS if self.text_min_objects is None else self.text_min_objects
        return n >= max(m, 1) and hits / n >= config.ADAPTIVE_TEXT_RECALL

    def quality_factor(self, X) -> np.ndarray | None:
        return None if self.quality is None else self.quality.factor(X)

    def fit(self, X, y, n_objects: int = 0):
        X = np.asarray(X, np.float32)
        y = np.asarray(y)
        self.classes = np.array(sorted(set(y.tolist()) | {BACKGROUND}))
        self.n_objects = n_objects
        C, (M, D) = len(self.classes), X.shape
        yi = np.searchsorted(self.classes, y)
        Y = np.eye(C, dtype=np.float32)[yi]
        counts = np.bincount(yi, minlength=C).astype(np.float32)
        fg = counts[1:]
        w = np.ones(C, np.float32)
        if fg.sum() > 0:
            w[1:] = np.where(fg > 0, fg.sum() / (np.count_nonzero(fg) * np.maximum(fg, 1)), 0)
        sw = w[yi]
        sw = sw / sw.sum()
        # initialise with scaled class prototypes (fast, stable convergence)
        W = np.zeros((D, C), np.float32)
        for c in range(C):
            if counts[c]:
                p = X[yi == c].mean(0)
                W[:, c] = 10 * p / (np.linalg.norm(p) + 1e-6)
        b = np.zeros(C, np.float32)
        mW, vW, mb, vb = (np.zeros_like(W), np.zeros_like(W), np.zeros_like(b), np.zeros_like(b))
        b1, b2, eps = 0.9, 0.999, 1e-8
        for t in range(1, self.iters + 1):
            Z = X @ W + b
            Z -= Z.max(1, keepdims=True)
            P = np.exp(Z)
            P /= P.sum(1, keepdims=True)
            G = (P - Y) * sw[:, None]
            gW = X.T @ G + self.l2 * W
            gb = G.sum(0)
            for p_, g_, m_, v_ in ((W, gW, mW, vW), (b, gb, mb, vb)):
                m_ *= b1
                m_ += (1 - b1) * g_
                v_ *= b2
                v_ += (1 - b2) * g_ * g_
                p_ -= self.lr * (m_ / (1 - b1 ** t)) / (np.sqrt(v_ / (1 - b2 ** t)) + eps)
        self.W, self.b = W, b
        return self

    def predict_proba(self, X) -> np.ndarray:
        Z = np.asarray(X, np.float32) @ self.W + self.b
        Z -= Z.max(1, keepdims=True)
        P = np.exp(Z)
        return P / P.sum(1, keepdims=True)

    def label_scores(self, X, label_ids) -> np.ndarray:
        """(N, len(label_ids)) probability per label; 0 for labels without training data."""
        P = self.predict_proba(X)
        out = np.zeros((len(P), len(label_ids)), np.float32)
        for j, lid in enumerate(label_ids):
            k = np.searchsorted(self.classes, lid)
            if k < len(self.classes) and self.classes[k] == lid and lid != BACKGROUND:
                out[:, j] = P[:, k]
        return out


def recall_table(hit_lists):
    """[(label_id, hit), ...] lists -> {label_id: (hits, n)}"""
    out = {}
    for hits in hit_lists:
        for lid, hit in hits:
            h, n = out.get(lid, (0, 0))
            out[lid] = (h + int(hit), n + 1)
    return out


class QualityHead:
    """Box-quality ("localisation") head, v4: ridge regression from a candidate's embedding to
    the IoU its box has with the object it belongs to (the idea of IoU-Net, Jiang et al. 2018,
    as a closed-form linear model). At prediction time the few-shot score is multiplied by
    min(1, predicted IoU / typical IoU of a good box), so among overlapping candidates the one
    that fits the object best ranks first and wins NMS; loose boxes around two touching cells
    are pushed down."""

    def __init__(self, power: float = 1.0):
        self.power = power
        self.w = None
        self.ref = 1.0

    def fit(self, X, iou, ref_mask):
        X = np.asarray(X, np.float32)
        A = np.hstack([X, np.ones((len(X), 1), np.float32)])
        lam = float(np.mean(np.sum(X * X, 0))) + 1e-3          # ~ average diagonal of X^T X
        R = lam * np.eye(A.shape[1], dtype=np.float32)
        R[-1, -1] = 0                                           # bias not shrunk
        self.w = np.linalg.solve(A.T @ A + R, A.T @ np.asarray(iou, np.float32))
        pred = self.predict(X[ref_mask]) if ref_mask.any() else np.array([1.0])
        self.ref = float(np.clip(np.median(pred), 0.3, 1.0))
        return self

    def predict(self, X) -> np.ndarray:
        X = np.asarray(X, np.float32)
        return np.clip(X @ self.w[:-1] + self.w[-1], 0.0, 1.0)

    def factor(self, X) -> np.ndarray:
        return np.clip(self.predict(X) / self.ref, 0.0, 1.0) ** self.power


def _unpack(s):
    """Accepts (X, y, n_obj) [v3] or (X, y, n_obj, iou, kind) [v4]."""
    X, y, k = s[:3]
    iou = s[3] if len(s) > 3 and s[3] is not None else None
    kind = s[4] if len(s) > 4 and s[4] is not None else None
    y = np.asarray(y)
    if kind is None:
        kind = np.where(y == BACKGROUND, NEG, POS).astype(np.int8)
    if iou is None:
        iou = np.full(len(y), np.nan, np.float32)
    return np.asarray(X), y, k, np.asarray(iou, np.float32), np.asarray(kind)


def train(samples, min_objects: int = 1, text_hits=None, loose: bool = True, quality: bool = True,
          text_min_objects: int | None = None, min_quality_samples: int = 50,
          quality_mode: str = "rank", quality_power: float = 1.0):
    """samples: iterable of (X, y, n_objects[, iou, kind]) per corrected image. text_hits:
    iterable of [(label_id, hit)] lists from the same images (adaptive mode).
    loose:   use LOOSE samples (badly placed boxes) as background                    (v4)
    quality: fit the box-quality head on POS/LOOSE/QUALITY samples with a known IoU  (v4)
    Returns a fitted LinearProbe or None."""
    Xs, ys, ious, kinds, n = [], [], [], [], 0
    for s in samples:
        X, y, k, iou, kind = _unpack(s)
        if len(X):
            Xs.append(X)
            ys.append(y)
            ious.append(iou)
            kinds.append(kind)
            n += k
    if not Xs:
        return None
    X, y, iou, kind = np.concatenate(Xs), np.concatenate(ys), np.concatenate(ious), np.concatenate(kinds)
    cls = (kind == POS) | (kind == NEG) | ((kind == LOOSE) & loose)
    if n < min_objects or not np.any(y[cls] > BACKGROUND):
        return None
    probe = LinearProbe().fit(X[cls], y[cls], n)
    probe.text_recall = recall_table(text_hits or [])
    probe.text_min_objects = text_min_objects
    q = np.isin(kind, [POS, LOOSE, QUALITY]) & ~np.isnan(iou)
    if quality and q.sum() >= min_quality_samples:
        probe.quality = QualityHead(quality_power).fit(X[q], iou[q], kind[q] == POS)
        probe.quality_mode = quality_mode
    return probe
