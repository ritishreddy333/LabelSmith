# Failure analysis — Blood cells

Operating threshold 0.50: 224 suggestions shown, 187 ground-truth objects.

## Wrong suggestions

| type | count | share of shown |
|---|---|---|
| localization | 51 | 22.8% |
| background | 10 | 4.5% |
| class | 3 | 1.3% |
| other | 2 | 0.9% |
| duplicate | 1 | 0.4% |

## Missed objects

| reason | count | share of GT |
|---|---|---|
| never_found | 30 | 16.0% |

## Miss rate by object size (COCO buckets)

| size | objects | missed | miss rate |
|---|---|---|---|
| small | 8 | 4 | 50% |
| medium | 80 | 11 | 14% |
| large | 99 | 15 | 15% |

## Errors per class

| class | missed | localization | class confusion | duplicate | background |
|---|---|---|---|---|---|
| RBC | 25 | 32 | 0 | 0 | 2 |
| WBC | 0 | 18 | 3 | 1 | 3 |
| Platelets | 5 | 1 | 0 | 0 | 5 |

![](failure_breakdown.png)

![](confusion.png)

## Worst images

Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, red = background (nothing there), white outline = missed object.

**BloodImage_00133_jpg.rf.4f9b4435c673ed96c9deeb985c805d24.jpg** — 22 errors (localization 8, class 2, other 1, background 4, never_found 7)

![](failures/img_11.jpg)

**BloodImage_00113_jpg.rf.250f3f0288ad89f4f961529434d99713.jpg** — 19 errors (localization 14, background 3, other 1, class 1)

![](failures/img_9.jpg)

**BloodImage_00112_jpg.rf.e4b507506c4a70882bb23cb743061a66.jpg** — 17 errors (localization 6, never_found 11)

![](failures/img_8.jpg)

**BloodImage_00241_jpg.rf.00d6593ca59122287542bf819f62fb43.jpg** — 13 errors (localization 5, duplicate 1, never_found 7)

![](failures/img_20.jpg)

**BloodImage_00235_jpg.rf.6028248c6b2b38ea0d4045d289d56ca3.jpg** — 10 errors (localization 6, never_found 4)

![](failures/img_19.jpg)

**BloodImage_00134_jpg.rf.f026a98ce4257048a617a01c70aac485.jpg** — 6 errors (background 3, localization 2, never_found 1)

![](failures/img_12.jpg)

**BloodImage_00120_jpg.rf.01566ae891eda007b18994a74255367c.jpg** — 4 errors (localization 4)

![](failures/img_10.jpg)

**BloodImage_00254_jpg.rf.3783a73c7c92da8010897e8fb9d14448.jpg** — 3 errors (localization 3)

![](failures/img_21.jpg)

**BloodImage_00265_jpg.rf.acdcdc5c22ee42608c69240af0c5d732.jpg** — 3 errors (localization 3)

![](failures/img_22.jpg)
