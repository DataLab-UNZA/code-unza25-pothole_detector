"""Download a public pothole-trained YOLO model to models/pothole.pt.

  python download_model.py            # default: Samdutse/pothole-yolov8 (YOLOv8s detection)
  python download_model.py --alt      # alternative: keremberke/yolov8s-pothole-segmentation
"""
import argparse
import shutil
from pathlib import Path

from huggingface_hub import hf_hub_download

MODELS = {
    "default": ("Samdutse/pothole-yolov8", "best.pt"),
    "alt": ("keremberke/yolov8s-pothole-segmentation", "best.pt"),
}

ap = argparse.ArgumentParser()
ap.add_argument("--alt", action="store_true")
ap.add_argument("--onnx", action="store_true", help="also export models/pothole.onnx for the lean server install")
a = ap.parse_args()
repo, fname = MODELS["alt" if a.alt else "default"]
out = Path(__file__).resolve().parent / "models"
out.mkdir(exist_ok=True)
p = hf_hub_download(repo_id=repo, filename=fname)
dst = out / "pothole.pt"
shutil.copy(p, dst)
print(f"Downloaded {repo}/{fname} -> {dst} ({dst.stat().st_size / 1e6:.1f} MB)")

from ultralytics import YOLO  # noqa: E402  quick sanity check
m = YOLO(str(dst))
print("Task:", m.task, "| classes:", m.names)

if a.onnx:  # the server runs this file with ONNX Runtime only (no PyTorch)
    onnx = Path(m.export(format="onnx", imgsz=640, simplify=True, opset=12))
    print("Exported", onnx, f"({onnx.stat().st_size / 1e6:.1f} MB)")
