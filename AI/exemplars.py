"""Learning from corrections (few-shot), storage side.

When an image is marked done, training samples for the few-shot classifier are extracted
from its verified annotations (positives) and from the rest of the image (background) and
stored. Predictions on other images of the project train a small classifier on these
samples (fewshot.py), so a label the text model can't understand (a part number, a cell
type, a form field) starts being detected after a few corrected images. The image being
predicted is always excluded from its own training data.
"""
from __future__ import annotations

from collections import OrderedDict

import numpy as np

from .. import db, storage
from . import fewshot


def image_key(path) -> str:
    try:
        return f"{path}:{path.stat().st_mtime_ns}"
    except FileNotFoundError:
        return str(path)


def refresh_image(service, image_id: int, db_path=None) -> int:
    """(Re)compute the training samples of one corrected image. Returns #objects used."""
    with db.tx(db_path) as c:
        im = db.get_image(c, image_id)
        if not im:
            return 0
        anns = [a for a in db.get_annotations(c, image_id) if a["reviewed"]]
        labels = db.get_labels(c, im["project_id"])
        thr = db.get_project(c, im["project_id"])["settings"]["threshold"]
    path = storage.image_path(im["project_id"], im["filename"])
    img = storage.load_rgb(path)
    X, y, obj, iou, kind = service.training_samples(image_key(path), img, [a["bbox"] for a in anns],
                                                    [a["label_id"] for a in anns])
    hits = service.text_hits(image_key(path), img, [a["bbox"] for a in anns], [a["label_id"] for a in anns],
                             labels, thr)
    model = service.detector.name
    with db.tx(db_path) as c:
        c.execute("DELETE FROM text_hits WHERE image_id=?", (image_id,))
        c.executemany("INSERT INTO text_hits (project_id, image_id, label_id, hit, model, created_at) VALUES (?,?,?,?,?,?)",
                      [(im["project_id"], image_id, lid, int(h), model, db.now()) for lid, h in hits])
        c.execute("DELETE FROM fewshot_samples WHERE image_id=?", (image_id,))
        t = db.now()
        c.executemany("""INSERT INTO fewshot_samples (project_id, image_id, label_id, annotation_id, model,
                         embedding, created_at, iou, kind) VALUES (?,?,?,?,?,?,?,?,?)""",
                      [(im["project_id"], image_id, int(lab), anns[o]["id"] if (o >= 0 and kind[i] == fewshot.POS) else None,
                        model, X[i].tobytes(), t, float(iou[i]), int(kind[i]))
                       for i, (lab, o) in enumerate(zip(y, obj))])
    return len(set(obj[kind == fewshot.POS].tolist()))


_probe_cache: OrderedDict = OrderedDict()


def load_probe(c, project_id: int, model: str, exclude_image_id: int | None = None, max_images: int = 60):
    """Train (or fetch from cache) the few-shot classifier from the project's corrected images,
    excluding `exclude_image_id`. Returns None if nothing has been corrected yet."""
    ex = exclude_image_id if exclude_image_id is not None else -1
    imgs = [r["image_id"] for r in c.execute(
        """SELECT image_id, MAX(id) m FROM fewshot_samples WHERE project_id=? AND model=? AND image_id != ?
           GROUP BY image_id ORDER BY m DESC LIMIT ?""", (project_id, model, ex, max_images))]
    if not imgs:
        return None
    sig = c.execute(f"""SELECT COUNT(*), MAX(id) FROM fewshot_samples WHERE project_id=? AND model=?
                        AND image_id IN ({','.join('?' * len(imgs))})""", (project_id, model, *imgs)).fetchone()
    th = c.execute("SELECT COUNT(*), MAX(id) FROM text_hits WHERE project_id=? AND model=?", (project_id, model)).fetchone()
    key = (project_id, model, ex, tuple(sorted(imgs)), tuple(sig), tuple(th))
    if key in _probe_cache:
        _probe_cache.move_to_end(key)
        return _probe_cache[key]
    rows = c.execute(f"""SELECT label_id, annotation_id, embedding, iou, kind FROM fewshot_samples
                         WHERE project_id=? AND model=? AND image_id IN ({','.join('?' * len(imgs))})""",
                     (project_id, model, *imgs)).fetchall()
    labels = {r["id"] for r in c.execute("SELECT id FROM labels WHERE project_id=?", (project_id,))}
    rows = [r for r in rows if r["label_id"] in (fewshot.BACKGROUND, -1) or r["label_id"] in labels]
    if not rows:
        return None
    X = np.stack([np.frombuffer(r["embedding"], dtype=np.float16) for r in rows])
    y = np.array([r["label_id"] for r in rows])
    # rows stored before v4 have no kind / iou: positives and plain background
    kind = np.array([r["kind"] if r["kind"] is not None else (fewshot.NEG if r["label_id"] == fewshot.BACKGROUND
                                                               else fewshot.POS) for r in rows], dtype=np.int8)
    iou = np.array([r["iou"] if r["iou"] is not None else np.nan for r in rows], dtype=np.float32)
    n_obj = len({r["annotation_id"] for r in rows if r["annotation_id"]})
    hits = [(r["label_id"], bool(r["hit"])) for r in c.execute(
        f"""SELECT label_id, hit FROM text_hits WHERE project_id=? AND model=?
            AND image_id IN ({','.join('?' * len(imgs))})""", (project_id, model, *imgs))]
    from .. import config
    probe = fewshot.train([(X, y, n_obj, iou, kind)], text_hits=[hits],
                          loose=config.FEWSHOT_LOOSE, quality=config.FEWSHOT_QUALITY,
                          quality_mode=config.FEWSHOT_QUALITY_MODE)
    _probe_cache[key] = probe
    while len(_probe_cache) > 8:
        _probe_cache.popitem(last=False)
    return probe


def text_recall(c, project_id: int) -> dict:
    """{label_id: (hits, n)}: how often the label's text prompt alone found its corrected objects."""
    return {r["label_id"]: (r["h"], r["n"]) for r in c.execute(
        "SELECT label_id, SUM(hit) h, COUNT(*) n FROM text_hits WHERE project_id=? GROUP BY label_id", (project_id,))}


def label_counts(c, project_id: int) -> dict:
    """{label_id: number of corrected objects the classifier learns from}"""
    return {r["label_id"]: r["n"] for r in c.execute(
        """SELECT label_id, COUNT(DISTINCT annotation_id) n FROM fewshot_samples
           WHERE project_id=? AND label_id != 0 GROUP BY label_id""", (project_id,))}
