"""G2 / RQ4: how well does merging repeated detections recover the number of unique potholes per stretch?
(session 25, December 14, 2026). Run from the paper repository root:
  python3 experiments/scripts-potholepaper26-g2_association.py detect [max_seconds]   (resumable)
  python3 experiments/scripts-potholepaper26-g2_association.py score
Inputs:
  experiments/results/export-potholepaper26-20261214-2.ndjson  (wave 3 G2 labels: boxes with pothole identifiers, pid)
  datasets/evalset/g2/db-potholepaper26-evalset-g2-stretches.csv and -gps_survey.csv
  datasets/evalset/blurred/g2/frames/<stretch>/kNNNN.jpg  (every 30th frame = 1 fps from t_start)
Positions: keyframe k is at clip time t_start + (k - 1) s; its position is interpolated linearly in time between the
OCR survey readings of the same clip (every 10 s). This stands for the pipeline's per-keyframe overlay positions after
the filters (Section 3.3), i.e. it assumes the overlay was read correctly.
Ground-truth potholes: one per pid and stretch. A pid that recurs after a gap of more than GAP keyframes is split into
separate potholes (the labelling tool lets an annotator reuse an identifier). A stretch where one pid appears twice in
the same keyframe breaks the protocol and is reported but left out of the totals.
Association, as in code/pothole_detector/backend/batch_process.py: detections sorted by confidence; a detection within
MERGE_M metres of an already kept one is merged into it, otherwise kept. Two settings:
  oracle   every annotated pothole box is a detection (confidence = box height, so nearer views are kept first);
           isolates the merging step from detector error;
  default  the live application's detector (samdutse) at its operating threshold of 0.4 on the blurred keyframes;
           a detection is attributed to the annotated pothole it overlaps with IoU >= 0.5, otherwise it is a false
           detection (detections at least half inside an ignore region are dropped, as in the detector evaluation).
Measures per stretch, with U annotated potholes and M merged potholes:
  count error M - U; duplicates D = sum over potholes of (merged potholes it appears in - 1), as a rate D / U;
  wrongly merged W = sum over merged potholes of (distinct annotated potholes in it - 1). M - U = D - W (+ false
  detections that form merged potholes of their own in the default setting).
Output: experiments/results/g2-potholepaper26-association.csv and .md, g2-potholepaper26-dets-samdutse.jsonl
"""
import bisect, csv, importlib.util, json, math, os, sys, time
from collections import Counter, defaultdict

EXPORT = 'experiments/results/export-potholepaper26-20261214-2.ndjson'
D = 'datasets/evalset/g2'
FR = 'datasets/evalset/blurred/g2/frames'
OUT = 'experiments/results'
DETS = f'{OUT}/g2-potholepaper26-dets-samdutse.jsonl'
GAP = 5
MERGE_M = 15.0
RADII = (5.0, 10.0, 15.0, 25.0)
CONF = 0.4


def hav(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    return 2 * 6371000.0 * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))


def iou(a, b):  # xyxy
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    i = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    return i / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i, 1e-9)


def inside(a, b):  # share of a inside b
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return max(0.0, x2 - x1) * max(0.0, y2 - y1) / max((a[2] - a[0]) * (a[3] - a[1]), 1e-9)


def stretches():
    return list(csv.DictReader(open(f'{D}/db-potholepaper26-evalset-g2-stretches.csv')))


def positions(s, n):
    pts = sorted((float(r['t_s']), float(r['lat']), float(r['lon'])) for r in
                 csv.DictReader(open(f'{D}/db-potholepaper26-evalset-g2-gps_survey.csv')) if r['file'] == s['file'] and r['lat'])
    ts = [p[0] for p in pts]
    out = {}
    for k in range(1, n + 1):
        t = float(s['t_start']) + (k - 1)
        j = min(max(bisect.bisect_right(ts, t), 1), len(pts) - 1)
        (t0, a0, o0), (t1, a1, o1) = pts[j - 1], pts[j]
        f = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
        out[k] = (a0 + f * (a1 - a0), o0 + f * (o1 - o0))
    return out


def detect(max_s):
    spec = importlib.util.spec_from_file_location('rd', 'experiments/scripts-potholepaper26-run_detectors.py')
    rd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rd)
    import cv2
    done = {json.loads(l)['item_id'] for l in open(DETS)} if os.path.exists(DETS) else set()
    det = rd.Detector(rd.MODELS['samdutse'], 2)
    t0 = time.time()
    with open(DETS, 'a') as f:
        for s in stretches():
            for p in sorted(os.listdir(f"{FR}/{s['stretch_id']}")):
                if not p.endswith('.jpg'):
                    continue
                iid = f"{s['stretch_id']}-{p[:-4]}"
                if iid in done:
                    continue
                if time.time() - t0 > max_s:
                    print('paused', len(done)); return
                boxes = det(cv2.imread(f"{FR}/{s['stretch_id']}/{p}"), conf=CONF)
                f.write(json.dumps({'item_id': iid, 'boxes': [[x, y, x + w, y + h, c] for (x, y, w, h), c in boxes]}) + '\n')
                done.add(iid)
    print('detect done', len(done))


def gt():
    rows = [json.loads(l) for l in open(EXPORT)]
    by = defaultdict(list)
    for r in rows:
        if r['kind'] == 'g2':
            by[r['item_id'][:5]].append(r)
    return by


