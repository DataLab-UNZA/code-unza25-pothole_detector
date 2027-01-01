"""Write the data files for the offline copy of the app (GitHub Pages, docs/).

  bash deploy/build_mirror.sh <job id> [<job id> ...]   # builds the frontend, then runs this script

The offline copy is the same Next.js app as the live one, built with NEXT_PUBLIC_STATIC=1: instead of the
API it reads docs/data/*.json, written here in exactly the shape the API returns (see main.py).
Close-up crops, the GPS text and GeoJSON are copied here, with number plates and faces blurred where found. The
whole original images (about 380 MB) stay on the live site; the offline copy links to them.

  python export_static.py --refresh   # rules, areas or positions changed, same runs: rewrites the data files from docs/data itself

Corrected positions go in first with: python apply_positions.py <list> --jobs ../docs/data
"""
import argparse
import json
import shutil
from pathlib import Path

from services import db
from services.admin_areas import lookup
from services.downloads import detections_csv, tag_geojson
from services.exporter import clean_lines, thin_line
from services.surveys import build, split

ROOT = Path(__file__).resolve().parents[1]
BOUNDARIES = Path(__file__).parent / "boundaries"
ap = argparse.ArgumentParser()
ap.add_argument("jobs", nargs="*")
ap.add_argument("--refresh", action="store_true")
ap.add_argument("--out", default=str(ROOT / "docs"))
a = ap.parse_args()
data = Path(a.out) / "data"
if bool(a.jobs) == a.refresh:
    ap.error("give the job ids, or --refresh alone")
if data.exists() and not a.refresh:
    shutil.rmtree(data)
(data / "results").mkdir(parents=True, exist_ok=True)


LIVE = "https://datalab.unza.zm/apps/road-condition"


def detection(job_id, p):  # as main._detection in public mode
    base = f"/data/{job_id}"
    crop = f"{base}/crops/{p['id']}.jpg"
    return {"id": p["id"], "jobId": job_id, "latitude": p["latitude"], "longitude": p["longitude"],
            "confidence": p["confidence"], "timestamp": p["timestamp"], "frameImage": crop, "cropImage": crop,
            "frameIndex": p.get("frame_index"), "speedKmh": p.get("speed_kmh"), "seen": p.get("seen"),
            "clip": p.get("clip"), "gpsInterpolated": bool(p.get("gps_interpolated")),
            "gpsImage": f"{base}/gps/{p['id']}.jpg?v=2" if (data / job_id / "gps" / f"{p['id']}.jpg").exists() else None,
            "originalImage": f"{LIVE}{base}/original/{p['id']}.webp",
            **{k: p.get(k) for k in ("province", "district", "constituency", "ward")}}


jobs, dets, tracks, stored = [], {}, {}, {}  # stored: with boxes, for the rules; not part of the API answers
if a.refresh:  # photos, routes and detections as exported before; only the files worked out from them are new
    jobs = json.loads((data / "jobs.json").read_text())
    for j in jobs:
        gj = json.loads((data / j["id"] / "detections.geojson").read_text())
        for f in gj["features"]:
            f["properties"].update(lookup(f["properties"]["latitude"], f["properties"]["longitude"]))
        (data / j["id"] / "detections.geojson").write_text(json.dumps(tag_geojson(gj)))
        stored[j["id"]] = [f["properties"] for f in gj["features"]]
        dets[j["id"]] = [detection(j["id"], p) for p in stored[j["id"]]]
        lines = json.loads((data / "results" / f"{j['id']}.json").read_text())["tracks"]
        tracks[j["id"]] = [ln for l in lines for ln in clean_lines(l)]
