"""HTTP API + static web app (Starlette / ASGI). Start with:  uvicorn app.server:app"""
from __future__ import annotations

import json
import logging
import random
import shutil
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import config, db, exporters, stats, storage, worker
from .ai import exemplars as ex
from .ai.service import AINotReady, get_service
from .geometry import polygon_bbox

log = logging.getLogger("labelsmith")
STATIC = Path(__file__).resolve().parent / "static"
PALETTE = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#42d4f4", "#f032e6", "#bfef45",
           "#fabed4", "#469990", "#dcbeff", "#9a6324", "#fffac8", "#800000", "#aaffc3", "#808000"]


# ====================================================================== helpers
def err(status, msg):
    raise HTTPException(status_code=status, detail=msg)


async def body(request: Request) -> dict:
    try:
        raw = await request.body()
        return json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        err(400, "invalid JSON")


def pint(request, name) -> int:
    try:
        return int(request.path_params[name])
    except (KeyError, ValueError):
        err(400, f"bad {name}")


def load_image_row(c, iid):
    im = db.get_image(c, iid)
    if not im:
        err(404, "image not found")
    return im


def image_file(im) -> Path:
    return storage.image_path(im["project_id"], im["filename"])


def log_event(c, pid, iid, typ, payload=None):
    c.execute("INSERT INTO events (project_id, image_id, ts, type, payload) VALUES (?,?,?,?,?)",
              (pid, iid, db.now() * 1000, typ, json.dumps(payload or {})))


def project_summary(c, p):
    counts = {r["status"]: r["n"] for r in c.execute(
        "SELECT status, COUNT(*) n FROM images WHERE project_id=? GROUP BY status", (p["id"],))}
    p["image_counts"] = counts
    p["n_images"] = sum(counts.values())
    cover = c.execute("SELECT id FROM images WHERE project_id=? ORDER BY id LIMIT 1", (p["id"],)).fetchone()
    p["cover_image_id"] = cover["id"] if cover else None
    return p


# ====================================================================== system
async def health(request):
    return JSONResponse({"ok": True})


async def ai_status(request):
    return JSONResponse(get_service().status())


# ====================================================================== projects
async def list_projects(request):
    with db.tx() as c:
        ps = [project_summary(c, db.project_dict(r)) for r in c.execute("SELECT * FROM projects ORDER BY id DESC")]
    return JSONResponse(ps)


async def create_project(request):
    b = await body(request)
    name = (b.get("name") or "").strip()
    if not name:
        err(400, "name is required")
    settings = dict(config.DEFAULT_SETTINGS)
    settings.update(b.get("settings") or {})
    with db.tx() as c:
        cur = c.execute("INSERT INTO projects (name, description, settings, created_at) VALUES (?,?,?,?)",
                        (name, b.get("description", ""), json.dumps(settings), db.now()))
        pid = cur.lastrowid
        for i, l in enumerate(b.get("labels") or []):
            _insert_label(c, pid, l, i)
        p = project_summary(c, db.get_project(c, pid))
        p["labels"] = db.get_labels(c, pid)
    return JSONResponse(p, status_code=201)


async def get_project(request):
    pid = pint(request, "pid")
    with db.tx() as c:
        p = db.get_project(c, pid)
        if not p:
            err(404, "project not found")
        p = project_summary(c, p)
        p["labels"] = db.get_labels(c, pid)
        counts = {r["label_id"]: r["n"] for r in c.execute(
            """SELECT a.label_id, COUNT(*) n FROM annotations a JOIN images i ON i.id=a.image_id
               WHERE i.project_id=? GROUP BY a.label_id""", (pid,))}
        ex_counts = ex.label_counts(c, pid)
        tr = ex.text_recall(c, pid)
        for l in p["labels"]:
            l["n_annotations"] = counts.get(l["id"], 0)
            l["n_exemplars"] = ex_counts.get(l["id"], 0)
            h, n = tr.get(l["id"], (0, 0))
            l["text_recall"] = round(h / n, 3) if n else None
            l["ai_mode"] = (None if not n else "text" if (n >= config.ADAPTIVE_MIN_OBJECTS and h / n >= config.ADAPTIVE_TEXT_RECALL)
                            else "few-shot")
    return JSONResponse(p)


