"""FastAPI backend for the pothole detector.

Run:  uvicorn main:app --port 8000      (from the backend/ folder)
"""
from __future__ import annotations

import json
import os
import shutil
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from services import db
from services.downloads import detections_csv, tag_geojson
from services.exporter import thin_line
from services.pothole_detector import PotholeDetector
from services.surveys import split
from services.video_processor import DEFAULTS, process_video

app = FastAPI(title="Pothole Detector API", version="2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
con = db.connect()
app.mount("/data", StaticFiles(directory=db.JOBS_DIR), name="data")

_detector: Optional[PotholeDetector] = None
_detector_lock = threading.Lock()
_run_lock = threading.Lock()  # one video at a time on CPU

# Production settings (see deploy/). UPLOAD_TOKEN set => uploads need it; PUBLIC_MODE=1 => only crops are exposed.
UPLOAD_TOKEN = os.environ.get("UPLOAD_TOKEN", "")
PUBLIC_MODE = os.environ.get("PUBLIC_MODE", "0") == "1"
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "1024"))
MIN_FREE_GB = float(os.environ.get("MIN_FREE_GB", "5"))


@app.middleware("http")
async def _hide_private_files(request, call_next):
    """In public mode never serve uploaded videos or full frames (faces, plates); crops only."""
    parts = request.url.path.split("/")
    if PUBLIC_MODE and len(parts) > 3 and parts[1] == "data" and (parts[3] in ("frames", "map.html")
                                                                    or parts[3].startswith("input.")):
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse("Not available", status_code=404)
    return await call_next(request)


