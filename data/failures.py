"""Where does the AI go wrong? Error taxonomy (in the spirit of Hoiem et al. 2012 / TIDE),
confusion matrix, error rate by object size, and a gallery of the worst images.

Every suggestion shown at the operating threshold is assigned exactly one outcome:
  correct      same class, IoU >= 0.5 with an unmatched ground-truth object
  localization same class, 0.1 <= IoU < 0.5        (box/polygon in the right place but sloppy)
  class        other class, IoU >= 0.5             (right object, wrong label)
  duplicate    same class, IoU >= 0.5 but that object was already matched
  background   IoU < 0.1 with every object          (hallucination / unlabeled object)
  other        anything else (wrong class AND poor localisation)
Every ground-truth object that no suggestion matched is a miss, split into
  low_score    the model did find it (same class, IoU >= 0.5) but below the threshold
  confused     found only with another class
  never_found  no candidate at all

  python -m eval.failures --project 1
  python -m eval.failures --gt annotations.json --pred results.json --images path/to/images
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .common import exclude_images, EvalData, from_coco, from_project, md_table, out_dir
from .metrics import box_iou, greedy_match

COLORS = {"correct": (60, 200, 120), "localization": (245, 165, 36), "class": (180, 90, 240), "duplicate": (90, 169, 239),
          "background": (239, 70, 70), "other": (200, 200, 200), "miss": (255, 255, 255)}


def size_bucket(b):
    a = b[2] * b[3]
    return "small" if a < 32 ** 2 else "medium" if a < 96 ** 2 else "large"


def analyse(data: EvalData, dt, thr, image_ids=None):
    G, D = defaultdict(list), defaultdict(list)
    ids = set(image_ids if image_ids is not None else data.images)
    for g in data.gt:
        if g["image_id"] in ids and g["category_id"] in data.categories:
            G[g["image_id"]].append(g)
    for d in dt:
        if d["image_id"] in ids and d["category_id"] in data.categories:
            D[d["image_id"]].append(d)
    per_image, fp_counts, miss_counts = {}, Counter(), Counter()
    by_size = defaultdict(lambda: [0, 0])  # size -> [missed, total]
    by_class = defaultdict(Counter)
    confusion = Counter()
    for iid in ids:
        gts, alld = G.get(iid, []), D.get(iid, [])
        vis = [d for d in alld if d["score"] >= thr]
        pairs, ious = greedy_match(gts, vis, 0.5)
        matched_g = {gi for _, gi, _ in pairs}
        matched_d = {di: gi for di, gi, _ in pairs}
        outcomes = []
        for di, d in enumerate(vis):
            if di in matched_d:
                o = "correct"
                confusion[(data.categories[gts[matched_d[di]]["category_id"]], data.categories[d["category_id"]])] += 1
            else:
                same = [gi for gi, g in enumerate(gts) if g["category_id"] == d["category_id"]]
                other = [gi for gi, g in enumerate(gts) if g["category_id"] != d["category_id"]]
                ms = max((ious[di, gi] for gi in same), default=0.0)
                mo = max((ious[di, gi] for gi in other), default=0.0)
                if ms >= 0.5:
                    o = "duplicate"
                elif mo >= 0.5:
                    o = "class"
                    gi = max(other, key=lambda j: ious[di, j])
                    confusion[(data.categories[gts[gi]["category_id"]], data.categories[d["category_id"]])] += 1
                elif ms >= 0.1:
                    o = "localization"
                elif max(ms, mo) < 0.1:
                    o = "background"
                    confusion[("(background)", data.categories[d["category_id"]])] += 1
                else:
                    o = "other"
                fp_counts[o] += 1
                by_class[data.categories[d["category_id"]]][o] += 1
            outcomes.append((d, o))
        misses = []
        all_ious = box_iou([d["bbox"] for d in alld], [g["bbox"] for g in gts]) if alld and gts else np.zeros((len(alld), len(gts)))
        for gi, g in enumerate(gts):
            sb = size_bucket(g["bbox"])
            by_size[sb][1] += 1
            if gi in matched_g:
                continue
            by_size[sb][0] += 1
            same = [k for k, d in enumerate(alld) if d["category_id"] == g["category_id"] and all_ious[k, gi] >= 0.5]
            anyc = [k for k, d in enumerate(alld) if all_ious[k, gi] >= 0.5]
            why = "low_score" if same else "confused" if anyc else "never_found"
            miss_counts[why] += 1
            by_class[data.categories[g["category_id"]]]["missed"] += 1
            confusion[(data.categories[g["category_id"]], "(missed)")] += 1
            misses.append((g, why))
        n_err = sum(1 for _, o in outcomes if o != "correct") + len(misses)
        per_image[iid] = {"outcomes": outcomes, "misses": misses, "n_errors": n_err, "n_gt": len(gts),
                          "error_rate": n_err / max(len(gts) + len(vis), 1)}
    return {"per_image": per_image, "fp": fp_counts, "misses": miss_counts, "by_size": by_size,
            "by_class": by_class, "confusion": confusion}


def _font(size=14):
    for f in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render(data, iid, info, path, max_side=1100):
    im = Image.open(data.images[iid]["path"]).convert("RGB")
    s = min(1.0, max_side / max(im.size))
    if s < 1:
        im = im.resize((int(im.width * s), int(im.height * s)))
    dr = ImageDraw.Draw(im, "RGBA")
    f = _font(max(12, int(13 * max(1.0, im.width / 900))))

    def shape(o):
        if o.get("points"):
            return [(x * s, y * s) for x, y in o["points"]]
        x, y, w, h = [v * s for v in o["bbox"]]
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]

    for g, why in info["misses"]:  # missed GT: thick white outline + reason
        pts = shape(g)
        dr.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=4)
        dr.line(pts + [pts[0]], fill=(0, 0, 0, 255), width=1)
        dr.text((pts[0][0] + 3, pts[0][1] + 2), f"MISSED {data.categories[g['category_id']]} ({why})", fill=(255, 255, 255), font=f,
                stroke_width=2, stroke_fill=(0, 0, 0))
    for d, o in info["outcomes"]:
        c = COLORS[o]
        pts = shape(d)
        dr.polygon(pts, outline=c + (255,), fill=c + (40,), width=3 if o != "correct" else 2)
        if o != "correct":
            dr.text((pts[0][0] + 3, max(0, pts[0][1] - 16)), f"{o}: {data.categories[d['category_id']]} {d['score']:.2f}",
                    fill=c, font=f, stroke_width=2, stroke_fill=(0, 0, 0))
    im.save(path, quality=88)


def plot_breakdown(res, path):
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    fp = res["fp"]
    keys = ["localization", "class", "duplicate", "background", "other"]
    axes[0].bar(keys, [fp.get(k, 0) for k in keys], color=[np.array(COLORS[k]) / 255 for k in keys])
    axes[0].set_title("wrong suggestions by type")
    axes[0].tick_params(axis="x", rotation=30)
    mk = ["low_score", "confused", "never_found"]
    axes[1].bar(mk, [res["misses"].get(k, 0) for k in mk], color="#888")
    axes[1].set_title("missed objects by reason")
    sizes = ["small", "medium", "large"]
    rates = [res["by_size"][k][0] / res["by_size"][k][1] if res["by_size"][k][1] else 0 for k in sizes]
    axes[2].bar([f"{k}\n(n={res['by_size'][k][1]})" for k in sizes], rates, color="#d98c00")
    axes[2].set_ylim(0, 1)
    axes[2].set_title("miss rate by object size")
    for ax in axes:
        ax.grid(axis="y", alpha=.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def plot_confusion(res, cats, path):
    names = list(cats.values())
    rows = names + ["(background)"]
    cols = names + ["(missed)"]
    M = np.zeros((len(rows), len(cols)))
    for (g, p), n in res["confusion"].items():
        if g in rows and p in cols:
            M[rows.index(g), cols.index(p)] += n
    if len(names) > 30:
        return False
    fig, ax = plt.subplots(figsize=(1.2 + 0.55 * len(cols), 1.0 + 0.5 * len(rows)))
    ax.imshow(M, cmap="Oranges")
    ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(rows)), rows, fontsize=8)
    ax.set_xlabel("AI suggestion")
    ax.set_ylabel("ground truth")
    for i in range(len(rows)):
        for j in range(len(cols)):
            if M[i, j]:
                ax.text(j, i, int(M[i, j]), ha="center", va="center", fontsize=7)
    ax.set_title("confusion at operating threshold")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return True


def report(data: EvalData, dt, thr, out: Path, top=24, image_ids=None, title=""):
    res = analyse(data, dt, thr, image_ids)
    gal = out_dir(out / "failures")
    worst = sorted(res["per_image"].items(), key=lambda kv: (-kv[1]["n_errors"], -kv[1]["error_rate"]))[:top]
    for iid, info in worst:
        if info["n_errors"] and Path(data.images[iid]["path"]).exists():
            render(data, iid, info, gal / f"img_{iid}.jpg")
    plot_breakdown(res, out / "failure_breakdown.png")
    has_conf = plot_confusion(res, data.categories, out / "confusion.png")
    total_vis = sum(len(v["outcomes"]) for v in res["per_image"].values())
    n_gt = sum(v["n_gt"] for v in res["per_image"].values())
    md = [f"# Failure analysis {title}", "", f"Operating threshold {thr:.2f}: {total_vis} suggestions shown, {n_gt} ground-truth objects.", "",
          "## Wrong suggestions", "", md_table(["type", "count", "share of shown"],
                                               [[k, v, f"{100 * v / max(total_vis, 1):.1f}%"] for k, v in res["fp"].most_common()]), "",
          "## Missed objects", "", md_table(["reason", "count", "share of GT"],
                                            [[k, v, f"{100 * v / max(n_gt, 1):.1f}%"] for k, v in res["misses"].most_common()]), "",
          "## Miss rate by object size (COCO buckets)", "",
          md_table(["size", "objects", "missed", "miss rate"],
                   [[k, res["by_size"][k][1], res["by_size"][k][0],
                     f"{100 * res['by_size'][k][0] / res['by_size'][k][1]:.0f}%" if res["by_size"][k][1] else "–"]
                    for k in ("small", "medium", "large")]), "",
          "## Errors per class", "",
          md_table(["class", "missed", "localization", "class confusion", "duplicate", "background"],
                   [[c, v.get("missed", 0), v.get("localization", 0), v.get("class", 0), v.get("duplicate", 0), v.get("background", 0)]
                    for c, v in sorted(res["by_class"].items(), key=lambda kv: -sum(kv[1].values()))]), "",
          "![](failure_breakdown.png)", ""]
    if has_conf:
        md += ["![](confusion.png)", ""]
    md += ["## Worst images", "", "Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, "
           "red = background (nothing there), white outline = missed object.", ""]
    for iid, info in worst:
        if info["n_errors"] and (gal / f"img_{iid}.jpg").exists():
            kinds = Counter(o for _, o in info["outcomes"] if o != "correct") + Counter(w for _, w in info["misses"])
            md += [f"**{data.images[iid]['file_name']}** — {info['n_errors']} errors ({', '.join(f'{k} {v}' for k, v in kinds.items())})", "",
                   f"![](failures/img_{iid}.jpg)", ""]
    (out / "failures.md").write_text("\n".join(md))
    summary = {"threshold": thr, "fp": dict(res["fp"]), "misses": dict(res["misses"]),
               "by_size": {k: {"missed": v[0], "total": v[1]} for k, v in res["by_size"].items()},
               "by_class": {k: dict(v) for k, v in res["by_class"].items()}}
    (out / "failures.json").write_text(json.dumps(summary, indent=2))
    return summary, md


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=int)
    ap.add_argument("--db")
    ap.add_argument("--gt")
    ap.add_argument("--pred")
    ap.add_argument("--images")
    ap.add_argument("--threshold", type=float)
    ap.add_argument("--top", type=int, default=24, help="number of worst images in the gallery")
    ap.add_argument("--exclude", type=int, nargs="*", default=[], help="image ids to leave out (e.g. a warm-up image)")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if a.project:
        data = exclude_images(from_project(a.project, a.db), a.exclude)
        out = out_dir(a.out or f"eval/out/project_{a.project}")
        ids = data.meta["images_with_predictions"]
    elif a.gt:
        if not a.pred:
            ap.error("--pred is required with --gt")
        data = from_coco(a.gt, a.images, a.pred)
        out = out_dir(a.out or "eval/out/coco")
        ids = None
    else:
        ap.error("give --project or --gt")
    thr = a.threshold if a.threshold is not None else data.meta.get("threshold", 0.25)
    _, md = report(data, data.dt, thr, out, a.top, ids, title=f"— {data.meta.get('project_name', '')}")
    print("\n".join(md[:40]))
    print(f"\nwritten: {out}/failures.md (+ gallery in {out}/failures/)")


if __name__ == "__main__":
    main()
