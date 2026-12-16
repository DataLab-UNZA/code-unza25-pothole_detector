"""One-clip GPS overlay check: does the overlay parser read this clip's dashcam overlay?

Usage (from backend/ with the venv active):
    python gps_check.py <clip.mp4> [--frames 12] [--save-dir DIR]

Takes evenly spaced frames (ffmpeg, read-only), runs the same OCR as batch_process.py and
prints, for each frame, the parsed position/time or the raw OCR text. Ends with a PASS/FAIL
line (PASS = at least 70% of frames give a position inside Zambia). Footage is never changed.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

from services.gps_parser import read_overlay


def duration(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def grab(path: str, t: float):
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    if not out.stdout:
        return None
    return cv2.imdecode(np.frombuffer(out.stdout, np.uint8), cv2.IMREAD_COLOR)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("clip")
    ap.add_argument("--frames", type=int, default=12)
    ap.add_argument("--save-dir", default="", help="also save the frames and the overlay strips here")
    a = ap.parse_args()
    d = duration(a.clip)
    save = Path(a.save_dir) if a.save_dir else None
    if save:
        save.mkdir(parents=True, exist_ok=True)
    ok, rows = 0, []
    for i in range(a.frames):
        t = d * (i + 0.5) / a.frames
        img = grab(a.clip, t)
        if img is None:
            print(f"{t:7.1f}s  no frame"); continue
        r, raw = read_overlay(img)
        h, w = img.shape[:2]
        if save:
            cv2.imwrite(str(save / f"f{i:02d}.jpg"), img)
            cv2.imwrite(str(save / f"f{i:02d}-strip.png"), img[int(h * 0.88):, :])
        if r:
            ok += 1
            print(f"{t:7.1f}s  {r.latitude:.5f},{r.longitude:.5f}  ts={r.timestamp}  speed={r.speed_kmh}")
        else:
            print(f"{t:7.1f}s  NO POSITION  raw={' '.join(raw.split())[:110]!r}")
        rows.append({"t": round(t, 1), "ok": bool(r), "reading": r.dict() if r else None, "raw": raw})
    rate = ok / max(1, a.frames)
    print(f"{Path(a.clip).name}: {w}x{h}, {d:.0f} s; {ok}/{a.frames} frames geolocated "
          f"({rate:.0%}) -> {'PASS' if rate >= 0.7 else 'FAIL'}")
    if save:
        (save / "gps_check.json").write_text(json.dumps(rows, indent=1))
    sys.exit(0 if rate >= 0.7 else 1)


if __name__ == "__main__":
    main()
