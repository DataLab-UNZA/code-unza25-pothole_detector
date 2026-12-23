#!/bin/bash
# Nightly backup of the Road Condition Monitor database (HOWTO §35): a consistent SQLite copy, checked and compressed,
# kept on the server for 30 days, then copied to Google Drive with the website's rclone remote.
# Installed as /usr/local/sbin/potholes-backup.sh; started by /etc/cron.d/potholes-backup.
set -euo pipefail
umask 077
D=/opt/potholes/backups; mkdir -p "$D"; F="$D/potholes-$(date +%Y%m%d).db"
trap 'rm -f "$F.tmp"' EXIT
/opt/potholes/venv/bin/python3 - "$F.tmp" <<'PY'
import sqlite3, sys
s = sqlite3.connect("file:/opt/potholes/app/backend/data/potholes.db?mode=ro", uri=True)
d = sqlite3.connect(sys.argv[1])
s.backup(d)
assert d.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "integrity check failed"
runs, dets = (d.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("jobs", "detections"))
assert runs and dets, "the copy is empty"
d.close()
print(f"{runs} runs, {dets} detections")
PY
gzip -c "$F.tmp" > "$F.gz.tmp" && mv "$F.gz.tmp" "$F.gz"
find "$D" -name 'potholes-*.db.gz' -mtime +30 -delete
rclone copy "$F.gz" "data-gdrive-unza_ac_zm:DataLab Road Condition Monitor backups/" --checksum
echo "$(date -Is) OK $F.gz"
