# Failure analysis — aquarium, zero-shot text

Operating threshold 0.25: 680 suggestions shown, 353 ground-truth objects.

## Wrong suggestions

| type | count | share of shown |
|---|---|---|
| background | 262 | 38.5% |
| localization | 97 | 14.3% |
| class | 33 | 4.9% |
| other | 12 | 1.8% |
| duplicate | 2 | 0.3% |

## Missed objects

| reason | count | share of GT |
|---|---|---|
| confused | 37 | 10.5% |
| low_score | 24 | 6.8% |
| never_found | 18 | 5.1% |

## Miss rate by object size (COCO buckets)

| size | objects | missed | miss rate |
|---|---|---|---|
| small | 33 | 15 | 45% |
| medium | 228 | 46 | 20% |
| large | 92 | 18 | 20% |

## Errors per class

| class | missed | localization | class confusion | duplicate | background |
|---|---|---|---|---|---|
| fish | 15 | 25 | 23 | 2 | 176 |
| jellyfish | 10 | 55 | 0 | 0 | 43 |
| penguin | 6 | 15 | 4 | 0 | 29 |
| shark | 24 | 0 | 3 | 0 | 4 |
| puffin | 19 | 1 | 0 | 0 | 1 |
| stingray | 4 | 1 | 3 | 0 | 4 |
| starfish | 1 | 0 | 0 | 0 | 5 |

![](failure_breakdown.png)

![](confusion.png)

## Worst images

Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, red = background (nothing there), white outline = missed object.

**IMG_2345_jpeg_jpg.rf.b0f3ee91d89f6d223cef92fe987549a3.jpg** — 38 errors (background 23, localization 12, never_found 3)

![](failures/img_99.jpg)

**IMG_2505_jpeg_jpg.rf.80b66eff8289099cdc00ac2a9e3be289.jpg** — 32 errors (background 26, localization 3, class 1, confused 1, never_found 1)

![](failures/img_58.jpg)

**IMG_2411_jpeg_jpg.rf.cf9cba2902a630b7318b7371961019f2.jpg** — 31 errors (class 5, localization 5, background 8, other 1, confused 5, never_found 3, low_score 4)

![](failures/img_103.jpg)

**IMG_2425_jpeg_jpg.rf.2a1288759e921393a1dccd01c7f002ba.jpg** — 28 errors (class 8, background 6, other 3, localization 2, never_found 1, confused 7, low_score 1)

![](failures/img_13.jpg)

**IMG_2464_jpeg_jpg.rf.3a22c426b1abcea19a7d5e5f67f63c1b.jpg** — 27 errors (localization 16, background 9, never_found 1, low_score 1)

![](failures/img_28.jpg)

**IMG_8341_jpg.rf.2bda2b9be27c60dc4eae9740a1a515ca.jpg** — 26 errors (background 24, localization 2)

![](failures/img_15.jpg)

**IMG_2424_jpeg_jpg.rf.dc4df3394fa5703c358e0cb366d5c697.jpg** — 24 errors (localization 2, class 4, background 13, other 1, confused 4)

![](failures/img_107.jpg)

**IMG_8591_MOV-1_jpg.rf.ef942b91b58bbe0ee05bac3e43b3e576.jpg** — 24 errors (localization 11, background 13)

![](failures/img_114.jpg)

**IMG_2491_jpeg_jpg.rf.bb48adaa00703e8323e0a967ccac18fe.jpg** — 21 errors (background 6, localization 8, low_score 5, never_found 2)

![](failures/img_88.jpg)

**IMG_2457_jpeg_jpg.rf.b3a11be0707133ffb2490df501d1dae0.jpg** — 19 errors (background 11, class 2, localization 3, duplicate 1, confused 2)

![](failures/img_92.jpg)

**IMG_8595_MOV-1_jpg.rf.805747b44de898fbda962f66d4f29107.jpg** — 19 errors (localization 12, background 7)

![](failures/img_72.jpg)

**IMG_2531_jpeg_jpg.rf.103b51095ba9eaca52a243de358020fd.jpg** — 15 errors (background 13, class 1, confused 1)

![](failures/img_3.jpg)

**IMG_2583_jpeg_jpg.rf.6a2f03994e45a5b54fc6d5df9a00d5c0.jpg** — 12 errors (class 2, other 3, background 4, confused 2, never_found 1)

![](failures/img_52.jpg)

**IMG_2428_jpeg_jpg.rf.f427a5bf18435b542928af62bddb5ef3.jpg** — 11 errors (class 2, background 5, localization 2, other 1, confused 1)

![](failures/img_111.jpg)

**IMG_8512_MOV-1_jpg.rf.7974da305dcca93ea9ee5b087d764fda.jpg** — 11 errors (other 1, background 10)

![](failures/img_47.jpg)

**IMG_2523_jpeg_jpg.rf.a8e2f7de69f84392db95a480a960d2bf.jpg** — 10 errors (low_score 6, never_found 3, confused 1)

![](failures/img_85.jpg)
