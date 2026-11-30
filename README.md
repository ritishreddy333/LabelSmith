# LabelSmith — AI-assisted image annotation

*Master's project, AI Vision · SRH Hochschule Heidelberg · Ritish Reddy Basani (1000006736) · November 2026*

A general-purpose, self-hosted annotation platform for **bounding boxes and polygons** on **any kind of image**
(street scenes, medical and microscopy images, products, documents, animals, aerial photos …) with
**user-defined labels per project** and an **integrated AI assistant** that runs locally inside the app.

* **Open-vocabulary pre-annotation**: the AI detects whatever labels you create, by name or by an optional text prompt
  (OWLv2, run locally with PyTorch + 🤗 transformers).
* **Learns from your corrections**: every image you finish becomes training data for a small few-shot classifier on
  top of the detector, so labels the text model can't understand (part numbers, cell types, form fields) start getting
  detected after a few corrected images. It trains in under a second on CPU, with no GPU and no waiting.
* **Click-to-segment**: polygons from one click, a few clicks or a box (SAM), and AI boxes can become polygons.
* **Full editor**: boxes, polygons, vertex editing, zoom/pan, undo/redo, keyboard shortcuts, autosave.
* **AI learning curve, live in the app**: a chart of how good the AI's suggestions were on every finished image
  (precision, recall, F1) next to the seconds per object, AI-assisted vs. manual. You can watch the assistant improve.
* **Smart order (active learning)**: optionally, "Done & next" opens the unfinished image the AI is least sure
  about, so human effort goes where it teaches the model most.
* **Export** COCO, YOLO (detection and segmentation) and Pascal VOC as a zip that includes the images.
* **Evidence built in**: an interaction and time log in the app, a manual-baseline mode, and evaluation scripts for
  mAP/IoU, effort saved and failure cases.

```
upload ──► AI suggestions (dashed) ──► correct / accept ──► Done ──► next image … ──► export (COCO/YOLO/VOC + images)
                 ▲                                              │
                 └──────── verified annotations become visual examples ◄──┘
```

## Results at a glance

| Question | Result | Where |
|---|---|---|
| Does the AI help where text prompts fail? | Blood-cell microscopy (BCCD, 100 test images, 1,381 cells): AP50 **0.041** with text only → **0.483** after 5 corrected images → **0.585** after 30. Simulated annotation time saved ≈ **25%**. | `eval/out/bench_bccd_v4/` |
| Does it generalise? | Vehicles AP50 0.635, Aquarium AP50 0.529 with text prompts alone; the adaptive rule never does worse than text only. | `eval/out/bench_vehicles_v4/`, `eval/out/bench_aquarium_v4/` |
| Does it save real time? | Timed session (9 manual + 9 assisted images): 4.15 → 3.52 s per object (1.18×), **1.77×** in the last block; actions per object 1.20 → 0.58. | `eval/out/project_2/` |
| Where does it fail? | Mostly localisation on touching cells and missed small objects; plural prompts ("cars") can merge a group into one box. | `eval/out/project_2/failures.md` |

The exported dataset from the timed session (20 blood-cell images, COCO and YOLO, with images) is in [`dataset/`](dataset/).

---

## Quick start

```bash
git clone <this repo> && cd labelsmith
docker compose up --build          # first start downloads ~1 GB of model weights once
```

Open **http://localhost:8000**. The pill in the top-right shows `AI loading…` while the weights download (a few
minutes on first start; later starts take seconds). The editor works for manual annotation in the meantime.

* Requirements: Docker with **≥ 6 GB RAM** for the container (Docker Desktop → Settings → Resources).
* Data stays on your disk: `./data` (database + images) and `./eval/out` (evaluation reports).
* NVIDIA GPU (optional): `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build`.

## Using it

1. **Create a project** and type its labels (comma-separated). Labels can be added, renamed, recoloured or deleted at any time,
   on the project page or directly in the editor. Nothing is hard-coded.
2. Optional: give a label an **AI prompt** if its name is cryptic (`RBC` → `red blood cell, erythrocyte`).
3. **Upload** images: drag & drop a folder's worth. JPG/PNG/WEBP/BMP/TIFF, including 16-bit scientific TIFFs, which are
   windowed to 8-bit; EXIF rotation is applied.
