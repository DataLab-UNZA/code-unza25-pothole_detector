"""Video -> keyframes -> GPS overlay OCR -> YOLO -> detections (+ GeoJSON and standalone map.html)."""
from __future__ import annotations

import json
import logging
import math
import os
import statistics
from datetime import datetime
import time
import uuid
from pathlib import Path
from typing import Callable, Optional

import cv2

from .exporter import write_outputs
from .gps_parser import GPSReading, read_overlay
from .overlay_reader import read_position, strip
from .pothole_detector import PotholeDetector

MAX_SPEED_MS = 50.0  # 180 km/h: faster than the car can have gone
MAX_GAP_S = 10.0  # longest gap between two good GPS fixes that may be interpolated across
FLIP_WINDOW = 20     # keyframes either side used as reference for the digit-flip check
FLIP_MIN_DEG = 0.01  # smallest single-digit difference treated as an OCR digit flip (~1 km)
DEFAULTS = dict(frame_interval=30, max_keyframes=300, conf=0.4, thumb_width=960)


def _crop(annotated, bbox, pad=0.6, min_side=220, out_w=360):
    """Crop around one detection for public display: full frames stay private. It can show vehicles, so blur_plates.py runs before publishing."""
    h, w = annotated.shape[:2]
    x1, y1, x2, y2 = bbox
    bw, bh = x2 - x1, y2 - y1
    px, py = max(bw * pad, (min_side - bw) / 2, 0), max(bh * pad, (min_side - bh) / 2, 0)
    X1, Y1 = max(0, int(x1 - px)), max(0, int(y1 - py))
    X2, Y2 = min(w, int(x2 + px)), min(h, int(y2 + py))
    c = annotated[Y1:Y2, X1:X2]
    if c.shape[1] > out_w:
        c = cv2.resize(c, (out_w, int(c.shape[0] * out_w / c.shape[1])))
    return c


def _haversine_m(a, b):
    R = 6371000.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def _digit_flip(value: float, ref: float, places: int = 4) -> float:
    """Size (deg) of the gap if value and ref, written with `places` decimals, differ in exactly one
    digit worth >= FLIP_MIN_DEG (smaller trailing digits may differ: normal movement); else 0.0."""
    a, b = f"{value:.{places}f}", f"{ref:.{places}f}"
    if len(a) != len(b) or a[0] != b[0]:
        return 0.0
    dot = a.index(".")
    big = [k for k, (x, y) in enumerate(zip(a, b))
           if x != y and (k < dot or 10.0 ** -(k - dot) >= FLIP_MIN_DEG)]
    if len(big) != 1:
        return 0.0
    k = big[0]
    unit = 10.0 ** (dot - k - 1) if k < dot else 10.0 ** -(k - dot)
    gap = abs(value - ref)
    return gap if abs(gap - abs(int(a[k]) - int(b[k])) * unit) < unit * 0.5 else 0.0


