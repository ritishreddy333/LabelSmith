"""Live project statistics shown in the UI (the formal analysis lives in eval/effort.py)."""
from __future__ import annotations


def project_stats(c, pid: int) -> dict:
    status = {r["status"]: r["n"] for r in c.execute(
        "SELECT status, COUNT(*) n FROM images WHERE project_id=? GROUP BY status", (pid,))}
    src = {r["source"]: r["n"] for r in c.execute(
        """SELECT a.source, COUNT(*) n FROM annotations a JOIN images i ON i.id=a.image_id
           WHERE i.project_id=? AND i.status='done' GROUP BY a.source""", (pid,))}
    groups = {}
    for r in c.execute(
            """SELECT i.ai_used, COUNT(*) n_images, SUM(i.active_seconds) secs,
                      SUM((SELECT COUNT(*) FROM annotations a WHERE a.image_id=i.id)) n_objects
               FROM images i WHERE i.project_id=? AND i.status='done' GROUP BY i.ai_used""", (pid,)):
        n_img, secs, n_obj = r["n_images"], r["secs"] or 0.0, r["n_objects"] or 0
        groups["ai" if r["ai_used"] else "manual"] = {
            "images": n_img, "objects": n_obj, "seconds": round(secs, 1),
            "sec_per_image": round(secs / n_img, 2) if n_img else None,
            "sec_per_object": round(secs / n_obj, 2) if n_obj else None,
        }
    ai_total = src.get("ai", 0) + src.get("ai_edited", 0)
    speedup = None
    if groups.get("ai", {}).get("sec_per_object") and groups.get("manual", {}).get("sec_per_object"):
        speedup = round(groups["manual"]["sec_per_object"] / groups["ai"]["sec_per_object"], 2)
    return {
        "images": status,
        "annotations_in_done_images": {"manual": src.get("manual", 0), "sam": src.get("sam", 0),
                                       "ai_unchanged": src.get("ai", 0), "ai_edited": src.get("ai_edited", 0)},
        "ai_acceptance_unchanged": round(src.get("ai", 0) / ai_total, 3) if ai_total else None,
        "timing": groups,
        "speedup_per_object": speedup,
    }


def _match(preds, gts, iou_thr=0.5):
    """Greedy, score-ordered, class-aware matching; returns number of true positives."""
    from .geometry import box_iou_matrix
    if not preds or not gts:
        return 0
    ious = box_iou_matrix([p["bbox"] for p in preds], [g["bbox"] for g in gts])
    used, tp = set(), 0
    for i in sorted(range(len(preds)), key=lambda k: -preds[k]["score"]):
        best, bj = iou_thr, -1
        for j, g in enumerate(gts):
            if j not in used and g["label_id"] == preds[i]["label_id"] and ious[i, j] >= best:
                best, bj = ious[i, j], j
        if bj >= 0:
            used.add(bj)
            tp += 1
    return tp


def learning_curve(c, pid: int) -> dict:
    """How good the AI's suggestions were on each finished image, in the order the images were
    finished. Precision/recall compare the suggestions shown (score >= project threshold) of the
    AI run made before the image was finished with the final, human-verified annotations."""
    import json
    from . import db
    thr = db.get_project(c, pid)["settings"]["threshold"]
    points = []
    for n, im in enumerate(c.execute("""SELECT * FROM images WHERE project_id=? AND status='done' AND done_at IS NOT NULL
                                        ORDER BY done_at""", (pid,)).fetchall()):
        gts = [{"label_id": r["label_id"], "bbox": json.loads(r["bbox"]), "source": r["source"]}
               for r in c.execute("SELECT label_id, bbox, source FROM annotations WHERE image_id=?", (im["id"],))]
        run = c.execute("""SELECT * FROM prediction_runs WHERE image_id=? AND mode='text' AND created_at <= ?
                           ORDER BY created_at DESC LIMIT 1""", (im["id"], im["done_at"] + 1)).fetchone()
        p = {"n": n + 1, "image_id": im["id"], "name": im["original_name"], "objects": len(gts),
             "ai_used": bool(im["ai_used"]), "seconds": round(im["active_seconds"], 1),
             "sec_per_object": round(im["active_seconds"] / len(gts), 2) if gts and im["active_seconds"] else None,
             "precision": None, "recall": None, "f1": None, "learned_from": None,
             "kept": sum(g["source"] == "ai" for g in gts), "fixed": sum(g["source"] == "ai_edited" for g in gts)}
        if run:
            preds = [{"label_id": r["label_id"], "bbox": json.loads(r["bbox"]), "score": r["score"]}
                     for r in c.execute("SELECT label_id, bbox, score FROM predictions WHERE run_id=? AND score>=?",
                                        (run["id"], thr))]
            tp = _match(preds, gts)
            prec = tp / len(preds) if preds else None
            rec = tp / len(gts) if gts else None
            p.update(precision=prec, recall=rec, learned_from=run["n_exemplars"],
                     f1=(2 * prec * rec / (prec + rec)) if prec and rec else 0.0)
        points.append(p)
    return {"threshold": thr, "points": points}


def uncertainty(c, image_id: int) -> float | None:
    """Active learning score of an unfinished image: how many of its AI candidates are ambiguous
    (sum of min(s, 1-s) over the latest run). None = never predicted."""
    run = c.execute("SELECT id FROM prediction_runs WHERE image_id=? ORDER BY created_at DESC LIMIT 1",
                    (image_id,)).fetchone()
    if not run:
        return None
    return float(sum(min(r["score"], 1 - r["score"]) for r in c.execute(
        "SELECT score FROM predictions WHERE run_id=? AND score >= 0.05", (run["id"],))))
