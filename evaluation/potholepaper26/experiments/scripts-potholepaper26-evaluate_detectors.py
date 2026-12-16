"""Score detectors on the test frames (session 04, December 6, 2026). Run from the paper repository root:
  python3 experiments/scripts-potholepaper26-evaluate_detectors.py GT.json DETS.json [DETS.json ...] [--conf 0.25]
mAP50 and mAP50-95 come from pycocotools (101-point interpolation, at most 100 detections per frame). `ignore`
boxes are COCO crowd regions: a detection matched to one is neither a true nor a false positive, and they are never
misses. Precision and recall are given at a fixed operating threshold (--conf, default 0.4, the live app's) and at
the threshold that maximises F1 on the whole set (reported with that threshold; an optimistic, tuned figure).
Matching for P/R: greedy by score, IoU >= 0.5 to an unmatched pothole box; an unmatched detection whose area lies
at least half inside an ignore region is dropped. Frames without potholes are included, so detections there count
as false positives.
Breakdowns: all, region, light and road class. Output: experiments/results/eval-potholepaper26-<mode>.csv and .md
(mode from the ground truth: dryrun or final).
"""
import argparse, contextlib, io, json, os
from collections import defaultdict

import numpy as np
from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval

OUT = 'experiments/results'


def iou_m(d, g):
    d, g = np.asarray(d, float).reshape(-1, 4), np.asarray(g, float).reshape(-1, 4)
    if not len(d) or not len(g):
        return np.zeros((len(d), len(g)))
    x1 = np.maximum(d[:, None, 0], g[None, :, 0]); y1 = np.maximum(d[:, None, 1], g[None, :, 1])
    x2 = np.minimum(d[:, None, 0] + d[:, None, 2], g[None, :, 0] + g[None, :, 2])
    y2 = np.minimum(d[:, None, 1] + d[:, None, 3], g[None, :, 1] + g[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    ad, ag = d[:, 2] * d[:, 3], g[:, 2] * g[:, 3]
    return inter / np.maximum(ad[:, None] + ag[None, :] - inter, 1e-9), inter / np.maximum(ad[:, None], 1e-9)


def match(gt_by_img, dets_by_img, img_ids):
    """Per detection (score, is_tp) after ignore handling, and the number of pothole boxes, over img_ids."""
    scored, npos = [], 0
    for i in img_ids:
        g = gt_by_img.get(i, [])
        pos = [a['bbox'] for a in g if not a['iscrowd']]
        ign = [a['bbox'] for a in g if a['iscrowd']]
        npos += len(pos)
        ds = sorted(dets_by_img.get(i, []), key=lambda x: -x['score'])
        if not ds:
            continue
        db = [x['bbox'] for x in ds]
        iou_p = iou_m(db, pos)[0] if pos else np.zeros((len(ds), 0))
        ioa_i = iou_m(db, ign)[1] if ign else np.zeros((len(ds), 0))
        used = set()
        for k, d in enumerate(ds):
            best, bj = 0.5, -1
            for j in range(len(pos)):
                if j not in used and iou_p[k, j] >= best:
                    best, bj = iou_p[k, j], j
            if bj >= 0:
                used.add(bj); scored.append((d['score'], 1))
            elif ign and ioa_i[k].max() >= 0.5:
                continue
            else:
                scored.append((d['score'], 0))
    return scored, npos


def pr_at(scored, npos, thr):
    tp = sum(t for s, t in scored if s >= thr)
    n = sum(1 for s, _ in scored if s >= thr)
    p = tp / n if n else 0.0
    r = tp / npos if npos else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def best_f1(scored, npos):
    best = (0.0, 0.0, 0.0, 1.0)
    for thr in sorted({round(s, 3) for s, _ in scored}):
        p, r, f = pr_at(scored, npos, thr)
        if f > best[2]:
            best = (p, r, f, thr)
    return best


def coco_map(cg, dets, img_ids):
    if not img_ids:
        return float('nan'), float('nan')
    sub = [d for d in dets if d['image_id'] in set(img_ids)]
    if not sub:
        return 0.0, 0.0
    with contextlib.redirect_stdout(io.StringIO()):
        cd = cg.loadRes(sub)
        e = COCOeval(cg, cd, 'bbox')
        e.params.imgIds = list(img_ids)
        e.evaluate(); e.accumulate(); e.summarize()
    return float(e.stats[1]), float(e.stats[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('gt')
    ap.add_argument('dets', nargs='+')
    ap.add_argument('--conf', type=float, default=0.4)
    args = ap.parse_args()
    with contextlib.redirect_stdout(io.StringIO()):
        cg = COCO(args.gt)
    gtj = json.load(open(args.gt))
    mode = gtj['info'].get('mode', 'dryrun')
    gt_by_img = defaultdict(list)
    for a in gtj['annotations']:
        gt_by_img[a['image_id']].append(a)
    groups = {('all', 'all'): [im['id'] for im in gtj['images']]}
    for key in ('region', 'light', 'road_class'):
        for im in gtj['images']:
            groups.setdefault((key, im.get(key, 'unknown')), []).append(im['id'])

    rows = []
    for path in args.dets:
        model = os.path.basename(path).replace('dets-potholepaper26-', '').replace('.json', '')
        fid2id = {im['frame_id']: im['id'] for im in gtj['images']}
        dj = json.load(open(path))
        missing = set(fid2id) - set(dj['frames_run'])
        if missing:
            raise SystemExit(f'{model}: {len(missing)} ground-truth frames were not run, e.g. {sorted(missing)[:3]};'
                             ' re-run scripts-potholepaper26-run_detectors.py')
        dets = [dict(d, image_id=fid2id[d['frame_id']]) for d in dj['detections'] if d['frame_id'] in fid2id]
        dets_by_img = defaultdict(list)
        for d in dets:
            dets_by_img[d['image_id']].append(d)
        thr_all = None
        for (key, val), ids in sorted(groups.items(), key=lambda x: (x[0][0] != 'all', x[0])):
            scored, npos = match(gt_by_img, dets_by_img, ids)
            p, r, f = pr_at(scored, npos, args.conf)
            if key == 'all':
                bp, br, bf, thr_all = best_f1(scored, npos)
            else:
                bp, br, bf = pr_at(scored, npos, thr_all)
            m50, m5095 = coco_map(cg, dets, ids)
            rows.append({'model': model, 'group': key, 'value': val, 'frames': len(ids), 'potholes': npos,
                         'P': p, 'R': r, 'F1': f, 'mAP50': m50, 'mAP50_95': m5095,
                         'thr_bestF1': thr_all, 'P_bestF1': bp, 'R_bestF1': br, 'F1_bestF1': bf})
    os.makedirs(OUT, exist_ok=True)
    import csv
    with open(f'{OUT}/eval-potholepaper26-{mode}.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
    fmt = lambda v: '–' if v != v else f'{v:.3f}'
    lines = [f'# Detector results ({mode}{": DRY RUN, unverified labels, not for reporting" if mode == "dryrun" else ""})',
             '', f'P, R and F1 at conf {args.conf}; best-F1 threshold chosen on all frames.', '',
             '| Model | Group | Value | Frames | Potholes | P | R | F1 | mAP50 | mAP50-95 | best-F1 thr | P | R | F1 |',
             '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['model']} | {r['group']} | {r['value']} | {r['frames']} | {r['potholes']} | {fmt(r['P'])} | "
                     f"{fmt(r['R'])} | {fmt(r['F1'])} | {fmt(r['mAP50'])} | {fmt(r['mAP50_95'])} | {r['thr_bestF1']} | "
                     f"{fmt(r['P_bestF1'])} | {fmt(r['R_bestF1'])} | {fmt(r['F1_bestF1'])} |")
    open(f'{OUT}/eval-potholepaper26-{mode}.md', 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(l for l in lines if '| all |' in l or l.startswith('| Model')))


if __name__ == '__main__':
    main()