4. **Annotate**. New images are pre-annotated automatically (or press **A**). AI suggestions are dashed and carry their
   confidence. Move the threshold slider to show more or fewer. Fix what's wrong, delete what's wrong, draw what's missing.
   Then press **Enter** (*Done & next*): everything visible is accepted.
   On CPU you can click **Pre-annotate all new images** on the project page and annotate while it works through the queue.
5. **Export** from the project page (COCO / YOLO / YOLO-seg / VOC, zip with images).

| Key | Action | Key | Action |
|---|---|---|---|
| V B P M H | select · box · polygon · magic (SAM) · pan | A / O | AI: detect labels / find any objects |
| 1–9 | choose label (re-labels the selection) | Tab | jump to next annotation (unreviewed AI first) |
| Del | delete selected | Enter | close polygon · accept SAM mask · done & next |
| Ctrl+Z / Ctrl+Shift+Z | undo / redo | ← → | previous/next image, or nudge the selection |
| Space+drag, wheel | pan, zoom | Alt+click vertex | delete vertex (drag a midpoint to add one) |

Magic tool: left-click on an object = include, right-click or Shift-click = exclude, drag = box prompt; Enter accepts.

## How the AI works

```mermaid
flowchart LR
  I[image] --> E["OWLv2 ViT-B/16 encoder<br/>(cached per image)"]
  E --> B["one box + embedding<br/>per patch (3600)"]
  T["label names / prompts"] --> TE[text encoder] --> S
  X["few-shot classifier<br/>(trained on corrected<br/>images: objects + background)"] --> S
  B --> S["adaptive score per label:<br/>text, or max(text, few-shot)"]
  Q["box-quality head<br/>(predicted IoU)"] --> N
  S --> N["NMS ranked by score × box quality<br/>+ nested-box suppression · top 100"] --> P[(predictions<br/>stored with score)]
  P -->|"≥ threshold"| U[dashed suggestions in editor]
  U -->|optional| SAM["SAM ViT-B<br/>box → polygon"]
  C[user clicks] --> SAM2[SAM: points/box → mask → polygon]
```

* `app/ai/owl.py`: OWLv2 is split into an expensive, query-independent **encode** step (cached) and a cheap **scoring**
  step, so changing labels, prompts or the threshold never re-runs the image encoder.
* `app/ai/fewshot.py` + `exemplars.py`: when an image is marked done, OWLv2 embeddings of the boxes matching its
  verified annotations (positives) and of background boxes (negatives) are stored. Predictions on other images train a
  softmax classifier on these samples (NumPy, < 1 s) and use its probability next to the text score. An image is never
  predicted with its own corrections. The first version used plain nearest-example similarity instead; on blood-cell
  images it scored almost everything high (precision ≈ 10%, and 5-shot was worse than 1-shot), which is why the
  classifier with explicit background samples replaced it.
* **Adaptive mode** (default): few corrected examples help a lot where the text prompt fails (microscopy: AP50 0.04 →
  0.48 after 5 corrected images, 0.59 after 30) but add false positives where it already works (vehicles, aquarium). So
  for each corrected object the app checks whether the label's text prompt alone would have found it. Labels whose
  prompt finds ≥ 50% of their objects keep text only; the others switch to the few-shot classifier. The project page
  shows the mode chosen per label.
* **v4: learning what a good box is.** Most remaining errors were boxes around two touching cells or half a cell.
  Such badly placed boxes (IoU 0.1–0.45 with an object) are now added as background samples, and a box-quality head
  (ridge regression embedding → IoU, after IoU-Net) decides which of several overlapping boxes survives NMS. On BCCD this
  raised precision 0.60 → 0.66 and AP75 0.13 → 0.17 (5 corrected images); with 30 corrected images simulated time saved
  is 25.6% vs 19.8% for v3, which lost precision as it got more data. `FEWSHOT_LOOSE=0 FEWSHOT_QUALITY=0
  ADAPTIVE_MIN_OBJECTS=2` reproduces v3. After updating an existing project run `python -m app.ai.relearn --project <id>`.
* `app/ai/sam.py`: SAM image embedding cached per image, so each further click only runs the light mask decoder. The mask
  becomes a polygon (largest contour, Douglas-Peucker simplification scaled to the object size).
* `app/ai/service.py`: background model loading, one inference at a time (lock), NMS and top-K. NMS also removes
  **nested duplicates** (a box ≥ 80% inside a better box of the same label, preferring the box of the whole object),
  which plain IoU-NMS misses, e.g. 4 boxes on one white blood cell (whole cell + parts of the nucleus). Every prediction is
  stored with its score (down to 0.02) so that mAP can be computed later. The editor shows only those above the threshold.

