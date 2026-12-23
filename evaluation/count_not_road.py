"""Count published detections that are almost never a pothole and are hidden in the app (HOWTO §36). Three rules:
same place on the screen as at least 5 others of the same trip and day (part of the car); box over 10% of the frame
(scenery); lower edge above row 600 of 1,440 (above the road).

  python evaluation/count_not_road.py              # the published runs, from docs/data (the offline copy)
  python evaluation/count_not_road.py <folder>     # any folder of job folders with detections.geojson
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from services.surveys import RULES, hidden_rules

folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "data"
every, off = [], {}
for f in sorted(folder.glob("*/detections.geojson")):
    ds = [x["properties"] for x in json.loads(f.read_text())["features"]]
    out = hidden_rules(ds)
    print(f"{f.parent.name:32} {len(out):5} of {len(ds):5}  {len(out) / max(1, len(ds)):6.1%}")
    every += ds
    off.update(out)
print()
for name, test in [("Any rule", lambda r: r), *((v, lambda r, k=k: k in r) for k, v in RULES.items()),
                   ("First two rules (arXiv v1)", lambda r: set(r) - {"above_road"})]:
    n = [d["confidence"] for d in every if test(off.get(d["id"], []))]
    print(f"{name:28} {len(n):5} of {len(every)} ({len(n) / len(every):.1%}); at 50% or more "
          f"{sum(c >= 0.5 for c in n)} of {sum(d['confidence'] >= 0.5 for d in every)}")
