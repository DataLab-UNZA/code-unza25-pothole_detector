"""Register a job folder processed elsewhere (e.g. on a laptop) in this backend's database.

  python import_job.py data/jobs/<job id>          # after copying the folder into data/jobs/

Heavy processing can then run on a fast laptop while the small server only serves results.
"""
import argparse
import json
from pathlib import Path

from services import db

ap = argparse.ArgumentParser()
ap.add_argument("job_dir")
ap.add_argument("--title", help="display name (default: video name from stats.json)")
a = ap.parse_args()
job_dir = Path(a.job_dir).resolve()
stats = json.loads((job_dir / "stats.json").read_text())
feats = json.loads((job_dir / "detections.geojson").read_text())["features"]
dets = [f["properties"] for f in feats]
con = db.connect()
created = dets[0]["timestamp"] if dets and "T" in str(dets[0]["timestamp"]) else job_dir.name
db.upsert_job(con, job_dir.name, filename=a.title or stats.get("video", job_dir.name), created_at=created,
              status="done", progress=1.0, stats=stats,
              message=f"{stats['detections']} potholes in {stats['frames_with_potholes']} frames")
db.insert_detections(con, job_dir.name, dets)
print(f"Imported {job_dir.name}: {len(dets)} detections")
