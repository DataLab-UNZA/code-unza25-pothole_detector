"""Run from the project root:  python tests/test_gps_interpolation.py"""
# Synthetic test: fake detector + overlay reader; check interpolation and skipping.
import sys, types, json, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import numpy as np, cv2
import services.video_processor as vp
from services.gps_parser import GPSReading
tmp = Path(tempfile.mkdtemp()); vid = tmp / "v.avi"
w = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 30, (320, 240))
for i in range(30 * 30): w.write(np.full((240, 320, 3), 100, np.uint8))
w.release()
n = {"i": 0}
def fake_read(frame):
    i = n["i"]; n["i"] += 1
    if i in (3, 4) or i >= 20: return None, "garbled"   # 3,4 interpolable; 20+ have no fix after
    return GPSReading(-13.6 - i * 0.0001, 32.6 + i * 0.0001, f"2026-06-16T10:00:{i:02d}", 20, "ok"), "ok"
vp.read_overlay = fake_read
class D:
    conf = 0.4; model_path = Path("pothole.onnx")
    def detect(self, f): return [{"confidence": 0.8, "label": "pothole", "bbox": [10, 10, 50, 50]}], f
out = vp.process_video(vid, tmp / "job", D(), max_keyframes=300)
dets = out["detections"]
it = [d for d in dets if d["gps_interpolated"]]
print(len(dets), "dets;", len(it), "interpolated;", out["stats"]["keyframes_interpolated"], "; skipped", len(out["skipped"]))
d3 = next(d for d in dets if d["frame_index"] == 90)
assert abs(d3["latitude"] - (-13.6003)) < 1e-9 and d3["gps_interpolated"]
assert len(it) == 2 and len(dets) == 20 and len(out["skipped"]) == 10
print("Interpolation test passed.")


def test_digit_flip():
    from services.video_processor import _digit_flip
    assert abs(_digit_flip(32.6851, 32.6451) - 0.04) < 1e-9   # one digit misread (June 16 case)
    assert _digit_flip(32.6461, 32.6451) == 0.0               # 0.001 deg: normal movement
    assert _digit_flip(32.7851, 32.6451) == 0.0               # two digits differ: not a flip
    print("digit flip check OK")


if __name__ == "__main__":
    test_digit_flip()
