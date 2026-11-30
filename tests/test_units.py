"""Unit tests: export formats, geometry helpers, correction-cost simulator."""
import numpy as np
import pytest

from app import exporters
from app.geometry import mask_to_polygon, nms, polygon_area, polygon_bbox
from eval.effort import DEFAULT_COSTS, simulate_image

IM = {"id": 1, "filename": "a.jpg", "width": 200, "height": 100}
BOX = {"label_id": 7, "kind": "box", "bbox": [20, 10, 40, 30], "points": None}
POLY = {"label_id": 8, "kind": "polygon", "bbox": [0, 0, 10, 10], "points": [[0, 0], [10, 0], [10, 10]]}


def test_yolo_detection_line():
    (line,) = exporters._yolo_lines(IM, [BOX], {7: 0}, seg=False)
    k, cx, cy, w, h = line.split()
    assert k == "0"
    assert (float(cx), float(cy), float(w), float(h)) == pytest.approx((0.2, 0.25, 0.2, 0.3))


def test_yolo_seg_lines_box_becomes_rectangle():
    lines = exporters._yolo_lines(IM, [BOX, POLY], {7: 0, 8: 1}, seg=True)
    assert len(lines[0].split()) == 1 + 8 and len(lines[1].split()) == 1 + 6
    assert lines[1].split()[1:3] == ["0.000000", "0.000000"]


def test_voc_is_one_based():
    xml = exporters._voc_xml(IM, [BOX], {7: "car & truck"})
    assert "<xmin>21</xmin>" in xml and "<xmax>60</xmax>" in xml and "car &amp; truck" in xml


def test_coco_dict_polygon_area():
    d = exporters.coco_dict({"name": "p"}, [{"id": 7, "name": "a"}, {"id": 8, "name": "b"}], [IM], {1: [BOX, POLY]})
    assert [c["id"] for c in d["categories"]] == [1, 2]
    poly = d["annotations"][1]
    assert poly["area"] == 50 and poly["segmentation"] == [[0, 0, 10, 0, 10, 10]]


def test_geometry():
    assert polygon_area([[0, 0], [4, 0], [4, 3]]) == 6
    assert polygon_bbox([[1, 2], [5, 1], [3, 7]]) == [1, 1, 4, 6]
    keep = nms([[0, 0, 10, 10], [1, 1, 10, 10], [50, 50, 5, 5]], [0.9, 0.8, 0.7], 0.5)
    assert keep == [0, 2]
    m = np.zeros((50, 60), bool)
    m[10:30, 20:45] = True
    poly = mask_to_polygon(m)
    assert polygon_bbox(poly) == pytest.approx([20, 10, 24, 19], abs=1)


def test_simulation_costs():
    gts = [{"category_id": 1, "bbox": [0, 0, 10, 10]}, {"category_id": 1, "bbox": [50, 50, 10, 10]},
           {"category_id": 2, "bbox": [100, 0, 10, 10]}]
    dts = [{"category_id": 1, "bbox": [0, 0, 10, 10], "score": 0.9},        # correct -> verify
           {"category_id": 1, "bbox": [100, 0, 10, 10], "score": 0.8},      # wrong class -> relabel
           {"category_id": 1, "bbox": [300, 300, 10, 10], "score": 0.7},    # background -> delete
           {"category_id": 1, "bbox": [50, 50, 10, 10], "score": 0.1}]      # below threshold
    t, manual, ops = simulate_image(gts, dts, 0.5, DEFAULT_COSTS)
    c = DEFAULT_COSTS
    assert ops == {"verify": 1, "relabel": 1, "delete": 1, "draw_box": 1}
    assert t == pytest.approx(c["verify"] + c["relabel"] + c["delete"] + c["draw_box"])
    assert manual == pytest.approx(3 * c["draw_box"])


def test_label_queries():
    from app.ai.service import label_queries
    assert label_queries({"name": "traffic_light", "prompt": ""}) == ["traffic light"]
    assert label_queries({"name": "RBC", "prompt": "red blood cell; erythrocyte"}) == ["red blood cell", "erythrocyte"]


