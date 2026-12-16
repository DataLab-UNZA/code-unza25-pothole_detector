"""Rank raw clips newest first by the new road they add (decision D30; session 06, December 6, 2026).
Run from the paper repository root after scripts-potholepaper26-position_probe.py:
  python3 datasets/scripts-potholepaper26-rank_clips_by_coverage.py [min_new_km]
Road coverage is a grid of 100 m x 100 m cells (local equirectangular projection). Each clip's track is its probed
positions (one per minute), joined in time order and filled in every 25 m where consecutive positions are less than
3 km apart (a longer gap is a missed reading or a stop, and is not filled). Clips are taken newest first; a clip is
selected when it adds at least `min_new_km` (default 0.5) of cells not covered by any newer selected clip. Clips with
no readable position are listed as `no_position` and not selected (their road is unknown).
Unique kilometres are approximated as new cells x 0.1 km; this is a coverage proxy, not a measured road length.
Outputs: datasets/db-potholepaper26-footage_clip_coverage.csv (every clip: new km, cumulative km, selected) and a
per-trip summary printed to the screen."""
import collections, csv, json, math, sys

MIN_NEW = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
PROBE = 'datasets/db-potholepaper26-footage_position_probe.jsonl'
OUT = 'datasets/db-potholepaper26-footage_clip_coverage.csv'
CELL, STEP, GAP = 100.0, 25.0, 3000.0
LAT0 = math.radians(-14.0)   # Zambia


def xy(lat, lon):
    return lat * 111320.0, lon * 111320.0 * math.cos(LAT0)


def valid(d):
    return d['lat'] is not None and -18.5 < d['lat'] < -8.0 and 21.5 < d['lon'] < 34.0   # inside Zambia's box


clips = collections.OrderedDict()
for line in open(PROBE):
    d = json.loads(line)
    c = clips.setdefault((d['storage'], d['path']), {'trip': d['trip'], 'start': d['start'], 'pts': [], 'n': 0})
    c['n'] += 1
    if valid(d):
        c['pts'].append((d['t_s'], xy(d['lat'], d['lon'])))

covered, rows, km = set(), [], 0.0
for (storage, path), c in sorted(clips.items(), key=lambda kv: kv[1]['start'], reverse=True):
    pts = sorted(c['pts'])
    cells = set()
    for i, (t, (x, y)) in enumerate(pts):
        cells.add((int(x // CELL), int(y // CELL)))
        if i + 1 < len(pts):
            x2, y2 = pts[i + 1][1]
            dist = math.hypot(x2 - x, y2 - y)
            if dist < GAP:
                for k in range(1, int(dist // STEP) + 1):
                    f = k * STEP / dist
                    cells.add((int((x + f * (x2 - x)) // CELL), int((y + f * (y2 - y)) // CELL)))
    new = cells - covered
    new_km = len(new) * CELL / 1000
    if not pts:
        status = 'no_position'
    elif new_km >= MIN_NEW:
        status = 'selected'
        covered |= cells
        km += new_km
    else:
        status = 'covered_by_newer'
    rows.append({'storage': storage, 'trip': c['trip'], 'path': path, 'start': c['start'], 'instants': c['n'],
                 'readable': len(pts), 'clip_km': round(len(cells) * CELL / 1000, 1), 'new_km': round(new_km, 1),
                 'cumulative_km': round(km, 1), 'status': status})

with open(OUT, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

trip = collections.OrderedDict()
for r in rows:
    t = trip.setdefault(r['trip'], collections.Counter())
    t[r['status']] += 1
    t['new_km'] += r['new_km'] if r['status'] == 'selected' else 0
print(f'unique road (proxy): {km:.0f} km from {sum(r["status"] == "selected" for r in rows)} of {len(rows)} clips')
for k, t in trip.items():
    print(f"{k}: selected {t['selected']}, covered {t['covered_by_newer']}, no position {t['no_position']}, new {t['new_km']:.0f} km")
