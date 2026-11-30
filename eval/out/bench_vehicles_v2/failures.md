# Failure analysis — vehicles, 5-shot text+fewshot

Operating threshold 0.25: 479 suggestions shown, 100 ground-truth objects.

## Wrong suggestions

| type | count | share of shown |
|---|---|---|
| background | 149 | 31.1% |
| localization | 133 | 27.8% |
| other | 55 | 11.5% |
| class | 47 | 9.8% |
| duplicate | 9 | 1.9% |

## Missed objects

| reason | count | share of GT |
|---|---|---|
| low_score | 7 | 7.0% |
| never_found | 4 | 4.0% |
| confused | 3 | 3.0% |

## Miss rate by object size (COCO buckets)

| size | objects | missed | miss rate |
|---|---|---|---|
| small | 5 | 4 | 80% |
| medium | 23 | 4 | 17% |
| large | 72 | 6 | 8% |

## Errors per class

| class | missed | localization | class confusion | duplicate | background |
|---|---|---|---|---|---|
| Car | 10 | 80 | 18 | 8 | 84 |
| Motorcycle | 0 | 36 | 0 | 1 | 56 |
| Ambulance | 0 | 15 | 27 | 0 | 6 |
| Truck | 4 | 0 | 2 | 0 | 3 |
| Bus | 0 | 2 | 0 | 0 | 0 |

![](failure_breakdown.png)

![](confusion.png)

## Worst images

Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, red = background (nothing there), white outline = missed object.

**819003a2f313a857_jpg.rf.QJd2vDZAqD1pPRtYPvNL.jpg** — 25 errors (other 11, duplicate 1, localization 7, background 5, low_score 1)

![](failures/img_191.jpg)

**819003a2f313a857_jpg.rf.975b1354c62379d93032d9ddd3a216c1.jpg** — 25 errors (other 11, duplicate 1, localization 7, background 5, low_score 1)

![](failures/img_105.jpg)

**61940061f7f0f8a8_jpg.rf.18dcdaaffe05310df526c1d9ac9405ac.jpg** — 19 errors (localization 8, background 8, other 2, class 1)

![](failures/img_19.jpg)

**fe64277a355adbc1_jpg.rf.fabff45c8703e6fb44aeca38ef50ea26.jpg** — 15 errors (background 14, localization 1)

![](failures/img_208.jpg)

**e6fc8c3669e7c657_jpg.rf.0cc9fcb5fe2ef6bca58a2e51b0ab205b.jpg** — 14 errors (background 12, class 1, localization 1)

![](failures/img_6.jpg)

**a427d2734cc7e939_jpg.rf.mew9bctJDZDUepI9WxXw.jpg** — 14 errors (localization 10, background 2, never_found 2)

![](failures/img_237.jpg)

**e46a1707296e5434_jpg.rf.720ca33720ad650b9a13649acdf517cd.jpg** — 13 errors (background 8, localization 3, class 2)

![](failures/img_67.jpg)

**7eeea1eb06c7de4f_jpg.rf.4GAdHi7m5KjLwq0Mb62h.jpg** — 12 errors (duplicate 1, localization 6, background 5)

![](failures/img_51.jpg)

**632bd6855da8a1ea_jpg.rf.7e1a24e9a34bd44621c9640a49738e91.jpg** — 12 errors (other 3, background 5, class 2, localization 2)

![](failures/img_96.jpg)

**be613907a0a28d0a_jpg.rf.ZdCMQrygPhXUH6NPwbgD.jpg** — 11 errors (background 8, localization 1, other 2)

![](failures/img_178.jpg)

**11b0e2dddc393e74_jpg.rf.58418e3bb1d6a4f0232dbce9bc7dde39.jpg** — 11 errors (localization 7, background 3, class 1)

![](failures/img_76.jpg)

**3a2a06b1d3705da9_jpg.rf.2d7bec38f174007fdee862e87a0681be.jpg** — 11 errors (localization 5, duplicate 2, never_found 2, low_score 2)

![](failures/img_29.jpg)

**96fa09e7f79763dc_jpg.rf.RzdNdxT5bnlgUfDD9dIW.jpg** — 9 errors (background 8, class 1)

![](failures/img_167.jpg)

**c4eeaa22024b4359_jpg.rf.ab895f04dfef661552c21225c2c1395b.jpg** — 9 errors (background 7, class 1, other 1)

![](failures/img_174.jpg)

**38a29a2b08ad3603_jpg.rf.VEzr25xgqJfUEzpMgeDK.jpg** — 9 errors (localization 7, background 1, duplicate 1)

![](failures/img_157.jpg)

**91173b5d90e594b4_jpg.rf.NaJmTaK8TLqlnRRBaWBl.jpg** — 8 errors (background 7, localization 1)

![](failures/img_131.jpg)
