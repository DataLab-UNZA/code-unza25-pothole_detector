"""G3 / RQ2: field-level exact-match accuracy of overlay reading (session 23, December 13, 2026).
Ground truth: where the wave 2 transcription(s) and the parser agree on every field, that value; otherwise the overlay
as read by the adjudicator from the strip (g3-adjudicated.txt; '-' marks a field absent from the overlay, e.g. no GPS
fix or no overlay in the upload). Raw Tesseract: a field counts if its exact overlay string (e.g. '36 KM/H', 'S13.660447',
'17/06/2026', '13:37:35') appears in the text of one Tesseract pass (threshold 140, psm 6). Parser: the field returned by
gps_parser.read_overlay equals the ground truth. Parser plus filters: see scripts-potholepaper26-g3_filters.py.
Usage: python3 scripts-potholepaper26-g3_accuracy.py <crops.csv> <transcriptions.csv> <adjudicated.txt> <ocr.jsonl> <out dir> [filters.jsonl]"""
import csv, json, re, sys
from collections import defaultdict
crops_csv, tr_csv, adj_txt, ocr_jl, out = sys.argv[1:6]
filt = {json.loads(l)['id']: json.loads(l) for l in open(sys.argv[6])} if len(sys.argv) > 6 else {}
F = ['speed', 'lat', 'lon', 'date', 'time']
crops = {r['crop_id']: r for r in csv.DictReader(open(crops_csv))}
tr = defaultdict(list)
for r in csv.DictReader(open(tr_csv)):
    tr[r['crop_id']].append(r)
ocr = {json.loads(l)['id']: json.loads(l) for l in open(ocr_jl)}

def to_overlay(f, v):
    """normalised transcription value -> overlay string"""
    if v in (None, '', '-'):
        return None
    if f == 'speed':
        return f'{int(v)} KM/H'
    if f == 'lat':
        return ('S' if v.startswith('-') else 'N') + v.lstrip('-')
    if f == 'lon':
        return ('W' if v.startswith('-') else 'E') + v.lstrip('-')
    return v

gt = {}
for line in open(adj_txt):
    c, *vals = line.strip().split('|')
    gt[c] = {f: (None if v == '-' else (f'{int(v)} KM/H' if f == 'speed' else v)) for f, v in zip(F, vals)}
for c in crops:
    if c not in gt:
        t = tr[c][0]
        gt[c] = {f: to_overlay(f, t[f]) for f in F}

def parsed_overlay(p):
    if not p:
        return {f: None for f in F}
    d = t = None
    if p.get('timestamp'):
        y, m, dd = p['timestamp'][:10].split('-'); d, t = f'{dd}/{m}/{y}', p['timestamp'][11:]
    sp = f"{p['speed_kmh']} KM/H" if p.get('speed_kmh') is not None else None
    return {'speed': sp, 'lat': p['latitude'], 'lon': p['longitude'], 'date': d, 'time': t}

def eq(f, g, v):
    if v is None:
        return False
    if f in ('lat', 'lon'):
        sign = -1 if g[0] in 'SW' else 1
        dec = len(g.split('.')[1])
        return round(abs(float(v) - sign * float(g[1:])), dec + 1) < 0.5 * 10 ** -dec
    return v == g

def in_raw(g, txt):
    return re.search(r'(?<![0-9])' + re.escape(g) + r'(?![0-9])', txt) is not None

strata = ['raw_day', 'raw_night', 'youtube_2023_24']
res = {m: {s: {f: [0, 0] for f in F} for s in strata + ['all']} for m in ['raw', 'parser', 'filters']}
rows = []
for c in sorted(crops):
    s = crops[c]['stratum']
    P = parsed_overlay(ocr[c]['parsed'])
    Q = parsed_overlay(filt[c]['final']) if c in filt else None
    row = {'crop_id': c, 'stratum': s}
    for f in F:
        g = gt[c][f]
        row[f'gt_{f}'] = g or ''
        if g is None:
            continue
        ok = {'raw': in_raw(g, ocr[c]['raw']), 'parser': eq(f, g, P[f])}
        if Q is not None:
            ok['filters'] = eq(f, g, Q[f])
        for m, v in ok.items():
            for k in (s, 'all'):
                res[m][k][f][0] += v; res[m][k][f][1] += 1
        row.update({f'{m}_{f}': int(v) for m, v in ok.items()})
    rows.append(row)

# Transcriber accuracy against the ground truth (normalised transcriptions)
hum = [0, 0]
for c, ts in tr.items():
    for t in ts:
        for f in F:
            g = gt[c][f]
            if g is None:
                continue
            hum[1] += 1; hum[0] += (to_overlay(f, t[f]) == g)
with open(f'{out}/g3-groundtruth.csv', 'w', newline='') as fo:
    w = csv.writer(fo); w.writerow(['crop_id', 'stratum'] + F)
    for c in sorted(crops):
        w.writerow([c, crops[c]['stratum']] + [gt[c][f] or '' for f in F])
with open(f'{out}/g3-scores.csv', 'w', newline='') as fo:
    keys = sorted({k for r in rows for k in r}, key=lambda k: (k not in ('crop_id', 'stratum'), k))
    w = csv.DictWriter(fo, keys); w.writeheader(); w.writerows(rows)
summ = {'n_crops': {s: sum(1 for c in crops if crops[c]['stratum'] == s) for s in strata},
        'no_overlay': sorted(c for c in crops if all(gt[c][f] is None for f in F)),
        'no_gps_fix': sorted(c for c in crops if gt[c]['lat'] is None and gt[c]['date'] is not None),
        'transcriber_field_accuracy': f'{hum[0]}/{hum[1]}', 'accuracy': res}
json.dump(summ, open(f'{out}/g3-summary.json', 'w'), indent=1)
for m in res:
    if not res[m]['all']['speed'][1]:
        continue
    print(m)
    for k in strata + ['all']:
        print(f'  {k:16s}', '  '.join(f"{f} {res[m][k][f][0]}/{res[m][k][f][1]} ({100*res[m][k][f][0]/max(1,res[m][k][f][1]):.1f}%)" for f in F))
print('transcribers', hum, round(100 * hum[0] / hum[1], 1))
print('no overlay', summ['no_overlay'], 'no fix', summ['no_gps_fix'])
