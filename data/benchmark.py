"""Generalisation benchmark on any labelled dataset in COCO format (any domain), using the
platform's own AI code. Measures zero-shot (text prompts only) and k-shot (k labelled images
used to train the few-shot classifier, like the app does after the user corrected k images).

  docker compose exec app python -m eval.benchmark --coco /data/bench/cells/_annotations.coco.json \
        --name cells --shots 0 1 5 --limit 100
  docker compose exec app python -m eval.benchmark --collect        # table over all benchmarks run

Protocol: images are shuffled with a fixed seed; the first max(shots) images form the support
pool (only used to train the few-shot classifier, never evaluated); the remaining images (up to
--limit) are the query set, identical for every setting so that the numbers are comparable.
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import numpy as np

from .common import fmt, from_coco, md_table, out_dir, to_coco_results
from .effort import DEFAULT_COSTS, simulate, sweep
from .evaluate import HEADER, evaluate, plot_pr, summary_rows
from .failures import report as failure_report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--coco", help="COCO annotation json")
    ap.add_argument("--images", help="image folder (default: folder of the json)")
    ap.add_argument("--name", help="short dataset name for the output folder")
    ap.add_argument("--domain", default="", help="free text, e.g. 'microscopy', shown in the summary")
    ap.add_argument("--shots", type=int, nargs="+", default=[0, 5])
    ap.add_argument("--ablation-shots", type=int, default=5,
                    help="k at which every variant is run (other k: v3 and v4 adaptive only, for the learning curve)")
    ap.add_argument("--limit", type=int, default=100, help="max query images")
    ap.add_argument("--prompts", help='JSON {"class name": "text prompt"} for classes with cryptic names')
    ap.add_argument("--threshold", type=float, default=0.25)
    ap.add_argument("--polygons", action="store_true", help="also produce SAM polygons (slower)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--collect", action="store_true", help="summarise all eval/out/bench_* results")
    a = ap.parse_args(argv)

    if a.collect:
        return collect()
    if not a.coco:
        ap.error("--coco is required")
    from . import predict as P

    data = from_coco(a.coco, a.images)
    name = a.name or Path(a.coco).parent.name
    out = out_dir(f"eval/out/bench_{name}")
    ids = [i for i in data.images if Path(data.images[i]["path"]).exists()]
    missing = len(data.images) - len(ids)
    random.Random(a.seed).shuffle(ids)
    kmax = max(a.shots)
    support, query = ids[:kmax], ids[kmax:kmax + a.limit]
    print(f"{name}: {len(data.categories)} classes, {len(query)} query images, {len(support)} support images"
          + (f" ({missing} image files missing)" if missing else ""))

    svc = P.get_service()
    labels = P.labels_for(data, json.loads(a.prompts) if a.prompts else None)
    samples = P.build_samples(svc, data, support, labels, a.threshold) if kmax else {}

    # (name, k, variant); variant -> (use_text, use_fewshot, fewshot_mode, probe options) in eval/predict.py
    configs = []
    for k in sorted(set(a.shots)):
        if k == 0:
            configs.append(("zero-shot text", 0, "text"))
        elif k == a.ablation_shots:
            configs += [(f"{k}-shot {v}", k, v) for v in
                        ("adaptive-v3", "v3+text-rule", "v3+loose", "v3+quality-rank", "v4-score",
                         "adaptive", "max", "fewshot")]
        else:
            configs += [(f"{k}-shot adaptive-v3", k, "adaptive-v3"), (f"{k}-shot adaptive", k, "adaptive")]
    probes = {}
    for _, k, v in configs:
        opts = P.VARIANTS[v][3]
        if k and (k, v) not in probes:
            probes[(k, v)] = P.train_probe(samples, support[:k], opts)
    preds = {c[0]: [] for c in configs}
    lat = []
    from app import storage
    from app.ai.exemplars import image_key
    for n, iid in enumerate(query):
        path = Path(data.images[iid]["path"])
        img = storage.load_rgb(path)
        key = image_key(path)
        for cname, k, v in configs:
            use_text, use_ex, fs_mode, _ = P.VARIANTS[v]
            probe = probes.get((k, v)) if use_ex else None
            if use_ex and probe is None:
                continue
            t0 = time.time()
            res = svc.predict(key, img, labels, fewshot=probe, fewshot_mode=fs_mode or "adaptive",
                              use_text=use_text, polygons=a.polygons,
                              polygon_threshold=a.threshold)
            if cname == configs[0][0]:
                lat.append(time.time() - t0)
            preds[cname] += [{"image_id": iid, "category_id": p["label_id"], "bbox": p["bbox"], "points": p["points"],
                              "score": p["score"]} for p in res["predictions"]]
        if (n + 1) % 10 == 0 or n + 1 == len(query):
            print(f"  {n + 1}/{len(query)} images, {np.mean(lat):.2f} s/image")

    rows, results = [], {}
    for cname, *_ in configs:
        if not preds[cname]:
            continue
        r = evaluate(data, dt=preds[cname], threshold=a.threshold, image_ids=query)
        eff = simulate(data, preds[cname], a.threshold, DEFAULT_COSTS, latency_s=float(np.mean(lat)), image_ids=query)
        best = min(sweep(data, preds[cname], DEFAULT_COSTS, latency_s=float(np.mean(lat)), image_ids=query),
                   key=lambda x: x["ai_seconds"])
        r["effort"] = {"at_threshold": eff, "best": best}
        results[cname] = r
        rows.append(summary_rows(cname, r) + [fmt(eff["saved_fraction"], True), f"{fmt(best['saved_fraction'], True)} @ {best['threshold']:.2f}"])
        (out / f"pred_{''.join(ch if ch.isalnum() or ch in '-_' else '_' for ch in cname)}.json").write_text(json.dumps(to_coco_results(preds[cname])))

    best_cfg = max(results, key=lambda c: results[c]["bbox"]["AP50"])
    plot_pr(results[best_cfg], out / "pr_curve.png", f"{name}: {best_cfg}")
    failure_report(data, preds[best_cfg], a.threshold, out, top=16, image_ids=query, title=f"— {name}, {best_cfg}")

    decisions = []
    pr = next((probes[key] for key in probes if key[0] == kmax and key[1] == "adaptive"), None)
    if pr is not None:
        for cid, cname_ in data.categories.items():
            h, n = pr.text_recall.get(cid, (0, 0))
            mode = "text" if pr.text_works(cid) else "few-shot"
            decisions.append(f"{cname_}: {mode} (text prompt found {h}/{n})")
    md = [f"# Benchmark: {name}", "", f"Domain: {a.domain or '–'} · classes: {', '.join(data.categories.values())}", "",
          (f"Adaptive decision from the {kmax} support images: " + "; ".join(decisions)) if decisions else "", "",
          f"Query images: {len(query)} · support images: {len(support)} · model: `{svc.status()['detector']}` on `{svc.device}` · "
          f"latency {np.mean(lat):.2f} s/image · threshold {a.threshold}", "",
          md_table(HEADER + ["simulated time saved @thr", "best"], rows), "",
          f"Failure analysis for the best setting ({best_cfg}): see [failures.md](failures.md).", "", "![](pr_curve.png)"]
    (out / "results.md").write_text("\n".join(md))
    summary = {"name": name, "domain": a.domain, "classes": list(data.categories.values()), "n_query": len(query),
               "latency_s": float(np.mean(lat)), "device": svc.device, "detector": svc.status()["detector"],
               "results": {c: {"AP": r["bbox"]["AP"], "AP50": r["bbox"]["AP50"], "AP75": r["bbox"]["AP75"],
                               "mask_AP": r.get("segm", {}).get("AP"),
                               "precision": r["operating_point"]["precision"], "recall": r["operating_point"]["recall"],
                               "f1": r["operating_point"].get("F1"),
                               "mean_IoU_TP": r["operating_point"]["mean_IoU_of_TP"],
                               "saved_at_thr": r["effort"]["at_threshold"]["saved_fraction"],
                               "saved_best": r["effort"]["best"]["saved_fraction"]} for c, r in results.items()}}
    (out / "results.json").write_text(json.dumps(summary, indent=2, default=lambda x: None if x != x else float(x)))
    print("\n".join(md))


def collect():
    rows = []
    for f in sorted(Path("eval/out").glob("bench_*/results.json")):
        s = json.loads(f.read_text())
        for c, r in s["results"].items():
            rows.append([s["name"], s.get("domain", ""), s["n_query"], c, fmt(r["AP"]), fmt(r["AP50"]), fmt(r["recall"]),
                         fmt(r["mean_IoU_TP"]), fmt(r["saved_at_thr"], True), fmt(r["saved_best"], True)])
    md = ["# Generalisation across domains", "",
          md_table(["dataset", "domain", "images", "setting", "mAP", "AP50", "recall@thr", "mean IoU (TP)",
                    "time saved @thr", "time saved (best thr)"], rows)]
    Path("eval/out/benchmarks.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
