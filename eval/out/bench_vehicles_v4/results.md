# Benchmark: vehicles_v4

Domain: street / vehicles · classes: Ambulance, Bus, Car, Motorcycle, Truck

Adaptive decision from the 10 support images: Ambulance: text (text prompt found 3/3); Bus: few-shot (text prompt found 0/0); Car: text (text prompt found 6/7); Motorcycle: text (text prompt found 1/1); Truck: text (text prompt found 1/2)

Query images: 60 · support images: 10 · model: `google/owlv2-base-patch16-ensemble` on `cpu` · latency 4.59 s/image · threshold 0.25

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT | simulated time saved @thr | best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero-shot text | 60 | 101 | 0.519 | 0.635 | 0.599 | – | 0.482 | 0.653 | 0.555 | 0.880 | 0.613 | 3.9% | 4.4% @ 0.15 |
| 1-shot adaptive-v3 | 60 | 101 | 0.534 | 0.656 | 0.616 | – | 0.282 | 0.683 | 0.399 | 0.880 | 0.642 | -12.9% | -6.8% @ 0.45 |
| 1-shot adaptive | 60 | 101 | 0.519 | 0.635 | 0.599 | – | 0.482 | 0.653 | 0.555 | 0.880 | 0.613 | 3.9% | 4.4% @ 0.15 |
| 2-shot adaptive-v3 | 60 | 101 | 0.512 | 0.630 | 0.589 | – | 0.349 | 0.673 | 0.459 | 0.880 | 0.633 | -7.7% | -5.9% @ 0.30 |
| 2-shot adaptive | 60 | 101 | 0.519 | 0.635 | 0.599 | – | 0.482 | 0.653 | 0.555 | 0.880 | 0.613 | 3.9% | 4.4% @ 0.15 |
| 5-shot adaptive-v3 | 60 | 101 | 0.504 | 0.626 | 0.577 | – | 0.375 | 0.653 | 0.477 | 0.880 | 0.617 | -3.5% | -2.2% @ 0.30 |
| 5-shot v3+text-rule | 60 | 101 | 0.519 | 0.635 | 0.599 | – | 0.482 | 0.653 | 0.555 | 0.880 | 0.613 | 3.9% | 4.4% @ 0.15 |
| 5-shot v3+loose | 60 | 101 | 0.519 | 0.635 | 0.599 | – | 0.482 | 0.653 | 0.555 | 0.880 | 0.613 | 3.9% | 4.4% @ 0.15 |
| 5-shot v3+quality-rank | 60 | 101 | 0.519 | 0.635 | 0.599 | – | 0.482 | 0.653 | 0.555 | 0.880 | 0.613 | 3.9% | 4.4% @ 0.15 |
| 5-shot v4-score | 60 | 101 | 0.519 | 0.635 | 0.599 | – | 0.482 | 0.653 | 0.555 | 0.880 | 0.613 | 3.9% | 4.4% @ 0.15 |
| 5-shot adaptive | 60 | 101 | 0.519 | 0.635 | 0.599 | – | 0.482 | 0.653 | 0.555 | 0.880 | 0.613 | 3.9% | 4.4% @ 0.15 |
| 5-shot max | 60 | 101 | 0.577 | 0.717 | 0.655 | – | 0.322 | 0.782 | 0.457 | 0.872 | 0.729 | -12.8% | 7.2% @ 0.50 |
| 5-shot fewshot | 60 | 101 | 0.194 | 0.262 | 0.195 | – | 0.284 | 0.574 | 0.380 | 0.832 | 0.538 | -13.4% | -6.1% @ 0.45 |
| 10-shot adaptive-v3 | 60 | 101 | 0.512 | 0.642 | 0.591 | – | 0.455 | 0.653 | 0.537 | 0.879 | 0.613 | 2.2% | 3.1% @ 0.30 |
| 10-shot adaptive | 60 | 101 | 0.519 | 0.635 | 0.599 | – | 0.482 | 0.653 | 0.555 | 0.880 | 0.613 | 3.9% | 4.4% @ 0.15 |

Failure analysis for the best setting (5-shot max): see [failures.md](failures.md).

![](pr_curve.png)