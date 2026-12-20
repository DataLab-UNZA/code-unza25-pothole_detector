#!/usr/bin/env bash
# Run several survey jobs one after another (e.g. overnight). Usage, from backend/ with the venv active:
#   POTHOLE_THREADS=4 nohup bash run_queue.sh queue.tsv > run-queue.log 2>&1 &
# queue.tsv: one job per line, tab-separated: folder <TAB> date prefix(es, comma-separated) <TAB> job id <TAB> title
# (lines starting with # are ignored). A job whose data/jobs/<job>/stats.json exists is skipped, and
# batch_process.py skips clips already done, so the queue can be restarted after a stop. A job with
# failed clips (e.g. a drive read error; listed in stats.json clips_failed) is run again to retry them.
# Job logs are appended to, so a restart keeps the earlier lines.
# Footage is only read, never changed. Each job logs to run-<job>.log.
set -u
q=${1:?queue file}
while IFS=$'\t' read -r -u 3 folder date job title; do
  [[ -z "${folder// }" || "$folder" == \#* ]] && continue
  if [[ -f "data/jobs/$job/stats.json" ]] && python -c "import json,sys; sys.exit(1 if json.load(open(sys.argv[1])).get('clips_failed') else 0)" "data/jobs/$job/stats.json"; then echo "$(date '+%F %T') skip $job (already done)"; continue; fi
  n=0; IFS=, read -r -a prefixes <<< "$date"; for d in "${prefixes[@]}"; do n=$(( n + $(find "$folder" -iname "${d}*.mp4" 2>/dev/null | wc -l) )); done
  if [[ "$n" -eq 0 ]]; then echo "$(date '+%F %T') skip $job (0 clips: is the drive mounted?)"; continue; fi
  echo "$(date '+%F %T') start $job ($n clips)"
  python batch_process.py "$folder" --date "$date" --job "$job" --title "$title" >> "run-$job.log" 2>&1
  rc=$?
  echo "$(date '+%F %T') end $job (exit $rc): $(tail -1 "run-$job.log")"
done 3< "$q"
echo "$(date '+%F %T') queue finished"