async def update_project(request):
    pid = pint(request, "pid")
    b = await body(request)
    with db.tx() as c:
        p = db.get_project(c, pid)
        if not p:
            err(404, "project not found")
        was_baseline = bool(p["settings"].get("manual_baseline"))  # read before the settings dict is updated
        if "name" in b and b["name"].strip():
            c.execute("UPDATE projects SET name=? WHERE id=?", (b["name"].strip(), pid))
        if "description" in b:
            c.execute("UPDATE projects SET description=? WHERE id=?", (b["description"], pid))
        if "settings" in b:
            s = p["settings"]
            for k, v in (b["settings"] or {}).items():
                if k in config.DEFAULT_SETTINGS:
                    s[k] = type(config.DEFAULT_SETTINGS[k])(v)
            c.execute("UPDATE projects SET settings=? WHERE id=?", (json.dumps(s), pid))
        out = db.get_project(c, pid)
        relearn = was_baseline and not out["settings"].get("manual_baseline")
        done_ids = [r["id"] for r in c.execute("SELECT id FROM images WHERE project_id=? AND status='done'", (pid,))]
    svc = get_service()
    if relearn and svc.state == "ready":  # AI switched back on: learn from images labelled meanwhile
        for i in done_ids:
            worker.submit(lambda job, i=i: ex.refresh_image(svc, i), track=False)
    return JSONResponse(out)


async def delete_project(request):
    pid = pint(request, "pid")
    with db.tx() as c:
        ids = [r["id"] for r in c.execute("SELECT id FROM images WHERE project_id=?", (pid,))]
        c.execute("DELETE FROM projects WHERE id=?", (pid,))
        c.execute("DELETE FROM events WHERE project_id=?", (pid,))
    shutil.rmtree(config.IMAGES_DIR / str(pid), ignore_errors=True)
    for i in ids:
        storage.thumb_path(i).unlink(missing_ok=True)
    return JSONResponse({"deleted": pid})


# ====================================================================== labels (user-defined, per project)
def _insert_label(c, pid, l, position=None):
    name = (l.get("name") or "").strip()
    if not name:
        err(400, "label name is required")
    if c.execute("SELECT 1 FROM labels WHERE project_id=? AND name=?", (pid, name)).fetchone():
        err(409, f"label '{name}' already exists")
    if position is None:
        position = c.execute("SELECT COALESCE(MAX(position)+1, 0) FROM labels WHERE project_id=?", (pid,)).fetchone()[0]
    used = {r["color"] for r in c.execute("SELECT color FROM labels WHERE project_id=?", (pid,))}
    color = l.get("color") or next((col for col in PALETTE if col not in used),
                                   "#%06x" % random.randint(0x404040, 0xffffff))
    cur = c.execute("INSERT INTO labels (project_id, name, color, prompt, position) VALUES (?,?,?,?,?)",
                    (pid, name, color, (l.get("prompt") or "").strip(), position))
    return cur.lastrowid


async def create_label(request):
    pid = pint(request, "pid")
    b = await body(request)
    with db.tx() as c:
        if not db.get_project(c, pid):
            err(404, "project not found")
        lid = _insert_label(c, pid, b)
        out = dict(c.execute("SELECT * FROM labels WHERE id=?", (lid,)).fetchone())
    return JSONResponse(out, status_code=201)


