"""Model-quality evaluation: COCO mAP (box, and mask/polygon if available), IoU and the
precision/recall the annotator actually experiences at the project's confidence threshold.

  # predictions the annotators saw vs. their corrected result (no model needed)
  python -m eval.evaluate --project 1

  # re-run the current model on every done image and compare zero-shot text vs text + few-shot
  # classifier (trained on all OTHER done images) vs few-shot only. Needs the models -> in Docker:
  docker compose exec app python -m eval.evaluate --project 1 --ablation

  # any COCO ground truth + COCO results file
  python -m eval.evaluate --gt annotations.json --pred results.json
"""
from __future__ import annotations

import argparse
import json

import matplotlib.pyplot as plt
import numpy as np

from .common import exclude_images, EvalData, fmt, from_coco, from_project, md_table, out_dir, to_coco_results
from .metrics import REC_THRS, coco_evaluate, operating_point


def evaluate(data: EvalData, dt=None, threshold=0.25, image_ids=None) -> dict:
    dt = data.dt if dt is None else dt
    ids = set(image_ids) if image_ids is not None else set(data.images)
    gt = [dict(g) for g in data.gt if g["image_id"] in ids and g["category_id"] in data.categories]
    dt = [dict(d) for d in dt if d["image_id"] in ids and d["category_id"] in data.categories]
    res = {"bbox": coco_evaluate([dict(g) for g in gt], [dict(d) for d in dt], "bbox", cat_names=data.categories),
           "operating_point": operating_point(gt, dt, threshold), "n_images": len(ids)}
    if any(g.get("points") for g in gt) and any(d.get("points") for d in dt):
        res["segm"] = coco_evaluate([dict(g) for g in gt], [dict(d) for d in dt], "segm", cat_names=data.categories)
    return res


