"""Top up the fine-tuning pool towards ~600 frames (session 04, December 6, 2026). Seed 20261207 (new).
Same rules as scripts-potholepaper26-sample_evaluation_frames.py: random instants per trip weighted by clip duration,
>= 30 s apart within a clip (now also from every instant already in the plan), 5 s clear of clip ends. Only the six
raw trips that supplied tune frames are used, with quotas proportional to their tune yield and oversampled 1.5x,
because the split is geographic (OCR'd GPS) and some instants fall in test regions. Those are dropped later by
scripts-potholepaper26-assign_tune_topup.py; the test split is never changed.
Appends rows zpe01805 onwards (after the original 1,805 planned instants) to datasets/evalset/db-potholepaper26-evalset-sample_plan.csv (run once; refuses to
run twice). Then extract with: python3 datasets/scripts-potholepaper26-extract_evaluation_frames.py raw 2"""
import csv, random, sys

random.seed(20261207)
R = 'datasets/db-potholepaper26-footage_manifest-files.csv'
PLAN = 'datasets/evalset/db-potholepaper26-evalset-sample_plan.csv'
SPLIT = 'datasets/evalset/db-potholepaper26-evalset-split.csv'
NEED, OVERSAMPLE = 600, 1.5
TRIPS = ['chitambo_to_lusaka', 'lusaka_to_mkushi', 'mkushi_to_chinsali', 'mufulira_to_lusaka-1', 'mufulira_to_lusaka-2',
         'lusaka_to_livingstone']

plan = list(csv.DictReader(open(PLAN)))
FIRST = 1805   # the original plan holds zpe00000 to zpe01804
if len(plan) != FIRST:
    sys.exit(f'plan has {len(plan)} rows, not {FIRST}: top-up already appended?')
split = list(csv.DictReader(open(SPLIT)))
have_tune = sum(r['split'] == 'tune' for r in split)
yield_ = {k: sum(1 for r in split if r['split'] == 'tune' and k in r['unit']) for k in TRIPS}
want = round((NEED - have_tune) * OVERSAMPLE)
quota = {k: max(5, round(want * v / sum(yield_.values()))) for k, v in yield_.items()}
taken = {}
for r in plan:
    if r['source'] == 'raw':
        taken.setdefault(r['clip'], []).append(float(r['t_s']))

files = [f for f in csv.DictReader(open(R)) if f['duplicate_copy'] == 'False' and f['duration_s']]
rows = []
for key, n in quota.items():
    fs = [f for f in files if key in f['trip']]
    pick = random.choices(fs, weights=[float(f['duration_s']) for f in fs], k=n)
    per = {}
    for f in pick:
        per[f['path']] = per.get(f['path'], 0) + 1
    for f in fs:
        if f['path'] not in per:
            continue
        lo, hi, out = 5, float(f['duration_s']) - 5, []
        old = taken.get(f['file'], [])
        for _ in range(2000):
            if len(out) == per[f['path']] or hi <= lo:
                break
            t = random.uniform(lo, hi)
            if all(abs(t - u) >= 30 for u in out + old):
                out.append(t)
        for t in sorted(out):
            rows.append(['raw', f['trip'], f['path'], f['file'], round(t, 1)])

with open(PLAN, 'a', newline='') as f:
    w = csv.writer(f)
    for i, r in enumerate(rows, FIRST):
        w.writerow([f'zpe{i:05d}'] + r)
print(f'tune now {have_tune}; want {want} new instants; quotas {quota}; appended {len(rows)} rows '
      f'(zpe{FIRST:05d} to zpe{FIRST + len(rows) - 1:05d})')