async def update_label(request):
    lid = pint(request, "lid")
    b = await body(request)
    with db.tx() as c:
        row = c.execute("SELECT * FROM labels WHERE id=?", (lid,)).fetchone()
        if not row:
            err(404, "label not found")
        if "name" in b:
            name = b["name"].strip()
            if not name:
                err(400, "label name is required")
            dup = c.execute("SELECT 1 FROM labels WHERE project_id=? AND name=? AND id!=?",
                            (row["project_id"], name, lid)).fetchone()
            if dup:
                err(409, f"label '{name}' already exists")
            c.execute("UPDATE labels SET name=? WHERE id=?", (name, lid))
        for k in ("color", "prompt", "position"):
            if k in b:
                c.execute(f"UPDATE labels SET {k}=? WHERE id=?", (b[k], lid))
        out = dict(c.execute("SELECT * FROM labels WHERE id=?", (lid,)).fetchone())
    return JSONResponse(out)


async def delete_label(request):
    lid = pint(request, "lid")
    with db.tx() as c:
        c.execute("DELETE FROM labels WHERE id=?", (lid,))
        c.execute("DELETE FROM predictions WHERE label_id=?", (lid,))
        c.execute("DELETE FROM fewshot_samples WHERE label_id=?", (lid,))
        c.execute("DELETE FROM text_hits WHERE label_id=?", (lid,))
    return JSONResponse({"deleted": lid})


# ====================================================================== images
async def list_images(request):
    pid = pint(request, "pid")
    status = request.query_params.get("status")
    q = """SELECT i.*, (SELECT COUNT(*) FROM annotations a WHERE a.image_id=i.id) AS n_annotations
           FROM images i WHERE project_id=?"""
    args = [pid]
    if status:
        q += " AND status=?"
        args.append(status)
    with db.tx() as c:
        rows = [db.image_dict(r) for r in c.execute(q + " ORDER BY id", args)]
    return JSONResponse(rows)


async def upload_images(request):
    pid = pint(request, "pid")
    with db.tx() as c:
        if not db.get_project(c, pid):
            err(404, "project not found")
    form = await request.form()
    files = [f for k, f in form.multi_items() if hasattr(f, "filename") and f.filename]
    created, errors = [], []
    pdir = config.IMAGES_DIR / str(pid)
    for f in files:
        data = await f.read()
        if Path(f.filename).suffix.lower() not in config.ALLOWED_EXT:
            errors.append({"file": f.filename, "error": "unsupported file type"})
            continue
        try:
            info = await run_in_threadpool(storage.ingest, data, f.filename, pdir)
        except Exception as e:
            errors.append({"file": f.filename, "error": f"cannot read image ({type(e).__name__})"})
            continue
        with db.tx() as c:
            cur = c.execute("""INSERT INTO images (project_id, filename, original_name, width, height, created_at)
                               VALUES (?,?,?,?,?,?)""",
                            (pid, info["filename"], f.filename, info["width"], info["height"], db.now()))
            iid = cur.lastrowid
            created.append(db.get_image(c, iid))
        try:
            await run_in_threadpool(storage.make_thumb, pdir / info["filename"], iid)
        except Exception:
            pass
    await form.close()
    return JSONResponse({"created": created, "errors": errors}, status_code=201 if created else 400)


async def get_image(request):
    iid = pint(request, "iid")
    with db.tx() as c:
        im = load_image_row(c, iid)
        im["annotations"] = db.get_annotations(c, iid)
        run = db.latest_run(c, iid)
        im["prediction_run"] = run
        im["predictions"] = db.get_predictions(c, run["id"]) if run else []
        ids = [r["id"] for r in c.execute("SELECT id FROM images WHERE project_id=? ORDER BY id", (im["project_id"],))]
        pos = ids.index(iid)
        im["prev_id"] = ids[pos - 1] if pos > 0 else None
        im["next_id"] = ids[pos + 1] if pos + 1 < len(ids) else None
        im["index"], im["total"] = pos, len(ids)
    return JSONResponse(im)


async def image_file_ep(request):
    iid = pint(request, "iid")
    with db.tx() as c:
        im = load_image_row(c, iid)
    p = image_file(im)
    if not p.exists():
        err(404, "file missing")
    return FileResponse(p, headers={"Cache-Control": "max-age=86400"})


