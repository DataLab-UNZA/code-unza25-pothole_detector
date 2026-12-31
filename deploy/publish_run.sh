#!/bin/bash
# Publish one finished batch job to the live Road Condition Monitor (HOWTO §21).
# Run on the laptop from the repository root:
#   bash deploy/publish_run.sh <job> "<title>" [--remove <old-job>]
# Steps: checks stats.json and plates.json, checks that the run went through the false marker filter and that its list is on GitHub, packs the job without clips/ and frames/ and with number plates blurred, copies it to the server,
# imports it with import_job.py, optionally removes an old job (database copied first) and
# prints the runs now live. ACCESS defaults to the DataLab website-upgrade access folder.
set -euo pipefail
JOB=${1:?job id}; TITLE=${2:?title}; OLD=""
[ "${3:-}" = "--remove" ] && OLD=${4:?old job id}
ROOT=${ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
SRC="$ROOT/backend/data/jobs/$JOB"
ACCESS=${ACCESS:-$HOME/Projects/work/2026/misc-datalab26-datalab_website_upgrade/access}
[ -d "$ACCESS" ] || ACCESS=$HOME/mnt/Projects/work/2026/misc-datalab26-datalab_website_upgrade/access
APP=/opt/potholes/app/backend
[ -f "$SRC/stats.json" ] || { echo "No $SRC/stats.json: the run has not finished." >&2; exit 1; }
[ -d "$SRC/gps" ] || { echo "No pictures of the GPS text yet. Run first (backend/): python gps_strips.py data/jobs/$JOB" >&2; exit 1; }
[ -f "$SRC/plates.json" ] || { echo "Number plates not checked yet. Run first (backend/): python blur_plates.py find data/jobs/$JOB" >&2; exit 1; }

# Every marker must be scored by the false marker filter or hidden by another rule (HOWTO §39)
python3 - "$ROOT" "$SRC" <<'PY' || { echo "Run first: python3 evaluation/false_marker_filter/false_marker_filter.py run backend/data/jobs/$JOB" >&2; exit 1; }
import csv, json, sys
from pathlib import Path
root, job = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(root / "backend"))
from services.surveys import hidden_rules
d = [f["properties"] for f in json.loads((job / "detections.geojson").read_text())["features"]]
folder = root / "evaluation" / "false_marker_filter"
scored = {r["id"] for f in (folder / "scores-20261224.csv", *folder.glob("runs/*.csv")) for r in csv.DictReader(f.open())}
other = {i for i, rules in hidden_rules(d).items() if set(rules) - {"filter"}}
left = [x for x in d if x["id"] not in scored | other]
if left:
    sys.exit(f"{len(left)} of {len(d)} markers of {job.name} have not been through the false marker filter.")
PY
LISTS=$(cat "$ROOT"/backend/services/{false_markers,on_vehicle}.json | sha256sum | cut -d' ' -f1)

K=$(mktemp); cp "$ACCESS/id_ed25519_claude_ops" "$K"; chmod 600 "$K"
TAR=$(mktemp --suffix=.tgz); PACK=$(mktemp -d)
trap 'rm -rf "$K" "$TAR" "$PACK"' EXIT
SSH=(ssh -i "$K" -o UserKnownHostsFile="$ACCESS/known_hosts" -o BatchMode=yes -o ConnectTimeout=15 claude-ops@41.63.1.14)

# The server reads the filter's list from GitHub: stop before anything is copied if it does not have this one
"${SSH[@]}" "sudo git -C /opt/potholes/app pull -q --ff-only && cat $APP/services/{false_markers,on_vehicle}.json | sha256sum | grep -q ^$LISTS" ||
  { echo "The lists of hidden markers on the server differ from yours. Commit and push backend/services/ and evaluation/false_marker_filter/runs/, then run this again." >&2; exit 1; }

# Blurred photos (blur_plates.py) replace the originals in the public copy; the list of plates stays here.
tar -C "$ROOT/backend/data/jobs" --exclude="$JOB/clips" --exclude="$JOB/frames" --exclude="$JOB/blurred" \
  --exclude="$JOB/plates*" -cf - "$JOB" | tar -C "$PACK" -xf -
[ -d "$SRC/blurred" ] && cp "$SRC"/blurred/*.jpg "$PACK/$JOB/crops/"
tar -C "$PACK" -czf "$TAR" "$JOB"
echo "Packed $JOB ($(du -h "$TAR" | cut -f1)); copying to the server"
scp -i "$K" -o UserKnownHostsFile="$ACCESS/known_hosts" -o BatchMode=yes "$TAR" claude-ops@41.63.1.14:/tmp/rcm-$JOB.tgz

"${SSH[@]}" "bash -s -- $(printf '%q ' "$JOB" "$TITLE" "$OLD")" <<'REMOTE'
set -euo pipefail
JOB=$1; TITLE=$2; OLD=$3; APP=/opt/potholes/app/backend; DB=$APP/data/potholes.db
sudo cp "$DB" "/opt/potholes/potholes.db.bak-$(date +%Y%m%d-%H%M)"
sudo tar -C "$APP/data/jobs" -xzf "/tmp/rcm-$JOB.tgz" && rm -f "/tmp/rcm-$JOB.tgz"
sudo chown -R potholes: "$APP/data/jobs/$JOB"
sudo -u potholes /opt/potholes/venv/bin/python "$APP/import_job.py" "$APP/data/jobs/$JOB" --title "$TITLE"
if [ -n "$OLD" ]; then
  sudo -u potholes /opt/potholes/venv/bin/python -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('DELETE FROM detections WHERE job_id=?',(sys.argv[2],)); c.execute('DELETE FROM jobs WHERE id=?',(sys.argv[2],)); c.commit()" "$DB" "$OLD"
  sudo rm -rf "$APP/data/jobs/$OLD"; echo "Removed $OLD"
fi
sudo -u potholes nice -n 10 /opt/potholes/venv/bin/python "$APP/build_surveys.py"
sudo systemctl restart potholes-api
for i in $(seq 30); do curl -sf http://127.0.0.1:8001/api/health >/dev/null && break; sleep 2; done
echo "Live runs:"; curl -s http://127.0.0.1:8001/api/results-all | python3 -c '
import json,sys; d=json.load(sys.stdin); dets=d.get("detections",[])
print(len(dets),"detections;",sum(x.get("confidence",0)>=0.5 for x in dets),">=50%")
for j in d.get("jobs",[]): print(" ",j.get("id"),"|",j.get("title") or j.get("filename"))' || true
REMOTE
