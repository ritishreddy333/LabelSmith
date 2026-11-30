# Benchmark: vehicles

Domain: street / vehicles · classes: Ambulance, Bus, Car, Motorcycle, Truck

Query images: 60 · support images: 5 · model: `google/owlv2-base-patch16-ensemble` on `cpu` · latency 8.47 s/image · threshold 0.25

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT | simulated time saved @thr | best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero-shot text | 60 | 100 | 0.530 | 0.655 | 0.621 | – | 0.456 | 0.720 | 0.558 | 0.878 | 0.664 | -28.3% | -26.5% @ 0.30 |
| 1-shot text+fewshot | 60 | 100 | 0.514 | 0.651 | 0.614 | – | 0.154 | 0.730 | 0.254 | 0.872 | 0.667 | -89.7% | -44.7% @ 0.55 |
| 1-shot fewshot only | 60 | 100 | 0.119 | 0.143 | 0.143 | – | 0.049 | 0.170 | 0.076 | 0.890 | 0.151 | -82.9% | -45.3% @ 0.55 |
| 5-shot text+fewshot | 60 | 100 | 0.586 | 0.713 | 0.682 | – | 0.180 | 0.860 | 0.297 | 0.869 | 0.772 | -88.9% | -25.2% @ 0.50 |
| 5-shot fewshot only | 60 | 100 | 0.228 | 0.285 | 0.248 | – | 0.158 | 0.660 | 0.255 | 0.840 | 0.600 | -85.8% | -38.5% @ 0.50 |

Failure analysis for the best setting (5-shot text+fewshot): see [failures.md](failures.md).

![](pr_curve.png)