async def image_thumb(request):
    iid = pint(request, "iid")
    t = storage.thumb_path(iid)
    if not t.exists():
        with db.tx() as c:
            im = load_image_row(c, iid)
        try:
            await run_in_threadpool(storage.make_thumb, image_file(im), iid)
        except Exception:
            err(404, "no thumbnail")
    return FileResponse(t, headers={"Cache-Control": "max-age=86400"})


async def delete_image(request):
    iid = pint(request, "iid")
    with db.tx() as c:
        im = load_image_row(c, iid)
        c.execute("DELETE FROM images WHERE id=?", (iid,))
    image_file(im).unlink(missing_ok=True)
    storage.thumb_path(iid).unlink(missing_ok=True)
    return JSONResponse({"deleted": iid})


def _validate_annotations(c, pid, anns, W, H):
    valid_labels = {l["id"] for l in db.get_labels(c, pid)}
    out = []
    for a in anns:
        if a.get("label_id") not in valid_labels:
            err(400, f"unknown label_id {a.get('label_id')}")
        kind = a.get("kind")
        if kind == "polygon":
            pts = a.get("points") or []
            if len(pts) < 3:
                err(400, "polygon needs >= 3 points")
            pts = [[min(max(float(x), 0), W), min(max(float(y), 0), H)] for x, y in pts]
            a["points"], a["bbox"] = pts, polygon_bbox(pts)
        elif kind == "box":
            x, y, w, h = [float(v) for v in a.get("bbox")]
            a["bbox"], a["points"] = [x, y, w, h], None
        else:
            err(400, f"unknown kind {kind}")
        a["id"] = str(a.get("id") or uuid.uuid4())
        out.append(a)
    return out


async def save_annotations(request):
    """The editor autosaves the complete annotation list of an image."""
    iid = pint(request, "iid")
    b = await body(request)
    status = b.get("status")
    with db.tx() as c:
        im = load_image_row(c, iid)
        anns = _validate_annotations(c, im["project_id"], b.get("annotations") or [], im["width"], im["height"])
        if status == "done":  # whatever is visible when the user confirms the image is accepted
            for a in anns:
                a["reviewed"] = True
        db.replace_annotations(c, iid, anns)
        meta = im["meta"]
        if "rejected_pred_ids" in b:
            meta["rejected_pred_ids"] = sorted(set(int(x) for x in b["rejected_pred_ids"]))
        if status:
            new_status = status
        elif im["status"] in ("new", "predicted", "in_progress") and anns:
            # only untouched AI suggestions -> still "predicted"; anything reviewed -> in progress
            new_status = "in_progress" if any(a.get("reviewed", True) for a in anns) else "predicted"
        else:
            new_status = im["status"]
        if new_status not in ("new", "predicted", "in_progress", "done"):
            err(400, "bad status")
        done_at = db.now() if new_status == "done" else (im["done_at"] if im["status"] == "done" else None)
        c.execute("UPDATE images SET status=?, meta=?, done_at=? WHERE id=?",
                  (new_status, json.dumps(meta), done_at, iid))
        if status == "done":
            log_event(c, im["project_id"], iid, "mark_done", {"n": len(anns)})
        pid = im["project_id"]
        settings = db.get_project(c, pid)["settings"]
    # learn from the verified annotations (few-shot exemplars), off the request path
    svc = get_service()
    if new_status == "done" and svc.state == "ready" and not settings.get("manual_baseline"):
        worker.submit(lambda job, i=iid: ex.refresh_image(svc, i), track=False)
    return JSONResponse({"ok": True, "status": new_status, "n": len(anns)})


async def update_image(request):
    iid = pint(request, "iid")
    b = await body(request)
    with db.tx() as c:
        load_image_row(c, iid)
        if "status" in b:
            if b["status"] not in ("new", "predicted", "in_progress", "done"):
                err(400, "bad status")
            c.execute("UPDATE images SET status=? WHERE id=?", (b["status"], iid))
        out = db.get_image(c, iid)
    return JSONResponse(out)