def plot_pr(res, path, title):
    curves = res["bbox"]["_pr_curve_iou50"]
    fig, ax = plt.subplots(figsize=(6, 4.5))
    for name, prec in sorted(curves.items(), key=lambda kv: -np.mean(np.clip(kv[1], 0, 1)))[:12]:
        p = np.asarray(prec)
        if (p < 0).all():
            continue
        ax.plot(REC_THRS, np.clip(p, 0, 1), label=f"{name} (AP50 {np.mean(np.clip(p, 0, 1)):.2f})", lw=1.6)
    ax.set_xlabel("recall")
    ax.set_ylabel("precision")
    ax.set_title(title)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.grid(alpha=.3)
    ax.legend(fontsize=7, loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def summary_rows(name, r):
    b, op = r["bbox"], r["operating_point"]
    row = [name, r["n_images"], b["n_gt"], fmt(b["AP"]), fmt(b["AP50"]), fmt(b["AP75"]),
           fmt(r["segm"]["AP"]) if "segm" in r else "–", fmt(op["precision"]), fmt(op["recall"]),
           fmt(op["F1"]), fmt(op["mean_IoU_of_TP"]), fmt(op["mean_best_IoU_per_GT"])]
    return row


HEADER = ["setting", "images", "GT objects", "mAP@[.5:.95]", "AP50", "AP75", "mask mAP",
          "precision@thr", "recall@thr", "F1@thr", "mean IoU (TP)", "mean best IoU / GT"]


def per_class_table(r):
    rows = [[k, v["n_gt"], fmt(v["AP"]), fmt(v["AP50"]), fmt(v["AR"])]
            for k, v in sorted(r["bbox"]["per_class"].items(), key=lambda kv: -kv[1]["n_gt"])]
    return md_table(["class", "GT", "AP", "AP50", "AR@100"], rows)


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, float) and o != o:
        return None
    return o


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=int)
    ap.add_argument("--db")
    ap.add_argument("--gt")
    ap.add_argument("--pred")
    ap.add_argument("--images")
    ap.add_argument("--threshold", type=float, help="operating threshold (default: project setting or 0.25)")
    ap.add_argument("--ablation", action="store_true", help="re-run the model: text, v3, each v4 change, v4 adaptive, max(text, few-shot), few-shot only")
    ap.add_argument("--exclude", type=int, nargs="*", default=[], help="image ids to leave out (e.g. a warm-up image)")
    ap.add_argument("--out")
    a = ap.parse_args(argv)

    if a.project:
        data = exclude_images(from_project(a.project, a.db), a.exclude)
        out = out_dir(a.out or f"eval/out/project_{a.project}")
    elif a.gt:
        data = from_coco(a.gt, a.images, a.pred)
        out = out_dir(a.out or "eval/out/coco")
    else:
        ap.error("give --project or --gt")
    thr = a.threshold if a.threshold is not None else data.meta.get("threshold", 0.25)
    if not data.images:
        raise SystemExit("no evaluable images (mark images as done in the app first)")

    md = [f"# Model quality — {data.meta.get('project_name', data.meta.get('gt_json'))}", "",
          f"Operating threshold for precision/recall: **{thr:.2f}**. mAP follows the COCO protocol "
          f"(101-point interpolated, IoU 0.50:0.05:0.95, max 100 detections), own implementation in `eval/metrics.py`.", ""]
    results, rows = {}, []

    if data.dt:
        ids = data.meta.get("images_with_predictions") or sorted({d["image_id"] for d in data.dt})
        r = evaluate(data, threshold=thr, image_ids=ids)
        results["as_seen_by_annotators"] = r
        rows.append(summary_rows("AI output shown to annotators vs. final labels", r))
        plot_pr(r, out / "pr_curve.png", "AI suggestions vs. corrected labels (IoU 0.5)")
        md += ["> Ground truth here is the human-corrected result of the same AI suggestions, so these numbers are "
               "optimistic (anchoring). Use `--ablation` on images labelled in manual-baseline mode for an unbiased estimate.", ""]

    if a.ablation:
        from . import predict as P
        svc = P.get_service()
        ids = sorted(data.images)
        labels = P.labels_for(data)
        print(f"building few-shot training samples from {len(ids)} images …")
        samples = P.build_samples(svc, data, ids, labels, thr)
        print("predicting (leave-one-image-out) …")
        preds, timing = P.run(svc, data, ids, P.ABLATION, labels, samples=samples)
        unbiased = [i for i in ids if not data.images[i].get("ai_used")]
        for v, dt in preds.items():
            if not dt:
                continue
            r = evaluate(data, dt=dt, threshold=thr, image_ids=ids)
            results[f"rerun_{v}"] = r
            rows.append(summary_rows(f"re-run: {v}", r))
            (out / f"predictions_{v}.json").write_text(json.dumps(to_coco_results(dt)))
            if unbiased and len(unbiased) < len(ids):
                ru = evaluate(data, dt=dt, threshold=thr, image_ids=unbiased)
                results[f"rerun_{v}_manual_gt_only"] = ru
                rows.append(summary_rows(f"re-run: {v} (only manually labelled images)", ru))
        # effort: what each variant would cost the annotator (simulation, literature costs)
        from .effort import DEFAULT_COSTS, simulate
        lat = float(np.mean([ms for v, ms in timing if v == "text"])) / 1000 if timing else 0.0
        eff_rows = []
        for v, dt in preds.items():
            if not dt:
                continue
            row = [v]
            for sub in ([unbiased] if unbiased and len(unbiased) < len(ids) else []) + [ids]:
                e = simulate(data, dt, thr, DEFAULT_COSTS, latency_s=lat, image_ids=sub)
                row += [f"{100 * e['saved_fraction']:.1f}%"]
            eff_rows.append(row)
        eff_head = ["variant"] + (["time saved (manually labelled images)"] if unbiased and len(unbiased) < len(ids) else []) + ["time saved (all images)"]
        md += ["## Ablation: simulated annotation time saved", "", md_table(eff_head, eff_rows), ""]
        print(md_table(eff_head, eff_rows))
        if timing:
            first = [ms for v, ms in timing if v == "text"]
            md += [f"Mean model latency per image (incl. ViT encoding): **{np.mean(first):.0f} ms** on `{svc.device}`.", ""]
        best = max((k for k in results if k.startswith("rerun_") and "manual" not in k),
                   key=lambda k: results[k]["bbox"]["AP50"], default=None)
        if best:
            plot_pr(results[best], out / "pr_curve_rerun.png", f"{best} (IoU 0.5)")

    md += ["## Summary", "", md_table(HEADER, rows), ""]
    for k, r in results.items():
        md += [f"## Per class — {k}", "", per_class_table(r), ""]
    md += ["Definitions: *mean IoU (TP)* = average IoU of suggestions matched to a ground-truth object (IoU ≥ 0.5, "
           "same class) at the operating threshold — localisation quality. *mean best IoU / GT* = for every ground-truth "
           "object the best IoU of any same-class suggestion (0 if none) — coverage and localisation together."]
    (out / "metrics.json").write_text(json.dumps(clean(results), indent=2))
    (out / "report.md").write_text("\n".join(md))
    print(md_table(HEADER, rows) if rows else "no predictions to evaluate")
    print(f"\nwritten: {out}/report.md, metrics.json")


if __name__ == "__main__":
    main()
