"""Command-line processing (no web UI needed). The job also appears in the web app's Results page.

Example:
  python process_video.py ~/Videos/sample-unza25-pothole_detector-central_street_to_great_east_road.mp4
"""
import argparse
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from services import db
from services.pothole_detector import PotholeDetector
from services.video_processor import DEFAULTS, process_video


def main():
    ap = argparse.ArgumentParser(description="Detect and geolocate potholes in a dashcam video")
    ap.add_argument("video")
    ap.add_argument("--interval", type=int, default=DEFAULTS["frame_interval"], help="process every Nth frame (default 30)")
    ap.add_argument("--max-keyframes", type=int, default=DEFAULTS["max_keyframes"], help="cap (default 300)")
    ap.add_argument("--conf", type=float, default=DEFAULTS["conf"], help="confidence threshold (default 0.4)")
    ap.add_argument("--model", default=None, help="path to .pt weights (default models/pothole.pt)")
    ap.add_argument("--copy", action="store_true", help="copy the video into the job folder (default: symlink)")
    a = ap.parse_args()

    src = Path(a.video).expanduser().resolve()
    con = db.connect()
    job_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    job_dir = db.JOBS_DIR / job_id
    job_dir.mkdir(parents=True)
    dst = job_dir / ("input" + src.suffix.lower())
    shutil.copy2(src, dst) if a.copy else dst.symlink_to(src)
    db.upsert_job(con, job_id, filename=src.name, created_at=datetime.now().isoformat(timespec="seconds"),
                  status="processing", progress=0, message="CLI run")

    det = PotholeDetector(model_path=a.model, conf=a.conf)
    out = process_video(dst, job_dir, det, frame_interval=a.interval, max_keyframes=a.max_keyframes,
                        title=src.name,
                        progress_cb=lambda p, m: print(f"\r{p * 100:5.1f}%  {m}", end="", flush=True))
    print()
    db.insert_detections(con, job_id, out["detections"])
    s = out["stats"]
    db.upsert_job(con, job_id, status="done", progress=1.0, stats=s,
                  message=f"{s['detections']} potholes in {s['frames_with_potholes']} frames")
    print(f"\nJob {job_id}: {s['detections']} detections in {s['frames_with_potholes']} frames; "
          f"{s['keyframes_skipped']} keyframes skipped (see skipped_frames.json); {s['processing_seconds']} s")
    print(f"Standalone map : {job_dir / 'map.html'}")
    print(f"GeoJSON        : {job_dir / 'detections.geojson'}")


if __name__ == "__main__":
    main()
