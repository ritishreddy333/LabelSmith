# Failure analysis — bccd, 5-shot adaptive

Operating threshold 0.25: 1034 suggestions shown, 902 ground-truth objects.

## Wrong suggestions

| type | count | share of shown |
|---|---|---|
| background | 229 | 22.1% |
| localization | 141 | 13.6% |
| other | 14 | 1.4% |
| class | 12 | 1.2% |
| duplicate | 3 | 0.3% |

## Missed objects

| reason | count | share of GT |
|---|---|---|
| never_found | 251 | 27.8% |
| low_score | 14 | 1.6% |
| confused | 2 | 0.2% |

## Miss rate by object size (COCO buckets)

| size | objects | missed | miss rate |
|---|---|---|---|
| small | 5 | 3 | 60% |
| medium | 274 | 135 | 49% |
| large | 623 | 129 | 21% |

## Errors per class

| class | missed | localization | class confusion | duplicate | background |
|---|---|---|---|---|---|
| RBC | 225 | 116 | 6 | 0 | 164 |
| Platelets | 33 | 20 | 1 | 0 | 61 |
| WBC | 9 | 5 | 5 | 3 | 4 |

![](failure_breakdown.png)

![](confusion.png)

## Worst images

Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, red = background (nothing there), white outline = missed object.

**BloodImage_00057_jpg.rf.f7f41df6357d9be574288e87bf5a48d7.jpg** — 23 errors (localization 6, background 6, class 1, other 1, never_found 9)

![](failures/img_62.jpg)

**BloodImage_00004_jpg.rf.5abe41b92c2d446545da27876795e4ec.jpg** — 21 errors (localization 7, other 1, class 1, background 3, never_found 9)

![](failures/img_19.jpg)

**BloodImage_00021_jpg.rf.a5330c5a9f79a73c6e526244171cf77b.jpg** — 20 errors (localization 6, background 1, never_found 12, low_score 1)

![](failures/img_48.jpg)

**BloodImage_00070_jpg.rf.b4fb3f14cc12d19aa8e7d2282fea7617.jpg** — 19 errors (background 9, localization 3, class 2, never_found 4, confused 1)

![](failures/img_51.jpg)

**BloodImage_00050_jpg.rf.41b081af31e41aec98eb77297ced3caa.jpg** — 18 errors (background 9, localization 5, never_found 4)

![](failures/img_26.jpg)

**BloodImage_00263_jpg.rf.1836ce652322fbd8d57ba81f0008e694.jpg** — 18 errors (localization 6, other 1, background 5, never_found 5, low_score 1)

![](failures/img_3.jpg)

**BloodImage_00228_jpg.rf.111186a1cfd183edefe928d8d0205179.jpg** — 17 errors (background 6, other 1, localization 3, never_found 7)

![](failures/img_8.jpg)

**BloodImage_00270_jpg.rf.e495ce06a313608e169c9720480c4cc7.jpg** — 17 errors (background 14, other 1, never_found 2)

![](failures/img_63.jpg)

**BloodImage_00259_jpg.rf.da944c073232164e4ccae44e6b183860.jpg** — 17 errors (background 8, localization 3, never_found 6)

![](failures/img_54.jpg)

**BloodImage_00104_jpg.rf.2ec5cb75581036d33efb68c2898f15f1.jpg** — 16 errors (localization 4, duplicate 1, background 2, never_found 9)

![](failures/img_12.jpg)

**BloodImage_00075_jpg.rf.61ef0160b81e5058d559b0cd90050820.jpg** — 16 errors (background 12, localization 1, never_found 3)

![](failures/img_39.jpg)

**BloodImage_00127_jpg.rf.3f6dcb7c8f7c879500ca02ca0cf0560b.jpg** — 15 errors (localization 3, background 7, never_found 5)

![](failures/img_35.jpg)

**BloodImage_00277_jpg.rf.e03e8b0cb7ba4887ccf226faffa039ea.jpg** — 15 errors (localization 5, background 1, other 1, never_found 8)

![](failures/img_66.jpg)

**BloodImage_00110_jpg.rf.0d0e768475c16aaca2b7cd8d88647bef.jpg** — 14 errors (localization 4, background 2, class 1, never_found 7)

![](failures/img_4.jpg)

**BloodImage_00076_jpg.rf.8f437a1c177a8400c0a4343ffce1935f.jpg** — 14 errors (background 4, localization 3, class 2, never_found 5)

![](failures/img_33.jpg)

**BloodImage_00026_jpg.rf.7937b64ebbc36c4e543219b113a85501.jpg** — 14 errors (localization 3, background 2, never_found 9)

![](failures/img_27.jpg)
