# Model quality — Blood cells

Operating threshold for precision/recall: **0.50**. mAP follows the COCO protocol (101-point interpolated, IoU 0.50:0.05:0.95, max 100 detections), own implementation in `eval/metrics.py`.

> Ground truth here is the human-corrected result of the same AI suggestions, so these numbers are optimistic (anchoring). Use `--ablation` on images labelled in manual-baseline mode for an unbiased estimate.

## Ablation: simulated annotation time saved

| variant | time saved (manually labelled images) | time saved (all images) |
|---|---|---|
| text | -2.4% | -2.5% |
| adaptive-v3 | 16.7% | 23.7% |
| v3+text-rule | 16.7% | 23.7% |
| v3+loose | 17.0% | 26.4% |
| v3+quality-rank | 17.7% | 25.9% |
| v4-score | 17.8% | 26.7% |
| v4-score-soft | 17.4% | 26.6% |
| adaptive | 17.8% | 26.7% |

Mean model latency per image (incl. ViT encoding): **3947 ms** on `cpu`.

## Summary

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT |
|---|---|---|---|---|---|---|---|---|---|---|---|
| AI output shown to annotators vs. final labels | 9 | 187 | 0.605 | 0.621 | 0.621 | – | 0.701 | 0.840 | 0.764 | 0.997 | 0.849 |
| re-run: text | 18 | 400 | 0.000 | 0.002 | 0.000 | – | – | 0.000 | 0.000 | – | 0.000 |
| re-run: text (only manually labelled images) | 9 | 213 | 0.000 | 0.002 | 0.000 | – | – | 0.000 | 0.000 | – | 0.000 |
| re-run: adaptive-v3 | 18 | 400 | 0.162 | 0.427 | 0.084 | – | 0.729 | 0.593 | 0.654 | 0.736 | 0.535 |
| re-run: adaptive-v3 (only manually labelled images) | 9 | 213 | 0.189 | 0.530 | 0.062 | – | 0.713 | 0.559 | 0.626 | 0.674 | 0.480 |
| re-run: v3+text-rule | 18 | 400 | 0.162 | 0.427 | 0.084 | – | 0.729 | 0.593 | 0.654 | 0.736 | 0.535 |
| re-run: v3+text-rule (only manually labelled images) | 9 | 213 | 0.189 | 0.530 | 0.062 | – | 0.713 | 0.559 | 0.626 | 0.674 | 0.480 |
| re-run: v3+loose | 18 | 400 | 0.163 | 0.412 | 0.093 | – | 0.761 | 0.598 | 0.669 | 0.759 | 0.550 |
| re-run: v3+loose (only manually labelled images) | 9 | 213 | 0.176 | 0.512 | 0.057 | – | 0.727 | 0.549 | 0.626 | 0.681 | 0.479 |
| re-run: v3+quality-rank | 18 | 400 | 0.163 | 0.411 | 0.097 | – | 0.801 | 0.583 | 0.674 | 0.751 | 0.530 |
| re-run: v3+quality-rank (only manually labelled images) | 9 | 213 | 0.188 | 0.499 | 0.089 | – | 0.781 | 0.535 | 0.635 | 0.683 | 0.467 |
| re-run: v4-score | 18 | 400 | 0.176 | 0.425 | 0.097 | – | 0.793 | 0.583 | 0.671 | 0.759 | 0.532 |
| re-run: v4-score (only manually labelled images) | 9 | 213 | 0.192 | 0.489 | 0.101 | – | 0.769 | 0.531 | 0.628 | 0.683 | 0.459 |
| re-run: v4-score-soft | 18 | 400 | 0.164 | 0.424 | 0.084 | – | 0.793 | 0.585 | 0.673 | 0.759 | 0.535 |
| re-run: v4-score-soft (only manually labelled images) | 9 | 213 | 0.176 | 0.508 | 0.048 | – | 0.765 | 0.535 | 0.630 | 0.681 | 0.465 |
| re-run: adaptive | 18 | 400 | 0.171 | 0.419 | 0.093 | – | 0.793 | 0.583 | 0.671 | 0.759 | 0.532 |
| re-run: adaptive (only manually labelled images) | 9 | 213 | 0.185 | 0.490 | 0.080 | – | 0.769 | 0.531 | 0.628 | 0.683 | 0.459 |

## Per class — as_seen_by_annotators

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 165 | 0.764 | 0.764 | 0.844 |
| Platelets | 13 | 0.496 | 0.496 | 0.615 |
| WBC | 9 | 0.555 | 0.603 | 0.978 |

