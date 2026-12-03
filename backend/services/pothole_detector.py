"""YOLO pothole detector wrapper (Ultralytics YOLOv8 / YOLO11, detect or segment weights)."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from ultralytics import YOLO

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = BACKEND_DIR / "models" / "pothole.pt"


class PotholeDetector:
    def __init__(self, model_path: str | os.PathLike | None = None, conf: float = 0.4,
                 imgsz: int = 640, classes_like: str = "pothole"):
        path = Path(model_path or os.environ.get("POTHOLE_MODEL", DEFAULT_MODEL))
        if not path.exists():
            raise FileNotFoundError(
                f"Model weights not found at {path}. Run: python download_model.py "
                f"(or set POTHOLE_MODEL=/path/to/best.pt)")
        self.model_path = path
        self.model = YOLO(str(path))
        self.conf = conf
        self.imgsz = imgsz
        names = self.model.names  # {id: name}
        wanted = [i for i, n in names.items() if classes_like in str(n).lower()]
        # Pothole-only models often have a single class; if none match by name, keep all.
        self.class_ids = wanted or None
        if not wanted:
            print(f"WARNING: no class named like '{classes_like}' in {path.name} ({list(names.values())[:5]}...); "
                  "all classes will be reported. Use a pothole-trained model for real results.")
        self.names = names

    def detect(self, frame_bgr: np.ndarray):
        """Return (detections, annotated_bgr). detections: list of dicts with conf, bbox, label."""
        res = self.model.predict(frame_bgr, conf=self.conf, imgsz=self.imgsz,
                                 classes=self.class_ids, device="cpu", verbose=False)[0]
        dets = []
        for b in res.boxes:
            x1, y1, x2, y2 = (float(v) for v in b.xyxy[0].tolist())
            cls = int(b.cls[0])
            dets.append({"confidence": round(float(b.conf[0]), 4),
                         "bbox": [round(x1), round(y1), round(x2), round(y2)],
                         "label": str(self.names.get(cls, cls))})
        annotated = res.plot(line_width=3) if dets else frame_bgr
        return dets, annotated
