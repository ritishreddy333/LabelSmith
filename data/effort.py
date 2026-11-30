"""Effort saved compared with manual labelling — two independent kinds of evidence.

A) MEASURED (project only): the editor logs active time per image (paused after 30 s idle or
   when the tab is hidden) and every interaction. Images annotated in "manual baseline mode"
   (AI disabled) are the control group; images where AI was used are the treatment group.
   We report seconds per object, actions per object and a bootstrap 95% CI of the speed-up.

B) SIMULATED (project or any COCO GT + predictions): replays the correction work an annotator
   needs to turn the AI suggestions into the ground truth, with per-action costs, and
   compares it with drawing every object from scratch. Swept over confidence thresholds.

  python -m eval.effort --project 1
  python -m eval.effort --gt annotations.json --pred results.json
  python -m eval.effort --project 1 --calibrate     # use your measured manual time as draw cost
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter, defaultdict

import matplotlib.pyplot as plt
import numpy as np

from .common import exclude_images, EvalData, default_db, fmt, from_coco, from_project, md_table, out_dir
from .metrics import box_iou, greedy_match

# Seconds per action. The two drawing costs come from the literature; the correction costs are
# assumptions (override with --costs '{"verify": 1.5}' or calibrate them from your own logs).
DEFAULT_COSTS = {
    "draw_box": 7.0,        # Papadopoulos et al., ICCV 2017 ("extreme clicking"; conservative: the
                            # traditional interface needs 25.5 s/box, Su et al. 2012)
    "draw_polygon": 79.0,   # Lin et al., ECCV 2014 (COCO: ~22 worker-hours per 1000 polygons)
    "verify": 1.0,          # look at a correct suggestion and move on
    "delete": 1.5,          # select + Delete
    "relabel": 2.0,         # select + number key
    "adjust_box": 3.5,      # drag one or two handles
    "adjust_polygon": 10.0, # move a few vertices / re-run SAM
}
SOURCES = {"draw_box": "Papadopoulos et al. 2017", "draw_polygon": "Lin et al. 2014 (COCO)"}


# ====================================================================== B) simulation
def simulate_image(gts, dts, thr, costs, accept_iou=0.8, latency_s=0.0):
    vis = [d for d in dts if d["score"] >= thr]
    ops = Counter()
    pairs, _ = greedy_match(gts, vis, 0.5, class_aware=True)
    used_g = {gi for _, gi, _ in pairs}
    used_d = {di for di, _, _ in pairs}
    t = latency_s if vis or dts else 0.0
    for di, gi, iou in pairs:
        poly = bool(gts[gi].get("points"))
        if iou >= accept_iou and (not poly or vis[di].get("points")):
            ops["verify"] += 1
            t += costs["verify"]
        else:
            ops["adjust"] += 1
            t += costs["verify"] + costs["adjust_polygon" if poly else "adjust_box"]
    # wrong class but right place -> relabel (and maybe adjust)
    rest_d = [di for di in range(len(vis)) if di not in used_d]
    rest_g = [gi for gi in range(len(gts)) if gi not in used_g]
    if rest_d and rest_g:
        ious = box_iou([vis[i]["bbox"] for i in rest_d], [gts[j]["bbox"] for j in rest_g])
        for a in np.argsort([-vis[i]["score"] for i in rest_d], kind="mergesort"):
            j = int(np.argmax(ious[a])) if len(rest_g) else -1
            if j >= 0 and ious[a, j] >= 0.5:
                gi = rest_g[j]
                poly = bool(gts[gi].get("points"))
                ops["relabel"] += 1
                t += costs["relabel"] + (0 if ious[a, j] >= accept_iou else costs["adjust_polygon" if poly else "adjust_box"])
                used_g.add(gi)
                used_d.add(rest_d[a])
                ious[:, j] = -1
    ops["delete"] = len(vis) - len(used_d)
    t += ops["delete"] * costs["delete"]
    for gi in range(len(gts)):
        if gi not in used_g:
            poly = bool(gts[gi].get("points"))
            ops["draw_polygon" if poly else "draw_box"] += 1
            t += costs["draw_polygon" if poly else "draw_box"]
    manual = sum(costs["draw_polygon" if g.get("points") else "draw_box"] for g in gts)
    return t, manual, ops


def simulate(data: EvalData, dt, thr, costs, accept_iou=0.8, latency_s=0.0, image_ids=None):
    G, D = defaultdict(list), defaultdict(list)
    ids = set(image_ids if image_ids is not None else data.images)
    for g in data.gt:
        if g["image_id"] in ids:
            G[g["image_id"]].append(g)
    for d in dt:
        if d["image_id"] in ids:
            D[d["image_id"]].append(d)
    tot_ai = tot_man = 0.0
    ops = Counter()
    for iid in ids:
        a, m, o = simulate_image(G.get(iid, []), D.get(iid, []), thr, costs, accept_iou, latency_s)
        tot_ai += a
        tot_man += m
        ops.update(o)
    return {"threshold": thr, "ai_seconds": tot_ai, "manual_seconds": tot_man,
            "saved_fraction": 1 - tot_ai / tot_man if tot_man else float("nan"),
            "speedup": tot_man / tot_ai if tot_ai else float("nan"), "operations": dict(ops),
            "n_objects": sum(len(v) for v in G.values()), "n_images": len(ids)}


def sweep(data, dt, costs, accept_iou=0.8, latency_s=0.0, image_ids=None):
    return [simulate(data, dt, t, costs, accept_iou, latency_s, image_ids) for t in np.round(np.arange(0.05, 0.91, 0.05), 2)]


def plot_sweep(rows, path, project_thr=None):
    t = [r["threshold"] for r in rows]
    fig, ax = plt.subplots(figsize=(6.4, 4))
    ax.plot(t, [r["ai_seconds"] / max(r["n_objects"], 1) for r in rows], label="AI-assisted (simulated)", lw=2, color="#d98c00")
    ax.axhline(rows[0]["manual_seconds"] / max(rows[0]["n_objects"], 1), label="manual (from scratch)", color="#555", ls="--")
    if project_thr is not None:
        ax.axvline(project_thr, color="#2a7", lw=1, ls=":", label=f"project threshold {project_thr:.2f}")
    ax.set_xlabel("confidence threshold for showing suggestions")
    ax.set_ylabel("seconds per object")
    ax.set_title("Annotation cost vs. threshold")
    ax.grid(alpha=.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


# ====================================================================== A) measured
def measured(project_id, db_path=None, n_boot=2000, seed=0, exclude=()):
    c = sqlite3.connect(str(db_path or default_db()))
    c.row_factory = sqlite3.Row
    rows = []
    for im in c.execute("SELECT * FROM images WHERE project_id=? AND status='done' ORDER BY done_at", (project_id,)):
        if im["id"] in set(exclude):
            continue
        n_obj = c.execute("SELECT COUNT(*) FROM annotations WHERE image_id=?", (im["id"],)).fetchone()[0]
        ev = Counter(r["type"] for r in c.execute("SELECT type FROM events WHERE image_id=?", (im["id"],)))
        actions = sum(v for k, v in ev.items() if k in ("create", "edit_geometry", "delete", "relabel", "sam_click",
                                                          "box_to_polygon", "undo", "redo"))
        srcs = Counter(r["source"] for r in c.execute("SELECT source FROM annotations WHERE image_id=?", (im["id"],)))
        rows.append({"image_id": im["id"], "group": "ai" if im["ai_used"] else "manual", "seconds": im["active_seconds"],
                     "objects": n_obj, "actions": actions, "sources": dict(srcs), "events": dict(ev)})
    groups = {}
    for gname in ("manual", "ai"):
        g = [r for r in rows if r["group"] == gname and r["seconds"] > 0]
        if not g:
            continue
        secs = np.array([r["seconds"] for r in g])
        objs = np.array([r["objects"] for r in g])
        acts = np.array([r["actions"] for r in g])
        groups[gname] = {"images": len(g), "objects": int(objs.sum()), "seconds": float(secs.sum()),
                         "sec_per_image": float(secs.mean()), "sec_per_object": float(secs.sum() / max(objs.sum(), 1)),
                         "median_sec_per_image": float(np.median(secs)),
                         "actions_per_object": float(acts.sum() / max(objs.sum(), 1)),
                         "_secs": secs, "_objs": objs}
    # consecutive runs of the same mode in working order (alternating blocks design)
    blocks = []
    for r in rows:
        if r["seconds"] <= 0:
            continue
        if not blocks or blocks[-1]["group"] != r["group"]:
            blocks.append({"group": r["group"], "image_ids": [], "seconds": 0.0, "objects": 0})
        b = blocks[-1]
        b["image_ids"].append(r["image_id"])
        b["seconds"] += r["seconds"]
        b["objects"] += r["objects"]
    for b in blocks:
        b["sec_per_object"] = b["seconds"] / max(b["objects"], 1)
    res = {"groups": {k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")} for k, v in groups.items()},
           "blocks": blocks, "per_image": rows}
    if "manual" in groups and "ai" in groups:
        m, a = groups["manual"], groups["ai"]
        rng = np.random.default_rng(seed)

        def ratio(ms, mo, as_, ao):
            return (ms.sum() / max(mo.sum(), 1)) / max(as_.sum() / max(ao.sum(), 1), 1e-9)
        boots = []
        for _ in range(n_boot):
            i = rng.integers(0, len(m["_secs"]), len(m["_secs"]))
            j = rng.integers(0, len(a["_secs"]), len(a["_secs"]))
            boots.append(ratio(m["_secs"][i], m["_objs"][i], a["_secs"][j], a["_objs"][j]))
        r = ratio(m["_secs"], m["_objs"], a["_secs"], a["_objs"])
        res["speedup_per_object"] = float(r)
        res["speedup_ci95"] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
        res["time_saved_fraction"] = float(1 - 1 / r)
    return res


# ====================================================================== CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=int)
    ap.add_argument("--db")
    ap.add_argument("--gt")
    ap.add_argument("--pred")
    ap.add_argument("--threshold", type=float)
    ap.add_argument("--accept-iou", type=float, default=0.8, help="IoU above which a suggestion needs no adjustment")
    ap.add_argument("--costs", help="JSON dict overriding action costs (seconds)")
    ap.add_argument("--latency", type=float, help="seconds the annotator waits for the model per image "
                                                  "(default: measured inference time of the project, else 0)")
    ap.add_argument("--calibrate", action="store_true", help="set manual draw cost from measured manual-baseline time")
    ap.add_argument("--exclude", type=int, nargs="*", default=[], help="image ids to leave out (e.g. a warm-up image)")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    costs = dict(DEFAULT_COSTS)
    if a.costs:
        costs.update(json.loads(a.costs))

    md = []
    result = {}
    if a.project:
        data = exclude_images(from_project(a.project, a.db), a.exclude)
        out = out_dir(a.out or f"eval/out/project_{a.project}")
        meas = measured(a.project, a.db, exclude=a.exclude)
        result["measured"] = meas
        md += [f"# Effort saved — {data.meta['project_name']}", "", "## A) Measured in the app", ""]
        if a.exclude:
            md += [f"Excluded image ids (e.g. warm-up): {', '.join(map(str, a.exclude))}.", ""]
        rows = [[g, v["images"], v["objects"], f"{v['sec_per_image']:.1f}", f"{v['sec_per_object']:.2f}",
                 f"{v['actions_per_object']:.2f}"] for g, v in meas["groups"].items()]
        if rows:
            md += [md_table(["group", "images", "objects", "s / image", "s / object", "actions / object"], rows), ""]
        if meas["blocks"]:
            md += ["Per block, in working order (the learning effect of the annotator and of the AI shows here):", "",
                   md_table(["block", "mode", "images", "objects", "s / object"],
                            [[i + 1, b["group"], len(b["image_ids"]), b["objects"], f"{b['sec_per_object']:.2f}"]
                             for i, b in enumerate(meas["blocks"])]), ""]
            pairs = [(meas["blocks"][i], meas["blocks"][i + 1]) for i in range(len(meas["blocks"]) - 1)
                     if meas["blocks"][i]["group"] == "manual" and meas["blocks"][i + 1]["group"] == "ai"]
            if pairs:
                md += ["Speed-up of each AI block over the manual block just before it: " +
                       ", ".join(f"blocks {meas['blocks'].index(m) + 1}→{meas['blocks'].index(a_) + 1}: "
                                 f"{m['sec_per_object'] / a_['sec_per_object']:.2f}×" for m, a_ in pairs) + ".", ""]
        if "speedup_per_object" in meas:
            lo, hi = meas["speedup_ci95"]
            md += [f"**Speed-up per object: {meas['speedup_per_object']:.2f}×** (bootstrap 95% CI {lo:.2f}–{hi:.2f}); "
                   f"time saved: **{100 * meas['time_saved_fraction']:.0f}%**.", ""]
        else:
            md += ["_Need done images in both groups: label some images with *Manual baseline mode* on "
                   "(project settings) and some with AI. Use comparable images for both groups._", ""]
        if a.calibrate and "manual" in meas["groups"]:
            spo = meas["groups"]["manual"]["sec_per_object"]
            key = "draw_polygon" if data.has_polygons() else "draw_box"
            costs[key] = spo
            SOURCES[key] = "calibrated from this project's manual-baseline images"
        lat = a.latency
        if lat is None:
            ms = [im.get("inference_ms") for im in data.images.values() if im.get("inference_ms")]
            lat = float(np.mean(ms)) / 1000 if ms else 0.0
        ids = data.meta.get("images_with_predictions")
    elif a.gt:
        data = from_coco(a.gt, None, a.pred)
        out = out_dir(a.out or "eval/out/coco")
        md += ["# Effort saved (simulated)", ""]
        lat = a.latency or 0.0
        ids = None
    else:
        ap.error("give --project or --gt")

    thr = a.threshold if a.threshold is not None else data.meta.get("threshold", 0.25)
    if data.dt and (ids is None or ids):
        rows = sweep(data, data.dt, costs, a.accept_iou, lat, ids)
        at = simulate(data, data.dt, thr, costs, a.accept_iou, lat, ids)
        best = min(rows, key=lambda r: r["ai_seconds"])
        result["simulated"] = {"at_threshold": at, "best": best, "sweep": rows, "costs": costs,
                               "accept_iou": a.accept_iou, "latency_s": lat}
        plot_sweep(rows, out / "effort_vs_threshold.png", thr)
        md += ["## B) Simulated correction cost", "",
               f"Images: {at['n_images']}, objects: {at['n_objects']}. A suggestion with IoU ≥ {a.accept_iou} to the final "
               f"object counts as correct as-is; model waiting time {lat:.2f} s/image is included.", "",
               md_table(["", "threshold", "AI-assisted (s)", "manual (s)", "time saved", "speed-up"], [
                   ["at project threshold", f"{at['threshold']:.2f}", f"{at['ai_seconds']:.0f}", f"{at['manual_seconds']:.0f}",
                    fmt(at["saved_fraction"], True), f"{at['speedup']:.2f}×"],
                   ["best threshold", f"{best['threshold']:.2f}", f"{best['ai_seconds']:.0f}", f"{best['manual_seconds']:.0f}",
                    fmt(best["saved_fraction"], True), f"{best['speedup']:.2f}×"]]), "",
               "Operations at the project threshold: " + ", ".join(f"{k} {v}" for k, v in sorted(at["operations"].items())), "",
               "Action costs (s): " + ", ".join(f"{k} = {v:g}" + (f" ({SOURCES[k]})" if k in SOURCES else " (assumed)")
                                                for k, v in costs.items()), "",
               "Sensitivity: with the traditional drawing cost of 25.5 s/box (Su et al. 2012, as reported by "
               "Papadopoulos et al. 2017) instead of 7 s, savings are " + fmt(simulate(data, data.dt, thr, {**costs, "draw_box": 25.5},
                                                          a.accept_iou, lat, ids)["saved_fraction"], True) + ".", "",
               "![](effort_vs_threshold.png)", ""]
    else:
        md += ["_No AI predictions available for simulation._"]
    (out / "effort.json").write_text(json.dumps(result, indent=2, default=float))
    (out / "effort.md").write_text("\n".join(md))
    print("\n".join(md))
    print(f"\nwritten: {out}/effort.md")


if __name__ == "__main__":
    main()
