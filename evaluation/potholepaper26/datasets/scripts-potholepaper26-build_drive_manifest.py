"""Footage manifest for the external drive LPHIRI-SEAGATE-2TB (decisions D29, D30; session 06, December 6, 2026).
Read only: footage is never moved, renamed or changed. Run from the paper repository root:
  python3 datasets/scripts-potholepaper26-build_drive_manifest.py <drive root> [max_seconds]
<drive root> is the mount point of LPHIRI-SEAGATE-2TB (e.g. /media/lightonphiri/LPHIRI-SEAGATE-2TB). Resumable: ffprobe
results are cached in datasets/db-potholepaper26-footage_manifest-drive_probe.jsonl; re-run until it reports 0 left.

Uses the neutral trip labels (datasets/db-potholepaper26-footage_trip_labels.csv): only folders labelled there are read,
and every row carries its `trip_label`. Duplicates (same file name and byte size) are flagged, never deleted:
  - a drive file also on the laptop (in datasets/db-potholepaper26-footage_manifest-files.csv) -> duplicate_of = laptop;
  - a file in more than one drive folder belongs to the folder with the earliest first_date in the label file; the
    other copies get duplicate_of = <owning trip label>.
Excluded folders (status `excluded`) are listed with their file count but not probed.
Outputs: datasets/db-potholepaper26-footage_manifest-drive_files.csv (one row per MP4) and
datasets/db-potholepaper26-footage_manifest-drive_trips.csv (one row per trip label, unique footage only)."""
import collections, csv, glob, json, os, re, subprocess, sys, time

ROOT, MAX_S = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 150
LAB = 'datasets/db-potholepaper26-footage_trip_labels.csv'
LAPTOP = 'datasets/db-potholepaper26-footage_manifest-files.csv'
CACHE = 'datasets/db-potholepaper26-footage_manifest-drive_probe.jsonl'
OUT_F = 'datasets/db-potholepaper26-footage_manifest-drive_files.csv'
OUT_T = 'datasets/db-potholepaper26-footage_manifest-drive_trips.csv'
RAW = re.compile(r'(\d{14})_(\d{6})\.MP4$', re.I)

labels = [r for r in csv.DictReader(open(LAB)) if 'drive' in r['storage'] or r['status'] == 'excluded']
folders = {}
for r in labels:
    hits = glob.glob(os.path.join(ROOT, 'projects', '*', 'vlogs', r['source_folder']))
    folders[r['source_folder']] = (r, hits[0] if hits else None)

cache = {}
if os.path.exists(CACHE):
    for line in open(CACHE):
        d = json.loads(line)
        cache[d['rel']] = d
t0, done, left = time.time(), 0, 0
with open(CACHE, 'a') as cf:
    for folder, (lab, path) in folders.items():
        if path is None or lab['status'] == 'excluded':
            continue
        for f in sorted(glob.glob(os.path.join(path, '**', '*.[mM][pP]4'), recursive=True)):
            rel = os.path.relpath(f, ROOT)
            if rel in cache:
                continue
            if time.time() - t0 > MAX_S:
                left += 1
                continue
            p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                                'format=duration,size:stream=codec_type,width,height,r_frame_rate', '-of', 'json', f],
                               capture_output=True, text=True)
            meta = json.loads(p.stdout or '{}')
            d = {'rel': rel, 'folder': folder, 'meta': meta, 'bytes': os.path.getsize(f)}
            cf.write(json.dumps(d) + '\n')
            cache[rel] = d
            done += 1
print(f'probed {done} files in {time.time() - t0:.0f} s; {left} left')
if left:
    sys.exit(0)

laptop = {(r['file'], round(float(r['size_gb']), 3)) for r in csv.DictReader(open(LAPTOP))}
order = sorted(folders, key=lambda k: (folders[k][0]['first_date'] or '9999', k))
owner, rows = {}, []
for folder in order:
    lab = folders[folder][0]
    for rel in sorted(k for k, d in cache.items() if d['folder'] == folder):
        d = cache[rel]
        name = os.path.basename(rel)
        key = (name, d['bytes'])
        fmt = d['meta'].get('format', {})
        vs = [s for s in d['meta'].get('streams', []) if s.get('codec_type') == 'video']
        m = RAW.search(name)
        if (name, round(d['bytes'] / 1e9, 3)) in laptop:
            dup = 'laptop'
        elif key in owner:
            dup = owner[key]
        else:
            dup = ''
            owner[key] = lab['trip_label']
        rows.append({'trip_label': lab['trip_label'], 'source_folder': folder, 'file': name, 'path': rel,
                     'locked': '/RO/' in rel, 'start': m.group(1) if m else '',
                     'duration_s': round(float(fmt.get('duration') or 0), 1),
                     'width': vs[0].get('width', '') if vs else '', 'height': vs[0].get('height', '') if vs else '',
                     'fps': vs[0].get('r_frame_rate', '') if vs else '', 'size_gb': round(d['bytes'] / 1e9, 3),
                     'duplicate_of': dup})
with open(OUT_F, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

trips = collections.OrderedDict()
for r in rows:
    t = trips.setdefault(r['trip_label'], {'trip_label': r['trip_label'], 'files_all': 0, 'duplicate_copies': 0,
                                           'files_unique': 0, 'hours_unique': 0.0, 'gb_unique': 0.0, 'video': collections.Counter(),
                                           'first_start': '', 'last_start': ''})
    t['files_all'] += 1
    if r['duplicate_of']:
        t['duplicate_copies'] += 1
        continue
    t['files_unique'] += 1
    t['hours_unique'] += r['duration_s'] / 3600
    t['gb_unique'] += r['size_gb']
    t['video'][f"{r['width']}x{r['height']}@{r['fps']}"] += 1
    if r['start']:
        t['first_start'] = min(t['first_start'] or r['start'], r['start'])
        t['last_start'] = max(t['last_start'], r['start'])
with open(OUT_T, 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['trip_label', 'files_all', 'duplicate_copies', 'files_unique', 'hours_unique', 'gb_unique', 'video', 'first_start', 'last_start'])
    for t in trips.values():
        w.writerow([t['trip_label'], t['files_all'], t['duplicate_copies'], t['files_unique'], round(t['hours_unique'], 2),
                    round(t['gb_unique'], 1), '; '.join(f'{k} ({v})' for k, v in t['video'].most_common()), t['first_start'], t['last_start']])
for lab, path in folders.values():
    if lab['status'] == 'excluded':
        n = len(glob.glob(os.path.join(path, '**', '*.[mM][pP]4'), recursive=True)) if path else 'folder not found'
        print('excluded', lab['trip_label'], n, 'MP4 files')
tot = [t for t in trips.values()]
print(f"unique drive files {sum(t['files_unique'] for t in tot)}, {sum(t['hours_unique'] for t in tot):.1f} h, "
      f"{sum(t['gb_unique'] for t in tot):.1f} GB; duplicate copies {sum(t['duplicate_copies'] for t in tot)}")
