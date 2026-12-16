#!/bin/bash
# Upload blurred wave-1 frames and their items to the labelling service (session 03, December 6, 2026).
# Run from the paper repository root after scripts-potholepaper26-prepare_labelling_upload.py. Safe to re-run:
# only images not yet on the server are sent, and the import keeps existing annotations.
#   bash datasets/scripts-potholepaper26-sync_labelling_upload.sh
# ACCESS = folder with the DataLab server ssh helper (default: the website-upgrade folder's access/).
set -euo pipefail
ACCESS=${ACCESS:-$HOME/Projects/work/2026/misc-datalab26-datalab_website_upgrade/access}
[ -f "$ACCESS/ssh.sh" ] || ACCESS=$HOME/mnt/2026/misc-datalab26-datalab_website_upgrade/access
S="bash $ACCESS/ssh.sh"
UP=datasets/evalset/upload
J=$UP/db-potholepaper26-labelling_items-wave${WAVE:-1}.jsonl   # WAVE=2 or WAVE=3 for the later waves (session 06)
have=$($S 'sudo ls /opt/pothole-labelling/data/images' | sort)
todo=$(comm -23 <(ls $UP/images | sort) <(echo "$have"))
n=$(echo "$todo" | grep -c . || true)
echo "sending $n new images"
if [ "$n" -gt 0 ]; then
  (cd $UP/images && echo "$todo" | tar -cf - -T -) | $S 'sudo tar -xf - -C /opt/pothole-labelling/data/images && sudo chown -R potholes:potholes /opt/pothole-labelling/data/images'
fi
$S 'cat > /tmp/pl-items.jsonl' < $J
$S 'sudo -u potholes bash -c "set -a; . /opt/pothole-labelling/labelling.env; cd /opt/pothole-labelling/app/labelling && /opt/potholes/venv/bin/python3 manage.py import /tmp/pl-items.jsonl && /opt/potholes/venv/bin/python3 manage.py stats"; rm -f /tmp/pl-items.jsonl'
