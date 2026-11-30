"""Checks that the real models load and every AI code path works, on a synthetic image.

    docker compose exec app python -m app.ai.selftest
"""
import time

import numpy as np
from PIL import Image, ImageDraw

from .service import AIService


def main():
    img = Image.new("RGB", (800, 600), (245, 245, 240))
    d = ImageDraw.Draw(img)
    d.ellipse([80, 120, 300, 340], fill=(220, 30, 30))
    d.rectangle([450, 200, 700, 420], fill=(30, 60, 220))
    labels = [{"id": 1, "name": "red circle", "prompt": ""}, {"id": 2, "name": "blue square", "prompt": ""}]

    t = time.time()
    svc = AIService()
    svc.start(blocking=True)
    print(f"[load] {svc.state}: {svc.message} ({time.time() - t:.1f} s) device={svc.device}")
    assert svc.state == "ready", svc.message

    t = time.time()
    res = svc.predict("selftest", img, labels, polygons=True, polygon_threshold=0.1)
    print(f"[detect] {len(res['predictions'])} predictions in {(time.time() - t):.2f} s (first call, incl. encoding)")
    for p in res["predictions"][:4]:
        print(f"   label={p['label_id']} score={p['score']:.3f} bbox={[round(v) for v in p['bbox']]} "
              f"polygon_pts={len(p['points']) if p['points'] else 0}")
    top = {p["label_id"]: p for p in sorted(res["predictions"], key=lambda p: p["score"])}
    ok_det = 1 in top and abs(top[1]["bbox"][0] - 80) < 40 and 2 in top and abs(top[2]["bbox"][0] - 450) < 40

    t = time.time()
    res2 = svc.predict("selftest", img, labels)
    print(f"[re-score] {(time.time() - t) * 1000:.0f} ms (cached encoding)")

    from .fewshot import train
    t = time.time()
    X, y, obj, iou, kind = svc.training_samples("selftest", img, [[80, 120, 220, 220], [450, 200, 250, 220]], [1, 2])
    probe = train([(X, y, 2, iou, kind)])
    res3 = svc.predict("selftest", img, labels, fewshot=probe, use_text=False)
    good = [p for p in res3["predictions"] if p["score"] >= 0.5]
    print(f"[few-shot] {len(X)} training samples ({int((y > 0).sum())} positive), trained in {time.time() - t:.2f} s; "
          f"{len(good)} predictions >= 0.5 on the training image (expect ~2)")

    t = time.time()
    seg = svc.segment("selftest", img, points=[[190, 230]], point_labels=[1])
    print(f"[sam click] polygon with {len(seg['points']) if seg else 0} points, bbox={[round(v) for v in seg['bbox']] if seg else None}, "
          f"{(time.time() - t):.2f} s")
    ok_seg = seg is not None and abs(seg["bbox"][0] - 80) < 15 and abs(seg["bbox"][2] - 220) < 25

    if svc.detector.has_objectness:
        res4 = svc.predict("selftest", img, labels, mode="objects", target_label_id=1)
        print(f"[objects] {sum(p['score'] >= 0.1 for p in res4['predictions'])} proposals with objectness >= 0.1")

    print("\nRESULT:", "OK" if ok_det and ok_seg else f"CHECK OUTPUT (detection ok={ok_det}, segmentation ok={ok_seg})")


if __name__ == "__main__":
    main()
