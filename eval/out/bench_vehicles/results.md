# Benchmark: vehicles

Domain: street / vehicles · classes: Ambulance, Bus, Car, Motorcycle, Truck

Adaptive decision from the 5 support images: Ambulance: text (text prompt found 2/2); Bus: few-shot (text prompt found 0/0); Car: text (text prompt found 4/4); Motorcycle: few-shot (text prompt found 1/1); Truck: few-shot (text prompt found 0/0)

Query images: 60 · support images: 5 · model: `google/owlv2-base-patch16-ensemble` on `cpu` · latency 4.61 s/image · threshold 0.25

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT | simulated time saved @thr | best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero-shot text | 60 | 100 | 0.510 | 0.629 | 0.597 | – | 0.478 | 0.650 | 0.551 | 0.882 | 0.613 | 3.0% | 3.5% @ 0.15 |
| 1-shot adaptive | 60 | 100 | 0.507 | 0.625 | 0.590 | – | 0.269 | 0.650 | 0.380 | 0.882 | 0.614 | -13.9% | -7.6% @ 0.45 |
| 1-shot max(text,fewshot) | 60 | 100 | 0.507 | 0.625 | 0.590 | – | 0.269 | 0.650 | 0.380 | 0.882 | 0.614 | -13.9% | -7.6% @ 0.45 |
| 1-shot fewshot only | 60 | 100 | 0.126 | 0.136 | 0.136 | – | 0.114 | 0.150 | 0.129 | 0.930 | 0.143 | -11.6% | -8.4% @ 0.45 |
| 5-shot adaptive | 60 | 100 | 0.495 | 0.621 | 0.574 | – | 0.374 | 0.650 | 0.474 | 0.882 | 0.618 | -4.2% | -1.9% @ 0.30 |
| 5-shot max(text,fewshot) | 60 | 100 | 0.555 | 0.695 | 0.638 | – | 0.317 | 0.760 | 0.447 | 0.873 | 0.711 | -12.8% | 7.6% @ 0.50 |
| 5-shot fewshot only | 60 | 100 | 0.204 | 0.274 | 0.212 | – | 0.284 | 0.570 | 0.379 | 0.836 | 0.535 | -11.6% | -4.9% @ 0.40 |

Failure analysis for the best setting (5-shot max(text,fewshot)): see [failures.md](failures.md).

![](pr_curve.png)