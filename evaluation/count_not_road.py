"""Count published detections that cannot be potholes (HOWTO §33): the box is at the same place on the screen as at
least 5 others of the same trip and day (part of the car), or covers more than 10% of the frame (scenery).

  python evaluation/count_not_road.py              # the published runs, from docs/data (the offline copy)
  python evaluation/count_not_road.py <folder>     # any folder of job folders with detections.geojson
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from services.surveys import BIG_BOX, FRAME_PX, not_road

folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "data"
big = lambda b: (b[2] - b[0]) * (b[3] - b[1]) > BIG_BOX * FRAME_PX
rows, conf, left = [], [], []
n_big = 0
for f in sorted(folder.glob("*/detections.geojson")):
    ds = [x["properties"] for x in json.loads(f.read_text())["features"]]
    out = not_road(ds)
    rows.append((f.parent.name, len(ds), len(out)))
    conf += [d["confidence"] for d in ds]
    left += [d["confidence"] for d in ds if d["id"] in out]
    n_big += sum(big(d["bbox"]) for d in ds)
for name, n, k in rows:
    print(f"{name:32} {k:5} of {n:5}  {k / n:6.1%}")
print(f"\nAll runs: {len(left)} of {len(conf)} ({len(left) / len(conf):.1%}); boxes over {BIG_BOX:.0%} of the frame: {n_big}")
for c in (0.5, 0.7):
    print(f"At {c:.0%} or more: {sum(x >= c for x in left)} of {sum(x >= c for x in conf)}")
