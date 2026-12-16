#!/usr/bin/env python3
"""Per-clip throughput of the first overnight network-scale run (December 8, 2026).

Reads stats.json and processing.log of every clip in the two first-night jobs
(network-trip-20260804-lusaka_chilanga, network-trip-20260724-lusaka), orders the
clips by processing start and marks the first 30 and the last 18 as clean; the 31
clips in between ran while another processing job used the same laptop and are
marked excluded (Section 4.5). Writes the same columns as the night-two table.

Usage: python3 scripts-potholepaper26-throughput_night1_per_clip.py JOBS_DIR OUT_CSV
"""
import csv, json, re, sys
from pathlib import Path

JOBS = ["network-trip-20260804-lusaka_chilanga", "network-trip-20260724-lusaka"]
TS = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")


def first_last_ts(log):
    lines = [l for l in log.read_text(errors="replace").splitlines() if TS.match(l)]
    return TS.match(lines[0]).group(1), TS.match(lines[-1]).group(1)


def main(jobs_dir, out_csv):
    rows = []
    for job in JOBS:
        for clip in sorted((Path(jobs_dir) / job / "clips").iterdir()):
            st = json.loads((clip / "stats.json").read_text())
            start, end = first_last_ts(clip / "processing.log")
            k = st["keyframes_processed"]
            rows.append(dict(trip=job.replace("network-trip-", ""), clip=clip.name, fps=st["fps"],
                             total_frames=st["total_frames"], keyframes=k,
                             parsed=st["keyframes_with_gps"], interpolated=st["keyframes_interpolated"],
                             skipped=st["keyframes_skipped"], detections=st["detections"],
                             keyframes_with_potholes=st["frames_with_potholes"],
                             processing_s=st["processing_seconds"],
                             s_per_keyframe=round(st["processing_seconds"] / k, 3),
                             start_local=start, end_local=end))
    rows.sort(key=lambda r: r["start_local"])
    n = len(rows)
    for i, r in enumerate(rows, 1):
        r["n"] = i
        r["status"] = "clean" if i <= 30 or i > n - 18 else "excluded"
    cols = ["n", "trip", "clip", "fps", "total_frames", "keyframes", "parsed", "interpolated", "skipped",
            "detections", "keyframes_with_potholes", "processing_s", "s_per_keyframe", "start_local",
            "end_local", "status"]
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    clean = [r for r in rows if r["status"] == "clean"]
    print(f"{n} clips; clean {len(clean)}: {sum(r['processing_s'] for r in clean)/3600:.2f} h, "
          f"{sum(r['keyframes'] for r in clean)} keyframes, "
          f"{sum(r['processing_s'] for r in clean)/sum(r['keyframes'] for r in clean):.3f} s per keyframe")


if __name__ == "__main__":
    main(*sys.argv[1:3])
