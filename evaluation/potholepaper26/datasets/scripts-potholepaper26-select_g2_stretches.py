"""G2 ground truth: select eight ~1 km stretches with a continuous readable GPS track and extract every keyframe
(every 30th frame = 1 fps) for each (session 03, December 5, 2026). Run from the repository root.
  python3 datasets/scripts-potholepaper26-select_g2_stretches.py survey [max_seconds]   (resumable OCR survey)
  python3 datasets/scripts-potholepaper26-select_g2_stretches.py select                 (choose stretches)
  python3 datasets/scripts-potholepaper26-select_g2_stretches.py extract [max_seconds]  (resumable keyframes)
Candidate clips are drawn at random (seed 20261205), not guided by the detector, so pothole counts are not biased.
  urban: Chipata, June 16, 2026 (the run on the live app); 4 stretches inside Chipata town.
  trunk: Chinsali -> Chitambo, February 14, 2026; 4 stretches. Both groups: day clips only (start 06:00-18:00).
Raw footage in ~/mnt/vlogs is only read."""
import csv, math, os, random, subprocess, sys, time
import cv2
sys.path.insert(0, 'code/pothole_detector/backend')
from services.gps_parser import read_overlay  # noqa: E402

V = os.path.expanduser('~/mnt/vlogs')
MAN = 'datasets/db-potholepaper26-footage_manifest-files.csv'
D = 'datasets/evalset/g2'
SURVEY = f'{D}/db-potholepaper26-evalset-g2-gps_survey.csv'
SEL = f'{D}/db-potholepaper26-evalset-g2-stretches.csv'
FR = 'datasets/evalset/g2/frames'
os.makedirs(FR, exist_ok=True)
GROUPS = {'urban': ('chipata', '20260616', 10, 20), 'trunk': ('chinsali_to_chitambo', '20260214', 15, 12)}
MIN_M = {'urban': 800, 'trunk': 1000}   # 'about 1 km': 3-min Chipata clips at 25-30 km/h rarely hold a full readable 1 km
TOWN = (-13.70, -13.58, 32.58, 32.70)   # Chipata town box (lat min, lat max, lon min, lon max)


def hav(a, b):
    r = 6371000.0
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    return 2 * r * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))


def candidates():
    rows = list(csv.DictReader(open(MAN)))
    rnd = random.Random(20261205)
    out = []
    for g, (trip, day, step, n) in GROUPS.items():
        c = [r for r in rows if trip in r['trip'] and r['file'].startswith(day) and r['raw'] == 'True'
             and r['duplicate_copy'] == 'False' and float(r['duration_s']) >= 60]
        c = [r for r in c if 6 <= int(r['file'][8:10]) < 18]   # day only
        rnd.shuffle(c)
        out += [(g, r, step) for r in sorted(c[:n], key=lambda r: r['file'])]
    return out


def grab(src, t):
    tmp = f'{D}/tmp.jpg'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', f'{t:.2f}', '-i', src, '-frames:v', '1', '-q:v', '3', '-y', tmp])
    return cv2.imread(tmp)


def survey(max_s):
    t0 = time.time()
    done = set()
    if os.path.exists(SURVEY):
        done = {(r['file'], r['t_s']) for r in csv.DictReader(open(SURVEY))}
    else:
        with open(SURVEY, 'w', newline='') as f:
            csv.writer(f).writerow(['group', 'trip', 'file', 't_s', 'lat', 'lon', 'speed', 'time'])
    for g, r, step in candidates():
        src = os.path.join(V, r['path'].lstrip('./'))
        t = 2.0
        while t < float(r['duration_s']) - 1:
            if (r['file'], f'{t:.1f}') not in done:
                if time.time() - t0 > max_s:
                    print('paused'); return
                img = grab(src, t)
                rd = read_overlay(img)[0] if img is not None else None
                ok = rd is not None and rd.latitude is not None and rd.longitude is not None
                with open(SURVEY, 'a', newline='') as f:
                    csv.writer(f).writerow([g, r['trip'], r['file'], f'{t:.1f}', rd.latitude if ok else '', rd.longitude if ok else '',
                                            (rd.speed_kmh if ok and getattr(rd, 'speed_kmh', None) is not None else ''),
                                            (rd.timestamp if ok and rd.timestamp else '')])
            t += step
    print('survey done')


