"""SQLite storage for jobs and detections (prototype)."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from .admin_areas import FIELDS, lookup

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "data"
JOBS_DIR = DATA_DIR / "jobs"
DB_PATH = DATA_DIR / "potholes.db"
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, filename TEXT, created_at TEXT, status TEXT,
  progress REAL DEFAULT 0, message TEXT, stats TEXT
);
CREATE TABLE IF NOT EXISTS detections (
  id TEXT PRIMARY KEY, job_id TEXT, latitude REAL, longitude REAL, confidence REAL,
  timestamp TEXT, frame_image_path TEXT, frame_index INTEGER, speed_kmh INTEGER,
  label TEXT, bbox TEXT, seen INTEGER, clip TEXT, gps_interpolated INTEGER,
  province TEXT, district TEXT, constituency TEXT, ward TEXT
);
CREATE INDEX IF NOT EXISTS idx_det_job ON detections(job_id);
"""


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(detections)")}
    for col, typ in (("seen", "INTEGER"), ("clip", "TEXT"), ("gps_interpolated", "INTEGER"),
                     ("province", "TEXT"), ("district", "TEXT"), ("constituency", "TEXT"), ("ward", "TEXT")):  # databases created before December 2026
        if col not in cols:
            con.execute(f"ALTER TABLE detections ADD COLUMN {col} {typ}")
    # Fill in area names for detections imported before December 2026, and for every detection
    # whenever the boundary files change (e.g. a corrected ward record)
    import hashlib
    bdir = Path(__file__).resolve().parent.parent / "boundaries"
    bhash = hashlib.sha1(b"".join((bdir / f).read_bytes() for f in
                                  ("wards_2016_2021.geojson", "constituencies_2016_2021.geojson"))).hexdigest()
    con.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    old = con.execute("SELECT value FROM meta WHERE key='boundaries'").fetchone()
    where = "" if old is None or old[0] != bhash else " WHERE province IS NULL"
    rows = con.execute("SELECT id, latitude, longitude FROM detections" + where).fetchall()
    for r in rows:
        n = lookup(r["latitude"], r["longitude"])
        con.execute("UPDATE detections SET province=?, district=?, constituency=?, ward=? WHERE id=?",
                    (*(n[k] for k in FIELDS), r["id"]))
    con.execute("INSERT OR REPLACE INTO meta VALUES ('boundaries', ?)", (bhash,))
    con.commit()
    return con


def upsert_job(con, job_id, **fields):
    with _lock:
        cur = con.execute("SELECT id FROM jobs WHERE id=?", (job_id,)).fetchone()
        if "stats" in fields and not isinstance(fields["stats"], str):
            fields["stats"] = json.dumps(fields["stats"])
        if cur is None:
            fields["id"] = job_id
            cols = ",".join(fields)
            con.execute(f"INSERT INTO jobs ({cols}) VALUES ({','.join('?' * len(fields))})",
                        tuple(fields.values()))
        elif fields:
            sets = ",".join(f"{k}=?" for k in fields)
            con.execute(f"UPDATE jobs SET {sets} WHERE id=?", (*fields.values(), job_id))
        con.commit()


def get_job(con, job_id):
    r = con.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["stats"] = json.loads(d["stats"]) if d.get("stats") else None
    return d


def list_jobs(con):
    rows = con.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["stats"] = json.loads(d["stats"]) if d.get("stats") else None
        out.append(d)
    return out


def _named(dets):
    """Area names for each detection (looked up unless already present)."""
    for d in dets:
        if not all(k in d for k in FIELDS):
            d.update(lookup(d["latitude"], d["longitude"]))
    return dets


def insert_detections(con, job_id, dets):
    with _lock:
        con.execute("DELETE FROM detections WHERE job_id=?", (job_id,))
        con.executemany(
            "INSERT INTO detections (id, job_id, latitude, longitude, confidence, timestamp, frame_image_path,"
            " frame_index, speed_kmh, label, bbox, seen, clip, gps_interpolated,"
            " province, district, constituency, ward) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(d["id"], job_id, d["latitude"], d["longitude"], d["confidence"], d["timestamp"],
              d["frame_image_path"], d["frame_index"], d.get("speed_kmh"), d.get("label"),
              json.dumps(d.get("bbox")), d.get("seen"), d.get("clip"),
              int(bool(d.get("gps_interpolated"))), *(d[k] for k in FIELDS)) for d in _named(dets)])
        con.commit()


def get_detections(con, job_id):
    rows = con.execute("SELECT * FROM detections WHERE job_id=? ORDER BY frame_index", (job_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["bbox"] = json.loads(d["bbox"]) if d.get("bbox") else None
        out.append(d)
    return out
