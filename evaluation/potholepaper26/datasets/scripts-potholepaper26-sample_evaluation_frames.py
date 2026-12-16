"""Draw the keyframe sample for the Zambian evaluation set (session 02, December 4, 2026). Seed 20261204.
Raw VIOFO: random instants per trip (weighted by clip duration), >=30 s apart within a clip, 5 s clear of clip ends.
YouTube: random videos per stratum, k instants per video, >=30 s apart, 30 s clear of ends.
Test/tune assignment is geographic and done later from OCR'd GPS (see protocol doc), not here."""
import csv, random, sys
random.seed(20261204)
R = 'datasets/db-potholepaper26-footage_manifest-files.csv'
Y = 'datasets/db-potholepaper26-footage_manifest-youtube.csv'
RAW_QUOTA = {  # trip keyword -> frames
 'exploring_chipata': 260, 'chinsali_to_chitambo': 130, 'chitambo_to_lusaka': 140, 'mkushi_to_chinsali': 110,
 'lubwa_mission': 40, 'mufulira_to_lusaka-1': 70, 'mufulira_to_lusaka-2': 20, 'lusaka_to_mkushi': 70,
 'lusaka_to_livingstone': 20, 'chilanga_undp': 10}
def spaced(n, lo, hi, gap=30, tries=2000):
    out = []
    for _ in range(tries):
        if len(out) == n or hi <= lo: break
        t = random.uniform(lo, hi)
        if all(abs(t - u) >= gap for u in out): out.append(t)
    return sorted(out)
rows = []
files = [f for f in csv.DictReader(open(R)) if f['duplicate_copy'] == 'False' and f['duration_s']]
for key, n in RAW_QUOTA.items():
    fs = [f for f in files if key in f['trip']]
    w = [float(f['duration_s']) for f in fs]
    pick = random.choices(fs, weights=w, k=n)
    per = {}
    for f in pick: per[f['path']] = per.get(f['path'], 0) + 1
    for f in fs:
        if f['path'] not in per: continue
        for t in spaced(per[f['path']], 5, float(f['duration_s']) - 5):
            rows.append(['raw', f['trip'], f['path'], f['file'], round(t, 1)])
yt = [v for v in csv.DictReader(open(Y)) if v['duration_s'] and float(v['duration_s']) > 120]
def ytpick(cond, nvid, k):
    vs = [v for v in yt if cond(v)]; random.shuffle(vs)
    for v in vs[:nvid]:
        for t in spaced(k, 30, float(v['duration_s']) - 30):
            rows.append(['youtube', v['stratum'] + ':' + (v['place'] or 'unknown'), v['url'], v['video_id'], round(t, 1)])
ytpick(lambda v: v['stratum'] == 'lusaka_driving', 340, 2)
ytpick(lambda v: v['stratum'] == 'zambia_other_driving' and v['place'] in ('chipata', 'katete', 'sinda'), 60, 2)
ytpick(lambda v: v['stratum'] == 'zambia_other_driving' and v['place'] not in ('chipata', 'katete', 'sinda'), 70, 2)
with open('datasets/evalset/db-potholepaper26-evalset-sample_plan.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['frame_id', 'source', 'unit', 'src', 'clip', 't_s'])
    for i, r in enumerate(rows): w.writerow([f'zpe{i:05d}'] + r)
print(len(rows), sum(r[0] == 'raw' for r in rows), sum(r[0] == 'youtube' for r in rows))
