# Evaluation Harness: Pothole Detection Paper

Scripts and result summaries behind the paper *Towards Low-Cost Artificial Intelligence-Driven Road Condition Monitoring: Pothole Mapping from Consumer Dashcam Video in Zambia* (Lighton Phiri, Peter Daka, Lloyd Hangoma, Harris Shikapande and David Tembo; DataLab Research Group, University of Zambia; arXiv:2612.43206, https://arxiv.org/abs/2612.43206).

The pipeline and the Road Condition Monitor are in the rest of this repository; this folder holds only what was used to build the evaluation sets and to produce the paper's results. The release tag `potholepaper26-arxiv-v1` marks the state of the repository used for version 1 of the arXiv paper. The tag `potholepaper26-journal-v1` adds the experiments made afterwards for the journal version and version 2 of the arXiv paper.

## Data

The evaluation set is published on Kaggle under CC BY 4.0:

- Zambian Dashcam Pothole Evaluation Set. https://doi.org/10.34740/kaggle/ds/14428335 (always opens the current version)

The set holds the 1,124 test frames with COCO and YOLO pothole labels (G1), seven of the eight annotated stretches for unique potholes (G2; stretch g2s06 is held back for a later version) and the 300 overlay crops with adjudicated transcriptions (G3). Raw dashcam footage is not released.

The results in the paper used version 1, which can no longer be downloaded. Version 2 (December 24, 2026) has the same frames, names and labels, with more number plates and faces blurred.

## Contents

- `datasets/`: corpus manifests, frame sampling and the geographic split, pre-labelling, blurring of faces and number plates, labelling uploads, G2 stretch and G3 overlay selection, and the Kaggle release build (`scripts-potholepaper26-build_kaggle_release.py`).
- `experiments/`: detector runs (`scripts-potholepaper26-run_detectors.py`) and evaluation (`scripts-potholepaper26-evaluate_detectors.py`), recall by pothole size, the pre-label check, G2 association, G3 overlay accuracy and filters, throughput, network-scale run totals, the figures, the YOLO11 fine-tuning notebook and the arXiv packaging script.
- Experiments added for the journal version, also in `experiments/`: camera calibration and pothole position on the road (`scripts-potholepaper26-ground_*.py`), leaving out detections that cannot be potholes (`scripts-potholepaper26-filter_detections.py`), two newer detectors, Grounding DINO and RF-DETR, and a learning curve over local frames (`scripts-potholepaper26-new_detectors.py` and three notebooks), and their figures. The notebooks also read the local fine-tuning frames, whole and cut into strips, which are not part of the released evaluation set. The calibration also needs the original footage.
- `experiments/results/`: the result summaries reported in the paper (detector scores, PR curves, recall by size, pre-label check, G2 association, G3 accuracy, throughput per clip and network totals). Raw detection files are not included; they can be regenerated with the scripts and the Kaggle data.

## Running

The scripts expect the folder layout of the paper's working repository (`datasets/`, `experiments/`, `models/`) and Python 3 with `onnxruntime`, `opencv-python`, `numpy`, `pycocotools`, `shapely`, `Pillow` and `matplotlib`; scripts that read the overlay or positions import modules from this repository's `backend/` (add it to `PYTHONPATH`). Run them from the root of that layout, for example:

```
python experiments/scripts-potholepaper26-run_detectors.py
python experiments/scripts-potholepaper26-evaluate_detectors.py
```

Each script's header describes its inputs and outputs.
