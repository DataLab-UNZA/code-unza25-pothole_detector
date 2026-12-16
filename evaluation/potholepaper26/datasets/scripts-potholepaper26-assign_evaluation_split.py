"""Final test/tune split, light condition and pre-screening for the evaluation set (session 03, December 5, 2026).
Reads the pre-labels and writes datasets/evalset/db-potholepaper26-evalset-split.csv. Run from the repository root.
Rules (protocol section 2, with the D12 deviation):
  region = OCR'd GPS region; else (YouTube) the title region; else (raw) the region of the nearest readable frame
  in the same clip; else the trip's default (the region where most of its readable frames fall).
  light  = overlay time (night 18:00-06:00); where there is no time, mean brightness against a threshold calibrated
  on raw frames whose overlay time is known.
  prescreen = 'dark' if mean brightness < 15 (black frame); such frames go to annotators but are expected to be
  tagged usable = no. Annotators make the final usable decision."""
import csv, collections, statistics

PRE = 'datasets/evalset/db-potholepaper26-evalset-prelabels.csv'
OUT = 'datasets/evalset/db-potholepaper26-evalset-split.csv'
rows = list(csv.DictReader(open(PRE)))


def hour(t):
    try:
        return int(t[11:13])
    except (ValueError, IndexError):
        return None


# brightness threshold for night, calibrated on raw frames with a known overlay time
day_b = [float(r['brightness']) for r in rows if hour(r['ocr_time']) is not None and 6 <= hour(r['ocr_time']) < 18]
night_b = [float(r['brightness']) for r in rows if hour(r['ocr_time']) is not None and not 6 <= hour(r['ocr_time']) < 18]
best = max(range(5, 150), key=lambda t: sum(b >= t for b in day_b) + sum(b < t for b in night_b))
acc = (sum(b >= best for b in day_b) + sum(b < best for b in night_b)) / max(1, len(day_b) + len(night_b))

# trip defaults and per-clip readable positions (raw)
trip = collections.defaultdict(collections.Counter)
clip = collections.defaultdict(list)
for r in rows:
    if r['source'] == 'raw' and r['region_ocr']:
        trip[r['unit']][r['region_ocr']] += 1
        clip[(r['unit'], r['clip'])].append((float(r['t_s']), r['region_ocr']))

out = []
for r in rows:
    how = 'gps'
    reg = r['region_ocr']
    if not reg and r['source'] == 'youtube':
        reg, how = r['region_title'], 'title'
    if not reg and r['source'] == 'raw':
        near = clip.get((r['unit'], r['clip']))
        if near:
            reg, how = min(near, key=lambda x: abs(x[0] - float(r['t_s'])))[1], 'nearest_in_clip'
        elif trip[r['unit']]:
            reg, how = trip[r['unit']].most_common(1)[0][0], 'trip_default'
    if not reg:
        reg, how = 'excluded', 'no_region'
    h = hour(r['ocr_time'])
    b = float(r['brightness'])
    if h is not None:
        light, lhow = ('day' if 6 <= h < 18 else 'night'), 'overlay_time'
    else:
        light, lhow = ('day' if b >= best else 'night'), 'brightness'
    out.append({'frame_id': r['frame_id'], 'source': r['source'], 'unit': r['unit'], 'clip': r['clip'],
                't_s': r['t_s'], 'split': 'test' if reg.startswith('test') else reg, 'region': reg,
                'region_how': how, 'light': light, 'light_how': lhow, 'brightness': r['brightness'],
                'prescreen': 'dark' if b < 15 else '', 'n_det': r['n_det'], 'max_conf': r['max_conf']})

with open(OUT, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)

print(f'night brightness threshold {best} (agreement with overlay time {acc:.1%}, n={len(day_b) + len(night_b)})')
c = collections.Counter((o['split'], o['region'], o['light']) for o in out)
for k in sorted(c):
    print(*k, c[k], sep='\t')
print('region_how', dict(collections.Counter(o['region_how'] for o in out)))
print('dark', sum(o['prescreen'] == 'dark' for o in out), '| split totals', dict(collections.Counter(o['split'] for o in out)))
