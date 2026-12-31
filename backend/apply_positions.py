"""Put corrected positions into the job folders and, on the server, into the database.

  python apply_positions.py ../evaluation/gps_check/positions-20261231.csv [--jobs data/jobs]

The list has one row per marker (id, trip, latitude, longitude, position: read or estimated). The position it had
before stays in detections.geojson as ocr_latitude and ocr_longitude. Running it twice changes nothing more.
Afterwards run build_surveys.py and restart the service. Counts per area follow the new positions.
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("list", type=Path)
ap.add_argument("--jobs", type=Path, default=Path(__file__).resolve().parent / "data" / "jobs")
a = ap.parse_args()
rows = defaultdict(dict)
for r in csv.DictReader(a.list.open()):
    rows[r["trip"]][r["id"]] = (float(r["latitude"]), float(r["longitude"]), r["position"] == "estimated")
done = {}
for job, new in rows.items():
    f = a.jobs / job / "detections.geojson"
    gj = json.loads(f.read_text())
    n = 0
    for x in gj["features"]:
        p = x["properties"]
        # every other marker's position was read from the text and confirmed, so none stays "estimated"
        lat, lon, estimated = new.get(p["id"], (p["latitude"], p["longitude"], False))
        if (lat, lon) != (p["latitude"], p["longitude"]):
            p.setdefault("ocr_latitude", p["latitude"])
            p.setdefault("ocr_longitude", p["longitude"])
            p["latitude"], p["longitude"] = lat, lon
            x["geometry"]["coordinates"] = [lon, lat]
            n += 1
        p["gps_interpolated"] = estimated
        done[p["id"]] = (lat, lon, int(estimated))
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(gj))
    tmp.replace(f)
    print(f"{job}: {n} positions changed")
missing = {i for v in rows.values() for i in v} - set(done)
if missing:
    raise SystemExit(f"{len(missing)} markers of the list are not in the job folders: {sorted(missing)[:5]}")

db = a.jobs.parent / "potholes.db"
if db.exists():
    from services import db as store
    con = store.connect()
    con.executemany("UPDATE detections SET province = CASE WHEN latitude=? AND longitude=? THEN province END,"
                    " latitude=?, longitude=?, gps_interpolated=? WHERE id=?",
                    [(la, lo, la, lo, e, i) for i, (la, lo, e) in done.items()])
    con.commit()
    store.connect()  # looks up the areas of the moved markers
    print("Database updated:", con.execute("SELECT COUNT(*) FROM detections WHERE province IS NULL").fetchone()[0], "markers without an area")