def test_fewshot_probe_learns_and_ignores_background():
    from app.ai.base import ImageEncoding
    from app.ai.fewshot import train, training_samples
    rng = np.random.default_rng(0)
    D = 64
    proto = {1: rng.normal(size=D), 2: rng.normal(size=D)}

    def image(seed):
        r = np.random.default_rng(seed)
        boxes, emb, gts, labs = [], [], [], []
        for g in range(6):
            lab = 1 if g < 4 else 2
            x, y = r.uniform(0, 800), r.uniform(0, 500)
            gts.append([x, y, 60, 60])
            labs.append(lab)
            for _ in range(5):
                boxes.append([x + r.normal(0, 2), y + r.normal(0, 2), 60, 60])
                emb.append(proto[lab] + r.normal(scale=0.8, size=D))
        for _ in range(400):
            boxes.append([r.uniform(0, 900), r.uniform(0, 600), 30, 30])
            emb.append(r.normal(size=D))
        emb = np.array(emb, np.float32)
        emb /= np.linalg.norm(emb, axis=1, keepdims=True)
        return ImageEncoding(np.array(boxes), r.uniform(0, 1, len(boxes)).astype(np.float32), emb, 1000, 700), gts, labs

    enc, gts, labs = image(1)
    X, y, obj, iou, kind = training_samples(enc, gts, labs)
    assert set(y[kind <= 1].tolist()) == {0, 1, 2} and len(set(obj[kind == 0].tolist())) == 6
    probe = train([(X, y, 6, iou, kind)])
    test, tg, tl = image(2)
    P = probe.label_scores(test.class_embeds, [1, 2, 99])
    assert P[:, 2].max() == 0                               # unknown label never predicted
    assert (P[:30].max(1) > 0.5).mean() > 0.9               # objects found
    assert (P[30:].max(1) > 0.5).mean() < 0.02              # background rejected
    assert (P[:30].argmax(1) + 1 == np.repeat(tl, 5)).mean() > 0.9


def test_adaptive_mode_keeps_text_for_labels_where_text_works():
    from PIL import Image
    from app.ai.fewshot import train, training_samples
    from app.ai.service import AIService
    svc = AIService("mock")
    svc.start(blocking=True)
    img = Image.new("RGB", (300, 300), (120, 40, 40))
    enc = svc.encode("k", img)
    labels = [{"id": 1, "name": "alpha"}, {"id": 2, "name": "beta"}]
    gts = [enc.boxes[0].tolist(), enc.boxes[7].tolist(), enc.boxes[14].tolist()]
    X, y, obj, iou, kind = training_samples(enc, gts, [1, 2, 2])
    probe = train([(X, y, 3, iou, kind)], text_hits=[[(1, True), (1, True), (2, False), (2, False)]])
    assert probe.text_works(1) and not probe.text_works(2)
    res = svc.predict("k", img, labels, fewshot=probe, fewshot_mode="adaptive")
    assert res["fewshot_labels"] == [2]
    res = svc.predict("k", img, labels, fewshot=probe, fewshot_mode="max")
    assert set(res["fewshot_labels"]) == {1, 2}
    hits = svc.text_hits("k", img, gts, [1, 2, 2], labels, 0.25)
    assert len(hits) == 3 and all(isinstance(h, bool) for _, h in hits)


def test_nms_removes_nested_duplicates():
    whole = [0, 0, 100, 100]
    part = [10, 10, 40, 40]          # IoU with whole = 0.16, but fully inside it
    neighbour = [80, 0, 100, 100]    # overlaps 20% of its area: a different object
    assert nms([whole, part, neighbour], [0.9, 0.95, 0.8], 0.5) == [1, 0, 2]          # plain NMS keeps the part
    # containment: the whole object wins over a slightly more confident part of it
    assert nms([whole, part, neighbour], [0.9, 0.95, 0.8], 0.5, 0.8) == [0, 2]
    # ... but not when the enclosing box is much less confident
    assert nms([whole, part, neighbour], [0.5, 0.95, 0.8], 0.5, 0.8) == [1, 2]
    # several nested parts collapse into the whole cell (the 4-boxes-on-one-WBC case)
    parts = [[5, 5, 50, 50], [40, 30, 50, 60], [20, 50, 60, 45]]
    assert nms([whole] + parts, [0.82, 0.98, 0.89, 0.82], 0.5, 0.8) == [0]


def test_text_rule_needs_one_object_and_v3_needs_two():
    from app.ai.fewshot import LinearProbe
    p = LinearProbe()
    p.text_recall = {1: (1, 1), 2: (0, 1), 3: (1, 2), 4: (0, 0)}
    assert p.text_works(1) and not p.text_works(2) and p.text_works(3) and not p.text_works(4)
    p.text_min_objects = 2                                   # v3 rule
    assert not p.text_works(1) and p.text_works(3)


