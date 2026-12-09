"""Print a short summary of finished batch jobs, to review before publishing (HOWTO §21).

Run from backend/:  python run_summary.py chinsali_chitambo-20260214 [chipata-20260616-v2 ...]
Reads data/jobs/<job>/stats.json and detections.geojson; nothing is changed."""
import json
import sys
from collections import Counter
from pathlib import Path

from services.admin_areas import lookup

JOBS = Path(__file__).resolve().parent / "data" / "jobs"


def summary(job: str) -> None:
    d = JOBS / job
    s = json.loads((d / "stats.json").read_text())
    feats = json.loads((d / "detections.geojson").read_text())["features"]
    conf = [f["properties"]["confidence"] for f in feats]
    conf = [c / 100 if c > 1 else c for c in conf]
    kf, read, interp = s["keyframes_processed"], s["keyframes_with_gps"], s.get("keyframes_interpolated", 0)
    print(f"== {job}: {s['video']}")
    print(f"  clips {s['clips']}, footage {s['total_frames'] / s['fps'] / 3600:.2f} h, processing {s['processing_seconds'] / 3600:.2f} h")
    print(f"  keyframes geolocated {read + interp:,} of {kf:,} ({(read + interp) / kf:.1%}; {read:,} read, {interp:,} interpolated)")
    print(f"  detections raw {s.get('raw_detections', '?')} -> merged {len(feats)}; "
          f">=50% {sum(c >= 0.5 for c in conf)}; >=70% {sum(c >= 0.7 for c in conf)}; "
          f"interpolated positions {sum(bool(f['properties'].get('gps_interpolated')) for f in feats)}")
    for f in feats:
        if not f["properties"].get("district"):
            f["properties"].update(lookup(f["properties"]["latitude"], f["properties"]["longitude"]))
    no_area = sum(not f["properties"].get("district") for f in feats)
    print(f"  without area names {no_area}")
    for level in ("province", "district"):
        c = Counter(f["properties"].get(level) or "-" for f in feats)
        print(f"  by {level}: " + ", ".join(f"{k} {v}" for k, v in c.most_common()))


if __name__ == "__main__":
    for j in sys.argv[1:] or sys.exit(__doc__):
        summary(j)
