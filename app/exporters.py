"""Dataset export in standard formats. Every export is a zip that contains the images.

  coco      images/ + annotations/instances.json   (boxes + polygon segmentations)
  yolo      images/ + labels/*.txt + data.yaml     (detection: class cx cy w h, normalised)
  yolo-seg  images/ + labels/*.txt + data.yaml     (segmentation: class x1 y1 x2 y2 ..., normalised)
  voc       JPEGImages/ + Annotations/*.xml + ImageSets/Main/default.txt + labelmap.txt
"""
from __future__ import annotations

import datetime as dt
import json
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from . import db, storage
from .geometry import polygon_area

FORMATS = ("coco", "yolo", "yolo-seg", "voc")


def _collect(c, pid, only_done: bool):
    labels = db.get_labels(c, pid)
    q = "SELECT * FROM images WHERE project_id=?" + (" AND status='done'" if only_done else "") + " ORDER BY id"
    images = [db.image_dict(r) for r in c.execute(q, (pid,))]
    anns = {im["id"]: db.get_annotations(c, im["id"]) for im in images}
    return labels, images, anns


def coco_dict(project, labels, images, anns) -> dict:
    cat_id = {l["id"]: i + 1 for i, l in enumerate(labels)}
    out = {
        "info": {"description": project["name"], "version": "1.0",
                 "date_created": dt.datetime.now(dt.timezone.utc).isoformat(),
                 "contributor": "LabelSmith"},
        "licenses": [],
        "categories": [{"id": cat_id[l["id"]], "name": l["name"], "supercategory": "none"} for l in labels],
        "images": [], "annotations": [],
    }
    aid = 1
    for im in images:
        out["images"].append({"id": im["id"], "file_name": im["filename"],
                              "width": im["width"], "height": im["height"]})
        for a in anns[im["id"]]:
            if a["label_id"] not in cat_id:
                continue
            x, y, w, h = a["bbox"]
            rec = {"id": aid, "image_id": im["id"], "category_id": cat_id[a["label_id"]],
                   "bbox": [round(v, 2) for v in (x, y, w, h)], "iscrowd": 0}
            if a["kind"] == "polygon" and a["points"]:
                rec["segmentation"] = [[round(v, 2) for p in a["points"] for v in p]]
                rec["area"] = round(polygon_area(a["points"]), 2)
            else:
                rec["segmentation"] = []
                rec["area"] = round(w * h, 2)
            out["annotations"].append(rec)
            aid += 1
    return out


def _yolo_lines(im, anns, cls_idx, seg: bool):
    W, H = im["width"], im["height"]
    lines = []
    for a in anns:
        if a["label_id"] not in cls_idx:
            continue
        k = cls_idx[a["label_id"]]
        x, y, w, h = a["bbox"]
        if seg:
            pts = a["points"] if (a["kind"] == "polygon" and a["points"]) else \
                [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]
            coords = " ".join(f"{min(max(px / W, 0), 1):.6f} {min(max(py / H, 0), 1):.6f}" for px, py in pts)
            lines.append(f"{k} {coords}")
        else:
            cx, cy = (x + w / 2) / W, (y + h / 2) / H
            lines.append(f"{k} {cx:.6f} {cy:.6f} {w / W:.6f} {h / H:.6f}")
    return lines


def _voc_xml(im, anns, names, folder="JPEGImages") -> str:
    objs = []
    for a in anns:
        if a["label_id"] not in names:
            continue
        x, y, w, h = a["bbox"]
        # VOC uses 1-based, inclusive pixel coordinates
        xmin, ymin = max(1, int(round(x)) + 1), max(1, int(round(y)) + 1)
        xmax, ymax = min(im["width"], int(round(x + w))), min(im["height"], int(round(y + h)))
        objs.append(f"""  <object>
    <name>{escape(names[a['label_id']])}</name>
    <pose>Unspecified</pose>
    <truncated>0</truncated>
    <difficult>0</difficult>
    <bndbox><xmin>{xmin}</xmin><ymin>{ymin}</ymin><xmax>{xmax}</xmax><ymax>{ymax}</ymax></bndbox>
  </object>""")
    return f"""<annotation>
  <folder>{folder}</folder>
  <filename>{escape(im['filename'])}</filename>
  <source><database>LabelSmith</database></source>
  <size><width>{im['width']}</width><height>{im['height']}</height><depth>3</depth></size>
  <segmented>0</segmented>
{chr(10).join(objs)}
</annotation>
"""


def build_export(c, pid: int, fmt: str, only_done: bool = False) -> Path:
    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r}; choose one of {FORMATS}")
    project = db.get_project(c, pid)
    labels, images, anns = _collect(c, pid, only_done)
    tmp = Path(tempfile.mkstemp(suffix=".zip", prefix=f"export_{pid}_")[1])
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        img_dir = "JPEGImages" if fmt == "voc" else "images"
        for im in images:
            src = storage.image_path(pid, im["filename"])
            if src.exists():
                z.write(src, f"{img_dir}/{im['filename']}", compress_type=zipfile.ZIP_STORED)
        if fmt == "coco":
            z.writestr("annotations/instances.json", json.dumps(coco_dict(project, labels, images, anns), indent=1))
        elif fmt in ("yolo", "yolo-seg"):
            cls_idx = {l["id"]: i for i, l in enumerate(labels)}
            for im in images:
                z.writestr(f"labels/{Path(im['filename']).stem}.txt",
                           "\n".join(_yolo_lines(im, anns[im["id"]], cls_idx, fmt == "yolo-seg")) + "\n")
            names = "\n".join(f"  {i}: {json.dumps(l['name'])}" for i, l in enumerate(labels))
            z.writestr("data.yaml", f"# exported by LabelSmith ({fmt})\npath: .\ntrain: images\nval: images\n"
                                    f"nc: {len(labels)}\nnames:\n{names}\n")
        elif fmt == "voc":
            names = {l["id"]: l["name"] for l in labels}
            for im in images:
                z.writestr(f"Annotations/{Path(im['filename']).stem}.xml", _voc_xml(im, anns[im["id"]], names))
            z.writestr("ImageSets/Main/default.txt", "\n".join(Path(im["filename"]).stem for im in images) + "\n")
            z.writestr("labelmap.txt", "\n".join(l["name"] for l in labels) + "\n")
        z.writestr("README.txt", f"Project: {project['name']}\nFormat: {fmt}\nImages: {len(images)}\n"
                                 f"Annotations: {sum(len(v) for v in anns.values())}\n"
                                 f"Only reviewed (done) images: {only_done}\n")
    return tmp