## Evaluation (evidence)

All scripts run inside the container (models included) and write Markdown reports and plots to `./eval/out/`.

```bash
docker compose exec app python -m eval.evaluate --project 1              # mAP, AP50/75, mask mAP, P/R/F1, IoU
docker compose exec app python -m eval.evaluate --project 1 --ablation   # re-run: text, v3, each v4 change, v4 (+ simulated effort)
docker compose exec app python -m eval.effort   --project 1              # measured time + simulated correction cost
docker compose exec app python -m eval.failures --project 1              # error taxonomy + gallery of worst images
docker compose exec app python -m eval.benchmark --coco /data/bench/<ds>/_annotations.coco.json \
        --name <ds> --shots 0 1 2 5 10 --limit 60                         # any labelled COCO dataset, any domain
docker compose exec app python -m eval.benchmark --collect               # one table across all benchmarks
docker compose exec app pytest -q                                        # tests (incl. mAP vs. pycocotools)
docker compose exec app python -m app.ai.selftest                        # check the real models on a synthetic image
```

| Question | Script | What it reports |
|---|---|---|
| How good is the model? | `evaluate` | COCO mAP@[.5:.95], AP50, AP75, AP small/medium/large, AR@100, mask mAP for polygons, per-class AP, PR curves; precision/recall/F1 at the threshold the annotator uses; **mean IoU** of correct suggestions and mean best IoU per object. Own implementation (`eval/metrics.py`), checked against `pycocotools` in the tests. |
| Does it generalise to new domains and classes? | `benchmark`, `evaluate --ablation` | Zero-shot (text only) vs. k-shot (few-shot classifier trained on k corrected images), on any dataset. |
| How much effort is saved? | `effort` | **A, measured:** seconds and actions per object, AI-assisted vs. manual-baseline images, with a bootstrap 95% CI of the speed-up. **B, simulated:** the correction work (verify / adjust / relabel / delete / draw missing) vs. drawing everything from scratch, swept over thresholds. Literature costs: 7 s per box (Papadopoulos et al. 2017), 79 s per polygon (COCO, Lin et al. 2014). |
| Where does the AI go wrong? | `failures` | Wrong suggestions split into localisation / class / duplicate / background; misses split into low score / confused / never found; miss rate by object size; confusion matrix; annotated gallery of the worst images. |

**Recommended protocol** (≈ 2–3 h of labelling):

1. Pick 3 different domains (e.g. street scenes, microscopy/medical, products or documents), 20–30 images each, one project each.
2. In each project alternate blocks of 5 images: *Manual baseline mode* **on** (AI disabled, timed control), then **off** (AI-assisted).
   Alternating cancels out the learning effect of getting faster over time.
3. Run `effort` (measured speed-up), `evaluate --ablation` (unbiased quality on the manually labelled images,
   zero-shot vs. few-shot) and `failures`.
4. Optionally add public datasets from other domains (e.g. from the Roboflow 100 benchmark or Roboflow Universe,
   *Export → COCO*), unzip them into `./data/bench/` and run `benchmark`.

Note: the AI-vs-final-labels numbers from `evaluate` (without `--ablation`) are optimistic, because the final labels started as
the AI's suggestions (anchoring). The report flags this. The ablation on manually labelled images avoids it.

## Design choices (summary — details in the project report)

| Decision | Choice | Why | Alternatives considered |
|---|---|---|---|
| Detector | **OWLv2 B/16** (Minderer et al., NeurIPS 2023) | Open vocabulary: any user label works without training. One box and one **embedding per patch**, so a light classifier can be trained on top for new domains. Its **objectness head** gives class-agnostic proposals. Apache-2.0, runs in transformers. | YOLO / RT-DETR (closed set, needs training per project); Grounding DINO (good text grounding but no reusable per-box embeddings); fine-tuning the whole detector (needs GPU and many labels, slow feedback) |
| Segmentation | **SAM ViT-B** (Kirillov et al., ICCV 2023) | Class-agnostic, promptable by boxes and points, works across domains; cached embedding makes clicks interactive | MobileSAM/SlimSAM (faster, less accurate); polygon-only manual tools |
| Adaptation | Few-shot linear classifier on frozen OWLv2 embeddings, with background samples, switched on **per label** only where the text prompt fails on the user's corrections | Improves after each corrected image, trains in < 1 s on CPU, no forgetting, no harm in domains where zero-shot already works | Nearest-example similarity (tried first, precision collapsed); always combining text + few-shot (hurt precision on natural images); fine-tuning the detector (GPU, slow) |
| Backend | Starlette (ASGI toolkit) + SQLite | Minimal, no annotation logic borrowed; one file DB that the evaluation scripts read directly | Django/FastAPI (heavier), Postgres (extra service) |
| Frontend | Vanilla JS + Canvas 2D, no build step | The editor is implemented in this repository; no annotation libraries; starts instantly | React + Konva/Fabric/annotorious |
| Packaging | Docker Compose, CPU PyTorch wheel | `docker compose up` on any laptop; GPU override provided | Conda/venv instructions |

