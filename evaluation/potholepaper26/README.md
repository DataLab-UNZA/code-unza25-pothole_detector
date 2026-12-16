# Evaluation Harness: Pothole Detection Paper

Scripts and result summaries behind the paper *Artificial Intelligence for Low-Cost Pothole Inventories from Consumer Dashcam Video: Overlay-Based Geotagging and Cross-Domain Detection in Zambia* (Lighton Phiri, Peter Daka, Lloyd Hangoma, Harris Shikapande and David Tembo; DataLab Research Group, University of Zambia).

The pipeline and the Road Condition Monitor are in the rest of this repository; this folder holds only what was used to build the evaluation sets and to produce the paper's results. The release tag `potholepaper26-arxiv-v1` marks the state of the repository used for the arXiv version.

## Data

The evaluation set is published on Kaggle under CC BY 4.0:

- Zambian Dashcam Pothole Evaluation Set, version 1. https://doi.org/10.34740/KAGGLE/DSV/24268544

Version 1 holds the 1,124 test frames with COCO and YOLO pothole labels (G1), seven of the eight annotated stretches for unique potholes (G2; stretch g2s06 is held back for version 2) and the 300 overlay crops with adjudicated transcriptions (G3). Raw dashcam footage is not released.

## Contents

- `datasets/`: corpus manifests, frame sampling and the geographic split, pre-labelling, blurring of faces and number plates, labelling uploads, G2 stretch and G3 overlay selection, and the Kaggle release build (`scripts-potholepaper26-build_kaggle_release.py`).
- `experiments/`: detector runs (`scripts-potholepaper26-run_detectors.py`) and evaluation (`scripts-potholepaper26-evaluate_detectors.py`), recall by pothole size, the pre-label check, G2 association, G3 overlay accuracy and filters, throughput, network-scale run totals, the figures, the YOLO11 fine-tuning notebook and the arXiv packaging script.
- `experiments/results/`: the result summaries reported in the paper (detector scores, PR curves, recall by size, pre-label check, G2 association, G3 accuracy, throughput per clip and network totals). Raw detection files are not included; they can be regenerated with the scripts and the Kaggle data.

## Running

The scripts expect the folder layout of the paper's working repository (`datasets/`, `experiments/`, `models/`) and Python 3 with `onnxruntime`, `opencv-python`, `numpy`, `pycocotools`, `shapely`, `Pillow` and `matplotlib`; scripts that read the overlay or positions import modules from this repository's `backend/` (add it to `PYTHONPATH`). Run them from the root of that layout, for example:

```
python experiments/scripts-potholepaper26-run_detectors.py
python experiments/scripts-potholepaper26-evaluate_detectors.py
```

Each script's header describes its inputs and outputs.
