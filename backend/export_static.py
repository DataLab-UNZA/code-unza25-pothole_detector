"""Export processed jobs to a static, read-only public map for GitHub Pages (docs/ folder).

  python export_static.py <job id> [<job id> ...]      # from backend/; writes ../docs/

Only GeoJSON, the route and close-up crops are published (no videos, no full frames).
The page stays up even when the DataLab server is down.
"""
import argparse
import json
import shutil
from pathlib import Path

from services import db
from services.admin_areas import lookup
from services.exporter import clean_track

ROOT = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("jobs", nargs="+")
ap.add_argument("--out", default=str(ROOT / "docs"))
a = ap.parse_args()
out = Path(a.out)
(out / "runs").mkdir(parents=True, exist_ok=True)
shutil.copytree(Path(__file__).parent / "static" / "leaflet", out / "leaflet", dirs_exist_ok=True)
index = []
for job in a.jobs:
    src, dst = db.JOBS_DIR / job, out / "runs" / job
    stats = json.loads((src / "stats.json").read_text())
    gj = json.loads((src / "detections.geojson").read_text())
    for f in gj["features"]:  # strip private paths
        f["properties"].pop("frame_image_path", None)
        f["properties"].update(lookup(f["properties"]["latitude"], f["properties"]["longitude"]))
    (dst / "crops").mkdir(parents=True, exist_ok=True)
    for f in gj["features"]:
        c = f["properties"].get("crop_image_path")
        if c:
            shutil.copy2(src / c, dst / c)
    (dst / "detections.geojson").write_text(json.dumps(gj))
    (dst / "track.geojson").write_text(json.dumps(clean_track(json.loads((src / "track.geojson").read_text()))))
    ts = [f["properties"]["timestamp"] for f in gj["features"]]
    index.append({"id": job, "title": stats.get("video", job), "detections": len(gj["features"]),
                  "date": (min(ts)[:10] if ts and "T" in min(ts) else "")})
(out / "runs.json").write_text(json.dumps(index, indent=1))
# 2026 MPs for the representatives line in popups (same source and matching as the live card, HOWTO §16)
lead = json.loads((Path(__file__).parent / "boundaries" / "leaders_2026_matched.json").read_text())
(out / "representatives.json").write_text(json.dumps({
    "source": lead["source"], "collected": lead["collected"],
    "mps": {k: {"mp": v["mp"], "party": v["party"], "url": v["source_url"]} for k, v in lead["constituencies"].items()},
    "wards": json.loads((Path(__file__).parent / "boundaries" / "councillors_2026_matched.json").read_text())["wards"]}))
shutil.copy2(Path(__file__).parent / "static" / "public_map.html", out / "index.html")
(out / ".nojekyll").write_text("")
print(f"Exported {len(index)} run(s) to {out}")