## Per class — rerun_text

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 344 | 0.001 | 0.005 | 0.002 |
| Platelets | 37 | 0.000 | 0.000 | 0.000 |
| WBC | 19 | 0.000 | 0.000 | 0.000 |

## Per class — rerun_text_manual_gt_only

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 179 | 0.000 | 0.005 | 0.001 |
| Platelets | 24 | 0.000 | 0.000 | 0.000 |
| WBC | 10 | 0.000 | 0.000 | 0.000 |

## Per class — rerun_adaptive-v3

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 344 | 0.196 | 0.541 | 0.319 |
| Platelets | 37 | 0.042 | 0.107 | 0.162 |
| WBC | 19 | 0.249 | 0.631 | 0.384 |

## Per class — rerun_adaptive-v3_manual_gt_only

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 179 | 0.151 | 0.492 | 0.230 |
| Platelets | 24 | 0.027 | 0.098 | 0.075 |
| WBC | 10 | 0.390 | 1.000 | 0.460 |

## Per class — rerun_v3+text-rule

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 344 | 0.196 | 0.541 | 0.319 |
| Platelets | 37 | 0.042 | 0.107 | 0.162 |
| WBC | 19 | 0.249 | 0.631 | 0.384 |

## Per class — rerun_v3+text-rule_manual_gt_only

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 179 | 0.151 | 0.492 | 0.230 |
| Platelets | 24 | 0.027 | 0.098 | 0.075 |
| WBC | 10 | 0.390 | 1.000 | 0.460 |

## Per class — rerun_v3+loose

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 344 | 0.218 | 0.534 | 0.353 |
| Platelets | 37 | 0.040 | 0.098 | 0.141 |
| WBC | 19 | 0.230 | 0.603 | 0.379 |

## Per class — rerun_v3+loose_manual_gt_only

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 179 | 0.154 | 0.475 | 0.237 |
| Platelets | 24 | 0.020 | 0.060 | 0.054 |
| WBC | 10 | 0.354 | 1.000 | 0.450 |

## Per class — rerun_v3+quality-rank

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 344 | 0.215 | 0.548 | 0.347 |
| Platelets | 37 | 0.002 | 0.010 | 0.005 |
| WBC | 19 | 0.271 | 0.676 | 0.421 |

## Per class — rerun_v3+quality-rank_manual_gt_only

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 179 | 0.151 | 0.497 | 0.237 |
| Platelets | 24 | 0.000 | 0.000 | 0.000 |
| WBC | 10 | 0.414 | 1.000 | 0.500 |

## Per class — rerun_v4-score

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 344 | 0.214 | 0.529 | 0.355 |
| Platelets | 37 | 0.001 | 0.006 | 0.005 |
| WBC | 19 | 0.311 | 0.741 | 0.453 |

## Per class — rerun_v4-score_manual_gt_only

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 179 | 0.146 | 0.467 | 0.235 |
| Platelets | 24 | 0.000 | 0.000 | 0.000 |
| WBC | 10 | 0.429 | 1.000 | 0.500 |

## Per class — rerun_v4-score-soft

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 344 | 0.217 | 0.534 | 0.356 |
| Platelets | 37 | 0.014 | 0.045 | 0.027 |
| WBC | 19 | 0.261 | 0.694 | 0.405 |

## Per class — rerun_v4-score-soft_manual_gt_only

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 179 | 0.145 | 0.464 | 0.232 |
| Platelets | 24 | 0.024 | 0.059 | 0.033 |
| WBC | 10 | 0.360 | 1.000 | 0.460 |

## Per class — rerun_adaptive

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 344 | 0.215 | 0.531 | 0.355 |
| Platelets | 37 | 0.001 | 0.007 | 0.005 |
| WBC | 19 | 0.298 | 0.717 | 0.453 |

## Per class — rerun_adaptive_manual_gt_only

| class | GT | AP | AP50 | AR@100 |
|---|---|---|---|---|
| RBC | 179 | 0.146 | 0.469 | 0.235 |
| Platelets | 24 | 0.000 | 0.000 | 0.000 |
| WBC | 10 | 0.409 | 1.000 | 0.500 |

Definitions: *mean IoU (TP)* = average IoU of suggestions matched to a ground-truth object (IoU ≥ 0.5, same class) at the operating threshold — localisation quality. *mean best IoU / GT* = for every ground-truth object the best IoU of any same-class suggestion (0 if none) — coverage and localisation together.