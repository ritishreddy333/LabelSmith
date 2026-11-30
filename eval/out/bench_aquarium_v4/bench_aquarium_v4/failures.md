# Failure analysis — aquarium_v4, zero-shot text

Operating threshold 0.25: 532 suggestions shown, 340 ground-truth objects.

## Wrong suggestions

| type | count | share of shown |
|---|---|---|
| background | 219 | 41.2% |
| localization | 49 | 9.2% |
| class | 31 | 5.8% |
| other | 4 | 0.8% |

## Missed objects

| reason | count | share of GT |
|---|---|---|
| never_found | 59 | 17.4% |
| confused | 38 | 11.2% |
| low_score | 14 | 4.1% |

## Miss rate by object size (COCO buckets)

| size | objects | missed | miss rate |
|---|---|---|---|
| small | 33 | 16 | 48% |
| medium | 219 | 74 | 34% |
| large | 88 | 21 | 24% |

## Errors per class

| class | missed | localization | class confusion | duplicate | background |
|---|---|---|---|---|---|
| fish | 23 | 15 | 21 | 0 | 179 |
| jellyfish | 32 | 30 | 0 | 0 | 21 |
| shark | 23 | 0 | 3 | 0 | 4 |
| puffin | 23 | 0 | 0 | 0 | 1 |
| penguin | 3 | 2 | 4 | 0 | 6 |
| stingray | 6 | 2 | 3 | 0 | 3 |
| starfish | 1 | 0 | 0 | 0 | 5 |

![](failure_breakdown.png)

![](confusion.png)

## Worst images

Legend: green = correct, orange = poor localisation, purple = wrong class, blue = duplicate, red = background (nothing there), white outline = missed object.

**IMG_2411_jpeg_jpg.rf.cf9cba2902a630b7318b7371961019f2.jpg** — 32 errors (class 5, localization 4, background 6, confused 5, never_found 10, low_score 2)

![](failures/img_103.jpg)

**IMG_2505_jpeg_jpg.rf.80b66eff8289099cdc00ac2a9e3be289.jpg** — 26 errors (background 22, localization 1, class 1, confused 1, never_found 1)

![](failures/img_58.jpg)

**IMG_8591_MOV-1_jpg.rf.ef942b91b58bbe0ee05bac3e43b3e576.jpg** — 24 errors (localization 9, background 7, never_found 8)

![](failures/img_114.jpg)

**IMG_8341_jpg.rf.2bda2b9be27c60dc4eae9740a1a515ca.jpg** — 24 errors (background 22, localization 2)

![](failures/img_15.jpg)

**IMG_2425_jpeg_jpg.rf.2a1288759e921393a1dccd01c7f002ba.jpg** — 23 errors (class 7, background 6, other 1, never_found 2, confused 7)

![](failures/img_13.jpg)

**IMG_2464_jpeg_jpg.rf.3a22c426b1abcea19a7d5e5f67f63c1b.jpg** — 22 errors (localization 9, background 2, low_score 1, never_found 10)

![](failures/img_28.jpg)

**IMG_2424_jpeg_jpg.rf.dc4df3394fa5703c358e0cb366d5c697.jpg** — 22 errors (localization 1, class 4, background 11, confused 4, never_found 2)

![](failures/img_107.jpg)

**IMG_8530_jpg.rf.1009d11596f29cf04dc40e1f4dbc8af5.jpg** — 19 errors (background 15, never_found 2, confused 2)

![](failures/img_8.jpg)

**IMG_2457_jpeg_jpg.rf.b3a11be0707133ffb2490df501d1dae0.jpg** — 16 errors (background 10, class 2, localization 2, confused 2)

![](failures/img_92.jpg)

**IMG_8582_MOV-4_jpg.rf.42b71fdd90ef50c731376565251b745c.jpg** — 13 errors (background 13)

![](failures/img_31.jpg)

**IMG_8595_MOV-1_jpg.rf.805747b44de898fbda962f66d4f29107.jpg** — 13 errors (localization 8, background 4, never_found 1)

![](failures/img_72.jpg)

**IMG_2491_jpeg_jpg.rf.bb48adaa00703e8323e0a967ccac18fe.jpg** — 12 errors (background 2, localization 2, never_found 8)

![](failures/img_88.jpg)

**IMG_2531_jpeg_jpg.rf.103b51095ba9eaca52a243de358020fd.jpg** — 11 errors (background 9, class 1, confused 1)

![](failures/img_3.jpg)

**IMG_8512_MOV-1_jpg.rf.7974da305dcca93ea9ee5b087d764fda.jpg** — 11 errors (other 1, background 10)

![](failures/img_47.jpg)

**IMG_2523_jpeg_jpg.rf.a8e2f7de69f84392db95a480a960d2bf.jpg** — 10 errors (low_score 6, never_found 3, confused 1)

![](failures/img_85.jpg)

**IMG_8535_MOV-5_jpg.rf.06ba5868fe8401a431f97ad424a41a15.jpg** — 10 errors (class 3, background 2, other 1, low_score 1, confused 3)

![](failures/img_22.jpg)
