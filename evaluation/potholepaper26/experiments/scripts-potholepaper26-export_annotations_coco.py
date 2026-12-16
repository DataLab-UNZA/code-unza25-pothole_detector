"""Convert the labelling service's NDJSON export into COCO ground truth for the test frames, and measure agreement
on the 10% overlap (session 04, December 6, 2026). Run from the paper repository root:
  python3 experiments/scripts-potholepaper26-export_annotations_coco.py EXPORT.ndjson [--final]

Ground-truth policy (protocol section 3.7, datasheet section 3):
  * the admin's (lightonphiri) saved annotation of a frame is the adjudicated label and always wins;
  * otherwise the primary annotator's label (overlap = 0) is used; the overlap copy is used only if the primary
    one is missing;
  * `blur` boxes (faces or plates EgoBlur missed) are not labels: they are left out of the ground truth and listed,
    from every annotator and the admin, in blurfix-potholepaper26.csv for the release step;
  * frames tagged usable = no are dropped; `ignore` boxes become COCO iscrowd = 1 regions, so detections falling
    in them count neither as true nor as false positives, and they are never misses;
  * --final keeps only frames the admin has saved (reviewed); without it the run is a DRY RUN and the output files
    say so. With --adjudication CSV (D46, session 13: datasets/evalset/db-potholepaper26-adjudication_set-20261208.csv),
    --final also keeps the tier-3 frames (left empty by the annotators and not drawn for the review sample) with the
    annotator's empty label, and reports the tier-2 sample's miss rate (reviewed sampled empty frames in which the
    admin drew at least one pothole box).
Frame attributes for the breakdowns: region (from the split), light and road class (the annotator's tags; light
falls back to the split's value).
Outputs (experiments/results/):
  gt-potholepaper26-test-<dryrun|final>.json   COCO ground truth (category 1 = pothole)
  agreement-potholepaper26-<dryrun|final>.json box F1 at IoU 0.5 and Cohen's kappa on "has pothole", overlap frames
  blurfix-potholepaper26.csv                   every blur box (all items and kinds): item, kind, user, x1, y1, x2, y2
"""
import argparse, csv, json, os, sys
from collections import defaultdict

ADMIN = 'lightonphiri'
SPLIT = 'datasets/evalset/db-potholepaper26-evalset-split.csv'
OUT = 'experiments/results'


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / u if u > 0 else 0.0


def ioa(det, region):
    """Share of the detection's area inside an ignore region."""
    ix = max(0, min(det[2], region[2]) - max(det[0], region[0]))
    iy = max(0, min(det[3], region[3]) - max(det[1], region[1]))
    a = (det[2] - det[0]) * (det[3] - det[1])
    return ix * iy / a if a > 0 else 0.0


def box_match(a_boxes, b_boxes, a_ign, b_ign, thr=0.5):
    """Greedy one-to-one matching of pothole boxes by IoU; a box lying mostly (IoA >= 0.5) inside the other
    annotator's ignore region is left out. Returns (matched, unmatched_a, unmatched_b)."""
    a = [x for x in a_boxes if not any(ioa(x, g) >= 0.5 for g in b_ign)]
    b = [x for x in b_boxes if not any(ioa(x, g) >= 0.5 for g in a_ign)]
    pairs = sorted(((iou(x, y), i, j) for i, x in enumerate(a) for j, y in enumerate(b)), reverse=True)
    ua, ub, m = set(range(len(a))), set(range(len(b))), 0
    for v, i, j in pairs:
        if v < thr:
            break
        if i in ua and j in ub:
            ua.discard(i); ub.discard(j); m += 1
    return m, len(ua), len(ub)


