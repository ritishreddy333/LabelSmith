"""End-to-end API flow with the mock AI backend: create project with user-defined labels ->
upload images of different kinds -> AI pre-annotation -> correction -> done -> exemplars ->
export in all formats."""
import io
import json
import time
import uuid
import zipfile

import numpy as np
from PIL import Image


def _png(w=320, h=240, color=(200, 30, 30), mode="RGB"):
    buf = io.BytesIO()
    if mode == "I;16":
        arr = (np.linspace(0, 4000, w * h).reshape(h, w)).astype(np.uint16)
        Image.fromarray(arr).save(buf, format="TIFF")
    else:
        im = Image.new("RGB", (w, h), color)
        im.save(buf, format="PNG")
    return buf.getvalue()


def _jpeg_rotated():
    im = Image.new("RGB", (200, 100), (10, 120, 200))
    exif = im.getexif()
    exif[0x0112] = 6  # rotate 90 CW -> displayed as 100 x 200
    buf = io.BytesIO()
    im.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def test_full_flow(client):
    code, p = client.json("POST", "/api/projects", {"name": "Mixed domain", "labels": [
        {"name": "widget"}, {"name": "RBC", "prompt": "red blood cell, erythrocyte"}]})
    assert code == 201 and len(p["labels"]) == 2
    pid = p["id"]
    # duplicate label rejected, new label added at runtime
    assert client.json("POST", f"/api/projects/{pid}/labels", {"name": "widget"})[0] == 409
    code, lab = client.json("POST", f"/api/projects/{pid}/labels", {"name": "dog"})
    assert code == 201 and lab["color"].startswith("#")

    code, up = client.upload(pid, [("a.png", _png()), ("a.jpg", _jpeg_rotated()), ("scan.tif", _png(mode="I;16")),
                                   ("notes.txt", b"hello")])
    assert code == 201, up
    assert len(up["created"]) == 3 and len(up["errors"]) == 1
    names = [i["filename"] for i in up["created"]]
    assert len({n.rsplit(".", 1)[0] for n in names}) == 3  # unique stems
    rot = next(i for i in up["created"] if i["original_name"] == "a.jpg")
    assert (rot["width"], rot["height"]) == (100, 200)  # EXIF orientation applied
    iid = up["created"][0]["id"]

    assert client.req("GET", f"/api/images/{iid}/thumb")[0] == 200
    assert client.req("GET", f"/api/images/{iid}/file")[0] == 200

    code, pr = client.json("POST", f"/api/images/{iid}/predict", {"polygons": True, "threshold": 0.3})
    assert code == 200, pr
    preds = pr["predictions"]
    assert preds and all(p["label_id"] in {l["id"] for l in p_labels(client, pid)} for p in preds)
    assert any(p["points"] for p in preds if p["score"] >= 0.3) or all(p["score"] < 0.3 for p in preds)
    scores = [p["score"] for p in preds]
    assert scores == sorted(scores, reverse=True)

    # class-agnostic proposals
    code, obj = client.json("POST", f"/api/images/{iid}/predict", {"mode": "objects", "target_label_id": lab["id"]})
    assert code == 200 and all(p["label_id"] == lab["id"] for p in obj["predictions"])

    # interactive segmentation
    code, seg = client.json("POST", f"/api/images/{iid}/segment", {"points": [[160, 120]], "labels": [1]})
    assert code == 200 and len(seg["points"]) >= 3

    # simulate correction: accept 2 AI boxes, edit 1, add 1 manual polygon
    keep = preds[:3]
    anns = []
    for k, p in enumerate(keep):
        b = list(p["bbox"])
        src = "ai"
        if k == 2:
            b[2] *= 0.8
            src = "ai_edited"
        anns.append({"id": str(uuid.uuid4()), "label_id": p["label_id"], "kind": "box", "bbox": b,
                     "source": src, "score": p["score"], "pred_id": p["id"], "reviewed": True})
    anns.append({"id": str(uuid.uuid4()), "label_id": lab["id"], "kind": "polygon",
                 "points": [[10, 10], [60, 12], [40, 70]], "source": "manual"})
    code, r = client.json("PUT", f"/api/images/{iid}/annotations",
                          {"annotations": anns, "status": "done", "rejected_pred_ids": [preds[3]["id"]]})
    assert code == 200 and r["status"] == "done"
    code, im = client.json("GET", f"/api/images/{iid}")
    assert len(im["annotations"]) == 4 and im["meta"]["rejected_pred_ids"] == [preds[3]["id"]]
    poly = next(a for a in im["annotations"] if a["kind"] == "polygon")
    assert poly["bbox"] == [10.0, 10.0, 50.0, 60.0]

    # events + time tracking
    code, _ = client.json("POST", "/api/events", {"events": [
        {"project_id": pid, "image_id": iid, "type": "time", "payload": {"seconds": 12.5}},
        {"project_id": pid, "image_id": iid, "type": "edit_geometry", "payload": {}}]})
    assert code == 200
    code, st = client.json("GET", f"/api/projects/{pid}/stats")
    assert st["timing"]["ai"]["seconds"] == 12.5

    # few-shot training samples were learned from the done image (background worker):
    # the 3 boxes that coincide with mock candidate boxes; the small polygon matches no candidate
    from app import worker
    worker.wait_idle()
    code, proj = client.json("GET", f"/api/projects/{pid}")
    assert sum(l["n_exemplars"] for l in proj["labels"]) == 3
    # ... and are used for the next image, never for the image they came from
    other = up["created"][1]["id"]
    code, pr2 = client.json("POST", f"/api/images/{other}/predict", {})
    assert pr2["n_exemplars"] == 3
    code, pr3 = client.json("POST", f"/api/images/{iid}/predict", {})
    assert pr3["n_exemplars"] == 0

    # batch pre-annotation job
    code, job = client.json("POST", f"/api/projects/{pid}/predict-all", {"only_new": True})
    assert code == 202
    for _ in range(100):
        job = client.json("GET", f"/api/jobs/{job['id']}")[1]
        if job["status"] in ("done", "error"):
            break
        time.sleep(0.05)
    assert job["status"] == "done", job

    # exports
    for fmt in ("coco", "yolo", "yolo-seg", "voc"):
        code, data, hdr = client.req("GET", f"/api/projects/{pid}/export?format={fmt}")
        assert code == 200, data
        z = zipfile.ZipFile(io.BytesIO(data))
        files = z.namelist()
        assert sum(f.startswith(("images/", "JPEGImages/")) for f in files) == 3
        if fmt == "coco":
            coco = json.loads(z.read("annotations/instances.json"))
            assert len(coco["categories"]) == 3 and len(coco["images"]) == 3
            seg = [a for a in coco["annotations"] if a["segmentation"]]
            assert seg and len(seg[0]["segmentation"][0]) >= 6
        if fmt == "yolo-seg":
            assert "nc: 3" in z.read("data.yaml").decode()
        if fmt == "voc":
            assert any(f.startswith("Annotations/") for f in files)
    code, data, _ = client.req("GET", f"/api/projects/{pid}/export?format=coco&only_done=1")
    coco = json.loads(zipfile.ZipFile(io.BytesIO(data)).read("annotations/instances.json"))
    assert len(coco["images"]) == 1 and len(coco["annotations"]) == 4


