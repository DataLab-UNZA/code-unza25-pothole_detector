"""Write the data files for the offline copy of the app (GitHub Pages, docs/).

  bash deploy/build_mirror.sh <job id> [<job id> ...]   # builds the frontend, then runs this script

The offline copy is the same Next.js app as the live one, built with NEXT_PUBLIC_STATIC=1: instead of the
API it reads docs/data/*.json, written here in exactly the shape the API returns (see main.py).
Only close-up crops and GeoJSON are published (no videos, no full frames), with number plates and
faces blurred where found, as on the live public site.
"""
import argparse
import json
import shutil
from pathlib import Path

from services import db
from services.admin_areas import lookup
from services.exporter import clean_lines, thin_line

ROOT = Path(__file__).resolve().parents[1]
BOUNDARIES = Path(__file__).parent / "boundaries"
ap = argparse.ArgumentParser()
ap.add_argument("jobs", nargs="+")
ap.add_argument("--out", default=str(ROOT / "docs"))
a = ap.parse_args()
data = Path(a.out) / "data"
if data.exists():
    shutil.rmtree(data)
(data / "results").mkdir(parents=True)


def detection(job_id, p):  # as main._detection in public mode
    base = f"/data/{job_id}"
    crop = f"{base}/crops/{p['id']}.jpg"
    return {"id": p["id"], "jobId": job_id, "latitude": p["latitude"], "longitude": p["longitude"],
            "confidence": p["confidence"], "timestamp": p["timestamp"], "frameImage": crop, "cropImage": crop,
            "frameIndex": p.get("frame_index"), "speedKmh": p.get("speed_kmh"), "seen": p.get("seen"),
            "clip": p.get("clip"), "gpsInterpolated": bool(p.get("gps_interpolated")),
            **{k: p.get(k) for k in ("province", "district", "constituency", "ward")}}


jobs, dets, tracks, boxes = [], {}, {}, {}  # boxes: for the comparison rules, not part of the API answers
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
    (dst / "detections.geojson").write_text(json.dumps(gj))
    feats = json.loads((src / "track.geojson").read_text()).get("features", [])
    tracks[job] = [ln for f in feats if f.get("geometry") for ln in clean_lines(f["geometry"]["coordinates"])]
    dets[job] = [detection(job, f["properties"]) for f in gj["features"]]
    boxes.update((f["properties"]["id"], f["properties"].get("bbox")) for f in gj["features"])
    ts = sorted(d["timestamp"] for d in dets[job])
    jobs.append({"id": job, "filename": stats.get("video", job), "created_at": ts[0] if ts else "",
                 "status": "done", "progress": 100, "message": "", "stats": stats})
jobs.sort(key=lambda j: j["created_at"], reverse=True)
for j in jobs:
    base = f"/data/{j['id']}"
    (data / "results" / f"{j['id']}.json").write_text(json.dumps({
        "job": j, "detections": dets[j["id"]], "tracks": tracks[j["id"]],
        "mapUrl": "", "geojsonUrl": f"{base}/detections.geojson"}))
(data / "jobs.json").write_text(json.dumps(jobs))
(data / "results-all.json").write_text(json.dumps({
    "jobs": jobs, "detections": [d for j in jobs for d in dets[j["id"]]],
    "tracks": {k: [thin_line(l) for l in v] for k, v in tracks.items()}}, separators=(",", ":")))
# Same as GET /api/stats
from stats_summary import summarise
(data / "stats.json").write_text(json.dumps(summarise(jobs, dets), separators=(",", ":")))
# Same as GET /api/surveys
from services.surveys import build
with_boxes = {j: [{**d, "bbox": boxes[d["id"]]} for d in ds] for j, ds in dets.items()}
(data / "surveys.json").write_text(json.dumps(build(jobs, with_boxes, tracks, lookup), separators=(",", ":")))
# Same as GET /api/representatives
rep = json.loads((BOUNDARIES / "leaders_2026_matched.json").read_text())
c = json.loads((BOUNDARIES / "councillors_2026_matched.json").read_text())
rep.update(wards=c["wards"], ward_source=c["source"], ward_councils=c["councils"])
(data / "representatives.json").write_text(json.dumps(rep))
print(f"Exported {len(jobs)} run(s), {sum(len(v) for v in dets.values())} detections to {data}")
