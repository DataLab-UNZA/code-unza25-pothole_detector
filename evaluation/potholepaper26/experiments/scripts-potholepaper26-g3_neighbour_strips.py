"""G3 filters: extract the overlay strips of the keyframes around each raw G3 frame (session 23, December 13, 2026).

The spatio-temporal filters of the pipeline (video_processor.py) judge a position against neighbouring keyframes of
the same clip (outlier filter: 5 on either side; digit-flip filter: 20 on either side; interpolation: good fixes at
most 10 s apart). To apply them to a G3 frame, this script extracts the bottom 5.5% strip of the frames at t +/- k s
(k = 1..20, the pipeline's one-keyframe-per-second spacing at 30 fps), clipped to the clip's duration.
Footage is read only. Resumable: frames whose strips already exist are skipped. Stops after --budget seconds.
Decoding 41 s of footage per frame takes about 25 s on the laptop, so the filters are evaluated on a stratified random
subsample of 100 raw G3 frames (seed 20261213; 67 day, 33 night, the 2:1 ratio of the raw G3 crops).
Run from the repo root:  python3 experiments/scripts-potholepaper26-g3_neighbour_strips.py <vlogs root> <out dir> [budget s]
"""
import csv, os, subprocess, sys, time

VLOGS, OUT = sys.argv[1], sys.argv[2]
BUDGET = float(sys.argv[3]) if len(sys.argv) > 3 else 150
K = 20
G3 = 'datasets/evalset/g3/db-potholepaper26-evalset-g3-overlay_crops.csv'
PLAN = 'datasets/evalset/db-potholepaper26-evalset-sample_plan.csv'
plan = {r['frame_id']: r for r in csv.DictReader(open(PLAN))}
import random
raw = [r for r in csv.DictReader(open(G3)) if r['source'] == 'raw']
rnd = random.Random(20261213)
rows = sorted(rnd.sample([r for r in raw if r['light'] == 'day'], 67) + rnd.sample([r for r in raw if r['light'] == 'night'], 33),
              key=lambda r: r['crop_id'])
t0 = time.time()
done = 0
for r in rows:
    d = f"{OUT}/{r['crop_id']}"
    if os.path.exists(f'{d}/done'):
        done += 1
        continue
    if time.time() - t0 > BUDGET:
        break
    p = plan[r['frame_id']]
    src = os.path.join(VLOGS, p['src'])
    if not os.path.exists(src):  # footage not on the laptop (e.g. moved to the external drive): skipped and listed
        print('missing footage', r['crop_id'], p['src'])
        continue
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src],
                               capture_output=True, text=True).stdout.strip())
    t = float(p['t_s'])
    start = max(0.0, t - K)
    end = min(dur - 0.05, t + K)
    os.makedirs(d, exist_ok=True)
    # fps=1 anchored at 'start' gives frames at start, start+1, ...; t itself is the G3 frame (read from the evaluation frame)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{start:.3f}', '-i', src, '-t', f'{end - start + 0.5:.3f}',
                    '-vf', "fps=1:start_time=0:round=near,crop=iw:ih-trunc(ih*0.945):0:trunc(ih*0.945),format=gray",
                    f'{d}/n%03d.png'], check=True)
    with open(f'{d}/meta.csv', 'w') as f:
        f.write(f"crop_id,frame_id,t_s,start_s,dur_s\n{r['crop_id']},{r['frame_id']},{t},{start},{dur}\n")
    open(f'{d}/done', 'w').close()
    done += 1
print(f'{done}/{len(rows)} done in {time.time() - t0:.0f} s')
