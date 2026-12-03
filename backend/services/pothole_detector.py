"""YOLO pothole detector.

Two back-ends with the same interface:
  * ONNX Runtime (``models/pothole.onnx``): light (about 300 MB RAM), no PyTorch; used on the server.
  * Ultralytics (``models/pothole.pt``): needs PyTorch; handy on a laptop.
The ONNX model is preferred when present. Set POTHOLE_MODEL to force a file.
"""
from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
MODELS_DIR = BACKEND_DIR / "models"


def _default_model() -> Path:
    env = os.environ.get("POTHOLE_MODEL")
    if env:
        return Path(env)
    onnx = MODELS_DIR / "pothole.onnx"
    return onnx if onnx.exists() else MODELS_DIR / "pothole.pt"


def _draw(frame, dets):
    out = frame.copy()
    for d in dets:
        x1, y1, x2, y2 = d["bbox"]
        cv2.rectangle(out, (x1, y1), (x2, y2), (0, 0, 255), 3)
        cv2.putText(out, f"{d['label']} {d['confidence']:.2f}", (x1, max(20, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
    return out


class PotholeDetector:
    def __init__(self, model_path: str | os.PathLike | None = None, conf: float = 0.4,
                 imgsz: int = 640, classes_like: str = "pothole"):
        path = Path(model_path) if model_path else _default_model()
        if not path.exists():
            raise FileNotFoundError(
                f"Model weights not found at {path}. Run: python download_model.py "
                f"(or set POTHOLE_MODEL=/path/to/model.onnx|.pt)")
        self.model_path, self.conf, self.imgsz = path, conf, imgsz
        self.onnx = path.suffix.lower() == ".onnx"
        if self.onnx:
            import ast
            import onnxruntime as ort
            so = ort.SessionOptions()
            so.intra_op_num_threads = int(os.environ.get("POTHOLE_THREADS", "1"))
            self.sess = ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])
            meta = self.sess.get_modelmeta().custom_metadata_map
            self.names = {int(k): v for k, v in ast.literal_eval(meta.get("names", "{0: 'pothole'}")).items()}
            self.imgsz = int(ast.literal_eval(meta.get("imgsz", f"[{imgsz}]"))[0])
        else:
            from ultralytics import YOLO
            self.model = YOLO(str(path))
            self.names = self.model.names
        wanted = [i for i, n in self.names.items() if classes_like in str(n).lower()]
        self.class_ids = wanted or None
        if not wanted:
            print(f"WARNING: no class named like '{classes_like}' in {path.name}; all classes reported.")

    # --- ONNX path: letterbox -> forward -> decode -> NMS ---
    def _detect_onnx(self, frame):
        h, w = frame.shape[:2]
        s = self.imgsz / max(h, w)
        nh, nw = round(h * s), round(w * s)
        img = np.full((self.imgsz, self.imgsz, 3), 114, np.uint8)
        top, left = (self.imgsz - nh) // 2, (self.imgsz - nw) // 2
        img[top:top + nh, left:left + nw] = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        blob = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        out = self.sess.run(None, {self.sess.get_inputs()[0].name: blob})[0][0].T  # (N, 4+nc)
        scores = out[:, 4:]
        cls = scores.argmax(1)
        conf = scores.max(1)
        keep = conf >= self.conf
        if self.class_ids is not None:
            keep &= np.isin(cls, self.class_ids)
        box, conf, cls = out[keep, :4], conf[keep], cls[keep]
        if not len(conf):
            return []
        xywh = np.stack([(box[:, 0] - box[:, 2] / 2 - left) / s, (box[:, 1] - box[:, 3] / 2 - top) / s,
                         box[:, 2] / s, box[:, 3] / s], 1)
        idx = cv2.dnn.NMSBoxes(xywh.tolist(), conf.tolist(), self.conf, 0.7)
        dets = []
        for i in np.array(idx).flatten():
            x, y, bw, bh = xywh[i]
            x1, y1 = max(0, round(x)), max(0, round(y))
            x2, y2 = min(w, round(x + bw)), min(h, round(y + bh))
            dets.append({"confidence": round(float(conf[i]), 4), "bbox": [x1, y1, x2, y2],
                         "label": str(self.names.get(int(cls[i]), int(cls[i])))})
        return dets

    def detect(self, frame_bgr: np.ndarray):
        """Return (detections, annotated_bgr). detections: list of dicts with confidence, bbox, label."""
        if self.onnx:
            dets = self._detect_onnx(frame_bgr)
        else:
            res = self.model.predict(frame_bgr, conf=self.conf, imgsz=self.imgsz,
                                     classes=self.class_ids, device="cpu", verbose=False)[0]
            dets = []
            for b in res.boxes:
                x1, y1, x2, y2 = (float(v) for v in b.xyxy[0].tolist())
                c = int(b.cls[0])
                dets.append({"confidence": round(float(b.conf[0]), 4),
                             "bbox": [round(x1), round(y1), round(x2), round(y2)],
                             "label": str(self.names.get(c, c))})
        return dets, (_draw(frame_bgr, dets) if dets else frame_bgr)