def instances(items):
    """pid occurrences -> potholes; returns {(k, box_index): instance}, n instances, protocol break flag."""
    occ = defaultdict(list)
    broken = False
    for r in items:
        k = int(r['item_id'][-4:])
        c = Counter(b['pid'] for b in r['boxes'] if b['cls'] == 'pothole')
        broken |= any(v > 1 for v in c.values())
        for i, b in enumerate(r['boxes']):
            if b['cls'] == 'pothole':
                occ[b['pid']].append((k, i))
    inst, n = {}, 0
    for pid, ks in occ.items():
        ks.sort()
        prev = None
        for k, i in ks:
            if prev is None or k - prev > GAP:
                n += 1
            inst[(k, i)] = n
            prev = k
    return inst, n, broken


def merge(dets, radius):
    """dets: list of (conf, (lat, lon), label); label = instance id or None (false detection)."""
    kept = []
    for c, pos, lab in sorted(dets, key=lambda d: -d[0]):
        twin = next((m for m in kept if hav(m['pos'], pos) < radius), None)
        if twin:
            twin['labels'].append(lab)
        else:
            kept.append({'pos': pos, 'labels': [lab]})
    return kept


def measures(kept, n):
    m = len(kept)
    clusters_of = Counter()
    w = false_only = 0
    for c in kept:
        labs = {l for l in c['labels'] if l is not None}
        for l in labs:
            clusters_of[l] += 1
        w += max(len(labs) - 1, 0)
        false_only += not labs
    d = sum(v - 1 for v in clusters_of.values())
    return {'U': n, 'M': m, 'error': m - n, 'found': len(clusters_of), 'D': d, 'dup_rate': d / n if n else 0.0,
            'W': w, 'false_only': false_only}


def score():
    by = gt()
    dd = {}
    if os.path.exists(DETS):
        dd = {r['item_id']: r['boxes'] for r in map(json.loads, open(DETS))}
    rows = []
    for s in stretches():
        sid = s['stretch_id']
        items = sorted(by[sid], key=lambda r: r['item_id'])
        pos = positions(s, len(items))
        inst, n, broken = instances(items)
        oracle = []
        for r in items:
            k = int(r['item_id'][-4:])
            for i, b in enumerate(r['boxes']):
                if b['cls'] == 'pothole':
                    oracle.append((b['xyxy'][3] - b['xyxy'][1], pos[k], inst[(k, i)]))
        base = {'stretch': sid, 'group': s['group'], 'annotator': items[0]['username'], 'keyframes': len(items),
                'length_m': s['dist_m'], 'protocol_break': broken, 'boxes': len(oracle)}
        for radius in RADII:
            rows.append(dict(base, setting='oracle', radius_m=radius, **measures(merge(oracle, radius), n)))
        if dd:
            dets = []
            for r in items:
                k = int(r['item_id'][-4:])
                gb = [(i, b) for i, b in enumerate(r['boxes']) if b['cls'] == 'pothole']
                ig = [b['xyxy'] for b in r['boxes'] if b['cls'] == 'ignore']
                sx = r['width'] / 2560.0  # labels are in the item's own pixel frame; detections in the blurred frame's
                for x1, y1, x2, y2, c in sorted(dd.get(r['item_id'], []), key=lambda d: -d[4]):
                    box = [x1 * sx, y1 * sx, x2 * sx, y2 * sx]
                    if any(inside(box, g) >= 0.5 for g in ig):
                        continue
                    best = max(gb, key=lambda ib: iou(box, ib[1]['xyxy']), default=None)
                    lab = inst[(k, best[0])] if best and iou(box, best[1]['xyxy']) >= 0.5 else None
                    dets.append((c, pos[k], lab))
            rows.append(dict(base, setting='default', radius_m=MERGE_M, **measures(merge(dets, MERGE_M), n)))
    with open(f'{OUT}/g2-potholepaper26-association.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    lines = ['# G2 association (unique potholes per stretch)', '',
             f'GAP {GAP} keyframes; merge radius {MERGE_M} m unless stated; default detector at {CONF}.', '',
             '| Stretch | Group | Setting | Radius | Keyframes | Boxes | U | M | M-U | Found | D | Dup. rate | W | False only | Protocol break |',
             '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for r in rows:
        lines.append(f"| {r['stretch']} | {r['group']} | {r['setting']} | {r['radius_m']:g} | {r['keyframes']} | {r['boxes']} | "
                     f"{r['U']} | {r['M']} | {r['error']:+d} | {r['found']} | {r['D']} | {r['dup_rate']:.2f} | {r['W']} | "
                     f"{r['false_only']} | {r['protocol_break']} |")
    lines += ['', '## Totals over stretches without a protocol break', '',
              '| Group | Setting | Radius | U | M | M-U | Found | D | W | False only |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for grp in ('urban', 'trunk', 'all'):
        for (st, rad) in sorted({(r['setting'], r['radius_m']) for r in rows}):
            sel = [r for r in rows if r['setting'] == st and r['radius_m'] == rad and not r['protocol_break']
                   and (grp == 'all' or r['group'] == grp)]
            t = {k: sum(r[k] for r in sel) for k in ('U', 'M', 'error', 'found', 'D', 'W', 'false_only')}
            lines.append(f"| {grp} | {st} | {rad:g} | {t['U']} | {t['M']} | {t['error']:+d} | {t['found']} | {t['D']} | {t['W']} | {t['false_only']} |")
    open(f'{OUT}/g2-potholepaper26-association.md', 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    {'detect': lambda: detect(float(sys.argv[2]) if len(sys.argv) > 2 else 160), 'score': score}[sys.argv[1]]()
