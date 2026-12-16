#!/usr/bin/env python3
"""Locate the 26 test frames taken from the exported Chipata file in the VIOFO originals (D60).

Usage: python3 datasets/scripts-potholepaper26-replace_exported_frames.py OUTDIR [ID ...]

The export (1,920x1,080) was cut in Kdenlive from the VIOFO clips (2,560x1,440, read-only):
timeline 0 to 69.977 s is clip 20260617135310_000116 from its start (with a fade and a map
overlay at the end), and from 73.947 s the clips 000110 to 000118 follow, 180 s each
(kdenlive_project-vlogs-chipata26-scheduled-dashcam-exploring_chipata-3-20260617.kdenlive).
For each frame the candidate time is refined by matching a 1.2 s window of the original
(160x90 greyscale, every frame) against the exported frame; the best frame is written at
full resolution with its similarity. Footage is only read, never moved or changed.
"""
import csv, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
MOVIE = Path.home() / 'mnt/vlogs/vlogs-chipata26-scheduled-dashcam-exploring_chipata-20260617/DCIM/Movie'
SEQ = ['20260617133508_000110', 'RO/20260617133810_000111', '20260617134110_000112', '20260617134410_000113',
       '20260617134710_000114', '20260617135010_000115', '20260617135310_000116', '20260617135610_000117',
       '20260617135910_000118']
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
want = set(sys.argv[2:])
rows = [r for r in csv.DictReader(open(REPO / 'datasets/evalset/db-potholepaper26-evalset-split.csv'))
        if r['clip'].endswith('exploring_chipata-3-20260617.mp4') and (not want or r['frame_id'] in want)]


def candidate(t):
    if t < 69.977:
        return '20260617135310_000116', t
    k = int((t - 73.947) // 180)
    return SEQ[min(max(k, 0), 8)], t - 73.947 - 180 * k


def small(img):
    a = np.asarray(img.convert('L').resize((160, 90), Image.BILINEAR), dtype=np.float32)
    return (a - a.mean()) / (a.std() + 1e-6)


res = []
for r in rows:
    fid, t = r['frame_id'], float(r['t_s'])
    clip, off = candidate(t)
    src = MOVIE / f'{clip}.MP4'
    start = max(off - 0.6, 0)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{start:.3f}', '-i', str(src), '-t', '1.2',
                          '-vf', 'scale=160:90', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 90, 160).astype(np.float32)
    ref = small(Image.open(REPO / f'datasets/evalset/frames/{fid}.jpg'))
    sims = [float((ref * ((f - f.mean()) / (f.std() + 1e-6))).mean()) for f in fr]
    i = int(np.argmax(sims)) if sims else -1
    best = start + i * 1001 / 30000 if i >= 0 else off
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{best:.3f}', '-i', str(src), '-frames:v', '1',
                    '-q:v', '2', str(out / f'{fid}.jpg')], check=True)
    sim = float((ref * small(Image.open(out / f'{fid}.jpg'))).mean())
    res.append((fid, f'{t:.1f}', Path(clip).name + '.MP4', f'{best:.3f}', f'{max(sims) if sims else 0:.3f}', f'{sim:.3f}'))
    print(*res[-1], flush=True)
with open(out / f"match-{rows[0]['frame_id']}.csv", 'w', newline='') as f:
    csv.writer(f).writerows([('frame_id', 'export_t_s', 'viofo_clip', 'viofo_t_s', 'window_sim', 'final_sim')] + res)
