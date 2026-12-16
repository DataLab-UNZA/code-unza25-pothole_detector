# Pre-label anchoring and annotator summary (final)

| Annotator | Frames saved | Overlap | Unusable | Frames with potholes | Pothole boxes | Kept pre-labels | s/frame |
|---|---:|---:|---:|---:|---:|---:|---:|
| davidtembo | 473 | 30 | 2 | 20 | 37 | 3 (8%) | 47.7 |
| harrisshikapande | 472 | 28 | 37 | 57 | 118 | 11 (9%) | 49.4 |
| lightonphiri | 283 | 0 | 16 | 95 | 209 | 0 (0%) | 40.9 |
| lloydhangoma | 473 | 30 | 9 | 44 | 77 | 22 (29%) | 23.9 |
| peterdaka | 470 | 29 | 2 | 18 | 33 | 23 (70%) | 29.1 |

Ground truth (1124 frames): 201 pothole boxes, of which 28 (14%) are kept samdutse pre-labels and 173 (86%) were drawn by the annotator.

| Model | Threshold | Recall, all | Recall, kept pre-labels | Recall, annotator-added |
|---|---|---:|---:|---:|
| keremberke-tiles3x1 | conf 0.4 (0.4) | 0.000 | 0.000 | 0.000 |
| keremberke-tiles3x1 | best-F1 (0.29) | 0.005 | 0.036 | 0.000 |
| keremberke | conf 0.4 (0.4) | 0.000 | 0.000 | 0.000 |
| keremberke | best-F1 (1) | 0.000 | 0.000 | 0.000 |
| potholepaper26-yolo11n-public-tiles3x1 | conf 0.4 (0.4) | 0.015 | 0.036 | 0.012 |
| potholepaper26-yolo11n-public-tiles3x1 | best-F1 (0.215) | 0.075 | 0.179 | 0.058 |
| potholepaper26-yolo11n-public | conf 0.4 (0.4) | 0.005 | 0.000 | 0.006 |
| potholepaper26-yolo11n-public | best-F1 (0.076) | 0.065 | 0.179 | 0.046 |
| potholepaper26-yolo11n-public_tune-tiles3x1 | conf 0.4 (0.4) | 0.015 | 0.036 | 0.012 |
| potholepaper26-yolo11n-public_tune-tiles3x1 | best-F1 (0.116) | 0.095 | 0.214 | 0.075 |
| potholepaper26-yolo11n-public_tune | conf 0.4 (0.4) | 0.010 | 0.036 | 0.006 |
| potholepaper26-yolo11n-public_tune | best-F1 (0.05) | 0.100 | 0.214 | 0.081 |
| potholepaper26-yolo11s-public-tiles3x1 | conf 0.4 (0.4) | 0.010 | 0.000 | 0.012 |
| potholepaper26-yolo11s-public-tiles3x1 | best-F1 (0.154) | 0.065 | 0.107 | 0.058 |
| potholepaper26-yolo11s-public | conf 0.4 (0.4) | 0.010 | 0.000 | 0.012 |
| potholepaper26-yolo11s-public | best-F1 (0.093) | 0.050 | 0.071 | 0.046 |
| potholepaper26-yolo11s-public_tune-tiles3x1 | conf 0.4 (0.4) | 0.020 | 0.036 | 0.017 |
| potholepaper26-yolo11s-public_tune-tiles3x1 | best-F1 (0.096) | 0.090 | 0.179 | 0.075 |
| potholepaper26-yolo11s-public_tune | conf 0.4 (0.4) | 0.010 | 0.036 | 0.006 |
| potholepaper26-yolo11s-public_tune | best-F1 (0.069) | 0.080 | 0.179 | 0.064 |
| rdd2022-tiles3x1 | conf 0.4 (0.4) | 0.000 | 0.000 | 0.000 |
| rdd2022-tiles3x1 | best-F1 (0.079) | 0.020 | 0.036 | 0.017 |
| rdd2022 | conf 0.4 (0.4) | 0.000 | 0.000 | 0.000 |
| rdd2022 | best-F1 (0.001) | 0.020 | 0.036 | 0.017 |
| samdutse-tiles3x1 | conf 0.4 (0.4) | 0.055 | 0.143 | 0.040 |
| samdutse-tiles3x1 | best-F1 (0.449) | 0.050 | 0.143 | 0.035 |
| samdutse | conf 0.4 (0.4) | 0.040 | 0.143 | 0.023 |
| samdutse | best-F1 (0.207) | 0.119 | 0.500 | 0.058 |
