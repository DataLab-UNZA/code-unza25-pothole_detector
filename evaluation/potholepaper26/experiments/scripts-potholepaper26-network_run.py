"""Network-scale run: the live app's batch processor over the selected clips, newest trip first (decision D30;
session 06, December 6, 2026). Footage is read only: selected clips are reached through symbolic links in
experiments/network_run/links/<trip label>/, never copied, moved or renamed. Run from the paper repository root:
  python3 experiments/scripts-potholepaper26-network_run.py <laptop vlogs root> <drive root> [max_hours]
Resumable: the app's batch_process.py skips clips already done, so stop it at any time (Ctrl+C) and re-run.
Each trip becomes one app job, network-<trip label>, in the app's data/jobs/ folder (code/pothole_detector/backend).
Keyframe interval: every 30th frame for 30 fps clips (2026) and every 60th for 60 fps clips (2023-24), i.e. 1 frame/s.
Progress is appended to experiments/network_run/log-potholepaper26-network_run.csv."""
import collections, csv, os, subprocess, sys, time

LAPTOP_ROOT, DRIVE_ROOT = os.path.expanduser(sys.argv[1]), os.path.expanduser(sys.argv[2])
MAX_H = float(sys.argv[3]) if len(sys.argv) > 3 else 0
RUN = os.path.abspath('experiments/network_run')
LOG = f'{RUN}/log-potholepaper26-network_run.csv'
BACKEND = os.path.abspath('code/pothole_detector/backend')

fps = {}
for r in csv.DictReader(open('datasets/db-potholepaper26-footage_manifest-files.csv')):
    fps[('laptop', os.path.normpath(r['path']))] = r['fps']
for r in csv.DictReader(open('datasets/db-potholepaper26-footage_manifest-drive_files.csv')):
    fps[('drive', os.path.normpath(r['path']))] = r['fps']

sel = [r for r in csv.DictReader(open('datasets/db-potholepaper26-footage_clip_coverage.csv')) if r['status'] == 'selected']
trips = collections.OrderedDict()
for r in sorted(sel, key=lambda r: r['start'], reverse=True):
    trips.setdefault(r['trip'], []).append(r)

t0 = time.time()
new = not os.path.exists(LOG)
os.makedirs(RUN, exist_ok=True)
with open(LOG, 'a', newline='') as lf:
    log = csv.writer(lf)
    if new:
        log.writerow(['when', 'trip', 'clips', 'interval', 'exit', 'minutes'])
    for trip, rows in trips.items():
        if MAX_H and time.time() - t0 > MAX_H * 3600:
            print('time limit reached; re-run to continue')
            break
        links = f'{RUN}/links/{trip}'
        os.makedirs(links, exist_ok=True)
        rates = collections.Counter()
        for r in rows:
            root = LAPTOP_ROOT if r['storage'] == 'laptop' else DRIVE_ROOT
            src = os.path.join(root, r['path'])
            dst = os.path.join(links, os.path.basename(r['path']))
            if not os.path.lexists(dst) or os.readlink(dst) != src:   # (re)link: a link made on another machine points elsewhere
                os.symlink(src, dst + '.new')
                os.replace(dst + '.new', dst)
            rates[fps.get((r['storage'], os.path.normpath(r['path'])), '30/1')] += 1
        interval = 60 if rates.most_common(1)[0][0].startswith('60') else 30
        t1 = time.time()
        env = dict(os.environ, POTHOLE_MODEL=os.path.abspath('models/pothole.onnx'))   # the live app's ONNX model
        p = subprocess.run([sys.executable, 'batch_process.py', links, '--title', trip, '--job', f'network-{trip}',
                            '--interval', str(interval)], cwd=BACKEND, env=env)
        log.writerow([time.strftime('%Y-%m-%d %H:%M'), trip, len(rows), interval, p.returncode, round((time.time() - t1) / 60, 1)])
        lf.flush()
        print(f'{trip}: {len(rows)} clips, exit {p.returncode}, {(time.time() - t1) / 60:.0f} min')
