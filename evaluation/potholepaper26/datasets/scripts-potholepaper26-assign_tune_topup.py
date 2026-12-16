"""Assign the tune-pool top-up frames (decision D24; session 06, December 6, 2026). Run from the repository root:
  python3 datasets/scripts-potholepaper26-assign_tune_topup.py
Reads the pre-labels of the top-up frames zpe01805 to zpe02284 and decides each frame's region with the same rules as
scripts-potholepaper26-assign_evaluation_split.py (OCR'd GPS; else the nearest readable frame in the same clip; else
the trip's default region). Only frames whose region is `tune` are kept, up to a tune pool of about 600 frames
(chosen at random, seed 20261207, if there are more). Frames that fall in a test region are NOT added to test:
the test split is never changed. Rows already in the split file are never modified (checked before writing).
Output: rows appended to datasets/evalset/db-potholepaper26-evalset-split.csv, and the decision for every top-up frame
in datasets/evalset/db-potholepaper26-evalset-tune_topup.csv."""
import collections, csv, random, sys

PRE = 'datasets/evalset/db-potholepaper26-evalset-prelabels.csv'
SPLIT = 'datasets/evalset/db-potholepaper26-evalset-split.csv'
LOG = 'datasets/evalset/db-potholepaper26-evalset-tune_topup.csv'
FIRST, LAST, TARGET = 1805, 2284, 600


def num(fid):
    return int(fid[3:])


def hour(t):
    try:
        return int(t[11:13])
    except (ValueError, IndexError):
        return None


pre = list(csv.DictReader(open(PRE)))
split = list(csv.DictReader(open(SPLIT)))
cols = list(split[0])
have = {r['frame_id'] for r in split}
new = [r for r in pre if FIRST <= num(r['frame_id']) <= LAST]
missing = (LAST - FIRST + 1) - len(new)
if missing:
    sys.exit(f'{missing} top-up frames are not pre-labelled yet; run scripts-potholepaper26-prelabel_evaluation_frames.py first')
if any(r['frame_id'] in have for r in new):
    sys.exit('top-up frames are already in the split file; nothing to do')

# night threshold: same calibration as the split script, on all raw frames with a known overlay time
day_b = [float(r['brightness']) for r in pre if hour(r['ocr_time']) is not None and 6 <= hour(r['ocr_time']) < 18]
night_b = [float(r['brightness']) for r in pre if hour(r['ocr_time']) is not None and not 6 <= hour(r['ocr_time']) < 18]
best = max(range(5, 150), key=lambda t: sum(b >= t for b in day_b) + sum(b < t for b in night_b))

trip = collections.defaultdict(collections.Counter)
clip = collections.defaultdict(list)
for r in pre:
    if r['source'] == 'raw' and r['region_ocr']:
        trip[r['unit']][r['region_ocr']] += 1
        clip[(r['unit'], r['clip'])].append((float(r['t_s']), r['region_ocr']))

log, keep = [], []
for r in new:
    reg, how = r['region_ocr'], 'gps'
    if not reg:
        near = clip.get((r['unit'], r['clip']))
        if near:
            reg, how = min(near, key=lambda x: abs(x[0] - float(r['t_s'])))[1], 'nearest_in_clip'
        elif trip[r['unit']]:
            reg, how = trip[r['unit']].most_common(1)[0][0], 'trip_default'
        else:
            reg, how = 'excluded', 'no_region'
    h, b = hour(r['ocr_time']), float(r['brightness'])
    light, lhow = (('day' if 6 <= h < 18 else 'night'), 'overlay_time') if h is not None else (('day' if b >= best else 'night'), 'brightness')
    row = {'frame_id': r['frame_id'], 'source': r['source'], 'unit': r['unit'], 'clip': r['clip'], 't_s': r['t_s'],
           'split': 'tune', 'region': reg, 'region_how': how, 'light': light, 'light_how': lhow,
           'brightness': r['brightness'], 'prescreen': 'dark' if b < 15 else '', 'n_det': r['n_det'], 'max_conf': r['max_conf']}
    log.append(dict(row, decision='candidate' if reg == 'tune' else f'dropped_{reg}'))
    if reg == 'tune':
        keep.append(row)

room = TARGET - sum(r['split'] == 'tune' for r in split)
if len(keep) > room:
    chosen = set(r['frame_id'] for r in random.Random(20261207).sample(keep, room))
    for l in log:
        if l['decision'] == 'candidate' and l['frame_id'] not in chosen:
            l['decision'] = 'dropped_over_target'
    keep = [r for r in keep if r['frame_id'] in chosen]
for l in log:
    if l['decision'] == 'candidate':
        l['decision'] = 'added_tune'

# the existing rows must come out unchanged
before = open(SPLIT).read()
with open(SPLIT, 'a', newline='') as f:
    csv.DictWriter(f, fieldnames=cols).writerows(sorted(keep, key=lambda r: r['frame_id']))
assert open(SPLIT).read().startswith(before)
with open(LOG, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(log[0]))
    w.writeheader()
    w.writerows(log)

print('top-up decisions', dict(collections.Counter(l['decision'] for l in log)))
print('added by light', dict(collections.Counter(r['light'] for r in keep)), '| dark', sum(r['prescreen'] == 'dark' for r in keep))
print('split totals now', dict(collections.Counter(r['split'] for r in csv.DictReader(open(SPLIT)))))
