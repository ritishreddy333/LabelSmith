# Generalisation across domains

| dataset | domain | images | setting | mAP | AP50 | recall@thr | mean IoU (TP) | time saved @thr | time saved (best thr) |
|---|---|---|---|---|---|---|---|---|---|
| aquarium | underwater animals | 60 | zero-shot text | 0.358 | 0.536 | 0.688 | 0.811 | 22.0% | 27.8% |
| aquarium | underwater animals | 60 | 1-shot adaptive | 0.348 | 0.520 | 0.691 | 0.811 | 7.4% | 23.4% |
| aquarium | underwater animals | 60 | 1-shot max(text,fewshot) | 0.320 | 0.481 | 0.683 | 0.800 | -15.3% | 15.2% |
| aquarium | underwater animals | 60 | 1-shot fewshot only | 0.020 | 0.044 | 0.295 | 0.759 | -20.2% | -6.8% |
| aquarium | underwater animals | 60 | 5-shot adaptive | 0.358 | 0.536 | 0.688 | 0.811 | 22.0% | 27.8% |
| aquarium | underwater animals | 60 | 5-shot max(text,fewshot) | 0.294 | 0.456 | 0.640 | 0.786 | -7.5% | 14.4% |
| aquarium | underwater animals | 60 | 5-shot fewshot only | 0.027 | 0.077 | 0.283 | 0.737 | -2.9% | 7.9% |
| aquarium | underwater animals | 60 | zero-shot text | 0.371 | 0.562 | 0.776 | 0.802 | 10.6% | 19.1% |
| aquarium | underwater animals | 60 | 1-shot text+fewshot | 0.330 | 0.496 | 0.785 | 0.795 | -68.4% | -2.6% |
| aquarium | underwater animals | 60 | 1-shot fewshot only | 0.025 | 0.049 | 0.348 | 0.755 | -69.2% | -17.8% |
| aquarium | underwater animals | 60 | 5-shot text+fewshot | 0.329 | 0.494 | 0.765 | 0.790 | -60.4% | 3.1% |
| aquarium | underwater animals | 60 | 5-shot fewshot only | 0.052 | 0.095 | 0.354 | 0.760 | -54.5% | -4.1% |
| bccd | medical microscopy | 68 | zero-shot text | 0.026 | 0.045 | 0.012 | 0.815 | -0.6% | 16.1% |
| bccd | medical microscopy | 68 | 1-shot adaptive | 0.181 | 0.411 | 0.551 | 0.710 | -11.5% | -3.3% |
| bccd | medical microscopy | 68 | 1-shot max(text,fewshot) | 0.181 | 0.411 | 0.551 | 0.710 | -11.5% | -3.3% |
| bccd | medical microscopy | 68 | 1-shot fewshot only | 0.181 | 0.411 | 0.550 | 0.710 | -11.5% | -3.3% |
| bccd | medical microscopy | 68 | 5-shot adaptive | 0.228 | 0.537 | 0.704 | 0.744 | 24.5% | 24.9% |
| bccd | medical microscopy | 68 | 5-shot max(text,fewshot) | 0.228 | 0.537 | 0.704 | 0.744 | 24.5% | 24.9% |
| bccd | medical microscopy | 68 | 5-shot fewshot only | 0.228 | 0.537 | 0.704 | 0.744 | 24.5% | 24.9% |
| bccd | medical microscopy | 68 | zero-shot text | 0.026 | 0.044 | 0.012 | 0.815 | -5.0% | 12.3% |
| bccd | medical microscopy | 68 | 1-shot text+exemplars | 0.089 | 0.190 | 0.783 | 0.758 | -104.1% | -104.1% |
| bccd | medical microscopy | 68 | 1-shot exemplars only | 0.089 | 0.190 | 0.783 | 0.758 | -104.1% | -104.1% |
| bccd | medical microscopy | 68 | 5-shot text+exemplars | 0.025 | 0.063 | 0.755 | 0.733 | -111.8% | -111.8% |
| bccd | medical microscopy | 68 | 5-shot exemplars only | 0.025 | 0.063 | 0.755 | 0.733 | -111.8% | -111.8% |
| bccd | medical microscopy | 68 | zero-shot text | 0.026 | 0.044 | 0.012 | 0.815 | -7.9% | 9.4% |
| bccd | medical microscopy | 68 | 1-shot text+fewshot | 0.214 | 0.442 | 0.747 | 0.724 | -43.2% | -10.8% |
| bccd | medical microscopy | 68 | 1-shot fewshot only | 0.214 | 0.442 | 0.747 | 0.724 | -43.0% | -10.8% |
| bccd | medical microscopy | 68 | 5-shot text+fewshot | 0.267 | 0.526 | 0.817 | 0.746 | 13.7% | 17.0% |
| bccd | medical microscopy | 68 | 5-shot fewshot only | 0.267 | 0.526 | 0.817 | 0.746 | 13.7% | 17.0% |
| vehicles | street / vehicles | 60 | zero-shot text | 0.510 | 0.629 | 0.650 | 0.882 | 3.0% | 3.5% |
| vehicles | street / vehicles | 60 | 1-shot adaptive | 0.507 | 0.625 | 0.650 | 0.882 | -13.9% | -7.6% |
| vehicles | street / vehicles | 60 | 1-shot max(text,fewshot) | 0.507 | 0.625 | 0.650 | 0.882 | -13.9% | -7.6% |
| vehicles | street / vehicles | 60 | 1-shot fewshot only | 0.126 | 0.136 | 0.150 | 0.930 | -11.6% | -8.4% |
| vehicles | street / vehicles | 60 | 5-shot adaptive | 0.495 | 0.621 | 0.650 | 0.882 | -4.2% | -1.9% |
| vehicles | street / vehicles | 60 | 5-shot max(text,fewshot) | 0.555 | 0.695 | 0.760 | 0.873 | -12.8% | 7.6% |
| vehicles | street / vehicles | 60 | 5-shot fewshot only | 0.204 | 0.274 | 0.570 | 0.836 | -11.6% | -4.9% |
| vehicles | street / vehicles | 60 | zero-shot text | 0.530 | 0.655 | 0.720 | 0.878 | -28.3% | -26.5% |
| vehicles | street / vehicles | 60 | 1-shot text+fewshot | 0.514 | 0.651 | 0.730 | 0.872 | -89.7% | -44.7% |
| vehicles | street / vehicles | 60 | 1-shot fewshot only | 0.119 | 0.143 | 0.170 | 0.890 | -82.9% | -45.3% |
| vehicles | street / vehicles | 60 | 5-shot text+fewshot | 0.586 | 0.713 | 0.860 | 0.869 | -88.9% | -25.2% |
| vehicles | street / vehicles | 60 | 5-shot fewshot only | 0.228 | 0.285 | 0.660 | 0.840 | -85.8% | -38.5% |