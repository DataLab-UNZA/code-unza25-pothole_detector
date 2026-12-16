#!/usr/bin/env python3
"""Build the Zambian tune pool (wave 3 frames) in YOLO layout for the Kaggle fine-tuning notebook.

Usage: python3 datasets/scripts-potholepaper26-build_tune_pool.py EXPORT.ndjson OUTDIR [START END]

- Frames: datasets/evalset/blurred/frames/<item_id>.jpg (already EgoBlur-anonymised).
- Annotator 'blur' boxes are blurred again; 'ignore' regions are filled with mid-grey,
  since YOLO has no ignore class; 'pothole' boxes become class 0.
- Frames tagged usable = no are left out and listed in OUTDIR/excluded.csv.
- Images are written at 1,280 pixels wide (training runs at 640).
"""
import json, sys, csv
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

exp, out = Path(sys.argv[1]), Path(sys.argv[2])
start, end = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 10**9)
root = Path(__file__).resolve().parent / 'evalset' / 'blurred' / 'frames'
rows = [json.loads(l) for l in open(exp)]
rows = sorted((r for r in rows if r['wave'] == 3 and r['kind'] == 'frame'), key=lambda r: r['item_id'])
(out / 'images').mkdir(parents=True, exist_ok=True)
(out / 'labels').mkdir(parents=True, exist_ok=True)
excl = []
for r in rows[start:end]:
    if r['tags'].get('usable') == 'no':
        excl.append((r['item_id'], r['username'], r['tags'].get('light', '')))
        continue
    im = Image.open(root / f"{r['item_id']}.jpg").convert('RGB')
    sx, sy = im.width / r['width'], im.height / r['height']
    lines = []
    for b in r['boxes']:
        x1, y1, x2, y2 = b['xyxy']
        box = (int(x1 * sx), int(y1 * sy), int(x2 * sx) + 1, int(y2 * sy) + 1)
        if b['cls'] == 'blur':
            im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(25)), box[:2])
        elif b['cls'] == 'ignore':
            ImageDraw.Draw(im).rectangle(box, fill=(114, 114, 114))
        elif b['cls'] == 'pothole':
            W, H = r['width'], r['height']
            lines.append(f"0 {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}")
    if im.width > 1280:
        im = im.resize((1280, round(im.height * 1280 / im.width)), Image.LANCZOS)
    im.save(out / 'images' / f"{r['item_id']}.jpg", quality=92)
    (out / 'labels' / f"{r['item_id']}.txt").write_text('\n'.join(lines) + ('\n' if lines else ''))
with open(out / f'excluded-{start}.csv', 'w', newline='') as f:
    csv.writer(f).writerows([('item_id', 'annotator', 'light')] + excl)
print(len(rows), 'wave 3 frames; this part', len(rows[start:end]), '; excluded', len(excl))
