# Benchmark: bccd

Domain: medical microscopy · classes: Platelets, RBC, WBC

Query images: 68 · support images: 5 · model: `google/owlv2-base-patch16-ensemble` on `cpu` · latency 10.69 s/image · threshold 0.25

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT | simulated time saved @thr | best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero-shot text | 68 | 902 | 0.026 | 0.044 | 0.032 | – | 0.124 | 0.012 | 0.022 | 0.815 | 0.010 | -7.9% | 9.4% @ 0.05 |
| 1-shot text+fewshot | 68 | 902 | 0.214 | 0.442 | 0.189 | – | 0.183 | 0.747 | 0.294 | 0.724 | 0.603 | -43.2% | -10.8% @ 0.80 |
| 1-shot fewshot only | 68 | 902 | 0.214 | 0.442 | 0.189 | – | 0.183 | 0.747 | 0.294 | 0.724 | 0.603 | -43.0% | -10.8% @ 0.80 |
| 5-shot text+fewshot | 68 | 902 | 0.267 | 0.526 | 0.261 | – | 0.485 | 0.817 | 0.609 | 0.746 | 0.641 | 13.7% | 17.0% @ 0.75 |
| 5-shot fewshot only | 68 | 902 | 0.267 | 0.526 | 0.261 | – | 0.485 | 0.817 | 0.609 | 0.746 | 0.641 | 13.7% | 17.0% @ 0.75 |

Failure analysis for the best setting (5-shot text+fewshot): see [failures.md](failures.md).

![](pr_curve.png)