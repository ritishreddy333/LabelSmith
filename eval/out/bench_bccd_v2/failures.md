# Failure analysis — bccd, 5-shot text+fewshot

Operating threshold 0.25: 1519 suggestions shown, 902 ground-truth objects.

## Wrong suggestions

| type | count | share of shown |
|---|---|---|
| localization | 359 | 23.6% |
| background | 334 | 22.0% |
| duplicate | 59 | 3.9% |
| other | 17 | 1.1% |
| class | 13 | 0.9% |

## Missed objects

| reason | count | share of GT |
|---|---|---|
| never_found | 154 | 17.1% |
| low_score | 10 | 1.1% |
| confused | 1 | 0.1% |

## Miss rate by object size (COCO buckets)

| size | objects | missed | miss rate |
|---|---|---|---|
| small | 5 | 3 | 60% |
| medium | 274 | 95 | 35% |
| large | 623 | 67 | 11% |

## Errors per class

| class | missed | localization | class confusion | duplicate | background |
|---|---|---|---|---|---|
| RBC | 124 | 223 | 7 | 49 | 240 |
| Platelets | 33 | 94 | 1 | 2 | 90 |
| WBC | 8 | 42 | 5 | 8 | 4 |

![](failure_breakdown.png)

![](confusion.png)

## Worst images

Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, red = background (nothing there), white outline = missed object.

**BloodImage_00057_jpg.rf.f7f41df6357d9be574288e87bf5a48d7.jpg** — 36 errors (localization 22, background 6, duplicate 1, class 1, other 2, never_found 4)

![](failures/img_62.jpg)

**BloodImage_00263_jpg.rf.1836ce652322fbd8d57ba81f0008e694.jpg** — 36 errors (localization 17, background 13, other 1, never_found 5)

![](failures/img_3.jpg)

**BloodImage_00004_jpg.rf.5abe41b92c2d446545da27876795e4ec.jpg** — 33 errors (localization 16, duplicate 1, class 2, background 7, other 1, never_found 6)

![](failures/img_19.jpg)

**BloodImage_00075_jpg.rf.61ef0160b81e5058d559b0cd90050820.jpg** — 32 errors (background 23, localization 5, duplicate 3, never_found 1)

![](failures/img_39.jpg)

**BloodImage_00076_jpg.rf.8f437a1c177a8400c0a4343ffce1935f.jpg** — 31 errors (background 12, localization 12, duplicate 1, class 2, never_found 4)

![](failures/img_33.jpg)

**BloodImage_00050_jpg.rf.41b081af31e41aec98eb77297ced3caa.jpg** — 30 errors (localization 13, background 14, other 1, never_found 2)

![](failures/img_26.jpg)

**BloodImage_00070_jpg.rf.b4fb3f14cc12d19aa8e7d2282fea7617.jpg** — 29 errors (background 15, localization 8, other 1, duplicate 1, class 2, never_found 2)

![](failures/img_51.jpg)

**BloodImage_00127_jpg.rf.3f6dcb7c8f7c879500ca02ca0cf0560b.jpg** — 26 errors (localization 12, background 11, never_found 3)

![](failures/img_35.jpg)

**BloodImage_00410_jpg.rf.ebc1cae591fa39c4465095853a64b1f7.jpg** — 26 errors (localization 19, background 3, never_found 4)

![](failures/img_69.jpg)

**BloodImage_00270_jpg.rf.e495ce06a313608e169c9720480c4cc7.jpg** — 23 errors (background 18, localization 2, other 1, never_found 2)

![](failures/img_63.jpg)

**BloodImage_00259_jpg.rf.da944c073232164e4ccae44e6b183860.jpg** — 22 errors (background 10, localization 6, duplicate 1, never_found 5)

![](failures/img_54.jpg)

**BloodImage_00258_jpg.rf.f0081a194a94d488b855f6f9692d8c74.jpg** — 21 errors (background 17, localization 4)

![](failures/img_64.jpg)

**BloodImage_00021_jpg.rf.a5330c5a9f79a73c6e526244171cf77b.jpg** — 21 errors (duplicate 2, localization 11, background 1, never_found 6, low_score 1)

![](failures/img_48.jpg)

**BloodImage_00228_jpg.rf.111186a1cfd183edefe928d8d0205179.jpg** — 19 errors (background 10, localization 3, other 1, never_found 5)

![](failures/img_8.jpg)

**BloodImage_00104_jpg.rf.2ec5cb75581036d33efb68c2898f15f1.jpg** — 19 errors (localization 10, background 2, never_found 7)

![](failures/img_12.jpg)

**BloodImage_00130_jpg.rf.957bac5f70900739553002f2785a05f6.jpg** — 18 errors (background 8, localization 7, duplicate 3)

![](failures/img_31.jpg)
