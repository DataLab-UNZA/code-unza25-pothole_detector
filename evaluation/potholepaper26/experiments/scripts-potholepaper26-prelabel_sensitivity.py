"""Pre-label anchoring check (decision D39) and wave summary per annotator (session 09, December 8, 2026).
Run from the paper repository root:
  python3 experiments/scripts-potholepaper26-prelabel_sensitivity.py EXPORT.ndjson GT.json DETS.json [DETS.json ...]

For the ground-truth frames in GT.json (made by export_annotations_coco.py from the same export):
  * pre-label share: pothole boxes kept from the samdutse pre-labels (`from_pre`) against boxes the annotator drew;
  * recall on all pothole boxes, on kept pre-label boxes and on annotator-added boxes only, at conf 0.4 and at each
    model's best-F1 threshold (read from eval-potholepaper26-<mode>.csv), IoU >= 0.5, one-to-one greedy matching
    by score within each frame; ignore regions are left out.
Also writes a per-annotator wave summary (items, done, unusable, pothole boxes, share kept from pre-labels, mean
seconds per frame). Outputs: experiments/results/prelabel-potholepaper26-<mode>.md
"""
import csv, json, os, sys
from collections import defaultdict


def iou(a, b):
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw, ih = max(0, min(ax2, bx2) - max(a[0], b[0])), max(0, min(ay2, by2) - max(a[1], b[1]))
    inter = iw * ih
    u = a[2] * a[3] + b[2] * b[3] - inter
    return inter / u if u > 0 else 0.0


def main():
    exp, gtf, detfs = sys.argv[1], sys.argv[2], sys.argv[3:]
    recs = [json.loads(l) for l in open(exp) if l.strip()]
    gt = json.load(open(gtf))
    mode = gt.get('info', {}).get('mode') or ('final' if 'final' in gtf else 'dryrun')
    by = {(r['item_id'], r['username']): r for r in recs}
    annot = defaultdict(list)  # frame_id -> wave-1 records of the student annotators
    for r in recs:
        if r.get('kind') == 'frame' and r.get('wave') == 1 and r['username'] != 'lightonphiri':
            annot[r['item_id']].append(r)
    out = [f'# Pre-label anchoring and annotator summary ({mode}{": DRY RUN, not for reporting" if mode == "dryrun" else ""})', '']

    # Per-annotator summary (all frame items in the export).
    s = defaultdict(lambda: defaultdict(float))
    for r in recs:
        if r.get('kind') != 'frame':
            continue
        a = s[r['username']]
        a['items'] += 1
        a['overlap'] += 1 if r.get('overlap') else 0
        a['unusable'] += 1 if (r.get('tags') or {}).get('usable') == 'no' else 0
        pots = [b for b in r.get('boxes') or [] if b.get('cls') == 'pothole']
        a['pot'] += len(pots)
        a['pre'] += sum(1 for b in pots if b.get('from_pre'))
        a['frames_with_pot'] += 1 if pots else 0
        a['sec'] += r.get('seconds') or 0
    out += ['| Annotator | Frames saved | Overlap | Unusable | Frames with potholes | Pothole boxes | Kept pre-labels | s/frame |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for u in sorted(s):
        a = s[u]
        out.append(f"| {u} | {int(a['items'])} | {int(a['overlap'])} | {int(a['unusable'])} | {int(a['frames_with_pot'])} | "
                   f"{int(a['pot'])} | {int(a['pre'])} ({a['pre'] / a['pot']:.0%}) | {a['sec'] / a['items']:.1f} |"
                   if a['pot'] else f"| {u} | {int(a['items'])} | {int(a['overlap'])} | {int(a['unusable'])} | 0 | 0 | - | {a['sec'] / a['items']:.1f} |")
    out.append('')

    # Ground-truth boxes split by origin.
    img = {i['id']: i for i in gt['images']}
    gtb = defaultdict(list)  # frame_id -> [(bbox, origin)]
    for an in gt['annotations']:
        if an['iscrowd']:
            continue
        im = img[an['image_id']]
        r = by[(im['frame_id'], im['labelled_by'])]
        x, y, w, h = an['bbox']
        origin = 'added'
        for b in r['boxes']:
            if b.get('cls') == 'pothole':
                x1, y1, x2, y2 = b['xyxy']
                if abs(x1 - x) < 1.5 and abs(y1 - y) < 1.5 and abs(x2 - x1 - w) < 2 and abs(y2 - y1 - h) < 2:
                    origin = 'pre' if b.get('from_pre') else 'added'
                    break
        if im.get('gt_source') == 'adjudicated':
            # Review records start from the annotators' boxes, so trace lineage: a reviewed box that overlaps
            # (IoU >= 0.5) an annotator's kept pre-label counts as pre-label origin.
            origin = 'added'
            for r2 in annot.get(im['frame_id'], []):
                for b in r2['boxes']:
                    if b.get('cls') == 'pothole' and b.get('from_pre'):
                        x1, y1, x2, y2 = b['xyxy']
                        if iou(an['bbox'], [x1, y1, x2 - x1, y2 - y1]) >= 0.5:
                            origin = 'pre'
        gtb[im['frame_id']].append((an['bbox'], origin))
    n = {k: sum(1 for v in gtb.values() for _, o in v if o == k) for k in ('pre', 'added')}
    tot = n['pre'] + n['added']
    out += [f"Ground truth ({len(img)} frames): {tot} pothole boxes, of which {n['pre']} ({n['pre'] / tot:.0%}) are kept "
            f"samdutse pre-labels and {n['added']} ({n['added'] / tot:.0%}) were drawn by the annotator.", '']

    best = {}
    evcsv = os.path.join(os.path.dirname(gtf), f'eval-potholepaper26-{mode}.csv')
    if os.path.exists(evcsv):
        for row in csv.DictReader(open(evcsv)):
            if row.get('group') == 'all':
                for k in row:
                    if 'thr' in k.lower() and row[k]:
                        best[row['model']] = float(row[k])
    out += ['| Model | Threshold | Recall, all | Recall, kept pre-labels | Recall, annotator-added |', '|---|---|---:|---:|---:|']
    for f in detfs:
        d = json.load(open(f))
        dets = defaultdict(list)
        for x in d['detections']:
            if x['frame_id'] in gtb or x['frame_id'] in {i['frame_id'] for i in img.values()}:
                dets[x['frame_id']].append(x)
        for name, t in (('conf 0.4', 0.4), ('best-F1', best.get(d['model']))):
            if t is None:
                continue
            hit = defaultdict(int)
            for fid, boxes in gtb.items():
                used = set()
                for x in sorted((x for x in dets.get(fid, []) if x['score'] >= t), key=lambda x: -x['score']):
                    cand = [(iou(x['bbox'], b), i) for i, (b, _) in enumerate(boxes) if i not in used]
                    cand = [c for c in cand if c[0] >= 0.5]
                    if cand:
                        i = max(cand)[1]
                        used.add(i)
                        hit[boxes[i][1]] += 1
            r_all = (hit['pre'] + hit['added']) / tot
            out.append(f"| {d['model']} | {name} ({t:g}) | {r_all:.3f} | {hit['pre'] / max(n['pre'], 1):.3f} | {hit['added'] / max(n['added'], 1):.3f} |")
    p = os.path.join(os.path.dirname(gtf), f'prelabel-potholepaper26-{mode}.md')
    open(p, 'w').write('\n'.join(out) + '\n')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
