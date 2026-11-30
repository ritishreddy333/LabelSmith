# Effort saved — Blood cells

## A) Measured in the app

Excluded image ids (e.g. warm-up): 3, 13.

| group | images | objects | s / image | s / object | actions / object |
|---|---|---|---|---|---|
| manual | 9 | 213 | 98.3 | 4.15 | 1.20 |
| ai | 9 | 187 | 73.2 | 3.52 | 0.58 |

Per block, in working order (the learning effect of the annotator and of the AI shows here):

| block | mode | images | objects | s / object |
|---|---|---|---|---|
| 1 | manual | 4 | 89 | 4.92 |
| 2 | ai | 5 | 101 | 4.79 |
| 3 | manual | 5 | 124 | 3.60 |
| 4 | ai | 4 | 86 | 2.03 |

Speed-up of each AI block over the manual block just before it: blocks 1→2: 1.03×, blocks 3→4: 1.77×.

**Speed-up per object: 1.18×** (bootstrap 95% CI 0.79–1.95); time saved: **15%**.

## B) Simulated correction cost

Images: 9, objects: 187. A suggestion with IoU ≥ 0.8 to the final object counts as correct as-is; model waiting time 7.15 s/image is included.

|  | threshold | AI-assisted (s) | manual (s) | time saved | speed-up |
|---|---|---|---|---|---|
| at project threshold | 0.50 | 535 | 1309 | 59.1% | 2.45× |
| best threshold | 0.05 | 535 | 1309 | 59.1% | 2.45× |

Operations at the project threshold: adjust 1, delete 67, draw_box 30, verify 156

Action costs (s): draw_box = 7 (Papadopoulos et al. 2017), draw_polygon = 79 (Lin et al. 2014 (COCO)), verify = 1 (assumed), delete = 1.5 (assumed), relabel = 2 (assumed), adjust_box = 3.5 (assumed), adjust_polygon = 10 (assumed)

Sensitivity: with the traditional drawing cost of 25.5 s/box (Su et al. 2012, as reported by Papadopoulos et al. 2017) instead of 7 s, savings are 77.1%.

![](effort_vs_threshold.png)
