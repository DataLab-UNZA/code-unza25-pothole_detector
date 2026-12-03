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
