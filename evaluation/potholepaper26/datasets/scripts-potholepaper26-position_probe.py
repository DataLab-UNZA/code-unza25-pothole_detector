"""Position probe: one keyframe per minute of every unique raw clip, overlay OCR only (decision D30; session 06,
December 6, 2026). Footage is read only. Run from the paper repository root:
  python3 datasets/scripts-potholepaper26-position_probe.py <laptop vlogs root> <drive root> [max_seconds]
e.g. ~/Projects/work/2026/vlogs /media/lightonphiri/LPHIRI-SEAGATE-2TB. Resumable (appends to
datasets/db-potholepaper26-footage_position_probe.jsonl and skips clip instants already there); max_seconds = 0 runs to the end.
Order: newest clips first, so a partial probe already covers the footage the network-scale run starts with.
Clips: the laptop manifest (datasets/db-potholepaper26-footage_manifest-files.csv, duplicate copies skipped) and the
drive manifest (datasets/db-potholepaper26-footage_manifest-drive_files.csv, rows with duplicate_of skipped).
Instants: 30 s, 90 s, 150 s, ... into each clip (at least 2 s before its end). Each instant: ffmpeg seeks to the
nearest keyframe, crops the bottom 6% of the frame, and the app's own parser (code/pothole_detector, read_overlay)
reads speed, position and time."""
import csv, json, os, subprocess, sys, time
import numpy as np
import cv2
sys.path.insert(0, 'code/pothole_detector/backend')
from services.gps_parser import read_overlay   # noqa: E402

LAPTOP_ROOT, DRIVE_ROOT = sys.argv[1], sys.argv[2]
MAX_S = float(sys.argv[3]) if len(sys.argv) > 3 else 150
OUT = 'datasets/db-potholepaper26-footage_position_probe.jsonl'
labels = {r['source_folder']: r['trip_label'] for r in csv.DictReader(open('datasets/db-potholepaper26-footage_trip_labels.csv'))}

clips = []
for r in csv.DictReader(open('datasets/db-potholepaper26-footage_manifest-files.csv')):
    if r['raw'] == 'True' and r['duplicate_copy'] != 'True':
        clips.append(('laptop', labels.get(r['trip'], r['trip']), os.path.join(LAPTOP_ROOT, r['path']), r['start'], float(r['duration_s'])))
for r in csv.DictReader(open('datasets/db-potholepaper26-footage_manifest-drive_files.csv')):
    if not r['duplicate_of']:
        clips.append(('drive', r['trip_label'], os.path.join(DRIVE_ROOT, r['path']), r['start'], float(r['duration_s'])))
clips.sort(key=lambda c: c[3], reverse=True)

done = set()
if os.path.exists(OUT):
    for line in open(OUT):
        d = json.loads(line)
        done.add((d['path'], d['t_s']))


def strip(path, t):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', path, '-frames:v', '1',
                        '-vf', 'crop=iw:ih*0.06:0:ih*0.94', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True)
    return cv2.imdecode(np.frombuffer(p.stdout, np.uint8), cv2.IMREAD_COLOR) if p.stdout else None


t0, n, left = time.time(), 0, 0
with open(OUT, 'a') as f:
    for storage, trip, path, start, dur in clips:
        rel = os.path.relpath(path, LAPTOP_ROOT if storage == 'laptop' else DRIVE_ROOT)
        for t in range(30, max(31, int(dur) - 1), 60):
            if (rel, t) in done or t > dur - 2:
                continue
            if MAX_S and time.time() - t0 > MAX_S:
                left += 1
                continue
            img = strip(path, t)
            g, txt = read_overlay(img, strip_frac=1.0) if img is not None else (None, '')
            f.write(json.dumps({'storage': storage, 'trip': trip, 'path': rel, 'start': start, 't_s': t,
                                'lat': g.latitude if g else None, 'lon': g.longitude if g else None,
                                'speed_kmh': g.speed_kmh if g else None,
                                'time': (g.timestamp or None) if g else None,
                                'ocr': ' '.join(txt.split())[:120]}) + '\n')
            f.flush()
            n += 1
total = sum(len(range(30, max(31, int(c[4]) - 1), 60)) for c in clips)
print(f'probed {n} instants in {time.time() - t0:.0f} s; {left} instants left of about {total} in {len(clips)} clips')
