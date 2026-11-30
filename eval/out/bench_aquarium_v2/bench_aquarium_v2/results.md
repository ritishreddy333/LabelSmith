# Benchmark: aquarium

Domain: underwater animals · classes: fish, jellyfish, penguin, puffin, shark, starfish, stingray

Query images: 60 · support images: 5 · model: `google/owlv2-base-patch16-ensemble` on `cpu` · latency 8.77 s/image · threshold 0.25

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT | simulated time saved @thr | best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero-shot text | 60 | 353 | 0.371 | 0.562 | 0.401 | – | 0.403 | 0.776 | 0.530 | 0.802 | 0.646 | 10.6% | 19.1% @ 0.45 |
| 1-shot text+fewshot | 60 | 353 | 0.330 | 0.496 | 0.353 | – | 0.140 | 0.785 | 0.237 | 0.795 | 0.652 | -68.4% | -2.6% @ 0.55 |
| 1-shot fewshot only | 60 | 353 | 0.025 | 0.049 | 0.023 | – | 0.074 | 0.348 | 0.122 | 0.755 | 0.275 | -69.2% | -17.8% @ 0.70 |
| 5-shot text+fewshot | 60 | 353 | 0.329 | 0.494 | 0.351 | – | 0.150 | 0.765 | 0.251 | 0.790 | 0.632 | -60.4% | 3.1% @ 0.60 |
| 5-shot fewshot only | 60 | 353 | 0.052 | 0.095 | 0.059 | – | 0.085 | 0.354 | 0.137 | 0.760 | 0.284 | -54.5% | -4.1% @ 0.60 |

Failure analysis for the best setting (zero-shot text): see [failures.md](failures.md).

![](pr_curve.png)