def p_labels(client, pid):
    return client.json("GET", f"/api/projects/{pid}")[1]["labels"]


def test_manual_baseline_blocks_ai(client):
    code, p = client.json("POST", "/api/projects", {"name": "baseline", "labels": [{"name": "x"}],
                                                    "settings": {"manual_baseline": True}})
    code, up = client.upload(p["id"], [("b.png", _png())])
    iid = up["created"][0]["id"]
    assert client.json("POST", f"/api/images/{iid}/predict", {})[0] == 409
    assert client.json("POST", f"/api/images/{iid}/segment", {"points": [[1, 1]], "labels": [1]})[0] == 409


def test_validation(client):
    code, p = client.json("POST", "/api/projects", {"name": "v", "labels": [{"name": "x"}]})
    code, up = client.upload(p["id"], [("c.png", _png())])
    iid = up["created"][0]["id"]
    bad = {"annotations": [{"label_id": 99999, "kind": "box", "bbox": [0, 0, 1, 1]}]}
    assert client.json("PUT", f"/api/images/{iid}/annotations", bad)[0] == 400
    assert client.json("POST", "/api/projects", {"name": ""})[0] == 400
    assert client.json("GET", "/api/projects/424242")[0] == 404
    assert client.req("GET", f"/api/projects/{p['id']}/export?format=xyz")[0] == 400


