"""Extract sampled frames (resumable). Usage: python3 ... youtube|raw [workers]
YouTube: one stream URL per video (<=1080p), ffmpeg input seek. Raw: ffmpeg input seek on the original MP4 (read-only).
Frames: datasets/evalset/frames/<frame_id>.jpg ; log: datasets/evalset/db-potholepaper26-evalset-extract_log.csv"""
import csv, os, subprocess, sys, collections, time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.expanduser('~/mnt'); OUT = 'datasets/evalset/frames'; os.makedirs(OUT, exist_ok=True)
LOG = 'datasets/evalset/db-potholepaper26-evalset-extract_log.csv'
YTDLP = os.path.expanduser('~/.local/bin/yt-dlp')
mode = sys.argv[1]; workers = int(sys.argv[2]) if len(sys.argv) > 2 else 4
plan = [r for r in csv.DictReader(open('datasets/evalset/db-potholepaper26-evalset-sample_plan.csv')) if r['source'] == ('youtube' if mode == 'youtube' else 'raw')]
def log(fid, status, note=''):
    with open(LOG, 'a', newline='') as f: csv.writer(f).writerow([fid, status, note, time.strftime('%H:%M:%S')])
def grab(src, t, out):
    tmp = out + '.part.jpg'
    r = subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', str(t), '-i', src, '-frames:v', '1', '-q:v', '3', '-y', tmp],
                       capture_output=True, text=True, timeout=120)
    ok = os.path.exists(tmp) and os.path.getsize(tmp) > 10000
    if ok: os.replace(tmp, out)
    return ok, r.stderr[-200:]
def do_group(items):
    todo = [r for r in items if not os.path.exists(f"{OUT}/{r['frame_id']}.jpg")]
    if not todo: return
    if mode == 'youtube':
        try:
            u = subprocess.run([YTDLP, '--no-warnings', '-g', '-f', 'bv*[height<=1080][vcodec^=avc1]/bv*[height<=1080]', todo[0]['src']],
                               capture_output=True, text=True, timeout=90).stdout.strip().splitlines()
            src = u[0] if u else None
        except Exception as e: src = None
        if not src:
            for r in todo: log(r['frame_id'], 'fail', 'no stream url')
            return
    else:
        src = os.path.join(ROOT, 'vlogs', todo[0]['src'].lstrip('./'))
    for r in todo:
        try: ok, err = grab(src, r['t_s'], f"{OUT}/{r['frame_id']}.jpg")
        except Exception as e: ok, err = False, str(e)
        log(r['frame_id'], 'ok' if ok else 'fail', '' if ok else err.replace('\n', ' '))
groups = collections.defaultdict(list)
for r in plan: groups[r['src']].append(r)
with ThreadPoolExecutor(workers) as ex: list(ex.map(do_group, groups.values()))
print('done', mode)