## Compliance with the course rules

| Rule | How this project complies |
|---|---|
| Own implementation | Editor, tools, AI pipeline (encode/score split, few-shot classifier, NMS, polygonisation), storage, exports and all metrics are implemented in this repository. |
| Pretrained models allowed if downloaded and run in the project's code | OWLv2 and SAM weights are downloaded from the Hugging Face Hub once and executed in-process by `app/ai/*.py` with PyTorch. No inference API. |
| No existing annotation tool / product adapted | Not based on CVAT, Label Studio, Roboflow, LabelImg, X-AnyLabeling or similar, and no annotation UI library. |
| No external AI services | No OpenAI, Gemini, Claude or cloud AI calls. After the first download the app runs fully offline. |
| Libraries used | PyTorch, transformers (model execution), Starlette/uvicorn (HTTP), SQLite, NumPy, Pillow, OpenCV (contours), matplotlib (plots), pycocotools (used **only** in a test that cross-checks the project's mAP implementation). |

## Configuration

| Env var (docker-compose.yml) | Default | Meaning |
|---|---|---|
| `DETECTOR_MODEL` | `google/owlv2-base-patch16-ensemble` | `google/owlv2-large-patch14-ensemble` is more accurate (GPU); `google/owlvit-base-patch32` is about 10× faster on CPU (no "any objects" mode) |
| `SAM_MODEL` | `facebook/sam-vit-base` | e.g. `facebook/sam-vit-large` |
| `DEVICE` | `auto` | `cpu`, `cuda` |
| `TORCH_THREADS` | `0` (torch default) | CPU threads |
| `PREDICTION_FLOOR` / `MAX_DETECTIONS` | `0.02` / `100` | what is stored for evaluation |
| `AI_BACKEND` | `real` | `mock` = deterministic fake models, used only by the automated tests |

Expected latency per new image (rough; measure yours with `benchmark`, which reports it): OWLv2-B/16 a few seconds on a laptop CPU, well under a second on a GPU. Changing the threshold, labels or
prompts afterwards takes milliseconds (cached encoding). SAM: about 1–3 s for the first click on an image, then about 0.1 s per click.

## Repository layout

```
app/
  server.py        HTTP API + static files (Starlette)
  db.py            SQLite schema (projects, labels, images, annotations, predictions, events, few-shot samples)
  storage.py       image ingestion (EXIF, 16-bit, thumbnails)   exporters.py  COCO / YOLO / YOLO-seg / VOC
  ai/              owl.py (detector) · sam.py (segmenter) · fewshot.py (few-shot + box quality) · exemplars.py · service.py · relearn.py · mock.py (tests only)
  static/          index.html · app.js (pages) · editor.js (canvas editor) · api.js · ui.js · styles.css
eval/              metrics.py · evaluate.py · effort.py · failures.py · benchmark.py · predict.py · common.py
eval/out/          evaluation results used in the report (project_2 = timed session, bench_*_v4 = benchmarks)
dataset/           exported annotated dataset (COCO + YOLO zips incl. images)
tests/             API end-to-end (mock AI) · metrics vs pycocotools · exporters · few-shot · simulator
docs/              DEMO_SCRIPT.md
```

## Known limitations

* CPU inference is several seconds per image (mitigated by caching and background batch pre-annotation).
* OWLv2 sees the image at 960×960. Very small objects in large images (e.g. 4000 px aerial photos) are hard to detect, and tiling is not implemented.
* One polygon per annotation (the largest connected part of a SAM mask); no holes.
* The few-shot head chooses between OWLv2's boxes but never moves them; boxes on touching objects can stay loose.
* Text prompts are sensitive to wording: use singular nouns ("car", not "cars"), or a group may get one box.
* Single-user (no accounts or review workflow); no video.
