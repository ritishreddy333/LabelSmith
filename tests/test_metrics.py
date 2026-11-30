"""Our COCO metric implementation: hand-checked cases + comparison with pycocotools (the
reference implementation) on random data when pycocotools is installed (it is in Docker)."""
import json
import math

import numpy as np
import pytest

from eval.metrics import coco_evaluate, operating_point, polygon_iou


def g(i, c, b, **kw):
    return {"image_id": i, "category_id": c, "bbox": b, **kw}


def test_perfect():
    gt = [g(1, 1, [0, 0, 10, 10]), g(1, 2, [20, 20, 30, 30]), g(2, 1, [5, 5, 50, 40])]
    dt = [dict(x, score=0.9) for x in gt]
    r = coco_evaluate([dict(x) for x in gt], dt)
    assert r["AP"] == pytest.approx(1.0) and r["AP50"] == pytest.approx(1.0) and r["AR100"] == pytest.approx(1.0)


def test_false_positive_ranked_first_halves_ap():
    gt = [g(1, 1, [0, 0, 10, 10])]
    dt = [g(1, 1, [50, 50, 10, 10], score=0.95), g(1, 1, [0, 0, 10, 10], score=0.9)]
    assert coco_evaluate(gt, dt)["AP"] == pytest.approx(0.5)


def test_iou_06_matches_three_of_ten_thresholds():
    # IoU = 0.6: a match at 0.50, 0.55 and 0.60 (IoU >= threshold), none above -> AP = 3/10
    r = coco_evaluate([g(1, 1, [0, 0, 10, 10])], [g(1, 1, [0, 0, 10, 6], score=0.9)])
    assert r["AP50"] == pytest.approx(1.0)
    assert r["AP"] == pytest.approx(0.3)


def test_missing_class_excluded_and_misses_counted():
    gt = [g(1, 1, [0, 0, 10, 10]), g(1, 1, [30, 30, 10, 10])]
    dt = [g(1, 1, [0, 0, 10, 10], score=0.8), g(1, 3, [0, 0, 5, 5], score=0.9)]  # class 3 has no GT
    r = coco_evaluate(gt, dt)
    assert r["AP"] == pytest.approx(0.5, abs=0.01) and set(r["per_class"]) == {"1"}


def test_polygon_iou():
    sq = [[0, 0], [10, 0], [10, 10], [0, 10]]
    tri = [[0, 0], [10, 0], [0, 10]]
    assert polygon_iou(sq, sq) == pytest.approx(1.0, abs=0.02)
    assert polygon_iou(sq, tri) == pytest.approx(0.5, abs=0.06)
    assert polygon_iou(sq, [[20, 20], [30, 20], [30, 30]]) == 0.0


def test_operating_point():
    gt = [g(1, 1, [0, 0, 10, 10]), g(1, 1, [30, 30, 10, 10]), g(1, 2, [60, 60, 10, 10])]
    dt = [g(1, 1, [0, 0, 10, 10], score=0.9), g(1, 2, [30, 30, 10, 10], score=0.8), g(1, 1, [0, 0, 9, 9], score=0.1)]
    r = operating_point(gt, dt, 0.5)
    assert (r["TP"], r["FP"], r["FN"]) == (1, 1, 2)
    assert r["mean_IoU_of_TP"] == pytest.approx(1.0)


def _random_case(seed, n_img=12, n_cat=3):
    rng = np.random.default_rng(seed)
    gt, dt, imgs = [], [], []
    aid = 1
    for i in range(1, n_img + 1):
        imgs.append({"id": i, "width": 640, "height": 480, "file_name": f"{i}.jpg"})
        for _ in range(rng.integers(0, 6)):
            x, y = rng.uniform(0, 500), rng.uniform(0, 380)
            w, h = rng.uniform(4, 140), rng.uniform(4, 100)
            c = int(rng.integers(1, n_cat + 1))
            gt.append({"id": aid, "image_id": i, "category_id": c, "bbox": [x, y, w, h], "area": w * h, "iscrowd": 0})
            aid += 1
            for _ in range(rng.integers(0, 3)):  # noisy detections around each object
                j = rng.normal(0, 0.15, 4) * [w, h, w, h]
                cc = c if rng.random() < 0.8 else int(rng.integers(1, n_cat + 1))
                dt.append({"image_id": i, "category_id": cc, "bbox": [x + j[0], y + j[1], max(1, w + j[2]), max(1, h + j[3])],
                           "score": float(rng.random())})
        for _ in range(rng.integers(0, 4)):  # pure false positives
            dt.append({"image_id": i, "category_id": int(rng.integers(1, n_cat + 1)),
                       "bbox": [rng.uniform(0, 500), rng.uniform(0, 380), rng.uniform(5, 80), rng.uniform(5, 80)],
                       "score": float(rng.random())})
    return imgs, gt, dt, n_cat


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_matches_pycocotools(seed, tmp_path):
    pycoco = pytest.importorskip("pycocotools.cocoeval")
    from pycocotools.coco import COCO
    imgs, gt, dt, n_cat = _random_case(seed)
    f = tmp_path / "gt.json"
    f.write_text(json.dumps({"images": imgs, "annotations": gt,
                             "categories": [{"id": c, "name": str(c)} for c in range(1, n_cat + 1)]}))
    cg = COCO(str(f))
    cd = cg.loadRes([dict(d) for d in dt])
    E = pycoco.COCOeval(cg, cd, "bbox")
    E.evaluate(); E.accumulate(); E.summarize()
    ours = coco_evaluate([dict(x) for x in gt], [dict(x) for x in dt])
    ref = dict(zip(["AP", "AP50", "AP75", "AP_small", "AP_medium", "AP_large"], E.stats[:6]))
    ref["AR100"] = E.stats[8]
    for k, v in ref.items():
        if v < 0:
            assert math.isnan(ours[k])
        else:
            assert ours[k] == pytest.approx(v, abs=1e-6), k
