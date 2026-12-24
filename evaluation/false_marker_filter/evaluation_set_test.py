"""Tests the false marker filter on the Zambian Dashcam Pothole Evaluation Set (1,124 test frames, 201 labelled potholes).

  python3 crop_evaluation_boxes.py boxes/          (from the paper repository: close-ups made as the app makes them)
  python3 evaluation_set_test.py --boxes boxes/ --numbers numbers/

The eight runs filmed on the same trips as the test frames are left out of the training photos. Settings are those of
false_marker_filter.py and were not chosen on the test frames. Detections are matched to labels as in evaluate_detectors.py."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import false_marker_filter as f

LEFT_OUT = ['chipata-20260616-v2', 'chipata-20260617', 'chinsali_chitambo-20260214', 'mkushi_chinsali-20260210',
            'chitambo_lusaka-20260214', 'lusaka_mkushi-20260209', 'mufulira_lusaka-20260121', 'lusaka_chilanga-20260804']


def overlap(a, b):
    """Overlap over union, and the share of a inside b."""
    i = max(0, min(a.x2, b.x2) - max(a.x1, b.x1)) * max(0, min(a.y2, b.y2) - max(a.y1, b.y1))
    s = (a.x2 - a.x1) * (a.y2 - a.y1)
    return i / (s + (b.x2 - b.x1) * (b.y2 - b.y1) - i), i / s


def outcomes(e):
    e['outcome'] = np.where((e.kind == 'labelled') & (e.iscrowd == 0), 'labelled pothole', '')
    for frame, x in e[e.kind == 'detected'].groupby('frame'):
        g, used = e[(e.kind == 'labelled') & (e.frame == frame)], set()
        for a in x.sort_values('score', ascending=False).itertuples():
            m = [(overlap(a, b)[0], b.Index) for b in g[g.iscrowd == 0].itertuples() if b.Index not in used]
            best = max([v for v in m if v[0] >= .5], default=None)
            if best:
                used.add(best[1])
                e.loc[a.Index, 'outcome'] = 'correct detection'
            elif any(overlap(a, b)[1] >= .5 for b in g[g.iscrowd == 1].itertuples()):
                e.loc[a.Index, 'outcome'] = 'in an area to ignore'
            else:
                e.loc[a.Index, 'outcome'] = 'false detection'
    return e


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--boxes', required=True)
    ap.add_argument('--numbers', required=True)
    a = ap.parse_args()
    d, x, real, false, _, _ = f.checked(a.numbers)
    use = (real | false) & ~d.trip.isin(LEFT_OUT).values
    c, cut, m = f.fit(x[use], real[use].astype(int), d.trip[use].values)
    print(f'{use.sum()} training photos (real {real[use].sum()}, false {false[use].sum()}), {d.trip[use].nunique()} trips; strength {c}, cut-off {cut:.4f}')
    e, im, xs = outcomes(pd.read_csv(Path(a.boxes) / 'key.csv')), f.image_model(), []
    for r in e.itertuples():
        row = argparse.Namespace(box_left=r.x1, box_top=r.y1, box_right=r.x2, box_bottom=r.y2)
        xs.append(f.read(im, list(f.views(row, Path(a.boxes) / 'crops' / f'{r.photo}.jpg', r.width))))
    e['hide'] = m.predict_proba(np.concatenate(xs))[:, 1] < cut
    youtube = e.unit.str.contains("lusaka_driving")
    for name, k in (('all frames', youtube | True), ('frames from the eight runs', ~youtube), ('YouTube frames, Lusaka', youtube)):
        print(name + ': ' + '; '.join(f'{o} {int(e.hide[k & (e.outcome == o)].sum())} of {int((k & (e.outcome == o)).sum())} hidden'
                                      for o in ('false detection', 'correct detection', 'labelled pothole')))
