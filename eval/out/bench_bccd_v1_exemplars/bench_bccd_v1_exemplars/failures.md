# Failure analysis — bccd, 1-shot text+exemplars

Operating threshold 0.25: 6800 suggestions shown, 902 ground-truth objects.

## Wrong suggestions

| type | count | share of shown |
|---|---|---|
| background | 2964 | 43.6% |
| other | 2036 | 29.9% |
| localization | 724 | 10.6% |
| class | 347 | 5.1% |
| duplicate | 23 | 0.3% |

## Missed objects

| reason | count | share of GT |
|---|---|---|
| never_found | 115 | 12.7% |
| confused | 63 | 7.0% |
| low_score | 18 | 2.0% |

## Miss rate by object size (COCO buckets)

| size | objects | missed | miss rate |
|---|---|---|---|
| small | 5 | 2 | 40% |
| medium | 274 | 79 | 29% |
| large | 623 | 115 | 18% |

## Errors per class

| class | missed | localization | class confusion | duplicate | background |
|---|---|---|---|---|---|
| Platelets | 20 | 355 | 274 | 17 | 2313 |
| RBC | 124 | 326 | 60 | 6 | 636 |
| WBC | 52 | 43 | 13 | 0 | 15 |

![](failure_breakdown.png)

![](confusion.png)

## Worst images

Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, red = background (nothing there), white outline = missed object.

**BloodImage_00021_jpg.rf.a5330c5a9f79a73c6e526244171cf77b.jpg** — 111 errors (background 40, other 35, localization 16, class 4, duplicate 1, confused 3, never_found 12)

![](failures/img_48.jpg)

**BloodImage_00057_jpg.rf.f7f41df6357d9be574288e87bf5a48d7.jpg** — 109 errors (background 51, localization 20, other 25, class 3, never_found 8, confused 2)

![](failures/img_62.jpg)

**BloodImage_00004_jpg.rf.5abe41b92c2d446545da27876795e4ec.jpg** — 105 errors (other 24, background 53, localization 18, class 1, never_found 7, confused 1, low_score 1)

![](failures/img_19.jpg)

**BloodImage_00127_jpg.rf.3f6dcb7c8f7c879500ca02ca0cf0560b.jpg** — 103 errors (background 73, localization 11, other 12, class 2, never_found 5)

![](failures/img_35.jpg)

**BloodImage_00258_jpg.rf.f0081a194a94d488b855f6f9692d8c74.jpg** — 101 errors (localization 14, class 3, background 74, other 8, never_found 1, confused 1)

![](failures/img_64.jpg)

**BloodImage_00110_jpg.rf.0d0e768475c16aaca2b7cd8d88647bef.jpg** — 101 errors (background 46, other 37, localization 9, class 2, never_found 5, confused 2)

![](failures/img_4.jpg)

**BloodImage_00107_jpg.rf.00b6520c219ea6e922de40ca6bfa4009.jpg** — 100 errors (background 43, duplicate 1, localization 14, other 29, class 6, confused 3, never_found 4)

![](failures/img_0.jpg)

**BloodImage_00123_jpg.rf.95abb6aab1bd67cf8339c23c060f4329.jpg** — 98 errors (background 63, other 21, class 1, localization 9, never_found 4)

![](failures/img_42.jpg)

**BloodImage_00277_jpg.rf.e03e8b0cb7ba4887ccf226faffa039ea.jpg** — 98 errors (class 6, localization 19, background 34, other 32, never_found 6, confused 1)

![](failures/img_66.jpg)

**BloodImage_00130_jpg.rf.957bac5f70900739553002f2785a05f6.jpg** — 97 errors (background 60, localization 8, other 23, class 3, never_found 2, confused 1)

![](failures/img_31.jpg)

**BloodImage_00270_jpg.rf.e495ce06a313608e169c9720480c4cc7.jpg** — 96 errors (background 66, other 15, localization 11, class 3, low_score 1)

![](failures/img_63.jpg)

**BloodImage_00187_jpg.rf.b7313efba5142b0ab554bf9858174c2e.jpg** — 96 errors (class 3, background 54, other 19, duplicate 1, localization 17, confused 1, low_score 1)

![](failures/img_57.jpg)

**BloodImage_00315_jpg.rf.2474ef08d570f6ce69c5987c05fc83e0.jpg** — 96 errors (background 46, other 35, localization 7, class 4, never_found 3, confused 1)

![](failures/img_7.jpg)

**BloodImage_00017_jpg.rf.6ea3d63ae24abe3c42a9b6192dbba5a4.jpg** — 96 errors (duplicate 1, background 41, other 26, localization 15, class 6, confused 2, never_found 4, low_score 1)

![](failures/img_36.jpg)

**BloodImage_00050_jpg.rf.41b081af31e41aec98eb77297ced3caa.jpg** — 95 errors (background 62, other 15, class 2, localization 12, duplicate 1, never_found 3)

![](failures/img_26.jpg)

**BloodImage_00281_jpg.rf.7f42dc6a75ba1e4fbcd0b2a2f5301f13.jpg** — 95 errors (background 55, other 30, class 7, never_found 1, confused 2)

![](failures/img_28.jpg)