def kappa(pairs):
    n = len(pairs)
    if not n:
        return None
    po = sum(1 for x, y in pairs if x == y) / n
    pa, pb = sum(x for x, _ in pairs) / n, sum(y for _, y in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def split_boxes(boxes):
    pot = [b['xyxy'] for b in boxes or [] if b.get('cls') == 'pothole']
    ign = [b['xyxy'] for b in boxes or [] if b.get('cls') == 'ignore']
    return pot, ign


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('export')
    ap.add_argument('--final', action='store_true', help='only admin-reviewed frames (for reported numbers)')
    ap.add_argument('--adjudication', help='adjudication set CSV (frame_id,tier,reason); tier 3 = accepted empty')
    args = ap.parse_args()
    mode = 'final' if args.final else 'dryrun'
    os.makedirs(OUT, exist_ok=True)

    split = {r['frame_id']: r for r in csv.DictReader(open(SPLIT)) if r['split'] == 'test'}
    tier = {r['frame_id']: int(r['tier']) for r in csv.DictReader(open(args.adjudication))} if args.adjudication else {}
    by_item = defaultdict(dict)
    blurs = []
    for line in open(args.export):
        if line.strip():
            d = json.loads(line)
            for b in d.get('boxes') or []:
                if b.get('cls') == 'blur':
                    blurs.append([d['item_id'], d['kind'], d['username']] + [round(v, 1) for v in b['xyxy']])
            if d['kind'] == 'frame' and d['item_id'] in split:
                by_item[d['item_id']][d['username']] = d

    images, anns, skipped = [], [], defaultdict(int)
    for k, fid in enumerate(sorted(by_item), 1):
        recs = by_item[fid]
        if ADMIN in recs:
            r, source = recs[ADMIN], 'adjudicated'
        elif args.final and tier.get(fid) == 3:
            prim = [x for x in recs.values() if not x.get('overlap')]
            r, source = (prim or list(recs.values()))[0], 'annotator-empty-accepted'
            if any(b.get('cls') in ('pothole', 'ignore') for x in recs.values() for b in (x.get('boxes') or [])):
                skipped['tier 3 but boxed (not reviewed)'] += 1
                continue
        elif args.final:
            skipped['not reviewed'] += 1
            continue
        else:
            prim = [x for x in recs.values() if not x.get('overlap')]
            r, source = (prim or list(recs.values()))[0], 'annotator'
        tags = r.get('tags') or {}
        if tags.get('usable') == 'no':
            skipped['unusable'] += 1
            continue
        s = split[fid]
        images.append({'id': k, 'file_name': f'{fid}.jpg', 'frame_id': fid, 'width': r['width'], 'height': r['height'],
                       'region': s['region'], 'light': tags.get('light') or s['light'],
                       'road_class': tags.get('road_class') or 'unknown', 'gt_source': source,
                       'labelled_by': r['username']})
        for b in r.get('boxes') or []:
            if b.get('cls') not in ('pothole', 'ignore'):
                continue
            x1, y1, x2, y2 = b['xyxy']
            w, h = max(0.0, x2 - x1), max(0.0, y2 - y1)
            anns.append({'id': len(anns) + 1, 'image_id': k, 'category_id': 1, 'bbox': [x1, y1, w, h], 'area': w * h,
                         'iscrowd': int(b['cls'] == 'ignore'), 'cluster': bool(b.get('cluster'))})

    gt = {'info': {'description': 'Zambian dashcam pothole evaluation set, test split', 'mode': mode,
                   'note': 'DRY RUN: unverified labels, not for reporting' if mode == 'dryrun' else 'verified labels'},
          'images': images, 'annotations': anns, 'categories': [{'id': 1, 'name': 'pothole'}]}
    json.dump(gt, open(f'{OUT}/gt-potholepaper26-test-{mode}.json', 'w'))
    with open(f'{OUT}/blurfix-potholepaper26.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['item_id', 'kind', 'username', 'x1', 'y1', 'x2', 'y2'])
        w.writerows(sorted(blurs))

    # Agreement on the overlap: the two annotators' own labels (never the admin's)
    tp = fa = fb = 0
    kp = []
    n_pairs = 0
    for fid, recs in by_item.items():
        ann = [x for u, x in recs.items() if u != ADMIN]
        if len(ann) < 2:
            continue
        a, b = sorted(ann, key=lambda x: x.get('overlap') or 0)[:2]
        if 'no' in ((a.get('tags') or {}).get('usable'), (b.get('tags') or {}).get('usable')):
            continue
        n_pairs += 1
        pa, ia = split_boxes(a['boxes'])
        pb, ib = split_boxes(b['boxes'])
        m, ua, ub = box_match(pa, pb, ia, ib)
        tp += m; fa += ua; fb += ub
        kp.append((int(bool(pa)), int(bool(pb))))
    f1 = 2 * tp / (2 * tp + fa + fb) if (tp + fa + fb) else None
    agr = {'mode': mode, 'overlap_frames_with_two_labels': n_pairs, 'matched_boxes': tp,
           'unmatched_first': fa, 'unmatched_second': fb, 'box_f1_iou50': f1, 'kappa_has_pothole': kappa(kp),
           'has_pothole_agreement': (sum(x == y for x, y in kp) / len(kp)) if kp else None}
    json.dump(agr, open(f'{OUT}/agreement-potholepaper26-{mode}.json', 'w'), indent=1)

    if tier:
        t2 = [f for f, t in tier.items() if t == 2 and ADMIN in by_item.get(f, {})]
        miss = [f for f in t2 if any(b.get('cls') == 'pothole' for b in by_item[f][ADMIN].get('boxes') or [])]
        agr['tier2_sample'] = {'drawn': sum(t == 2 for t in tier.values()), 'reviewed': len(t2),
                               'with_missed_pothole': len(miss), 'frames': sorted(miss)}
        agr['tier1_reviewed'] = sum(1 for f, t in tier.items() if t == 1 and ADMIN in by_item.get(f, {}))
        json.dump(agr, open(f'{OUT}/agreement-potholepaper26-{mode}.json', 'w'), indent=1)
    n_ign = sum(a['iscrowd'] for a in anns)
    print(f'[{mode}] {len(images)} frames, {len(anns) - n_ign} pothole boxes, {n_ign} ignore regions;'
          f' skipped {dict(skipped)}; frames with any label: {len(by_item)}; blur boxes to apply: {len(blurs)}')
    print('agreement:', json.dumps(agr))


if __name__ == '__main__':
    sys.exit(main())
