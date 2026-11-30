# Failure analysis — bccd_v4, 30-shot adaptive

Operating threshold 0.25: 1600 suggestions shown, 1381 ground-truth objects.

## Wrong suggestions

| type | count | share of shown |
|---|---|---|
| background | 287 | 17.9% |
| localization | 207 | 12.9% |
| other | 36 | 2.2% |
| class | 17 | 1.1% |
| duplicate | 16 | 1.0% |

## Missed objects

| reason | count | share of GT |
|---|---|---|
| never_found | 322 | 23.3% |
| low_score | 22 | 1.6% |

## Miss rate by object size (COCO buckets)

| size | objects | missed | miss rate |
|---|---|---|---|
| small | 12 | 3 | 25% |
| medium | 445 | 191 | 43% |
| large | 924 | 150 | 16% |

## Errors per class

| class | missed | localization | class confusion | duplicate | background |
|---|---|---|---|---|---|
| RBC | 285 | 138 | 4 | 2 | 232 |
| Platelets | 48 | 45 | 0 | 3 | 40 |
| WBC | 11 | 24 | 13 | 11 | 15 |

![](failure_breakdown.png)

![](confusion.png)

## Worst images

Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, red = background (nothing there), white outline = missed object.

**BloodImage_00074_jpg.rf.d76fb021c6e3ea3606b74b9f38a982da.jpg** — 25 errors (background 9, localization 6, other 4, class 1, never_found 5)

![](failures/img_252.jpg)

**BloodImage_00059_jpg.rf.ef31566ba8899bf8358f53c7ce29063c.jpg** — 21 errors (background 2, localization 9, class 1, other 2, never_found 7)

![](failures/img_19.jpg)

**BloodImage_00327_jpg.rf.421f505f875168babd109d8a26f2ec25.jpg** — 19 errors (background 18, never_found 1)

![](failures/img_99.jpg)

**BloodImage_00007_jpg.rf.7f3cae9502e84fc765fadf5c2c003c14.jpg** — 19 errors (localization 3, background 3, never_found 13)

![](failures/img_151.jpg)

**BloodImage_00156_jpg.rf.fe572186390c601ff6d64ae7c79ce5d1.jpg** — 19 errors (localization 8, background 6, duplicate 1, never_found 4)

![](failures/img_40.jpg)

**BloodImage_00224_jpg.rf.cb09b3e08c44e1027385f1e243a2de03.jpg** — 18 errors (localization 1, background 15, never_found 2)

![](failures/img_217.jpg)

**BloodImage_00124_jpg.rf.f6f4e0138db2ebd88cce18a056627c2d.jpg** — 18 errors (background 4, other 3, localization 5, duplicate 1, never_found 5)

![](failures/img_28.jpg)

**BloodImage_00268_jpg.rf.e1d8eccd1a77cadaeadebca867a24c62.jpg** — 17 errors (background 17)

![](failures/img_13.jpg)

**BloodImage_00041_jpg.rf.80dc89cfe56e555cef5aa8742dec9ed7.jpg** — 17 errors (localization 6, background 2, never_found 9)

![](failures/img_161.jpg)

**BloodImage_00037_jpg.rf.f10b2a6625522717d70040e245a43103.jpg** — 17 errors (localization 4, never_found 11, low_score 2)

![](failures/img_26.jpg)

**BloodImage_00064_jpg.rf.bf19df7bdde5d68567661f7a9d2d586e.jpg** — 16 errors (background 4, localization 4, other 2, class 1, never_found 5)

![](failures/img_210.jpg)

**BloodImage_00034_jpg.rf.2ffb51d919ecc92d369cffbfe88f41c3.jpg** — 16 errors (background 3, localization 2, class 2, never_found 9)

![](failures/img_82.jpg)

**BloodImage_00032_jpg.rf.99717e8579fd0c8d1fb28dfb5e96dae0.jpg** — 16 errors (background 2, localization 4, never_found 9, low_score 1)

![](failures/img_189.jpg)

**BloodImage_00147_jpg.rf.922f24aecdc26dd8165f897a4ee02826.jpg** — 15 errors (background 12, duplicate 1, localization 1, class 1)

![](failures/img_191.jpg)

**BloodImage_00200_jpg.rf.40a9a85811c5f4c96fee214db545fa87.jpg** — 15 errors (localization 3, background 9, never_found 3)

![](failures/img_109.jpg)

**BloodImage_00256_jpg.rf.94c1a3062aeebb1df2b67c20e0532932.jpg** — 14 errors (background 7, localization 3, other 1, never_found 3)

![](failures/img_168.jpg)
