"""Prepare waves 2 and 3 for the labelling service (session 06, December 6, 2026). Run from the repository root:
  python3 datasets/scripts-potholepaper26-prepare_labelling_waves23.py
Wave 1 (test frames) is prepared by scripts-potholepaper26-prepare_labelling_upload.py and is not touched here.

Wave 2, kind `g3` (G3 overlay transcription, protocol section 4): the 300 overlay crops in datasets/evalset/g3/crops,
shuffled (seed 20261208) and dealt into four batches of 75; 10% (30) also go to the least-loaded other annotator, so the
transcription agreement can be reported. Crops are uploaded at full size (text must stay legible).

Wave 3:
  kind `frame`: the tune pool (split = tune), dealt into four batches (seed 20261209), no overlap (agreement is
  measured on the test frames). Only blurred frames are written: re-run after more frames are blurred.
  kind `g2`: the 8 G2 stretches (875 keyframes). A stretch goes to one annotator as a whole, because pothole IDs must stay
  consistent across its keyframes; stretches are given out largest first to the least-loaded annotator. Keyframes are
  queued in time order. Only blurred keyframes are written.

Item ids: g3 crops keep their crop id (g3c001...); G2 keyframes are g2s01-<file stem>. Images go to
datasets/evalset/upload/images/ (frames and G2 keyframes resized to at most 1920 px wide); items to
datasets/evalset/upload/db-potholepaper26-labelling_items-wave2.jsonl and -wave3.jsonl; batches to the matching CSVs.
Upload with scripts-potholepaper26-sync_labelling_upload.sh WAVE=2 and WAVE=3 (needs the DataLab ssh helper)."""
import csv, glob, json, os, random
import cv2

ANN = ['harrisshikapande', 'peterdaka', 'lloydhangoma', 'davidtembo']
E = 'datasets/evalset'
UP = f'{E}/upload'
os.makedirs(f'{UP}/images', exist_ok=True)


def put(src, out, resize=True):
    img = cv2.imread(src)
    h, w = img.shape[:2]
    if not os.path.exists(out):
        s = min(1.0, 1920 / w) if resize else 1.0
        small = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img
        cv2.imwrite(out, small, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return w, h


def deal(ids, seed, frac):
    """Shuffle, deal round-robin, add `frac` overlap to the least-loaded other annotator; return {(id, user): (ord, ovl)}."""
    rnd = random.Random(seed)
    ids = sorted(ids)
    rnd.shuffle(ids)
    prim = {x: ANN[i % 4] for i, x in enumerate(ids)}
    load = {a: sum(v == a for v in prim.values()) for a in ANN}
    q = {a: [(x, 0) for x in ids if prim[x] == a] for a in ANN}
    for x in rnd.sample(ids, round(frac * len(ids))):
        m = min(load[a] for a in ANN if a != prim[x])
        b = rnd.choice([a for a in ANN if a != prim[x] and load[a] == m])
        load[b] += 1
        q[b].append((x, 1))
    out = {}
    for a in ANN:
        rnd.shuffle(q[a])
        for k, (x, ov) in enumerate(q[a], 1):
            out[(x, a)] = (k, ov)
    return out


def write(wave, items, order):
    with open(f'{UP}/db-potholepaper26-labelling_batches-wave{wave}.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['item_id', 'annotator', 'order', 'overlap'])
        for (x, a), (k, ov) in sorted(order.items(), key=lambda t: (t[0][1], t[1][0])):
            w.writerow([x, a, k, ov])
    with open(f'{UP}/db-potholepaper26-labelling_items-wave{wave}.jsonl', 'w') as f:
        for it in items:
            it['assign'] = [{'user': a, 'ord': order[(it['id'], a)][0], 'overlap': order[(it['id'], a)][1]}
                            for a in ANN if (it['id'], a) in order]
            f.write(json.dumps(it) + '\n')
    per = {a: sum(1 for (x, b) in order if b == a) for a in ANN}
    print(f'wave {wave}: {len(items)} items written; per annotator {per}')


# ---- wave 2: G3 overlay crops
g3 = list(csv.DictReader(open(f'{E}/g3/db-potholepaper26-evalset-g3-overlay_crops.csv')))
order2 = deal([r['crop_id'] for r in g3], 20261208, 0.10)
items2 = []
for r in g3:
    w, h = put(f'{E}/g3/crops/{r["crop_id"]}.jpg', f'{UP}/images/{r["crop_id"]}.jpg', resize=False)
    items2.append({'id': r['crop_id'], 'kind': 'g3', 'wave': 2, 'image': f'{r["crop_id"]}.jpg', 'width': w, 'height': h,
                   'prelabels': [], 'meta': {'frame_id': r['frame_id'], 'stratum': r['stratum'], 'light': r['light']}})
write(2, items2, order2)

# ---- wave 3: tune frames
pre = {r['frame_id']: r for r in csv.DictReader(open(f'{E}/db-potholepaper26-evalset-prelabels.csv'))}
tune = [r for r in csv.DictReader(open(f'{E}/db-potholepaper26-evalset-split.csv')) if r['split'] == 'tune']
order3 = deal([r['frame_id'] for r in tune], 20261209, 0.0)
items3, waiting = [], 0
for r in tune:
    src = f'{E}/blurred/frames/{r["frame_id"]}.jpg'
    if not os.path.exists(src):
        waiting += 1
        continue
    w, h = put(src, f'{UP}/images/{r["frame_id"]}.jpg')
    items3.append({'id': r['frame_id'], 'kind': 'frame', 'wave': 3, 'image': f'{r["frame_id"]}.jpg', 'width': w, 'height': h,
                   'prelabels': json.loads(pre[r['frame_id']]['boxes_json'] or '[]'),
                   'meta': {'source': r['source'], 'region': r['region'], 'light': r['light']}})

# ---- wave 3: G2 stretches, whole stretch per annotator
stretches = list(csv.DictReader(open(f'{E}/g2/db-potholepaper26-evalset-g2-stretches.csv')))
kf = {s['stretch_id']: sorted(glob.glob(f'{E}/g2/frames/{s["stretch_id"]}/*.jpg')) for s in stretches}
load = {a: sum(1 for (x, b) in order3 if b == a) for a in ANN}
owner = {}
for sid in sorted(kf, key=lambda s: -len(kf[s])):
    a = min(ANN, key=lambda u: (load[u], ANN.index(u)))
    owner[sid] = a
    load[a] += len(kf[sid])
nxt = {a: 1 + sum(1 for (x, b) in order3 if b == a) for a in ANN}
for s in stretches:
    sid, a = s['stretch_id'], owner[s['stretch_id']]
    for p in kf[sid]:
        src = f'{E}/blurred/g2/frames/{sid}/{os.path.basename(p)}'
        if not os.path.exists(src):
            waiting += 1
            continue
        iid = f'{sid}-{os.path.splitext(os.path.basename(p))[0]}'
        w, h = put(src, f'{UP}/images/{iid}.jpg')
        order3[(iid, a)] = (nxt[a], 0)
        nxt[a] += 1
        items3.append({'id': iid, 'kind': 'g2', 'wave': 3, 'image': f'{iid}.jpg', 'width': w, 'height': h, 'prelabels': [],
                       'meta': {'stretch': sid, 'group': s['group'], 'dist_m': s['dist_m']}})
order3 = {k: v for k, v in order3.items() if any(it['id'] == k[0] for it in items3)}
write(3, items3, order3)
print('G2 stretch owners', owner, '| waiting for blur', waiting)
