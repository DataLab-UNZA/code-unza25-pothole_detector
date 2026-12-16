"""G3 / RQ2, parser plus filters (session 23, December 13, 2026).
For each subsampled raw G3 frame, the overlay strips of the keyframes at t +/- k s (k <= 20; extracted by
scripts-potholepaper26-g3_neighbour_strips.py) are read with gps_parser.read_overlay, the G3 frame itself is read from
its evaluation-frame strip, and passes 2a (outlier), 2a (digit flip), 2a' (interpolation) and 2b (clock) of
video_processor.process_video are applied exactly as in the pipeline, with its constants. Difference from a full run:
the clock offset of pass 2b is the median over this 41-keyframe window rather than over the whole clip.
Output per G3 frame: the final position (or None if skipped), whether it was rejected or interpolated, and the
repaired timestamp; speed is the parser's (None when interpolated, as in the pipeline).
Usage: python3 scripts-potholepaper26-g3_filters.py <strips dir> <native strip dir> <out.jsonl> [shard k/n]"""
import csv, json, math, os, statistics, sys
from datetime import datetime, timezone
import cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'code', 'pothole_detector', 'backend', 'services'))
from gps_parser import GPSReading, read_overlay

MAX_GAP_S, FLIP_WINDOW, FLIP_MIN_DEG = 10.0, 20, 0.01

def hav(a, b):
    R = 6371000.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

def digit_flip(value, ref, places=4):
    a, b = f"{value:.{places}f}", f"{ref:.{places}f}"
    if len(a) != len(b) or a[0] != b[0]:
        return 0.0
    dot = a.index(".")
    big = [k for k, (x, y) in enumerate(zip(a, b)) if x != y and (k < dot or 10.0 ** -(k - dot) >= FLIP_MIN_DEG)]
    if len(big) != 1:
        return 0.0
    k = big[0]
    unit = 10.0 ** (dot - k - 1) if k < dot else 10.0 ** -(k - dot)
    gap = abs(value - ref)
    return gap if abs(gap - abs(int(a[k]) - int(b[k])) * unit) < unit * 0.5 else 0.0

def read(path):
    g = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    r, _ = read_overlay(cv2.cvtColor(g, cv2.COLOR_GRAY2BGR), strip_frac=1.0)
    return r

sdir, ndir, out = sys.argv[1:4]
k, n = (map(int, sys.argv[4].split('/')) if len(sys.argv) > 4 else (0, 1))
ids = sorted(d for d in os.listdir(sdir) if os.path.exists(f'{sdir}/{d}/done'))[k::n]
with open(out, 'w') as fo:
    for cid in ids:
        meta = next(csv.DictReader(open(f'{sdir}/{cid}/meta.csv')))
        t, start = float(meta['t_s']), float(meta['start_s'])
        files = sorted(f for f in os.listdir(f'{sdir}/{cid}') if f.endswith('.png'))
        ic = round(t - start)
        records = []
        for i, f in enumerate(files):
            vt = start + i
            p = f'{ndir}/{cid}.png' if i == ic else f'{sdir}/{cid}/{f}'
            records.append({'vt': t if i == ic else vt, 'r': read(p), 'g3': i == ic, 'why': None})
        if not any(r['g3'] for r in records):
            records.append({'vt': t, 'r': read(f'{ndir}/{cid}.png'), 'g3': True, 'why': None})
            records.sort(key=lambda r: r['vt'])
        for r in records:
            if r['r'] is None:
                r['why'] = 'gps_unparsed'
        parsed = next(r for r in records if r['g3'])['r']
        fixed = [r for r in records if r['r']]
        for i, rec in enumerate(fixed):
            nb = [fixed[j] for j in range(max(0, i - 5), min(len(fixed), i + 6)) if j != i]
            if len(nb) >= 3:
                mlat = statistics.median(x['r'].latitude for x in nb); mlon = statistics.median(x['r'].longitude for x in nb)
                dt = statistics.median(abs(x['vt'] - rec['vt']) for x in nb)
                if hav((mlat, mlon), (rec['r'].latitude, rec['r'].longitude)) > 300.0 + 35.0 * dt:
                    rec['why'] = 'gps_outlier'
        for i, rec in enumerate(fixed):
            if rec['why']:
                continue
            nb = [fixed[j] for j in range(max(0, i - FLIP_WINDOW), min(len(fixed), i + FLIP_WINDOW + 1)) if j != i and not fixed[j]['why']]
            if len(nb) < 6:
                continue
            mlat = statistics.median(x['r'].latitude for x in nb); mlon = statistics.median(x['r'].longitude for x in nb)
            dt = statistics.median(abs(x['vt'] - rec['vt']) for x in nb)
            dist = hav((mlat, mlon), (rec['r'].latitude, rec['r'].longitude))
            flip = digit_flip(rec['r'].latitude, mlat) or digit_flip(rec['r'].longitude, mlon)
            if flip and dist > 300.0 + 35.0 * dt:
                rec['why'] = 'gps_digit_flip'
        for rec in fixed:
            if rec['why']:
                rec['r'] = None
        fixes = [r for r in records if r['r']]
        g3 = next(r for r in records if r['g3'])
        final, interp = g3['r'], False
        if final is None:
            a = [x for x in fixes if x['vt'] < g3['vt']]; b = [x for x in fixes if x['vt'] > g3['vt']]
            if a and b and b[0]['vt'] - a[-1]['vt'] <= MAX_GAP_S:
                A, B = a[-1], b[0]; fr = (g3['vt'] - A['vt']) / (B['vt'] - A['vt'])
                final = GPSReading(A['r'].latitude + fr * (B['r'].latitude - A['r'].latitude),
                                   A['r'].longitude + fr * (B['r'].longitude - A['r'].longitude), None, None, '')
                interp = True
        offsets = []
        for rec in records:
            if rec['r'] and rec['r'].timestamp:
                try:
                    offsets.append(datetime.fromisoformat(rec['r'].timestamp).replace(tzinfo=timezone.utc).timestamp() - rec['vt'])
                except ValueError:
                    pass
        ts = None
        if offsets and final is not None:
            ts = datetime.fromtimestamp(statistics.median(offsets) + g3['vt'], timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
        out_r = None if final is None else {'latitude': final.latitude, 'longitude': final.longitude,
                                            'timestamp': ts, 'speed_kmh': final.speed_kmh}
        fo.write(json.dumps({'id': cid, 'n_keyframes': len(records), 'why': g3['why'], 'interpolated': interp,
                             'parsed': parsed.dict() if parsed else None, 'final': out_r}) + '\n')
        fo.flush()
