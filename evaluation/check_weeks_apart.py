"""How often Compare periods flags a stretch between trips made at most 45 days apart, when the road has hardly
changed (HOWTO §33, §36). Every pair of published trips that shares judged stretches is compared.

  python evaluation/check_weeks_apart.py     # from docs/data (the offline copy)
"""
import json
import sys
from datetime import date
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from services.surveys import Run, compare

data = ROOT / "docs" / "data"
runs = []
for j in json.loads((data / "jobs.json").read_text()):
    ds = [f["properties"] for f in json.loads((data / j["id"] / "detections.geojson").read_text())["features"]]
    runs.append(Run(j, ds, json.loads((data / "results" / f"{j['id']}.json").read_text())["tracks"]))
runs.sort(key=lambda r: (r.end, r.start, r.id))
pairs = judged = flagged = 0
for a, b in combinations(runs, 2):
    if (date.fromisoformat(b.start) - date.fromisoformat(a.end)).days > 45:
        continue
    v = [s["verdict"] for s in compare([a], [b])]
    n = sum(x in ("fewer", "more", "similar") for x in v)
    k = sum(x in ("fewer", "more") for x in v)
    pairs, judged, flagged = pairs + (n > 0), judged + n, flagged + k
print(f"{pairs} pairs of trips with judged stretches: {flagged} of {judged} flagged ({flagged / judged:.1%})")
