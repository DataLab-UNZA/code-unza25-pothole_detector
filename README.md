# Pothole Detector

Dashcam video to a map of potholes: keyframes are extracted from dashcam footage, the GPS overlay burned into each frame is read with OCR, a YOLO model detects potholes, and the detections are shown on a Leaflet map of Zambia.

Developed by the DataLab Research Group, University of Zambia, as part of the Road Safety in Zambia project. It extends the 2024 ICT 4014 capstone project by Peter Daka, Lloyd Hangoma, David Tembo and Harris Shikapande, supervised by Lighton Phiri: https://datalab.unza.zm/publications/69

## Components

- `backend/` — Python FastAPI service: OpenCV keyframe extraction, Tesseract GPS-overlay OCR, Ultralytics YOLO detection, SQLite storage, GeoJSON and standalone Leaflet map export; `process_video.py` for command-line processing.
- `frontend/` — Next.js 14 (TypeScript, Tailwind, react-dropzone, react-leaflet) upload page and results dashboard.
- `colab/` — notebook for fine-tuning a YOLO11n pothole model.
- `tests/` — GPS-overlay parser tests on a real dashcam frame.

## Getting started

See [HOWTO.md](HOWTO.md) for environment set-up, model download, running the two services and processing a video.

## Licence

Copyright (C) 2026 Lighton Phiri, DataLab Research Group, University of Zambia.

The code is free software under the GNU Affero General Public License, version 3 only (AGPL-3.0-only): see [LICENSE](LICENSE). An additional permission allows combining it with the map library react-leaflet ([THIRD-PARTY-LICENCES.md](THIRD-PARTY-LICENCES.md)). It comes without any warranty. Software, models and data by others keep their own licences: see [THIRD-PARTY-LICENCES.md](THIRD-PARTY-LICENCES.md). The licence covers the code, not the close-up photos and map data in `docs/data/`.

## Citation

Please cite the version that you used. Version 2.0.0:

> Phiri, L. (2026). *Road Condition Monitor: Pothole Detection and Mapping from Dashcam Video* (Version 2.0.0) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25592672

The same details are in [CITATION.cff](CITATION.cff). The copy on Zenodo has the code without the map photos and map data, which are in `docs/` in this repository. The project began as the 2024 ICT 4014 capstone project of Peter Daka, Lloyd Hangoma, Harris Shikapande and David Tembo, supervised by Lighton Phiri (https://datalab.unza.zm/publications/69); the present software was written in 2026.
