"""Recall by pothole size, with and without tiled inference (session 11, December 8, 2026; decision D44).
Run from the paper repository root:
  python3 experiments/scripts-potholepaper26-recall_by_size.py GT.json DETS.json [DETS.json ...]
Pothole boxes are grouped by their side (square root of area) once the frame is scaled to the 640-pixel model input:
under 16, 16-32 and at least 32 pixels. For each detector, recall is given at the live application's threshold (0.4)
and at the confidence floor of the detection files (0.001, i.e. the highest recall the detector can reach with at most
100 boxes per frame). Matching as in scripts-potholepaper26-evaluate_detectors.py: greedy by score, IoU >= 0.5 to an
unmatched pothole box. Output: experiments/results/recall_by_size-potholepaper26-<mode>.md
"""
import json, os, sys
from collections import defaultdict

import numpy as np

BINS = [(0, 16, '<16 px'), (16, 32, '16-32 px'), (32, 1e9, '>=32 px')]


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    i = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    return i / max(a[2] * a[3] + b[2] * b[3] - i, 1e-9)


def recall(gt_by_fid, dets_by_fid, thr):
    hit = {}
    for fid, gts in gt_by_fid.items():
        used = set()
        for d in sorted((d for d in dets_by_fid.get(fid, []) if d['score'] >= thr), key=lambda d: -d['score']):
            best, bj = 0.5, -1
            for j, g in enumerate(gts):
                if j not in used:
                    v = iou(d['bbox'], g['bbox'])
                    if v >= best:
                        best, bj = v, j
            if bj >= 0:
                used.add(bj)
        for j, g in enumerate(gts):
            hit[g['id']] = j in used
    return hit


def main():
    gtj = json.load(open(sys.argv[1]))
    mode = gtj['info'].get('mode', 'dryrun')
    im = {i['id']: i for i in gtj['images']}
    gt_by_fid, size = defaultdict(list), {}
    for a in gtj['annotations']:
        if a.get('iscrowd'):
            continue
        i = im[a['image_id']]
        gt_by_fid[i['frame_id']].append(a)
        size[a['id']] = np.sqrt(a['bbox'][2] * a['bbox'][3]) * 640 / max(i['width'], i['height'])
    n = {lab: sum(lo <= s < hi for s in size.values()) for lo, hi, lab in BINS}
    lines = [f'# Recall by pothole size ({mode}{": DRY RUN, not for reporting" if mode == "dryrun" else ""})', '',
             f'{len(size)} pothole boxes; side at 640 input: ' + ', '.join(f'{lab} {n[lab]}' for _, _, lab in BINS), '',
             '| Model | Threshold | ' + ' | '.join(lab for _, _, lab in BINS) + ' | All |',
             '|---|---|' + '---:|' * (len(BINS) + 1)]
    for path in sys.argv[2:]:
        model = os.path.basename(path).replace('dets-potholepaper26-', '').replace('.json', '')
        dets = defaultdict(list)
        for d in json.load(open(path))['detections']:
            dets[d['frame_id']].append(d)
        for thr in (0.4, 0.001):
            hit = recall(gt_by_fid, dets, thr)
            cells = []
            for lo, hi, lab in BINS:
                ids = [k for k, s in size.items() if lo <= s < hi]
                cells.append(f'{sum(hit[k] for k in ids) / len(ids):.3f}' if ids else '-')
            cells.append(f'{sum(hit.values()) / len(hit):.3f}')
            lines.append(f'| {model} | {thr} | ' + ' | '.join(cells) + ' |')
    out = f'experiments/results/recall_by_size-potholepaper26-{mode}.md'
    open(out, 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
