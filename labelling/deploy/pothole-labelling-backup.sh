#!/bin/bash
# Nightly backup of the labelling database: a consistent SQLite copy kept on the server for 30 days,
# then copied to Google Drive with the website's rclone remote (folder "DataLab pothole labelling backups").
set -euo pipefail
D=/opt/pothole-labelling/backups; mkdir -p "$D"; F="$D/labelling-$(date +%Y%m%d).sqlite"
/opt/potholes/venv/bin/python3 -c "import sqlite3,sys; s=sqlite3.connect('/opt/pothole-labelling/data/labelling.sqlite'); d=sqlite3.connect(sys.argv[1]); s.backup(d); d.close()" "$F.tmp"
mv "$F.tmp" "$F"; find "$D" -name 'labelling-*.sqlite' -mtime +30 -delete
rclone copy "$F" "data-gdrive-unza_ac_zm:DataLab pothole labelling backups/" --checksum
echo "$(date -Is) OK $F"