def _check_token(token: Optional[str]):
    if UPLOAD_TOKEN and token != UPLOAD_TOKEN:
        raise HTTPException(401, "Uploads are restricted to DataLab staff: a valid upload token is required")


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
        return {"ok": True, "model": d.model_path.name, "classes": d.names,
                "uploadsRestricted": bool(UPLOAD_TOKEN), "publicMode": PUBLIC_MODE}
    except FileNotFoundError as e:
        return {"ok": False, "error": str(e)}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...), x_upload_token: Optional[str] = Header(None)):
    _check_token(x_upload_token)
    if shutil.disk_usage(db.JOBS_DIR).free < MIN_FREE_GB * 1e9:
        raise HTTPException(507, "The server is low on disk space; please try again later")
    if not file.filename.lower().endswith((".mp4", ".avi", ".mov", ".mkv")):
        raise HTTPException(400, "Please upload an MP4, AVI, MOV or MKV video")
    job_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    job_dir = db.JOBS_DIR / job_id
    job_dir.mkdir(parents=True)
    dest = job_dir / ("input" + Path(file.filename).suffix.lower())
    size = 0
    with dest.open("wb") as f:
        while chunk := file.file.read(8 * 1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_MB * 1e6:
                f.close()
                shutil.rmtree(job_dir, ignore_errors=True)
                raise HTTPException(413, f"Video larger than {MAX_UPLOAD_MB} MB; split it into shorter clips")
            f.write(chunk)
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
def process(req: ProcessRequest, x_upload_token: Optional[str] = Header(None)):
    _check_token(x_upload_token)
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


def _gps_images(job_id):
    """Markers of a run that have a picture of the GPS text in their original frame (backend/gps_strips.py)."""
    return {f.stem for f in (db.JOBS_DIR / job_id / "gps").glob("*.jpg")}


def _originals(job_id):
    """Markers of a run whose whole original frame is published, with plates, faces and heads blurred (HOWTO §44)."""
    return {f.stem for f in (db.JOBS_DIR / job_id / "original").glob("*.webp")}


def _detection(job_id, d, gps=frozenset(), originals=frozenset()):
    base = f"/data/{job_id}"
    return {"id": d["id"], "jobId": job_id, "latitude": d["latitude"], "longitude": d["longitude"],
            "confidence": d["confidence"], "timestamp": d["timestamp"],
            "frameImage": f"{base}/crops/{d['id']}.jpg" if PUBLIC_MODE else f"{base}/{d['frame_image_path']}",
            "cropImage": f"{base}/crops/{d['id']}.jpg", "frameIndex": d["frame_index"],
            "speedKmh": d["speed_kmh"], "seen": d.get("seen"), "clip": d.get("clip"),
            "gpsInterpolated": bool(d.get("gps_interpolated")),
            "gpsImage": f"{base}/gps/{d['id']}.jpg?v=2" if d["id"] in gps else None,
            "originalImage": f"{base}/original/{d['id']}.webp" if d["id"] in originals else None,
            "province": d.get("province"), "district": d.get("district"),
            "constituency": d.get("constituency"), "ward": d.get("ward")}


def _track(job_id):
    import json
    track_file = db.JOBS_DIR / job_id / "track.geojson"
    if not track_file.exists():
        return []
    feats = json.loads(track_file.read_text()).get("features", [])
    # One line per clip for batch jobs; a single-clip job has one line.
    from services.exporter import clean_lines
    return [line for f in feats if f.get("geometry") for line in clean_lines(f["geometry"]["coordinates"])]


@app.get("/api/results/{job_id}")
def results(job_id: str):
    job = db.get_job(con, job_id)
    if not job:
        raise HTTPException(404, "Unknown jobId")
    shown, hidden = split(db.get_detections(con, job_id))
    gps, originals = _gps_images(job_id), _originals(job_id)
    return {"job": job, "detections": [_detection(job_id, d, gps, originals) for d in shown], "hidden": {job_id: hidden},
            "tracks": _track(job_id), "mapUrl": f"/data/{job_id}/map.html", "geojsonUrl": f"/api/geojson/{job_id}"}


@app.get("/api/geojson/{job_id}")
def geojson(job_id: str):
    """Every detection of one run, also the hidden ones, with the rule that hides them (hidden_rule)."""
    f = db.JOBS_DIR / job_id / "detections.geojson"
    if not db.get_job(con, job_id) or not f.exists():
        raise HTTPException(404, "Unknown jobId")
    return Response(json.dumps(tag_geojson(json.loads(f.read_text()))), media_type="application/geo+json",
                    headers={"Content-Disposition": f'attachment; filename="{job_id}-detections.geojson"'})


@app.get("/api/detections.csv")
def all_detections_csv():
    """Every detection of every published run as CSV, also the hidden ones, with the rule that hides them."""
    jobs = [j for j in db.list_jobs(con) if j["status"] == "done"]
    return Response(detections_csv((j["id"], db.get_detections(con, j["id"])) for j in jobs), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="road-condition-monitor-detections.csv"'})


@app.get("/api/area")
def area(level: str, name: str, district: str | None = None):
    """Outline of a ward, constituency, district or province (2016-2021 electoral boundaries)."""
    from services.admin_areas import outline
    return outline(level, name, district)


@app.get("/api/representatives")
def representatives():
    """2026 MPs matched to 2016-2021 constituencies, and 2026 ward councillors and mayors from council
    websites matched to 2016-2021 wards ("district|ward" keys); unambiguous matches only, with sources."""
    b = Path(__file__).parent / "boundaries"
    data = json.loads((b / "leaders_2026_matched.json").read_text())
    c = json.loads((b / "councillors_2026_matched.json").read_text())
    data.update(wards=c["wards"], ward_source=c["source"], ward_councils=c["councils"])
    return data


_ALL_CACHE: dict = {}


def _all_signature(jobs):
    """Changes whenever a run is published, re-imported or its detections change."""
    files = [db.DB_PATH, db.DB_PATH.with_name(db.DB_PATH.name + "-wal")]
    files += [db.JOBS_DIR / j["id"] / n for j in jobs for n in ("track.geojson", "gps", "original")]
    return tuple((j["id"], j.get("status")) for j in jobs) + tuple(f.stat().st_mtime_ns for f in files if f.exists())


def _json_response(request: Request, key: str, build):
    """Serve a large JSON payload from memory, gzip-compressed when the browser accepts it."""
    import gzip
    sig, make = build
    hit = _ALL_CACHE.get(key)
    if not hit or hit[0] != sig:
        raw = json.dumps(make(), separators=(",", ":")).encode()
        hit = _ALL_CACHE[key] = (sig, raw, gzip.compress(raw, 6))
    headers = {"Cache-Control": "no-cache", "Vary": "Accept-Encoding"}
    if "gzip" in request.headers.get("accept-encoding", ""):
        return Response(hit[2], media_type="application/json", headers={**headers, "Content-Encoding": "gzip"})
    return Response(hit[1], media_type="application/json", headers=headers)


@app.get("/api/stats")
def stats_all(request: Request):
    """Counts per run, area and certainty band for the Statistics page (a few KB instead of every
    detection). Cached and gzip-compressed like /api/results-all."""
    from stats_summary import summarise
    jobs = [j for j in db.list_jobs(con) if j["status"] == "done"]

    def make():
        parts = {j["id"]: split(db.get_detections(con, j["id"])) for j in jobs}
        return summarise(jobs, {k: v[0] for k, v in parts.items()}, {k: v[1] for k, v in parts.items()})
    return _json_response(request, "stats", (_all_signature(jobs), make))


@app.get("/api/results-all")
def results_all(request: Request):
    """Every finished survey run on one map: detections tagged with their run, plus each run's route
    (thinned for drawing). Cached in memory and gzip-compressed; rebuilt when a run changes."""
    jobs = [j for j in db.list_jobs(con) if j["status"] == "done"]

    def make():
        parts = {j["id"]: split(db.get_detections(con, j["id"])) for j in jobs}
        gps = {j["id"]: _gps_images(j["id"]) for j in jobs}
        originals = {j["id"]: _originals(j["id"]) for j in jobs}
        return {"jobs": jobs, "hidden": {k: v[1] for k, v in parts.items()},
                "detections": [_detection(j["id"], d, gps[j["id"]], originals[j["id"]]) for j in jobs for d in parts[j["id"]][0]],
                "tracks": {j["id"]: [thin_line(l) for l in _track(j["id"])] for j in jobs}}
    return _json_response(request, "results-all", (_all_signature(jobs), make))


@app.get("/api/surveys")
def surveys(request: Request):
    """Latest survey of each piece of road and period comparisons, worked out at publishing time by
    build_surveys.py (never on request: the server is small)."""
    f = db.DATA_DIR / "surveys.json"
    if not f.exists():
        raise HTTPException(404, "Run build_surveys.py first")
    return _json_response(request, "surveys", (f.stat().st_mtime_ns, lambda: json.loads(f.read_text())))