def _hms(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _keyframes(video_path: Path, frame_interval: int):
    """Return (fps, total_frames, generator of (frame_index, BGR frame)) for every frame_interval-th frame.

    Fast path (PyAV installed, POTHOLE_FAST_DECODE not 0): when every wanted frame is an I-frame (dashcam
    clips: an I-frame every 15 frames, wanted every 30th), decode the I-frames only; identical frames,
    about 3x less decoding. Otherwise OpenCV decodes every frame and keeps every frame_interval-th one."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    def opencv():
        idx = 0
        try:
            while cap.grab():
                if idx % frame_interval == 0:
                    ok, frame = cap.retrieve()
                    if not ok:
                        break
                    yield idx, frame
                idx += 1
        finally:
            cap.release()

    if os.environ.get("POTHOLE_FAST_DECODE", "1") == "0":
        return fps, total, opencv
    try:
        import av
    except ImportError:
        return fps, total, opencv

    def iframes(c):  # indices of the I-frames, from packet flags (no decoding)
        s = c.streams.video[0]
        return {round(float(p.pts * s.time_base) * fps) for p in c.demux(s) if p.pts is not None and p.is_keyframe}

    with av.open(str(video_path)) as c:
        keys = iframes(c)
    wanted = range(0, total, frame_interval)
    if not total or not all(i in keys for i in wanted):
        return fps, total, opencv
    cap.release()

    def pyav_iframes():
        with av.open(str(video_path)) as c:
            s = c.streams.video[0]
            s.codec_context.skip_frame = "NONKEY"
            s.thread_type = "AUTO"
            for f in c.decode(s):
                idx = round(float(f.time) * fps)
                if idx % frame_interval == 0:
                    yield idx, f.to_ndarray(format="bgr24")
    return fps, total, pyav_iframes


def process_video(video_path: str | Path, job_dir: str | Path, detector: PotholeDetector,
                  frame_interval: int = DEFAULTS["frame_interval"],
                  max_keyframes: int = DEFAULTS["max_keyframes"],
                  thumb_width: int = DEFAULTS["thumb_width"],
                  title: Optional[str] = None,
                  progress_cb: Optional[Callable[[float, str], None]] = None) -> dict:
    video_path, job_dir = Path(video_path), Path(job_dir)
    frames_dir = job_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    crops_dir = job_dir / "crops"
    crops_dir.mkdir(exist_ok=True)
    gps_dir = job_dir / "gps"
    gps_dir.mkdir(exist_ok=True)

    log = logging.getLogger(f"job.{job_dir.name}")
    log.setLevel(logging.INFO)
    log.handlers.clear()
    fh = logging.FileHandler(job_dir / "processing.log", mode="w")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(fh)
    log.addHandler(logging.StreamHandler())

    fps, total, frames = _keyframes(video_path, frame_interval)
    planned = min(max_keyframes, max(1, total // frame_interval + 1)) if total else max_keyframes
    log.info("Video %s: %d frames @ %.2f fps; every %dth frame, cap %d keyframes, conf %.2f, model %s, decoder %s",
             video_path.name, total, fps, frame_interval, max_keyframes, detector.conf, detector.model_path.name,
             frames.__name__)

    records, skipped = [], []
    n_key, n_hits, t0 = 0, 0, time.time()
    # Pass 1: OCR + detection on every keyframe
    for idx, frame in frames():
        if n_key >= max_keyframes:
            break
        n_key += 1
        vt = idx / fps
        reading, raw = read_overlay(frame)
        text = read_position(frame)
        if text.sure:  # the reader made for this text is more reliable than general OCR, which still gives the clock
            reading = GPSReading(text.latitude, text.longitude, reading.timestamp if reading else None, text.speed_kmh, raw)
        gps = strip(frame) if text.found else None
        if reading is None:
            log.warning("frame %d (%s): GPS not parsed; position will be interpolated if possible. OCR=%r",
                        idx, _hms(vt), raw[:120])
        dets, annotated = detector.detect(frame)
        fname = None
        if dets:
            n_hits += len(dets)
            fname = f"frame_{idx:06d}.jpg"
            h, w = annotated.shape[:2]
            thumb = cv2.resize(annotated, (thumb_width, int(h * thumb_width / w))) if w > thumb_width else annotated
            cv2.imwrite(str(frames_dir / fname), thumb, [cv2.IMWRITE_JPEG_QUALITY, 82])
        crops = [_crop(annotated, d["bbox"]) for d in dets]
        records.append({"idx": idx, "vt": vt, "r": reading, "raw": raw, "dets": dets, "fname": fname,
                        "crops": crops, "why": None if reading else "gps_unparsed", "gps": gps if dets else None})
        if progress_cb:
            progress_cb(min(0.99, n_key / planned), f"Keyframe {n_key}/{planned}: {n_hits} detections so far")

    # Pass 2a: reject positions far from the median of neighbouring keyframes (OCR digit errors)
    fixed = [rec for rec in records if rec["r"]]
    for i, rec in enumerate(fixed):
        nb = [fixed[j] for j in range(max(0, i - 5), min(len(fixed), i + 6)) if j != i]
        if len(nb) >= 3:
            mlat = statistics.median(n["r"].latitude for n in nb)
            mlon = statistics.median(n["r"].longitude for n in nb)
            dt = statistics.median(abs(n["vt"] - rec["vt"]) for n in nb)
            dist = _haversine_m((mlat, mlon), (rec["r"].latitude, rec["r"].longitude))
            limit = 300.0 + 35.0 * dt
            if dist > limit:
                rec["why"], rec["dist"] = "gps_outlier", round(dist)
                log.warning("frame %d (%s): GPS %.0f m from neighbours (> %.0f m); treated as OCR error",
                            rec["idx"], _hms(rec["vt"]), dist, limit)
    # Pass 2a (digit flips): OCR sometimes misreads one digit of a coordinate for several frames
    # in a row (e.g. longitude off by exactly 0.04 deg), which can outvote the +/-5 median above.
    # Compare with the median of a wider window and reject a fix whose latitude or longitude
    # differs from it in exactly one digit worth >= FLIP_MIN_DEG, when the jump is also too far
    # to have been driven.
    for i, rec in enumerate(fixed):
        if rec["why"]:
            continue
        nb = [fixed[j] for j in range(max(0, i - FLIP_WINDOW), min(len(fixed), i + FLIP_WINDOW + 1))
              if j != i and not fixed[j]["why"]]
        if len(nb) < 6:
            continue
        mlat = statistics.median(n["r"].latitude for n in nb)
        mlon = statistics.median(n["r"].longitude for n in nb)
        dt = statistics.median(abs(n["vt"] - rec["vt"]) for n in nb)
        dist = _haversine_m((mlat, mlon), (rec["r"].latitude, rec["r"].longitude))
        flip = _digit_flip(rec["r"].latitude, mlat) or _digit_flip(rec["r"].longitude, mlon)
        if flip and dist > 300.0 + 35.0 * dt:
            rec["why"], rec["dist"] = "gps_digit_flip", round(dist)
            log.warning("frame %d (%s): one GPS digit differs from neighbours by %.4f deg (%.0f m); treated as OCR error",
                        rec["idx"], _hms(rec["vt"]), flip, dist)
    # Pass 2a (driving speed): reject a fix that the car could not have reached from most of the fixes around it
    # (at most a minute away). Smaller errors than the two checks above, down to a few tens of metres.
    left = [rec for rec in fixed if not rec["why"]]
    odd = []
    for i, rec in enumerate(left):
        nb = [n for n in left[max(0, i - 4):i] + left[i + 1:i + 5] if abs(n["vt"] - rec["vt"]) <= 60]
        far = sum(_haversine_m((n["r"].latitude, n["r"].longitude), (rec["r"].latitude, rec["r"].longitude))
                  > MAX_SPEED_MS * abs(n["vt"] - rec["vt"]) + 15 for n in nb)
        if far * 2 > len(nb):
            odd.append(rec)
    for rec in odd:
        rec["why"] = "gps_too_far"
        log.warning("frame %d (%s): position cannot be reached from its neighbours; treated as misread", rec["idx"], _hms(rec["vt"]))
    for rec in fixed:
        if rec["why"]:
            rec["r"] = None

    # Pass 2a': frames without a usable fix get a position interpolated in video time between the
    # nearest good fixes before and after (at most MAX_GAP_S apart); otherwise they are skipped.
    fixes = [rec for rec in records if rec["r"]]
    good, j = [], 0
    for rec in records:
        rec["interp"] = False
        if rec["r"] is None:
            while j < len(fixes) and fixes[j]["vt"] < rec["vt"]:
                j += 1
            a, b = (fixes[j - 1] if j > 0 else None), (fixes[j] if j < len(fixes) else None)
            if a and b and b["vt"] - a["vt"] <= MAX_GAP_S:
                f = (rec["vt"] - a["vt"]) / (b["vt"] - a["vt"])
                ra, rb = a["r"], b["r"]
                rec["r"] = GPSReading(ra.latitude + f * (rb.latitude - ra.latitude),
                                      ra.longitude + f * (rb.longitude - ra.longitude), None, None, "")
                rec["interp"] = True
            else:
                item = {"frame_index": rec["idx"], "video_time": _hms(rec["vt"]), "reason": rec["why"],
                        "ocr": rec["raw"]}
                if rec.get("dist") is not None:
                    item["distance_from_neighbours_m"] = rec["dist"]
                skipped.append(item)
                if rec["fname"]:
                    (frames_dir / rec["fname"]).unlink(missing_ok=True)
                continue
        good.append(rec)

    # Pass 2b: overlay clock = median(OCR time - video time) + video time (fixes misread seconds)
    offsets = []
    for rec in good:
        if rec["r"].timestamp:
            try:
                offsets.append(datetime.fromisoformat(rec["r"].timestamp).timestamp() - rec["vt"])
            except ValueError:
                pass
    base = statistics.median(offsets) if offsets else None

    detections, track = [], []
    for rec in good:
        r, vt = rec["r"], rec["vt"]
        if not rec["interp"]:
            track.append([r.longitude, r.latitude])
        ts = (datetime.fromtimestamp(base + vt).strftime("%Y-%m-%dT%H:%M:%S") if base is not None
              else f"video+{_hms(vt)}")
        for d, crop in zip(rec["dets"], rec["crops"]):
            did = uuid.uuid4().hex[:12]
            cv2.imwrite(str(crops_dir / f"{did}.jpg"), crop, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if rec["gps"] is not None:
                cv2.imwrite(str(gps_dir / f"{did}.jpg"), rec["gps"], [cv2.IMWRITE_JPEG_QUALITY, 72])
            detections.append({
                "id": did, "crop_image_path": f"crops/{did}.jpg",
                "latitude": r.latitude, "longitude": r.longitude,
                "confidence": d["confidence"], "timestamp": ts,
                "frame_image_path": f"frames/{rec['fname']}",
                "frame_index": rec["idx"], "video_time": _hms(vt), "speed_kmh": r.speed_kmh,
                "label": d["label"], "bbox": d["bbox"], "gps_interpolated": rec["interp"],
            })
        if rec["dets"]:
            log.info("frame %d (%s) %s: %d detection(s), max conf %.2f", rec["idx"], _hms(vt), ts,
                     len(rec["dets"]), max(d["confidence"] for d in rec["dets"]))
    skipped.sort(key=lambda x: x["frame_index"])

    stats = {
        "video": title or video_path.name, "fps": round(fps, 2), "total_frames": total,
        "keyframes_processed": n_key, "keyframes_with_gps": len(track),
        "keyframes_interpolated": sum(rec["interp"] for rec in good),
        "keyframes_skipped": len(skipped), "detections": len(detections),
        "frames_with_potholes": len({d["frame_index"] for d in detections}),
        "frame_interval": frame_interval, "max_keyframes": max_keyframes, "conf_threshold": detector.conf,
        "model": detector.model_path.name, "processing_seconds": round(time.time() - t0, 1),
    }
    (job_dir / "skipped_frames.json").write_text(json.dumps(skipped, indent=2))
    write_outputs(job_dir, detections, track, stats, title=title or video_path.stem)
    log.info("Done: %s", json.dumps(stats))
    for h in list(log.handlers):
        h.close()
        log.removeHandler(h)
    return {"detections": detections, "track": track, "stats": stats, "skipped": skipped}
