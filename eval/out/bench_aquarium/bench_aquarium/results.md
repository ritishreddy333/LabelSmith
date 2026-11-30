# Benchmark: aquarium

Domain: underwater animals · classes: fish, jellyfish, penguin, puffin, shark, starfish, stingray

Adaptive decision from the 5 support images: fish: text (text prompt found 30/54); jellyfish: few-shot (text prompt found 0/0); penguin: few-shot (text prompt found 0/0); puffin: few-shot (text prompt found 0/0); shark: text (text prompt found 1/2); starfish: few-shot (text prompt found 0/0); stingray: text (text prompt found 4/4)

Query images: 60 · support images: 5 · model: `google/owlv2-base-patch16-ensemble` on `cpu` · latency 4.68 s/image · threshold 0.25

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT | simulated time saved @thr | best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero-shot text | 60 | 353 | 0.358 | 0.536 | 0.391 | – | 0.440 | 0.688 | 0.537 | 0.811 | 0.601 | 22.0% | 27.8% @ 0.40 |
| 1-shot adaptive | 60 | 353 | 0.348 | 0.520 | 0.377 | – | 0.302 | 0.691 | 0.420 | 0.811 | 0.603 | 7.4% | 23.4% @ 0.45 |
| 1-shot max(text,fewshot) | 60 | 353 | 0.320 | 0.481 | 0.346 | – | 0.206 | 0.683 | 0.316 | 0.800 | 0.599 | -15.3% | 15.2% @ 0.55 |
| 1-shot fewshot only | 60 | 353 | 0.020 | 0.044 | 0.019 | – | 0.115 | 0.295 | 0.165 | 0.759 | 0.253 | -20.2% | -6.8% @ 0.65 |
| 5-shot adaptive | 60 | 353 | 0.358 | 0.536 | 0.391 | – | 0.440 | 0.688 | 0.537 | 0.811 | 0.601 | 22.0% | 27.8% @ 0.40 |
| 5-shot max(text,fewshot) | 60 | 353 | 0.294 | 0.456 | 0.302 | – | 0.244 | 0.640 | 0.353 | 0.786 | 0.561 | -7.5% | 14.4% @ 0.55 |
| 5-shot fewshot only | 60 | 353 | 0.027 | 0.077 | 0.019 | – | 0.154 | 0.283 | 0.199 | 0.737 | 0.245 | -2.9% | 7.9% @ 0.50 |

Failure analysis for the best setting (zero-shot text): see [failures.md](failures.md).

![](pr_curve.png)