# Benchmark: bccd

Domain: medical microscopy · classes: Platelets, RBC, WBC

Adaptive decision from the 5 support images: Platelets: few-shot (text prompt found 0/8); RBC: few-shot (text prompt found 0/52); WBC: few-shot (text prompt found 1/5)

Query images: 68 · support images: 5 · model: `google/owlv2-base-patch16-ensemble` on `cpu` · latency 3.94 s/image · threshold 0.25

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT | simulated time saved @thr | best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero-shot text | 68 | 902 | 0.026 | 0.045 | 0.032 | – | 0.124 | 0.012 | 0.022 | 0.815 | 0.010 | -0.6% | 16.1% @ 0.05 |
| 1-shot adaptive | 68 | 902 | 0.181 | 0.411 | 0.137 | – | 0.240 | 0.551 | 0.334 | 0.710 | 0.515 | -11.5% | -3.3% @ 0.75 |
| 1-shot max(text,fewshot) | 68 | 902 | 0.181 | 0.411 | 0.137 | – | 0.240 | 0.551 | 0.334 | 0.710 | 0.515 | -11.5% | -3.3% @ 0.75 |
| 1-shot fewshot only | 68 | 902 | 0.181 | 0.411 | 0.137 | – | 0.240 | 0.550 | 0.334 | 0.710 | 0.515 | -11.5% | -3.3% @ 0.75 |
| 5-shot adaptive | 68 | 902 | 0.228 | 0.537 | 0.156 | – | 0.614 | 0.704 | 0.656 | 0.744 | 0.599 | 24.5% | 24.9% @ 0.60 |
| 5-shot max(text,fewshot) | 68 | 902 | 0.228 | 0.537 | 0.156 | – | 0.614 | 0.704 | 0.656 | 0.744 | 0.599 | 24.5% | 24.9% @ 0.60 |
| 5-shot fewshot only | 68 | 902 | 0.228 | 0.537 | 0.156 | – | 0.614 | 0.704 | 0.656 | 0.744 | 0.599 | 24.5% | 24.9% @ 0.60 |

Failure analysis for the best setting (5-shot adaptive): see [failures.md](failures.md).

![](pr_curve.png)