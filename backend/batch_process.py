"""Process a whole dashcam drive (many clips) into ONE job, on a laptop, ready for import_job.py.

  python batch_process.py <folder> --title "Chipata, June 17, 2026" --date 20260617 --job chipata-20260617

Clips (*.MP4, including the dashcam's locked RO/ folder) are processed in name order; a clip already
done is skipped, so the run can be stopped and restarted. Each clip keeps its own folder under
clips/; the job folder gets the merged detections.geojson, track.geojson (one line per clip),
crops/ and stats.json. Then copy the job folder to the server and run import_job.py there.
"""
import argparse
import json
import shutil
import math
import sys
import time
from pathlib import Path

from services import db
from services.exporter import clean_track, write_outputs
from services.pothole_detector import PotholeDetector
from services.video_processor import DEFAULTS, process_video

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--title", required=True, help='display name, e.g. "Chipata, June 17, 2026"')
ap.add_argument("--job", required=True, help="job id (folder name under data/jobs/)")
ap.add_argument("--date", default="", help="only clips whose name starts with this (e.g. 20260617); several prefixes may be given, comma-separated (e.g. 20230526,20230527)")
ap.add_argument("--interval", type=int, default=DEFAULTS["frame_interval"])
ap.add_argument("--conf", type=float, default=DEFAULTS["conf"])
ap.add_argument("--model", default=None)
ap.add_argument("--recorded-by", default="Lighton Phiri", help="who filmed the footage (credited in the app)")
ap.add_argument("--merge-m", type=float, default=15.0, help="merge detections closer than this (metres); 0 = keep all")
a = ap.parse_args()

clips = sorted((p for p in Path(a.folder).expanduser().rglob("*") if p.suffix.lower() == ".mp4"
                and p.name.startswith(tuple(a.date.split(",")))), key=lambda p: p.name)
job_dir = db.JOBS_DIR / a.job
(job_dir / "clips").mkdir(parents=True, exist_ok=True)
det = PotholeDetector(model_path=a.model, conf=a.conf)
t0 = time.time()
for i, clip in enumerate(clips, 1):
    cdir = job_dir / "clips" / clip.stem
    if (cdir / "stats.json").exists():
        continue
    shutil.rmtree(cdir, ignore_errors=True)
    cdir.mkdir(parents=True)
    try:
        out = process_video(clip, cdir, det, frame_interval=a.interval, max_keyframes=100000, title=clip.name)
    except Exception as e:  # e.g. an I/O error on the footage drive: skip this clip, retry it on the next run
        (cdir / "failed.txt").write_text(f"{type(e).__name__}: {e}\n")
        print(f"[{i}/{len(clips)}] {clip.name}: FAILED ({type(e).__name__}: {e}); skipped, retried on restart", flush=True)
        continue
    print(f"[{i}/{len(clips)}] {clip.name}: {out['stats']['detections']} detections, "
          f"{out['stats']['processing_seconds']} s, {round(time.time() - t0)} s total", flush=True)

# Merge the clips into the job folder
(job_dir / "crops").mkdir(exist_ok=True)
(job_dir / "gps").mkdir(exist_ok=True)
dets, tracks, stats = [], [], {"video": a.title, "clips": 0, "total_frames": 0, "keyframes_processed": 0,
                               "keyframes_with_gps": 0, "keyframes_interpolated": 0, "keyframes_skipped": 0, "detections": 0,
                               "frames_with_potholes": 0, "processing_seconds": 0.0}
failed = []
for clip in clips:
    cdir = job_dir / "clips" / clip.stem
    if not (cdir / "stats.json").exists():
        failed.append(clip.name)
        continue
    s = json.loads((cdir / "stats.json").read_text())
    for k in ("total_frames", "keyframes_processed", "keyframes_with_gps", "keyframes_interpolated",
              "keyframes_skipped", "detections", "frames_with_potholes", "processing_seconds"):
        stats[k] += s.get(k, 0)
    stats["clips"] += 1
    stats.update({k: s[k] for k in ("fps", "frame_interval", "conf_threshold", "model")})
    for f in json.loads((cdir / "detections.geojson").read_text())["features"]:
        p = f["properties"]
        shutil.copy2(cdir / p["crop_image_path"], job_dir / p["crop_image_path"])
        if (cdir / "gps" / f"{p['id']}.jpg").exists():
            shutil.copy2(cdir / "gps" / f"{p['id']}.jpg", job_dir / "gps")
        p["frame_image_path"] = f"clips/{clip.stem}/{p['frame_image_path']}"
        p["clip"] = clip.name
        dets.append(p)
    tracks += json.loads((cdir / "track.geojson").read_text())["features"]


def _dist_m(a, b):
    dlat, dlon = math.radians(b["latitude"] - a["latitude"]), math.radians(b["longitude"] - a["longitude"])
    h = math.sin(dlat / 2) ** 2 + math.cos(math.radians(a["latitude"])) * math.cos(math.radians(b["latitude"])) * math.sin(dlon / 2) ** 2
    return 12742000 * math.asin(math.sqrt(h))


# The same pothole is usually seen in two or three consecutive keyframes: keep the most confident one
stats["raw_detections"] = len(dets)
if a.merge_m > 0:
    kept = []
    for d in sorted(dets, key=lambda d: -d["confidence"]):
        twin = next((k for k in kept if _dist_m(k, d) < a.merge_m), None)
        if twin:
            twin["seen"] = (twin.get("seen") or 1) + 1
        else:
            kept.append(d)
    dets = sorted(kept, key=lambda d: d["timestamp"])
    stats["detections"] = len(dets)
    stats["frames_with_potholes"] = len({d["frame_image_path"] for d in dets})
    stats["merge_m"] = a.merge_m
keep = {d["crop_image_path"] for d in dets}
for c in (job_dir / "crops").glob("*.jpg"):
    if f"crops/{c.name}" not in keep:
        c.unlink()
        (job_dir / "gps" / c.name).unlink(missing_ok=True)
stats["processing_seconds"] = round(stats["processing_seconds"], 1)
stats["max_keyframes"] = 0
stats["recorded_by"] = a.recorded_by
stats["clips_failed"] = failed
write_outputs(job_dir, dets, [c for t in tracks for c in t["geometry"]["coordinates"]], stats, title=a.title)
(job_dir / "track.geojson").write_text(json.dumps(clean_track({"type": "FeatureCollection", "features": tracks})))
print(f"Job {a.job}: {len(clips)} clips, {len(dets)} detections -> {job_dir}")
if failed:
    print(f"WARNING: {len(failed)} clip(s) failed and are not in this job: {', '.join(failed)}. Re-run to retry them.")
    sys.exit(3)
