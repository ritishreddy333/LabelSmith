# Failure analysis — vehicles_v4, 5-shot max

Operating threshold 0.25: 245 suggestions shown, 101 ground-truth objects.

## Wrong suggestions

| type | count | share of shown |
|---|---|---|
| background | 79 | 32.2% |
| class | 39 | 15.9% |
| localization | 25 | 10.2% |
| other | 22 | 9.0% |
| duplicate | 1 | 0.4% |

## Missed objects

| reason | count | share of GT |
|---|---|---|
| never_found | 17 | 16.8% |
| confused | 4 | 4.0% |
| low_score | 1 | 1.0% |

## Miss rate by object size (COCO buckets)

| size | objects | missed | miss rate |
|---|---|---|---|
| small | 6 | 5 | 83% |
| medium | 25 | 11 | 44% |
| large | 70 | 6 | 9% |

## Errors per class

| class | missed | localization | class confusion | duplicate | background |
|---|---|---|---|---|---|
| Car | 19 | 13 | 16 | 0 | 44 |
| Motorcycle | 1 | 12 | 0 | 1 | 25 |
| Ambulance | 0 | 0 | 21 | 0 | 6 |
| Truck | 2 | 0 | 2 | 0 | 3 |
| Bus | 0 | 0 | 0 | 0 | 1 |

![](failure_breakdown.png)

![](confusion.png)

## Worst images

Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, red = background (nothing there), white outline = missed object.

**819003a2f313a857_jpg.rf.QJd2vDZAqD1pPRtYPvNL.jpg** — 12 errors (other 7, background 2, localization 2, never_found 1)

![](failures/img_191.jpg)

**819003a2f313a857_jpg.rf.975b1354c62379d93032d9ddd3a216c1.jpg** — 12 errors (other 7, background 2, localization 2, never_found 1)

![](failures/img_105.jpg)

**a427d2734cc7e939_jpg.rf.mew9bctJDZDUepI9WxXw.jpg** — 12 errors (localization 3, background 2, never_found 6, confused 1)

![](failures/img_237.jpg)

**e46a1707296e5434_jpg.rf.720ca33720ad650b9a13649acdf517cd.jpg** — 11 errors (background 7, localization 2, class 1, confused 1)

![](failures/img_67.jpg)

**fe64277a355adbc1_jpg.rf.fabff45c8703e6fb44aeca38ef50ea26.jpg** — 10 errors (background 10)

![](failures/img_208.jpg)

**3a2a06b1d3705da9_jpg.rf.2d7bec38f174007fdee862e87a0681be.jpg** — 9 errors (localization 2, never_found 7)

![](failures/img_29.jpg)

**e6fc8c3669e7c657_jpg.rf.0cc9fcb5fe2ef6bca58a2e51b0ab205b.jpg** — 8 errors (background 7, class 1)

![](failures/img_6.jpg)

**61940061f7f0f8a8_jpg.rf.18dcdaaffe05310df526c1d9ac9405ac.jpg** — 6 errors (localization 2, background 2, class 1, other 1)

![](failures/img_19.jpg)

**91173b5d90e594b4_jpg.rf.NaJmTaK8TLqlnRRBaWBl.jpg** — 5 errors (background 5)

![](failures/img_131.jpg)

**6f276e419bd817e1_jpg.rf.3671f9cb028c749c0caa3d9a71c6e6ff.jpg** — 5 errors (class 2, localization 3)

![](failures/img_32.jpg)

**96fa09e7f79763dc_jpg.rf.RzdNdxT5bnlgUfDD9dIW.jpg** — 5 errors (background 3, class 1, localization 1)

![](failures/img_167.jpg)

**c4eeaa22024b4359_jpg.rf.ab895f04dfef661552c21225c2c1395b.jpg** — 5 errors (background 4, class 1)

![](failures/img_174.jpg)

**94003454cbe9f9ca_jpg.rf.2d2731321c576ed27a263aedffc2a700.jpg** — 5 errors (background 4, localization 1)

![](failures/img_26.jpg)

**71cc934013f02bfe_jpg.rf.38bd90e5292738c592909a16a2fef79e.jpg** — 4 errors (background 2, class 2)

![](failures/img_39.jpg)

**7fa18bd0fbca2fe8_jpg.rf.4fb47fbdee76df27d26a959dc6121b51.jpg** — 4 errors (class 1, other 3)

![](failures/img_58.jpg)

**632bd6855da8a1ea_jpg.rf.7e1a24e9a34bd44621c9640a49738e91.jpg** — 4 errors (other 1, background 1, class 2)

![](failures/img_96.jpg)
