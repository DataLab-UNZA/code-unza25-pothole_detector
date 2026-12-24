# False marker filter: training record

A small program that learns from a person's photo checks to spot map markers whose close-up photo shows no road damage. It works after detection: the detector, the published runs and the 15 m merging are unchanged. **Status on December 24, 2026: tested, not yet in use on the map.**

## Photos and answers
- `../photo_checks/shown_markers-20261224.csv` (check 2, 416 photos), `../photo_checks/shown_markers_check_3-20261224.csv` (check 3, 450 new photos and 50 repeats). Together 866 different markers from 26 trips; 750 were picked at random from the markers shown, the other 116 had been flagged by a vehicle detector and are used for training only.
- **All answers come from one person** (Lighton Phiri), one look at each photo, median 1.4 s a photo. In check 2, the 122 photos answered "road damage" had a second look to separate repaired patches; in check 3 that second look is still to come (check 4, `shown_markers_check_4_key-20261224.csv`).
- Instructions: road damage = pothole, broken road edge or broken road surface, also a broken patch; repaired patch = filled and in good condition; on a vehicle = another vehicle or the filming car; no damage = anything else; unclear = cannot tell. The certainty, the trip and the reason for the choice of photo were not shown. The patch button came after the first five answers of check 3.
- Steadiness on the 50 repeats: 66% the same answer (Cohen's kappa 0.55); for "damage or not", 86% (0.64).

## Method and settings
- The drawn box and its label are removed. Two views of each photo (the whole close-up; the box with a quarter of its size around it), 224 pixels.
- DINOv2 ViT-B/14 (Meta, Apache-2.0; timm `vit_base_patch14_dinov2.lvd142m`), used as published: 3,072 numbers a photo. Then standardisation and logistic regression with balanced classes; strength chosen from 1e-5 to 1 by five-fold tests that keep trips together, inside the training trips.
- Real = road damage or repaired patch; false = no damage or on a vehicle; unclear is not used for training.
- Cut-off: the score below which the lowest 2% of real training markers fall. torch 2.16.0, timm 1.0.32, scikit-learn 1.9.1.

## Results
**Trips left out, 750 random markers** (each trip scored by a filter that never saw it):

| Answer | Hidden |
|---|---|
| Road damage | 3 of 229 (1%) |
| Repaired patch | 4 of 45 (9%) |
| No damage or on a vehicle | 226 of 271 (83%) |
| Unclear | 67 of 205 (33%) |
| All | 300 of 750 (40%) |

Area under the curve 0.961 (95% interval over trips 0.934 to 0.981) in the first run and 0.967 when repeated with the code in this folder, which reads the photos with 16-bit arithmetic; the counts in the table, and those of the evaluation set below, are the same in both; with real = road damage only, 0.979 (0.965 to 0.989). For comparison: the detector's certainty alone 0.594; certainty, box position and light 0.826. With patches left out, the result stays the same when same-date trips and photos within 1 km are left out (0.976), and falls to chance with shuffled answers (0.44 to 0.55).

**Hand-labelled evaluation set** (1,124 test frames; the eight runs of the same trips left out of training: 357 photos from 18 trips, 75 real of which 26 patches, 282 false):

| | All frames | Eight runs | YouTube frames, Lusaka |
|---|---|---|---|
| False detections removed | 50 of 113 | 5 of 33 | 45 of 80 |
| Correct detections removed | 0 of 8 | 0 of 7 | 0 of 1 |
| Labelled potholes it would reject | 14 of 201 | 8 of 168 | 6 of 33 |

The YouTube frames were filmed from 2020 to February 2023, and one video in July 2023; that one has no label and no detection. The app's Lusaka runs start in May 2023, so no frame with a label or detection comes from a trip in the training photos. They can show the same streets.

**An earlier look at the test frames.** Before the rules for this test were agreed, the test frames had been scored with other versions of the filter (two image model sizes, two definitions of "real", three cut-offs, only same-date trips left out). The version above was recommended from the 750 random markers, but the test is not strictly a first and only look.

**Whole map.** Trained on all 648 real and false answers, this version would hide 6,345 of the 15,991 markers now shown (2,760 of 7,952 at 50% certainty and above). It will be trained again after check 4.

## Running
See the notes at the top of `false_marker_filter.py` (train and test) and `evaluation_set_test.py`. `crop_evaluation_boxes.py` runs in the paper's working repository.
