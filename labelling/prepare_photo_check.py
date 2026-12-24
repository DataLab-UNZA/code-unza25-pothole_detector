"""Prepares a photo check for the labelling service: a reviewer sees one close-up photo at a time and says what the red box shows.
The label above the box is removed (it gives the detector's certainty); the certainty and the trip are not shown to the reviewer.

  python3 prepare_photo_check.py --user <username> --wave 10 --name check5 --random 150 --seed 20261228 --exclude done.csv --out /tmp/check5
  python3 prepare_photo_check.py --user <username> --wave 11 --name check5b --ids ids.csv --seed 1 --out /tmp/check5b

--random N takes N markers at random from those shown on the map (docs/data/detections.csv, sorted by id, random.Random(seed).sample);
--exclude and --ids are CSV files with a column `id`. Writes photos/*.webp, items.jsonl and key.csv. Then, on the server, copy the
photos to the image folder (LABEL_IMAGES/<name>/) and run `python3 manage.py import items.jsonl`. Answers: GET api/export (fields.answer)."""
import argparse, csv, json, random
from pathlib import Path

import cv2
import numpy as np

DATA = Path(__file__).resolve().parents[1] / 'docs' / 'data'


def region(r):
    """The part of the 2560-pixel frame that the close-up shows (as in backend/services/video_processor.py), and the box."""
    x1, y1, x2, y2 = (int(r['box_' + k]) for k in ('left', 'top', 'right', 'bottom'))
    px, py = max((x2 - x1) * .6, (220 - x2 + x1) / 2, 0), max((y2 - y1) * .6, (220 - y2 + y1) / 2, 0)
    return max(0, int(x1 - px)), max(0, int(y1 - py)), min(2560, int(x2 + px)), x1, y1, x2, y2


def without_label(im, r):
    h, w = im.shape[:2]
    X1, Y1, X2, x1, y1, x2, y2 = region(r)
    z = w / (X2 - X1)
    top, left = (y1 - Y1) * z, (x1 - X1) * z
    b, g, rr = (im[:, :, i].astype(int) for i in range(3))
    red = ((rr > 110) & (rr - g > 50) & (rr - b > 50)).astype(np.uint8)
    band = np.zeros_like(red)
    band[max(0, int(top - 46 * z)):max(0, int(top - 3 * z)), max(0, int(left - 6)):] = 1
    m = cv2.dilate(red * band, np.ones((3, 3), np.uint8))
    m[max(0, int(top - 2 * z)):] = 0
    if y1 <= 60:  # the label runs into the box: take out both, then draw the box again
        loose = ((rr - g > 25) & (rr - b > 25)).astype(np.uint8)
        loose[int(top + 60 * z):] = 0
        m = cv2.dilate(loose, np.ones((3, 3), np.uint8))
    if m.any():
        im = cv2.inpaint(im, m, 3, cv2.INPAINT_TELEA)
    if y1 <= 60 or z < .5:
        cv2.rectangle(im, (int(left), max(1, int(top))), (min(w - 2, int((x2 - X1) * z)), int((y2 - Y1) * z)), (0, 0, 235), 2)
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--user', required=True)
    ap.add_argument('--wave', type=int, required=True)
    ap.add_argument('--name', required=True)
    ap.add_argument('--random', type=int, default=0)
    ap.add_argument('--ids')
    ap.add_argument('--exclude', action='append', default=[])
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rows = {r['id']: r for r in csv.DictReader(open(DATA / 'detections.csv'))}
    g = random.Random(a.seed)
    ids = [r['id'] for r in csv.DictReader(open(a.ids))] if a.ids else []
    if a.random:
        done = {r['id'] for f in a.exclude for r in csv.DictReader(open(f))} | set(ids)
        ids += g.sample(sorted(i for i, r in rows.items() if not r['hidden_rule'] and i not in done), a.random)
    g.shuffle(ids)
    out = Path(a.out)
    (out / 'photos').mkdir(parents=True, exist_ok=True)
    with open(out / 'items.jsonl', 'w') as jl, open(out / 'key.csv', 'w', newline='') as kf:
        key = csv.writer(kf)
        key.writerow(['item', 'id', 'trip', 'certainty'])
        for n, i in enumerate(ids, 1):
            r, item = rows[i], f'{a.name}-{n:04d}'
            im = without_label(cv2.imread(str(DATA / r['trip'] / 'crops' / f'{i}.jpg')), r)
            cv2.imwrite(str(out / 'photos' / f'{item}.webp'), im, [cv2.IMWRITE_WEBP_QUALITY, 76])
            jl.write(json.dumps({'id': item, 'kind': 'photo', 'wave': a.wave, 'image': f'{a.name}/{item}.webp', 'width': im.shape[1],
                                 'height': im.shape[0], 'assign': [{'user': a.user, 'ord': n, 'overlap': 0}]}) + '\n')
            key.writerow([item, i, r['trip'], r['certainty']])
    print(f'{len(ids)} photos in {out}')


if __name__ == '__main__':
    main()
