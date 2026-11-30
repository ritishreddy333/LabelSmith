"""Loading evaluation data either from a LabelSmith project (the SQLite DB the app writes)
or from standard COCO files, plus small reporting helpers."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")


@dataclass
class EvalData:
    images: dict          # image_id -> {"id", "file_name", "width", "height", "path", ...}
    categories: dict      # category_id -> name
    gt: list              # {"image_id", "category_id", "bbox", "points", "area"?}
    dt: list = field(default_factory=list)   # + "score"
    meta: dict = field(default_factory=dict)

    def has_polygons(self) -> bool:
        return any(g.get("points") for g in self.gt)


def default_db() -> Path:
    data = Path(os.environ.get("DATA_DIR", ROOT / "data"))
    return data / "labelsmith.sqlite3"


def _connect(db_path):
    if not Path(db_path).exists():
        sys.exit(f"database not found: {db_path} (run the app first, or pass --db)")
    c = sqlite3.connect(str(db_path))
    c.row_factory = sqlite3.Row
    return c


def from_project(project_id: int, db_path=None) -> EvalData:
    """Ground truth = final annotations of images marked *done*.
    Predictions = the AI run the annotator saw before finishing the image (latest run created
    before done_at). Images that never had an AI run are kept for GT (e.g. manual baseline)."""
    db_path = db_path or default_db()
    c = _connect(db_path)
    p = c.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if not p:
        sys.exit(f"project {project_id} not found in {db_path}")
    data_dir = Path(db_path).parent
    cats = {r["id"]: r["name"] for r in c.execute("SELECT * FROM labels WHERE project_id=? ORDER BY position, id", (project_id,))}
    images, gt, dt = {}, [], []
    with_pred = set()
    for im in c.execute("SELECT * FROM images WHERE project_id=? AND status='done' ORDER BY id", (project_id,)):
        images[im["id"]] = {"id": im["id"], "file_name": im["filename"], "width": im["width"], "height": im["height"],
                            "path": str(data_dir / "images" / str(project_id) / im["filename"]),
                            "ai_used": bool(im["ai_used"]), "active_seconds": im["active_seconds"],
                            "done_at": im["done_at"], "created_at": im["created_at"]}
        for a in c.execute("SELECT * FROM annotations WHERE image_id=?", (im["id"],)):
            gt.append({"image_id": im["id"], "category_id": a["label_id"], "bbox": json.loads(a["bbox"]),
                       "points": json.loads(a["points"]) if a["points"] else None, "source": a["source"],
                       "pred_id": a["pred_id"]})
        run = c.execute("""SELECT * FROM prediction_runs WHERE image_id=? AND created_at <= ?
                           ORDER BY created_at DESC LIMIT 1""", (im["id"], (im["done_at"] or 9e18) + 1)).fetchone()
        if run and run["mode"] == "text":
            with_pred.add(im["id"])
            images[im["id"]]["inference_ms"] = run["duration_ms"]
            images[im["id"]]["n_exemplars"] = run["n_exemplars"]
            for r in c.execute("SELECT * FROM predictions WHERE run_id=?", (run["id"],)):
                dt.append({"image_id": im["id"], "category_id": r["label_id"], "bbox": json.loads(r["bbox"]),
                           "points": json.loads(r["points"]) if r["points"] else None, "score": r["score"],
                           "pred_id": r["id"]})
    settings = json.loads(p["settings"] or "{}")
    return EvalData(images, cats, gt, dt, meta={
        "source": "project", "project_id": project_id, "project_name": p["name"], "db": str(db_path),
        "threshold": settings.get("threshold", 0.25), "images_with_predictions": sorted(with_pred)})


def exclude_images(data: EvalData, ids) -> EvalData:
    """Drop images (e.g. a warm-up image) from every part of the evaluation."""
    ids = set(ids or [])
    if not ids:
        return data
    data.images = {k: v for k, v in data.images.items() if k not in ids}
    data.gt = [g for g in data.gt if g["image_id"] not in ids]
    data.dt = [d for d in data.dt if d["image_id"] not in ids]
    if "images_with_predictions" in data.meta:
        data.meta["images_with_predictions"] = [i for i in data.meta["images_with_predictions"] if i not in ids]
    data.meta["excluded_images"] = sorted(ids)
    return data


def _coco_points(seg):
    if isinstance(seg, list) and seg and isinstance(seg[0], list) and len(seg[0]) >= 6:
        poly = max(seg, key=len)  # largest part of multi-part polygons
        return [[float(poly[i]), float(poly[i + 1])] for i in range(0, len(poly) - 1, 2)]
    return None


def from_coco(gt_json, images_dir=None, pred_json=None, drop_empty_categories=True) -> EvalData:
    """COCO GT (+ optional COCO results file). Crowd annotations are skipped."""
    gt_json = Path(gt_json)
    d = json.loads(gt_json.read_text())
    images_dir = Path(images_dir) if images_dir else gt_json.parent
    images = {}
    for im in d["images"]:
        p = images_dir / im["file_name"]
        if not p.exists() and (images_dir / Path(im["file_name"]).name).exists():
            p = images_dir / Path(im["file_name"]).name
        images[im["id"]] = {"id": im["id"], "file_name": im["file_name"], "width": im.get("width"),
                            "height": im.get("height"), "path": str(p)}
    gt = []
    for a in d.get("annotations", []):
        if a.get("iscrowd"):
            continue
        gt.append({"image_id": a["image_id"], "category_id": a["category_id"], "bbox": [float(v) for v in a["bbox"]],
                   "points": _coco_points(a.get("segmentation")), "area": a.get("area")})
    used = {g["category_id"] for g in gt}
    cats = {c["id"]: c["name"] for c in d["categories"] if (c["id"] in used or not drop_empty_categories)}
    dt = []
    if pred_json:
        for r in json.loads(Path(pred_json).read_text()):
            dt.append({"image_id": r["image_id"], "category_id": r["category_id"], "bbox": r["bbox"],
                       "points": _coco_points(r.get("segmentation")), "score": r["score"]})
    return EvalData(images, cats, gt, dt, meta={"source": "coco", "gt_json": str(gt_json)})


def to_coco_results(dt) -> list:
    out = []
    for d in dt:
        r = {"image_id": d["image_id"], "category_id": d["category_id"], "bbox": [round(v, 2) for v in d["bbox"]],
             "score": round(float(d["score"]), 5)}
        if d.get("points"):
            r["segmentation"] = [[round(v, 2) for p in d["points"] for v in p]]
        out.append(r)
    return out


def fmt(v, pct=False):
    if v is None or (isinstance(v, float) and v != v):
        return "–"
    if isinstance(v, float):
        return f"{100 * v:.1f}%" if pct else f"{v:.3f}"
    return str(v)


def md_table(header, rows) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def out_dir(path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p