for job in a.jobs:
    src, dst = db.JOBS_DIR / job, data / job
    if not (src / "plates.json").exists():
        raise SystemExit(f"{job}: number plates not checked yet. Run: python blur_plates.py find data/jobs/{job}")
    stats = json.loads((src / "stats.json").read_text())
    gj = json.loads((src / "detections.geojson").read_text())
    (dst / "crops").mkdir(parents=True)
    for f in gj["features"]:
        p = f["properties"]
        p.pop("frame_image_path", None)  # private
        p.update(lookup(p["latitude"], p["longitude"]))
        if p.get("crop_image_path"):
            blurred = src / "blurred" / f"{p['id']}.jpg"  # number plates and faces blurred: blur_plates.py
            shutil.copy2(blurred if blurred.exists() else src / p["crop_image_path"], dst / "crops" / f"{p['id']}.jpg")
    (dst / "detections.geojson").write_text(json.dumps(tag_geojson(gj)))
    (dst / "gps").mkdir()
    for d in split([f["properties"] for f in gj["features"]])[0]:  # GPS text pictures, for the markers on the map only
        if (src / "gps" / f"{d['id']}.jpg").exists():
            shutil.copy2(src / "gps" / f"{d['id']}.jpg", dst / "gps")
    feats = json.loads((src / "track.geojson").read_text()).get("features", [])
    tracks[job] = [ln for f in feats if f.get("geometry") for ln in clean_lines(f["geometry"]["coordinates"])]
    dets[job] = [detection(job, f["properties"]) for f in gj["features"]]
    stored[job] = [f["properties"] for f in gj["features"]]
    ts = sorted(d["timestamp"] for d in dets[job])
    jobs.append({"id": job, "filename": stats.get("video", job), "created_at": ts[0] if ts else "",
                 "status": "done", "progress": 100, "message": "", "stats": stats})
jobs.sort(key=lambda j: j["created_at"], reverse=True)
# Boxes that are almost never a pothole are left out here and kept, with the rule, in the two downloads (HOWTO §36)
parts = {k: split(ds) for k, ds in stored.items()}
hidden = {k: v[1] for k, v in parts.items()}
keep = {d["id"] for v in parts.values() for d in v[0]}
shown = {k: [d for d in ds if d["id"] in keep] for k, ds in dets.items()}
(data / "detections.csv").write_text(detections_csv((j["id"], stored[j["id"]]) for j in jobs))
for j in jobs:
    base = f"/data/{j['id']}"
    (data / "results" / f"{j['id']}.json").write_text(json.dumps({
        "job": j, "detections": shown[j["id"]], "hidden": {j["id"]: hidden[j["id"]]}, "tracks": tracks[j["id"]],
        "mapUrl": "", "geojsonUrl": f"{base}/detections.geojson"}))
(data / "jobs.json").write_text(json.dumps(jobs))
(data / "results-all.json").write_text(json.dumps({
    "jobs": jobs, "hidden": hidden, "detections": [d for j in jobs for d in shown[j["id"]]],
    "tracks": {k: [thin_line(l) for l in v] for k, v in tracks.items()}}, separators=(",", ":")))
# Same as GET /api/stats
from stats_summary import summarise
(data / "stats.json").write_text(json.dumps(summarise(jobs, shown, hidden), separators=(",", ":")))
# Same as GET /api/surveys
with_boxes = {j: [{**d, "bbox": p.get("bbox")} for d, p in zip(ds, stored[j])] for j, ds in dets.items()}
(data / "surveys.json").write_text(json.dumps(build(jobs, with_boxes, tracks, lookup), separators=(",", ":")))
# Same as GET /api/representatives
rep = json.loads((BOUNDARIES / "leaders_2026_matched.json").read_text())
c = json.loads((BOUNDARIES / "councillors_2026_matched.json").read_text())
rep.update(wards=c["wards"], ward_source=c["source"], ward_councils=c["councils"])
(data / "representatives.json").write_text(json.dumps(rep))
print(f"Exported {len(jobs)} run(s), {sum(len(v) for v in shown.values())} detections shown, {sum(map(sum, hidden.values()))} hidden, to {data}")
