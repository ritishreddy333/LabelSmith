# Benchmark: bccd

Domain: medical microscopy · classes: Platelets, RBC, WBC

Query images: 68 · support images: 5 · model: `google/owlv2-base-patch16-ensemble` on `cpu` · latency 8.01 s/image · threshold 0.25

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT | simulated time saved @thr | best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero-shot text | 68 | 902 | 0.026 | 0.044 | 0.032 | – | 0.124 | 0.012 | 0.022 | 0.815 | 0.010 | -5.0% | 12.3% @ 0.05 |
| 1-shot text+exemplars | 68 | 902 | 0.089 | 0.190 | 0.073 | – | 0.104 | 0.783 | 0.183 | 0.758 | 0.652 | -104.1% | -104.1% @ 0.05 |
| 1-shot exemplars only | 68 | 902 | 0.089 | 0.190 | 0.073 | – | 0.104 | 0.783 | 0.183 | 0.758 | 0.652 | -104.1% | -104.1% @ 0.05 |
| 5-shot text+exemplars | 68 | 902 | 0.025 | 0.063 | 0.017 | – | 0.100 | 0.755 | 0.177 | 0.733 | 0.640 | -111.8% | -111.8% @ 0.05 |
| 5-shot exemplars only | 68 | 902 | 0.025 | 0.063 | 0.017 | – | 0.100 | 0.755 | 0.177 | 0.733 | 0.640 | -111.8% | -111.8% @ 0.05 |

Failure analysis for the best setting (1-shot text+exemplars): see [failures.md](failures.md).

![](pr_curve.png)