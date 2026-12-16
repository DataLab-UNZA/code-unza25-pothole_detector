#!/bin/bash
# Overnight batch for the ThinkPad T14 (December 6, 2026). Long jobs run in your own terminal:
#   cd ~/Projects/academic/2026/paper-datalab26-dashcam_pothole_mapping
#   bash experiments/scripts-potholepaper26-overnight_t14.sh
# Every step is resumable: if the laptop sleeps or you press Ctrl+C, run the same command again.
# Footage is only read: nothing in ~/Projects/work/2026/vlogs or on LPHIRI-SEAGATE-2TB is moved, renamed or deleted.
# Close other heavy programs first (the throughput step measures the CPU).
set -uo pipefail
cd "$(dirname "$0")/.."
VLOGS=$HOME/Projects/work/2026/vlogs
DRIVE=/media/$USER/LPHIRI-SEAGATE-2TB
[ -d "$DRIVE/projects" ] || { echo "Connect the drive LPHIRI-SEAGATE-2TB first"; exit 1; }
APPENV=$(find "$HOME/Projects" -maxdepth 6 -type d -name env-datalab_pothole_mapper_app 2>/dev/null | head -1)
PY=${APPENV:+$APPENV/bin/python3}; PY=${PY:-python3}
BLURPY=models/egoblur/env-potholepaper26_egoblur/bin/python3
echo "app Python: $PY"
mkdir -p tmp-overnight
LOG=tmp-overnight/overnight-$(date +%Y%m%d-%H%M).log
exec > >(tee -a "$LOG") 2>&1

echo "== 1. Blur the last tune-pool frames (EgoBlur, tune frames only)"
ONLY=tmp-session06-tune_to_blur.txt $BLURPY datasets/scripts-potholepaper26-blur_evaluation_frames.py frames 0

echo "== 2. CPU throughput on the T14 (100 frames, 1 and 4 threads)"
for th in 1 4; do
  $PY experiments/scripts-potholepaper26-run_detectors.py --bench 100 --models samdutse,keremberke,rdd2022 --threads $th
done

echo "== 3. Position probe (one keyframe per minute, newest clips first; about 3-4 hours)"
$PY datasets/scripts-potholepaper26-position_probe.py "$VLOGS" "$DRIVE" 0

echo "== 4. Rank clips by new road coverage"
$PY datasets/scripts-potholepaper26-rank_clips_by_coverage.py 0.5

echo "== 5. Network-scale run, newest trip first (stops after 8 hours; re-run on later nights)"
$PY experiments/scripts-potholepaper26-network_run.py "$VLOGS" "$DRIVE" 8
echo "== done $(date)"
