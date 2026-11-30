# Benchmark: aquarium_v4

Domain: underwater animals · classes: fish, jellyfish, penguin, puffin, shark, starfish, stingray

Adaptive decision from the 10 support images: fish: text (text prompt found 50/74); jellyfish: few-shot (text prompt found 0/0); penguin: few-shot (text prompt found 2/5); puffin: few-shot (text prompt found 0/0); shark: text (text prompt found 5/7); starfish: few-shot (text prompt found 0/0); stingray: text (text prompt found 6/6)

Query images: 60 · support images: 10 · model: `google/owlv2-base-patch16-ensemble` on `cpu` · latency 4.88 s/image · threshold 0.25

| setting | images | GT objects | mAP@[.5:.95] | AP50 | AP75 | mask mAP | precision@thr | recall@thr | F1@thr | mean IoU (TP) | mean best IoU / GT | simulated time saved @thr | best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero-shot text | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 1-shot adaptive-v3 | 60 | 340 | 0.354 | 0.527 | 0.374 | – | 0.296 | 0.676 | 0.412 | 0.815 | 0.593 | 5.5% | 21.2% @ 0.45 |
| 1-shot adaptive | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 2-shot adaptive-v3 | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 2-shot adaptive | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 5-shot adaptive-v3 | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 5-shot v3+text-rule | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 5-shot v3+loose | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 5-shot v3+quality-rank | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 5-shot v4-score | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 5-shot adaptive | 60 | 340 | 0.354 | 0.529 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 5-shot max | 60 | 340 | 0.322 | 0.488 | 0.329 | – | 0.250 | 0.656 | 0.362 | 0.800 | 0.574 | -4.6% | 17.0% @ 0.50 |
| 5-shot fewshot | 60 | 340 | 0.030 | 0.073 | 0.022 | – | 0.162 | 0.271 | 0.203 | 0.736 | 0.231 | -1.3% | 7.1% @ 0.40 |
| 10-shot adaptive-v3 | 60 | 340 | 0.354 | 0.526 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |
| 10-shot adaptive | 60 | 340 | 0.354 | 0.526 | 0.373 | – | 0.430 | 0.674 | 0.525 | 0.816 | 0.590 | 20.0% | 25.8% @ 0.40 |

Failure analysis for the best setting (zero-shot text): see [failures.md](failures.md).

![](pr_curve.png)