# ====================================================================== AI endpoints
def _ai_guard(fn):
    async def wrapped(request):
        try:
            return await fn(request)
        except AINotReady as e:
            return JSONResponse({"error": str(e), "ai": get_service().status()}, status_code=503)
        except ValueError as e:  # e.g. "objects" mode with a detector that has no objectness head
            return JSONResponse({"error": str(e)}, status_code=400)
    return wrapped


def _do_predict(iid: int, opts: dict) -> dict:
    svc = get_service()
    with db.tx() as c:
        im = load_image_row(c, iid)
        pid = im["project_id"]
        project = db.get_project(c, pid)
        s = project["settings"]
        if s.get("manual_baseline"):
            err(409, "AI is disabled in this project (manual baseline mode)")
        labels = db.get_labels(c, pid)
        if opts.get("label_ids"):
            labels = [l for l in labels if l["id"] in set(opts["label_ids"])]
        if not labels:
            err(400, "create at least one label first")
        mode = opts.get("mode", "text")
        use_ex = opts.get("use_exemplars", s["use_exemplars"]) and mode == "text"
        probe = ex.load_probe(c, pid, svc.detector.name, exclude_image_id=iid) if (use_ex and svc.detector) else None
    path = image_file(im)
    img = storage.load_rgb(path)
    res = svc.predict(ex.image_key(path), img, labels, mode=mode, fewshot=probe,
                      target_label_id=opts.get("target_label_id"),
                      polygons=bool(opts.get("polygons", s["ai_polygons"])),
                      polygon_threshold=float(opts.get("threshold", s["threshold"])))
    run_id = uuid.uuid4().hex
    with db.tx() as c:
        c.execute("INSERT INTO prediction_runs (id, image_id, model, mode, n_exemplars, duration_ms, created_at) "
                  "VALUES (?,?,?,?,?,?,?)", (run_id, iid, svc.detector.name, mode, res["n_exemplars"],
                                            res["duration_ms"], db.now()))
        for p in res["predictions"]:
            cur = c.execute("""INSERT INTO predictions (run_id, image_id, label_id, bbox, points, score,
                               text_score, exemplar_score) VALUES (?,?,?,?,?,?,?,?)""",
                            (run_id, iid, p["label_id"], json.dumps(p["bbox"]),
                             json.dumps(p["points"]) if p["points"] else None, p["score"],
                             p["text_score"], p["exemplar_score"]))
            p["id"] = cur.lastrowid
            p["run_id"] = run_id
        c.execute("UPDATE images SET ai_used=1 WHERE id=?", (iid,))
        log_event(c, pid, iid, "ai_predict", {"run_id": run_id, "mode": mode, "n": len(res["predictions"]),
                                              "n_exemplars": res["n_exemplars"], "ms": res["duration_ms"]})
    return {"run_id": run_id, **res}


@_ai_guard
async def predict(request):
    iid = pint(request, "iid")
    opts = await body(request)
    return JSONResponse(await run_in_threadpool(_do_predict, iid, opts))


def _seg_context(iid):
    with db.tx() as c:
        im = load_image_row(c, iid)
        if db.get_project(c, im["project_id"])["settings"].get("manual_baseline"):
            err(409, "AI is disabled in this project (manual baseline mode)")
        c.execute("UPDATE images SET ai_used=1 WHERE id=?", (iid,))
    path = image_file(im)
    return im, ex.image_key(path), storage.load_rgb(path)


@_ai_guard
async def segment(request):
    iid = pint(request, "iid")
    b = await body(request)

    def work():
        _, key, img = _seg_context(iid)
        return get_service().segment(key, img, b.get("points"), b.get("labels"), b.get("box"))
    res = await run_in_threadpool(work)
    if res is None:
        return JSONResponse({"error": "no object found at that location"}, status_code=422)
    return JSONResponse(res)


@_ai_guard
async def to_polygon(request):
    iid = pint(request, "iid")
    b = await body(request)

    def work():
        _, key, img = _seg_context(iid)
        return get_service().boxes_to_polygons(key, img, b.get("bboxes") or [])
    return JSONResponse({"polygons": await run_in_threadpool(work)})


