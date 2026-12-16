"""Figure: precision-recall curves of the five detectors on the adjudicated test frames, full frame (solid) and
three overlapping tiles (dashed), with the live app's operating point (confidence 0.4) marked.

Matching is that of scripts-potholepaper26-evaluate_detectors.py (IoU 0.5, greedy by score; ignore regions treated as
COCO crowd: a detection lying at least half inside one is dropped). Run from the paper repository root:
  python3 experiments/scripts-potholepaper26-fig_pr_curves.py
Output: figures/fig-potholepaper26-pr_curves.pdf and experiments/results/fig-potholepaper26-pr_curves.csv
"""
import csv, importlib.util, json, os
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), os.path.join(HERE, name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ev = load('scripts-potholepaper26-evaluate_detectors')
st = load('scripts-potholepaper26-fig_style')
import matplotlib.pyplot as plt  # noqa: E402  (after the style module selects the backend)

GT = 'experiments/results/gt-potholepaper26-test-final.json'
DETS = 'experiments/results/dets-potholepaper26-{}.json'
OUT_PDF = 'figures/fig-potholepaper26-pr_curves.pdf'
OUT_CSV = 'experiments/results/fig-potholepaper26-pr_curves.csv'
CONF = 0.4


def curve(scored, npos):
    s = sorted(scored, key=lambda x: -x[0])
    tp = np.cumsum([t for _, t in s])
    n = np.arange(1, len(s) + 1)
    rec, prec = tp / npos, tp / n
    env = np.maximum.accumulate(prec[::-1])[::-1]  # interpolated precision, as in COCO-style AP
    return np.array([x for x, _ in s]), rec, prec, env


def main():
    st.setup()
    gtj = json.load(open(GT))
    fid2id = {im['frame_id']: im['id'] for im in gtj['images']}
    gt_by_img = defaultdict(list)
    for a in gtj['annotations']:
        gt_by_img[a['image_id']].append(a)
    ids = [im['id'] for im in gtj['images']]
    fig, ax = plt.subplots(figsize=(st.TEXT_WIDTH_IN * 0.72, 3.2))
    rows = []
    for key, label, colour, marker in st.DETECTORS:
        for suffix, ls in (('', '-'), ('-tiles3x1', '--')):
            dj = json.load(open(DETS.format(key + suffix)))
            by = defaultdict(list)
            for d in dj['detections']:
                if d['frame_id'] in fid2id:
                    by[fid2id[d['frame_id']]].append(d)
            scored, npos = ev.match(gt_by_img, by, ids)
            sc, rec, prec, env = curve(scored, npos)
            if len(rec) and rec[-1] > 0:
                ax.plot(rec, env, ls=ls, color=colour, lw=1.1 if ls == '-' else 1.0, drawstyle='steps-post')
            p, r, _ = ev.pr_at(scored, npos, CONF)
            if r > 0:
                ax.plot([r], [p], marker=marker, ms=5, mfc=colour if ls == '-' else 'white', mec=colour, mew=1.1,
                        ls='none', zorder=5)
            rows.append({'model': key + suffix, 'detections_scored': len(scored), 'potholes': npos,
                         'max_recall': round(float(rec[-1]) if len(rec) else 0.0, 4),
                         'P_at_0.4': round(p, 4), 'R_at_0.4': round(r, 4)})
    # Legend: one entry per detector (colour, marker) plus the two line styles.
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=c, marker=m, ms=4.5, lw=1.1, label=l) for _, l, c, m in st.DETECTORS]
    handles += [Line2D([], [], color=st.TEXT, lw=1.1, ls='-', label='Full frame (filled marker at 0.4)'),
                Line2D([], [], color=st.TEXT, lw=1.0, ls='--', label='Three tiles (open marker at 0.4)')]
    ax.legend(handles=handles, loc='upper right', handlelength=2.4)
    ax.set_xlabel('Recall')
    ax.set_ylabel('Precision (interpolated, log scale)')
    ax.set_xlim(0, 0.6)
    ax.set_yscale('log')
    ax.set_ylim(2e-3, 1.05)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:g}'))
    os.makedirs('figures', exist_ok=True)
    fig.savefig(OUT_PDF)
    with open(OUT_CSV, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == '__main__':
    main()