def _loose_world(seed, D=48):
    """Objects in touching pairs. Every object has tight candidate boxes (embedding = object
    prototype) and 'merged' candidate boxes spanning the pair (embedding = prototype + a
    'two objects' direction), like OWLv2 boxes around two touching cells."""
    from app.ai.base import ImageEncoding
    r = np.random.default_rng(seed)
    proto = np.random.default_rng(99).normal(size=D)
    merged_dir = np.random.default_rng(98).normal(size=D)
    boxes, emb, gts, kinds = [], [], [], []
    for pair in range(5):
        x, y = 150 * pair + 10, r.uniform(0, 300)
        for j in range(2):
            gx = x + 50 * j
            gts.append([gx, y, 50, 50])
            for _ in range(4):
                boxes.append([gx + r.normal(0, 1.5), y + r.normal(0, 1.5), 50, 50])
                emb.append(proto + r.normal(scale=0.5, size=D))
                kinds.append("tight")
        for _ in range(3):
            boxes.append([x + r.normal(0, 2), y + r.normal(0, 2), 100, 50])
            emb.append(proto + 1.2 * merged_dir + r.normal(scale=0.5, size=D))
            kinds.append("merged")
    for _ in range(300):
        boxes.append([r.uniform(0, 800), r.uniform(400, 700), 30, 30])
        emb.append(r.normal(size=D))
        kinds.append("bg")
    emb = np.array(emb, np.float32)
    emb /= np.linalg.norm(emb, axis=1, keepdims=True)
    obj = np.array([0.9 if k == "merged" else 0.6 if k == "tight" else 0.1 for k in kinds], np.float32)
    return ImageEncoding(np.array(boxes, float), obj, emb, 800, 800), gts, np.array(kinds)


def test_v4_loose_negatives_and_quality_head_rank_tight_boxes_first():
    from app.ai.fewshot import LOOSE, QUALITY, train, training_samples
    enc, gts, _ = _loose_world(1)
    X, y, obj, iou, kind = training_samples(enc, gts, [1] * len(gts))
    assert (kind == LOOSE).any() and (y[kind == LOOSE] == 0).all() and (y[kind == QUALITY] == -1).all()
    s = [(X, y, len(gts), iou, kind)]
    v3 = train(s, loose=False, quality=False)
    v4 = train(s, loose=True, quality=True, min_quality_samples=10)
    assert v3.quality is None and v4.quality is not None
    test, _, kinds = _loose_world(2)

    def margin(probe):
        sc = probe.label_scores(test.class_embeds, [1])[:, 0]
        f = probe.quality_factor(test.class_embeds)
        if f is not None:
            sc = sc * f
        return sc[kinds == "tight"].mean() - sc[kinds == "merged"].mean()
    # v3 cannot tell a box around two objects from a box around one; v4 can
    assert margin(v4) > margin(v3) + 0.2
    assert margin(v4) > 0.3


def test_v3_samples_reproduce_v3_probe():
    """Rows stored before v4 (no kind / iou) train exactly like v3."""
    from app.ai.fewshot import train, training_samples
    enc, gts, _ = _loose_world(3)
    X, y, obj, iou, kind = training_samples(enc, gts, [1] * len(gts))
    old = kind <= 1
    a = train([(X[old], y[old], len(gts))])
    b = train([(X, y, len(gts), iou, kind)], loose=False, quality=False)
    assert np.allclose(a.W, b.W) and a.quality is None and b.quality is None


def test_quality_rank_mode_keeps_classifier_scores():
    """'rank' mode only decides which overlapping box survives; scores are not lowered."""
    import copy
    from PIL import Image
    from app.ai.fewshot import train, training_samples
    from app.ai.service import AIService
    svc = AIService("mock")
    svc.start(blocking=True)
    img = Image.new("RGB", (300, 300), (120, 40, 40))
    enc = svc.encode("q", img)
    gts = [enc.boxes[i].tolist() for i in (0, 7, 14, 21)]
    X, y, obj, iou, kind = training_samples(enc, gts, [1, 1, 1, 1])
    labels = [{"id": 1, "name": "alpha"}]
    plain = train([(X, y, 4, iou, kind)], quality=False)
    ranked = train([(X, y, 4, iou, kind)], quality=True, min_quality_samples=1, quality_mode="rank")
    scored = copy.copy(ranked)
    scored.quality_mode = "score"
    assert ranked.quality is not None
    top = lambda probe: max(p["score"] for p in svc.predict("q", img, labels, fewshot=probe, use_text=False)["predictions"])
    cand = plain.label_scores(enc.class_embeds, [1])[:, 0]
    assert top(ranked) in np.round(cand, 4)            # a classifier score, unchanged
    assert top(scored) <= top(plain) + 1e-9            # score mode can only lower scores