def _batch_job(job, pid, only_new):
    with db.tx() as c:
        q = "SELECT id FROM images WHERE project_id=?" + (" AND status='new'" if only_new else " AND status!='done'")
        ids = [r["id"] for r in c.execute(q + " ORDER BY id", (pid,))]
        thr = db.get_project(c, pid)["settings"]["threshold"]
    job["total"] = len(ids)
    job["failed"] = 0
    for iid in ids:
        try:
            res = _do_predict(iid, {})
        except Exception as e:  # one unreadable image must not stop the batch
            log.warning("batch predict failed for image %s: %s", iid, e)
            job["failed"] += 1
            job["done"] += 1
            continue
        with db.tx() as c:
            im = db.get_image(c, iid)
            if im and im["status"] in ("new", "predicted"):
                anns = [{"id": str(uuid.uuid4()), "label_id": p["label_id"], "kind": "polygon" if p["points"] else "box",
                         "bbox": p["bbox"], "points": p["points"], "source": "ai", "score": p["score"],
                         "pred_id": p["id"], "reviewed": False}
                        for p in res["predictions"] if p["score"] >= thr]
                for a in anns:
                    if a["points"]:
                        a["bbox"] = polygon_bbox(a["points"])
                db.replace_annotations(c, iid, anns)
                c.execute("UPDATE images SET status='predicted', meta='{}' WHERE id=?", (iid,))
        job["done"] += 1


@_ai_guard
async def predict_all(request):
    pid = pint(request, "pid")
    b = await body(request)
    get_service()._require()
    with db.tx() as c:
        p = db.get_project(c, pid)
        if not p:
            err(404, "project not found")
        if p["settings"].get("manual_baseline"):
            err(409, "AI is disabled in this project (manual baseline mode)")
    jid = worker.submit(_batch_job, pid, bool(b.get("only_new", True)), kind="predict_all")
    return JSONResponse(worker.JOBS[jid], status_code=202)


async def get_job(request):
    job = worker.JOBS.get(request.path_params["jid"])
    if not job:
        err(404, "job not found")
    return JSONResponse(job)


# ====================================================================== events, stats, export
async def post_events(request):
    """Interaction log from the editor (used for the effort-saved analysis)."""
    b = await body(request)
    evs = b.get("events") or []
    with db.tx() as c:
        for e in evs:
            iid = e.get("image_id")
            pid = e.get("project_id")
            c.execute("INSERT INTO events (project_id, image_id, ts, type, payload) VALUES (?,?,?,?,?)",
                      (pid, iid, float(e.get("ts") or db.now() * 1000), str(e.get("type"))[:40],
                       json.dumps(e.get("payload") or {})))
            if e.get("type") == "time" and iid:
                secs = float((e.get("payload") or {}).get("seconds", 0))
                if 0 < secs <= 120:
                    c.execute("UPDATE images SET active_seconds = active_seconds + ? WHERE id=?", (secs, iid))
    return JSONResponse({"stored": len(evs)})


async def project_stats(request):
    pid = pint(request, "pid")
    with db.tx() as c:
        if not db.get_project(c, pid):
            err(404, "project not found")
        return JSONResponse(stats.project_stats(c, pid))


async def learning(request):
    pid = pint(request, "pid")
    with db.tx() as c:
        if not db.get_project(c, pid):
            err(404, "project not found")
        return JSONResponse(stats.learning_curve(c, pid))