def select():
    rows = [r for r in csv.DictReader(open(SURVEY))]
    by = {}
    for r in rows:
        by.setdefault((r['group'], r['trip'], r['file']), []).append(r)
    rnd = random.Random(20261205)
    win = {'urban': [], 'trunk': []}
    for (g, trip, fn), pts in by.items():
        pts.sort(key=lambda r: float(r['t_s']))
        step = GROUPS[g][2]
        if not 6 <= int(fn[8:10]) < 18:   # day only (clip start time)
            continue
        for i in range(len(pts)):   # a window starts at each readable point and runs while the track is continuous
            if not pts[i]['lat']:
                continue
            dist, prev, j = 0.0, i, i + 1
            while j < len(pts) and dist < 1000:
                if pts[j]['lat']:
                    a = (float(pts[prev]['lat']), float(pts[prev]['lon']))
                    b = (float(pts[j]['lat']), float(pts[j]['lon']))
                    dt = float(pts[j]['t_s']) - float(pts[prev]['t_s'])
                    d = hav(a, b)
                    if dt > 2 * step or d > 40 * dt:   # gap of more than one missed reading, or an implausible jump
                        break
                    dist += d
                    prev = j
                j += 1
            if dist >= MIN_M[g]:
                p0, p1 = pts[i], pts[prev]
                lat0, lon0 = float(p0['lat']), float(p0['lon'])
                if g == 'urban' and not (TOWN[0] <= lat0 <= TOWN[1] and TOWN[2] <= lon0 <= TOWN[3]):
                    continue
                win[g].append((trip, fn, float(p0['t_s']), float(p1['t_s']), round(dist), lat0, lon0))
    chosen = []
    for g in ('urban', 'trunk'):
        w = win[g]
        rnd.shuffle(w)
        used = []
        for c in w:   # four stretches per group, at most one per clip, at least 300 m apart at their starts
            if any(u[1] == c[1] for u in used) or any(hav((u[5], u[6]), (c[5], c[6])) < 300 for u in used):
                continue
            used.append(c)
            if len(used) == 4:
                break
        print(g, 'windows', len(w), 'chosen', len(used))
        chosen += [(g,) + c for c in used]
    with open(SEL, 'w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow(['stretch_id', 'group', 'trip', 'file', 't_start', 't_end', 'dist_m', 'lat0', 'lon0'])
        for k, c in enumerate(chosen, 1):
            wr.writerow([f'g2s{k:02d}'] + list(c))
            print(f'g2s{k:02d}', *c)


def extract(max_s):
    t0 = time.time()
    man = {r['file']: r for r in csv.DictReader(open(MAN))}
    for s in csv.DictReader(open(SEL)):
        out = f"{FR}/{s['stretch_id']}"
        if os.path.exists(f'{out}/.done'):
            continue
        if time.time() - t0 > max_s:
            print('paused'); return
        os.makedirs(out, exist_ok=True)
        src = os.path.join(V, man[s['file']]['path'].lstrip('./'))
        t_s, t_e = float(s['t_start']), float(s['t_end'])
        # every 30th frame of the clip from t_start to t_end (1 fps at 30 fps); names carry the clip time in 0.1 s
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', f'{t_s:.2f}', '-i', src, '-t', f'{t_e - t_s:.2f}',
                        '-vf', 'select=not(mod(n\\,30))', '-vsync', 'vfr', '-q:v', '3', '-y', f'{out}/k%04d.jpg'])
        open(f'{out}/.done', 'w').close()
        print(s['stretch_id'], len(os.listdir(out)) - 1, 'keyframes')
    print('extract done')


if __name__ == '__main__':
    mode = sys.argv[1]
    lim = float(sys.argv[2]) if len(sys.argv) > 2 else 160
    {'survey': lambda: survey(lim), 'select': select, 'extract': lambda: extract(lim)}[mode]()
