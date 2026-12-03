"""FastAPI backend for the pothole detector.

Run:  uvicorn main:app --port 8000      (from the backend/ folder)
"""
from __future__ import annotations

import shutil
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from services import db
from services.pothole_detector import PotholeDetector
from services.video_processor import DEFAULTS, process_video

app = FastAPI(title="Pothole Detector API", version="2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
con = db.connect()
app.mount("/data", StaticFiles(directory=db.JOBS_DIR), name="data")

_detector: Optional[PotholeDetector] = None
_detector_lock = threading.Lock()
_run_lock = threading.Lock()  # one video at a time on CPU


class PotholeDetection(BaseModel):  # data model from the original specification
    id: str
    latitude: float
    longitude: float
    confidence: float
    timestamp: str
    frame_image_path: str


class ProcessRequest(BaseModel):
    jobId: str
    frameInterval: int = DEFAULTS["frame_interval"]
    maxKeyframes: int = DEFAULTS["max_keyframes"]
    confidence: float = DEFAULTS["conf"]


def get_detector(conf: float) -> PotholeDetector:
    global _detector
    with _detector_lock:
        if _detector is None:
            _detector = PotholeDetector(conf=conf)
        _detector.conf = conf
        return _detector


@app.get("/api/health")
def health():
    try:
        d = get_detector(DEFAULTS["conf"])
        return {"ok": True, "model": d.model_path.name, "classes": d.names}
    except FileNotFoundError as e:
        return {"ok": False, "error": str(e)}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    if not file.filename.lower().endswith((".mp4", ".avi", ".mov", ".mkv")):
        raise HTTPException(400, "Please upload an MP4, AVI, MOV or MKV video")
    job_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    job_dir = db.JOBS_DIR / job_id
    job_dir.mkdir(parents=True)
    dest = job_dir / ("input" + Path(file.filename).suffix.lower())
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f, length=8 * 1024 * 1024)
    db.upsert_job(con, job_id, filename=file.filename, created_at=datetime.now().isoformat(timespec="seconds"),
                  status="uploaded", progress=0, message="Uploaded")
    return {"jobId": job_id, "filename": file.filename, "sizeMB": round(dest.stat().st_size / 1e6, 1)}


def _run(job_id: str, req: ProcessRequest):
    job = db.get_job(con, job_id)
    job_dir = db.JOBS_DIR / job_id
    video = next(job_dir.glob("input.*"))
    with _run_lock:
        try:
            det = get_detector(req.confidence)
            db.upsert_job(con, job_id, status="processing", progress=0.01, message="Extracting keyframes")
            out = process_video(video, job_dir, det, frame_interval=req.frameInterval,
                                max_keyframes=req.maxKeyframes, title=job["filename"],
                                progress_cb=lambda p, m: db.upsert_job(con, job_id, progress=p, message=m))
            db.insert_detections(con, job_id, out["detections"])
            db.upsert_job(con, job_id, status="done", progress=1.0, stats=out["stats"],
                          message=f"{out['stats']['detections']} potholes in {out['stats']['frames_with_potholes']} frames")
        except Exception as e:  # surface errors to the UI
            db.upsert_job(con, job_id, status="error", message=f"{type(e).__name__}: {e}")
            raise


@app.post("/api/process")
def process(req: ProcessRequest):
    job = db.get_job(con, req.jobId)
    if not job:
        raise HTTPException(404, "Unknown jobId")
    if job["status"] == "processing":
        return {"jobId": req.jobId, "status": "processing"}
    db.upsert_job(con, req.jobId, status="queued", progress=0, message="Queued")
    threading.Thread(target=_run, args=(req.jobId, req), daemon=True).start()
    return {"jobId": req.jobId, "status": "queued"}


@app.get("/api/status/{job_id}")
def status(job_id: str):
    job = db.get_job(con, job_id)
    if not job:
        raise HTTPException(404, "Unknown jobId")
    return job


@app.get("/api/jobs")
def jobs():
    return db.list_jobs(con)


@app.get("/api/results/{job_id}")
def results(job_id: str):
    job = db.get_job(con, job_id)
    if not job:
        raise HTTPException(404, "Unknown jobId")
    dets = db.get_detections(con, job_id)
    track_file = db.JOBS_DIR / job_id / "track.geojson"
    track = []
    if track_file.exists():
        import json
        feats = json.loads(track_file.read_text()).get("features", [])
        track = feats[0]["geometry"]["coordinates"] if feats else []
    base = f"/data/{job_id}"
    return {
        "job": job,
        "detections": [{"id": d["id"], "latitude": d["latitude"], "longitude": d["longitude"],
                        "confidence": d["confidence"], "timestamp": d["timestamp"],
                        "frameImage": f"{base}/{d['frame_image_path']}",
                        "frame_image_path": d["frame_image_path"], "frameIndex": d["frame_index"],
                        "speedKmh": d["speed_kmh"]} for d in dets],
        "track": track,
        "mapUrl": f"{base}/map.html", "geojsonUrl": f"{base}/detections.geojson",
    }