async def next_image(request):
    """Which image to open after the current one. Sequential by default; with smart order
    (active learning) the unfinished image whose AI suggestions are most ambiguous."""
    pid = pint(request, "pid")
    cur = int(request.query_params.get("current", 0))
    with db.tx() as c:
        p = db.get_project(c, pid)
        if not p:
            err(404, "project not found")
        todo = [r["id"] for r in c.execute(
            "SELECT id FROM images WHERE project_id=? AND status!='done' AND id!=? ORDER BY id", (pid, cur))]
        if not todo:
            return JSONResponse({"id": None, "reason": "all images are done"})
        if p["settings"].get("smart_order"):
            scored = [(stats.uncertainty(c, i), i) for i in todo]
            known = [(u, i) for u, i in scored if u is not None]
            if known:
                u, i = max(known, key=lambda t: (t[0], -t[1]))  # ties -> earlier image
                return JSONResponse({"id": i, "reason": f"most uncertain image (ambiguity {u:.2f})"})
        later = [i for i in todo if i > cur]
        return JSONResponse({"id": (later or todo)[0], "reason": "next in order"})


async def export(request):
    pid = pint(request, "pid")
    fmt = request.query_params.get("format", "coco")
    only_done = request.query_params.get("only_done", "0") in ("1", "true", "yes")
    if fmt not in exporters.FORMATS:
        err(400, f"format must be one of {exporters.FORMATS}")

    def work():
        with db.tx() as c:
            p = db.get_project(c, pid)
            if not p:
                err(404, "project not found")
            return p, exporters.build_export(c, pid, fmt, only_done)
    p, path = await run_in_threadpool(work)
    name = f"{storage.safe_name(p['name'])}_{fmt}.zip"
    return FileResponse(path, media_type="application/zip", filename=name,
                        background=BackgroundTask(lambda: path.unlink(missing_ok=True)))


# ====================================================================== app
async def index(request):
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


async def http_error(request, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


@asynccontextmanager
async def lifespan(app):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    db.init_db()
    worker.start()
    get_service().start()
    yield


routes = [
    Route("/", index),
    Route("/api/health", health),
    Route("/api/ai/status", ai_status),
    Route("/api/projects", list_projects, methods=["GET"]),
    Route("/api/projects", create_project, methods=["POST"]),
    Route("/api/projects/{pid:int}", get_project, methods=["GET"]),
    Route("/api/projects/{pid:int}", update_project, methods=["PATCH"]),
    Route("/api/projects/{pid:int}", delete_project, methods=["DELETE"]),
    Route("/api/projects/{pid:int}/labels", create_label, methods=["POST"]),
    Route("/api/labels/{lid:int}", update_label, methods=["PATCH"]),
    Route("/api/labels/{lid:int}", delete_label, methods=["DELETE"]),
    Route("/api/projects/{pid:int}/images", list_images, methods=["GET"]),
    Route("/api/projects/{pid:int}/images", upload_images, methods=["POST"]),
    Route("/api/projects/{pid:int}/predict-all", predict_all, methods=["POST"]),
    Route("/api/projects/{pid:int}/stats", project_stats, methods=["GET"]),
    Route("/api/projects/{pid:int}/export", export, methods=["GET"]),
    Route("/api/projects/{pid:int}/learning", learning, methods=["GET"]),
    Route("/api/projects/{pid:int}/next", next_image, methods=["GET"]),
    Route("/api/images/{iid:int}", get_image, methods=["GET"]),
    Route("/api/images/{iid:int}", update_image, methods=["PATCH"]),
    Route("/api/images/{iid:int}", delete_image, methods=["DELETE"]),
    Route("/api/images/{iid:int}/file", image_file_ep),
    Route("/api/images/{iid:int}/thumb", image_thumb),
    Route("/api/images/{iid:int}/annotations", save_annotations, methods=["PUT"]),
    Route("/api/images/{iid:int}/predict", predict, methods=["POST"]),
    Route("/api/images/{iid:int}/segment", segment, methods=["POST"]),
    Route("/api/images/{iid:int}/to-polygon", to_polygon, methods=["POST"]),
    Route("/api/jobs/{jid}", get_job),
    Route("/api/events", post_events, methods=["POST"]),
    Mount("/static", StaticFiles(directory=str(STATIC)), name="static"),
]

app = Starlette(routes=routes, lifespan=lifespan, exception_handlers={HTTPException: http_error})