def test_learning_curve_and_smart_next(client):
    code, p = client.json("POST", "/api/projects", {"name": "learn", "labels": [{"name": "a"}, {"name": "b"}]})
    pid = p["id"]
    code, up = client.upload(pid, [(f"l{i}.png", _png(color=(i * 40, 90, 200 - i * 30))) for i in range(4)])
    ids = [im["id"] for im in up["created"]]
    # sequential order by default
    assert client.json("GET", f"/api/projects/{pid}/next?current={ids[0]}")[1]["id"] == ids[1]
    # predict all, finish two images (accepting the AI's suggestions)
    for iid in ids:
        client.json("POST", f"/api/images/{iid}/predict", {})
    for iid in ids[:2]:
        im = client.json("GET", f"/api/images/{iid}")[1]
        anns = [{"id": str(uuid.uuid4()), "label_id": q["label_id"], "kind": "box", "bbox": q["bbox"],
                 "source": "ai", "pred_id": q["id"], "score": q["score"]} for q in im["predictions"] if q["score"] >= 0.25]
        client.json("PUT", f"/api/images/{iid}/annotations", {"annotations": anns, "status": "done"})
    lc = client.json("GET", f"/api/projects/{pid}/learning")[1]
    assert [q["image_id"] for q in lc["points"]] == ids[:2]
    assert all(q["precision"] == 1.0 and q["recall"] == 1.0 for q in lc["points"] if q["objects"])
    # smart order picks the most ambiguous unfinished image
    client.json("PATCH", f"/api/projects/{pid}", {"settings": {"smart_order": True}})
    nxt = client.json("GET", f"/api/projects/{pid}/next?current={ids[0]}")[1]
    assert nxt["id"] in ids[2:] and "uncertain" in nxt["reason"]
    from app import db, stats
    with db.tx() as c:
        u = {i: stats.uncertainty(c, i) for i in ids[2:]}
    assert u[nxt["id"]] == max(u.values())


def test_switching_off_manual_baseline_learns_from_finished_images(client):
    from app import worker
    code, p = client.json("POST", "/api/projects", {"name": "relearn", "labels": [{"name": "a"}],
                                                    "settings": {"manual_baseline": True}})
    pid, lid = p["id"], p["labels"][0]["id"]
    code, up = client.upload(pid, [("r1.png", _png()), ("r2.png", _png(color=(10, 200, 10)))])
    iid = up["created"][0]["id"]
    # mock candidate boxes form a 6x6 grid over the 320x240 image: this box matches one exactly
    box = [0, 0, 320 / 6, 240 / 6]
    client.json("PUT", f"/api/images/{iid}/annotations",
                {"annotations": [{"id": str(uuid.uuid4()), "label_id": lid, "kind": "box", "bbox": box}], "status": "done"})
    worker.wait_idle()
    assert client.json("GET", f"/api/projects/{pid}")[1]["labels"][0]["n_exemplars"] == 0   # AI off: nothing learned
    client.json("PATCH", f"/api/projects/{pid}", {"settings": {"manual_baseline": False}})
    worker.wait_idle()
    assert client.json("GET", f"/api/projects/{pid}")[1]["labels"][0]["n_exemplars"] == 1   # learned after switching on
