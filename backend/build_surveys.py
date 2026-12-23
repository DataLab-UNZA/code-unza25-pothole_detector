"""Work out the latest survey of each piece of road and the period comparisons (services/surveys.py), and
save them as data/surveys.json for GET /api/surveys. Run after every import; publish_run.sh does this.

  python build_surveys.py
"""
import json
import os
import time

from services import db
from services.admin_areas import lookup
from services.exporter import clean_lines
from services.surveys import build

PATH = db.DATA_DIR / "surveys.json"


class Tracks:
    """Routes read one run at a time, so that they are never all in memory."""

    def __getitem__(self, job_id):
        f = db.JOBS_DIR / job_id / "track.geojson"
        feats = json.loads(f.read_text()).get("features", []) if f.exists() else []
        return [ln for x in feats if x.get("geometry") for ln in clean_lines(x["geometry"]["coordinates"])]


if __name__ == "__main__":
    t = time.time()
    con = db.connect()
    jobs = [j for j in db.list_jobs(con) if j["status"] == "done"]
    out = build(jobs, {j["id"]: db.get_detections(con, j["id"]) for j in jobs}, Tracks(), lookup)
    tmp = PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":")))
    os.replace(tmp, PATH)
    print(f"Surveys: {len(jobs)} runs, {sum(out['totals']['latest'])} of {sum(out['totals']['all'])} shown detections are the latest "
          f"for their road, {sum(out['totals']['hidden'])} hidden; periods {', '.join(out['periods'])} ({time.time() - t:.0f} s)")
