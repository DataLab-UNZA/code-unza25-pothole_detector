"""Prepare wave 1 (the test frames, G1) for the labelling service (session 03, December 6, 2026). Run from the repo root:
  python3 datasets/scripts-potholepaper26-prepare_labelling_upload.py
Batches (protocol section 3.7): the 1,173 test frames are shuffled (seed 20261206) and dealt into four disjoint batches;
10% of them (117), drawn at random, also go to a second, different annotator (the least-loaded one, so batches stay equal). Overlap frames are mixed into each
queue in random order so annotators cannot tell them apart. Only frames already blurred by EgoBlur are written:
re-run after more frames are blurred (assignments do not change). Images are resized to at most 1920 px wide for the
browser; boxes stay in original-image pixels.
Output: datasets/evalset/upload/images/<frame_id>.jpg and datasets/evalset/upload/db-potholepaper26-labelling_items-wave1.jsonl
plus db-potholepaper26-labelling_batches-wave1.csv (frame, annotator, order, overlap) for the record."""
import csv, json, os, random
import cv2

ANN = ['harrisshikapande', 'peterdaka', 'lloydhangoma', 'davidtembo']
SPLIT = 'datasets/evalset/db-potholepaper26-evalset-split.csv'
PRE = 'datasets/evalset/db-potholepaper26-evalset-prelabels.csv'
BL = 'datasets/evalset/blurred/frames'
UP = 'datasets/evalset/upload'
os.makedirs(f'{UP}/images', exist_ok=True)

pre = {r['frame_id']: r for r in csv.DictReader(open(PRE))}
test = [r for r in csv.DictReader(open(SPLIT)) if r['split'] == 'test']
rnd = random.Random(20261206)
ids = sorted(r['frame_id'] for r in test)
rnd.shuffle(ids)
primary = {fid: ANN[i % 4] for i, fid in enumerate(ids)}
overlap = rnd.sample(ids, round(0.10 * len(ids)))
load = {a: sum(1 for v in primary.values() if v == a) for a in ANN}
second = {}
for fid in overlap:   # the least-loaded other annotator (ties broken at random), so batches stay equal
    m = min(load[a] for a in ANN if a != primary[fid])
    second[fid] = rnd.choice([a for a in ANN if a != primary[fid] and load[a] == m])
    load[second[fid]] += 1
queues = {a: [] for a in ANN}
for fid in ids:
    queues[primary[fid]].append((fid, 0))
for fid in overlap:
    queues[second[fid]].append((fid, 1))
order = {}
for a, q in queues.items():
    rnd.shuffle(q)
    for k, (fid, ov) in enumerate(q, 1):
        order[(fid, a)] = (k, ov)

with open(f'{UP}/db-potholepaper26-labelling_batches-wave1.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['frame_id', 'annotator', 'order', 'overlap'])
    for (fid, a), (k, ov) in sorted(order.items(), key=lambda x: (x[0][1], x[1][0])):
        w.writerow([fid, a, k, ov])

meta = {r['frame_id']: r for r in test}
n = 0
with open(f'{UP}/db-potholepaper26-labelling_items-wave1.jsonl', 'w') as f:
    for fid in sorted(ids):
        src = f'{BL}/{fid}.jpg'
        if not os.path.exists(src):
            continue
        out = f'{UP}/images/{fid}.jpg'
        img = cv2.imread(src)
        h, w = img.shape[:2]
        if not os.path.exists(out):
            s = min(1.0, 1920 / w)
            small = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img
            cv2.imwrite(out, small, [cv2.IMWRITE_JPEG_QUALITY, 88])
        m = meta[fid]
        assign = [{'user': a, 'ord': order[(fid, a)][0], 'overlap': order[(fid, a)][1]} for a in ANN if (fid, a) in order]
        f.write(json.dumps({'id': fid, 'kind': 'frame', 'wave': 1, 'image': f'{fid}.jpg', 'width': w, 'height': h,
                            'prelabels': json.loads(pre[fid]['boxes_json'] or '[]'),
                            'meta': {'source': m['source'], 'region': m['region'], 'light': m['light']},
                            'assign': assign}) + '\n')
        n += 1
print(f'{n} of {len(ids)} test frames ready; per annotator (with overlap):',
      {a: len(q) for a, q in queues.items()}, '| overlap', len(overlap))
