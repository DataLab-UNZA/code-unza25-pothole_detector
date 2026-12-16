"""G3 ground truth from the wave 2 transcriptions (session 23). Normalises each transcription to the overlay's form
(speed as an integer; latitude and longitude as signed decimals with the transcribed digits; date DD/MM/YYYY;
time HH:MM:SS), reports inter-annotator agreement on doubly transcribed crops, and writes candidates for adjudication.
Usage: python3 scripts-potholepaper26-g3_groundtruth.py <export.ndjson> <crops.csv> <out dir>"""
import csv, json, re, sys
from collections import defaultdict
exp, crops_csv, out = sys.argv[1:4]
crops = {r['crop_id']: r for r in csv.DictReader(open(crops_csv))}

def norm(f):
    s = (f.get('speed') or '').strip()
    m = re.fullmatch(r'(\d{1,3})\s*(km/h)?', s, re.I)
    sp = m.group(1).lstrip('0') or '0' if m else (None if not s else 'BAD:' + s)
    def coord(v, pos, neg):
        v = (v or '').strip().replace(' ', '')
        m = re.fullmatch(rf'([{pos}{neg}])(\d{{1,3}}\.\d{{3,8}})', v)
        if not m:
            return None if not v else 'BAD:' + v
        return ('-' if m.group(1) == neg else '') + m.group(2)
    la, lo = coord(f.get('lat'), 'N', 'S'), coord(f.get('lon'), 'E', 'W')
    d = (f.get('date') or '').strip().replace(' ', '')
    d = d if re.fullmatch(r'\d{2}/\d{2}/\d{4}', d) else (None if not d else 'BAD:' + d)
    t = (f.get('time') or '').strip()
    t = t if re.fullmatch(r'\d{2}:\d{2}:\d{2}', t) else (None if not t else 'BAD:' + t)
    return {'speed': sp, 'lat': la, 'lon': lo, 'date': d, 'time': t}

tr = defaultdict(dict)
for line in open(exp):
    o = json.loads(line)
    if o['kind'] == 'g3':
        tr[o['item_id']][o['username']] = norm(o['fields'])
F = ['speed', 'lat', 'lon', 'date', 'time']
pairs = {c: v for c, v in tr.items() if len(v) == 2}
agree = {f: sum(1 for v in pairs.values() if len({x[f] for x in v.values()}) == 1) for f in F}
print('transcribed crops', len(tr), 'of', len(crops), '| doubly transcribed', len(pairs))
print('agreement', {f: f'{agree[f]}/{len(pairs)}' for f in F})
with open(f'{out}/g3-transcriptions-normalised.csv', 'w', newline='') as fo:
    w = csv.writer(fo)
    w.writerow(['crop_id', 'stratum', 'username'] + F)
    for c in sorted(tr):
        for u, v in sorted(tr[c].items()):
            w.writerow([c, crops[c]['stratum'], u] + [v[f] or '' for f in F])
missing = sorted(set(crops) - set(tr))
print('not transcribed', missing)
