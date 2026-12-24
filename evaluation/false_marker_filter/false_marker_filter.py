"""False marker filter: learns from a person's photo checks to spot map markers whose close-up photo shows no road damage.

It works after detection. The detector, the published runs and the 15 m merging stay as they are; the result is a list of marker ids to hide
(backend/services/false_markers.json), because the server cannot run an image model.

  python3 false_marker_filter.py numbers --out numbers/            every shown marker's photo to numbers (about 20 min on 2 CPU cores; resumable)
  python3 false_marker_filter.py test --numbers numbers/           leave-one-trip-out test on the checked photos
  python3 false_marker_filter.py fit --numbers numbers/ --model filter_model.npz --scores scores.csv     trains on all answers, scores all
  python3 false_marker_filter.py score --numbers numbers/ --model filter_model.npz --scores scores.csv   scores with the filter as it is
  python3 false_marker_filter.py run ../../backend/data/jobs/<job>     a NEW run, before it is published (about 0.1 s a photo): scores its photos with
                                                                 the filter as it is, writes runs/<job>.csv and the lists that the app reads

Method: the drawn box and its label are removed from the photo; the whole close-up and the box with a quarter of its size around it are each read by
DINOv2 ViT-B/14 (Meta, Apache-2.0), used as published, not trained further; a logistic regression on those numbers gives the chance that
the marker is real. Real = road damage or a repaired patch; false = no damage or on a vehicle; unclear answers are not used for training.
A marker is hidden when its score is below that of the lowest 2% of real markers, measured inside the training trips on trips left out.
Needs torch, timm, pandas, opencv-python, and scikit-learn for test and fit. Settings and results: README.md in this folder."""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'docs' / 'data'
CHECKS = ROOT / 'evaluation' / 'photo_checks'
HERE = Path(__file__).resolve().parent
MODEL_FILE = HERE / 'filter_model.npz'
RUNS = HERE / 'runs'  # scores of the runs published after December 24, 2026, one file a run
MODEL = 'vit_base_patch14_dinov2.lvd142m'
STRENGTHS = (1e-5, 1e-4, 1e-3, 1e-2, .1, 1)
LOSE = .02  # share of real training markers allowed below the cut-off
REAL, FALSE = ('damage', 'patch'), ('no_damage', 'vehicle')


def views(row, path=None, frame_width=2560):
    """The two pictures the image model reads: whole close-up, and the box with a quarter of its size around it."""
    import cv2
    sys.path.insert(0, str(ROOT / 'backend'))
    from blur_plates import without_drawing
    im = cv2.imread(str(path or DATA / row.trip / 'crops' / f'{row.id}.jpg'))
    x1, y1, x2, y2 = int(row.box_left), int(row.box_top), int(row.box_right), int(row.box_bottom)
    px, py = max((x2 - x1) * .6, (220 - x2 + x1) / 2, 0), max((y2 - y1) * .6, (220 - y2 + y1) / 2, 0)
    X1, X2, Y1 = max(0, int(x1 - px)), min(frame_width, int(x2 + px)), max(0, int(y1 - py))
    z = im.shape[1] / (X2 - X1)
    im = without_drawing(im)
    left, top, right, bottom = (x1 - X1) * z, (y1 - Y1) * z, (x2 - X1) * z, (y2 - Y1) * z
    mx, my = (right - left) * .25, (bottom - top) * .25
    near = im[max(0, int(top - my)):int(bottom + my) + 1, max(0, int(left - mx)):int(right + mx) + 1]
    return square(im), square(near)


def square(im, size=224):
    import cv2
    h, w = im.shape[:2]
    s = size / max(h, w)
    t = cv2.resize(im, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    a = np.full((size, size, 3), 114, np.uint8)
    y, x = (size - t.shape[0]) // 2, (size - t.shape[1]) // 2
    a[y:y + t.shape[0], x:x + t.shape[1]] = t
    return ((a[:, :, ::-1] / 255 - np.array([.485, .456, .406])) / np.array([.229, .224, .225])).transpose(2, 0, 1).astype('f4')


def numbers(out, part=512, batch=16):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(DATA / 'detections.csv')
    judged = set(answers().id)
    by_photo = d.hidden_rule.fillna('').isin(['', 'no road damage (photo filter)', 'no road damage (photo checked)'])  # not hidden by another rule
    d = d[by_photo | d.id.isin(judged)].sort_values('id')
    m = image_model()
    for a in range(0, len(d), part):
        f = out / f'{a:05d}.npz'
        if f.exists():
            continue
        c = d.iloc[a:a + part]
        x = np.concatenate([read(m, [v for r in c.iloc[b:b + batch].itertuples() for v in views(r)]) for b in range(0, len(c), batch)])
        np.savez(str(f) + '.tmp.npz', id=np.array(list(c.id), dtype='U12'), x=x)
        os.rename(str(f) + '.tmp.npz', f)
        print(a + len(c), 'of', len(d), flush=True)


def run(job, folder=None):
    """A finished run that is not published yet: its photos as they will be published (number plates blurred) through the filter as it is.
    Markers that another rule already hides are not scored. Nothing is trained. Returns the file of scores."""
    import json
    job = Path(job).resolve()
    if not (job / 'plates.json').exists():
        sys.exit(f'{job.name}: number plates not checked yet. Run first (backend/): python blur_plates.py find data/jobs/{job.name}')
    sys.path.insert(0, str(ROOT / 'backend'))
    from services.surveys import hidden_rules
    d = [f['properties'] for f in json.loads((job / 'detections.geojson').read_text())['features']]
    other = {i for i, rules in hidden_rules(d).items() if set(rules) - {'checked', 'filter'}}
    todo = sorted((x for x in d if x['id'] not in other), key=lambda x: x['id'])
    photos = [next(f for f in (job / 'blurred' / f"{x['id']}.jpg", job / 'crops' / f"{x['id']}.jpg") if f.exists()) for x in todo]
    boxes = [pd.Series(dict(zip(('box_left', 'box_top', 'box_right', 'box_bottom'), x['bbox']))) for x in todo]
    out = Path(folder or RUNS) / f'{job.name}.csv'
    out.parent.mkdir(parents=True, exist_ok=True)
    m, x = image_model() if todo else None, []
    for a in range(0, len(todo), 16):
        x.append(read(m, [v for b, f in zip(boxes[a:a + 16], photos[a:a + 16]) for v in views(b, f)]))
        print(min(a + 16, len(todo)), 'of', len(todo), end='\r', flush=True)
    p = chance(np.concatenate(x), np.load(MODEL_FILE)) if todo else np.zeros(0)
    t = pd.DataFrame({'id': [x['id'] for x in todo], 'score': p.round(4), 'hide': (p < np.load(MODEL_FILE)['cut']).astype(int)})
    t.to_csv(out, index=False)
    print(f'{job.name}: {len(d)} markers, {len(other)} hidden by the other rules, {t.hide.sum()} of the other {len(t)} show no road damage '
          f'by the filter; {len(t) - t.hide.sum()} left. Scores: {out}')
    return out


def chance(x, m):
    """The chance that each marker is real, with a saved filter."""
    return 1 / (1 + np.exp(-(((x - m['mean']) / m['scale']) @ m['weights'] + m['bias'])))


def image_model():
    import timm
    return timm.create_model(MODEL, pretrained=True, num_classes=0, img_size=224, global_pool='').eval()


def read(m, pictures):
    """3,072 numbers a photo: the summary token and the mean of the patch tokens, for each of its two views."""
    import torch
    with torch.inference_mode(), torch.autocast('cpu', dtype=torch.bfloat16):
        y = m(torch.from_numpy(np.stack(pictures))).float()
    return torch.cat([y[:, 0], y[:, 1:].mean(1)], 1).numpy().reshape(len(pictures) // 2, -1)


def answers():
    """One row per judged marker: id, trip, answer, random (picked at random from the map, so it can estimate shares)."""
    a = pd.read_csv(CHECKS / 'shown_markers-20261224.csv')
    b = pd.read_csv(CHECKS / 'shown_markers_check_3-20261224.csv')
    b = b[b.repeat_of_check_2 == 0]
    if 'final_answer' not in b:
        b = b.assign(final_answer=b.answer)
    return pd.concat([a[['id', 'trip', 'final_answer']].assign(random=a.in_random_300 == 1),
                      b[['id', 'trip', 'final_answer']].assign(random=True)]).rename(columns={'final_answer': 'answer'}).reset_index(drop=True)


def load(folder):
    z = [np.load(f, allow_pickle=False) for f in sorted(Path(folder).glob('*.npz'))]
    return pd.Series(range(sum(len(p['id']) for p in z)), index=np.concatenate([p['id'] for p in z])), np.concatenate([p['x'] for p in z])


def pipeline(c):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), LogisticRegression(C=c, class_weight='balanced', max_iter=2000))


def fit(x, y, trips):
    """Chooses the strength by five-fold tests that keep trips together; returns it, the cut-off and the filter trained on everything."""
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    best = None
    for c in STRENGTHS:
        p = np.zeros(len(y))
        for a, b in GroupKFold(5).split(x, y, trips):
            p[b] = pipeline(c).fit(x[a], y[a]).predict_proba(x[b])[:, 1]
        u = roc_auc_score(y, p)
        if best is None or u > best[0] + 1e-4:
            best = (u, c, p)
    return best[1], float(np.quantile(best[2][y == 1], LOSE)), pipeline(best[1]).fit(x, y)


def checked(folder):
    at, x = load(folder)
    d = answers()
    d = d[d.id.isin(at.index)].reset_index(drop=True)
    return d, x[at[d.id].values], d.answer.isin(REAL).values, d.answer.isin(FALSE).values, at, x


def test(folder):
    from sklearn.metrics import roc_auc_score
    d, x, real, false, _, _ = checked(folder)
    use, score, hide = real | false, np.zeros(len(d)), np.zeros(len(d), bool)
    for t in d.trip.unique():
        out = (d.trip == t).values
        _, cut, m = fit(x[use & ~out], real[use & ~out].astype(int), d.trip[use & ~out].values)
        score[out] = m.predict_proba(x[out])[:, 1]
        hide[out] = score[out] < cut
    r = d.random.values
    print(f'{len(d)} photos, {d.trip.nunique()} trips; area under the curve on random photos {roc_auc_score(real[r & use], score[r & use]):.3f}')
    for a in ('damage', 'patch', 'no_damage', 'vehicle', 'unclear'):
        k = r & (d.answer == a).values
        print(f'{a}: {(hide & k).sum()} of {k.sum()} hidden')
    print(f'all: {(hide & r).sum()} of {r.sum()} hidden')


def train(folder, model, scores):
    d, x, real, false, at, every = checked(folder)
    use = real | false
    c, cut, m = fit(x[use], real[use].astype(int), d.trip[use].values)
    s, lr = m[0], m[1]
    np.savez(model, mean=s.mean_, scale=s.scale_, weights=lr.coef_[0], bias=lr.intercept_[0], cut=cut, strength=c)
    out = pd.DataFrame({'id': at.index, 'score': m.predict_proba(every)[:, 1].round(4)})
    out['hide'] = (m.predict_proba(every)[:, 1] < cut).astype(int)
    out.sort_values('id').to_csv(scores, index=False)
    print(f'trained on {use.sum()} photos (real {real.sum()}, false {false.sum()}); strength {c}, cut-off {cut:.4f}; {out.hide.sum()} of {len(out)} below it')


def score(folder, model, scores):
    at, x = load(folder)
    m = np.load(model)
    p = chance(x, m)
    out = pd.DataFrame({'id': at.index, 'score': p.round(4), 'hide': (p < m['cut']).astype(int)}).sort_values('id')
    out.to_csv(scores, index=False)
    print(f'{out.hide.sum()} of {len(out)} below the cut-off')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('step', choices=['numbers', 'test', 'fit', 'score', 'run'])
    ap.add_argument('job', nargs='?', help='run: the job folder')
    ap.add_argument('--try', dest='folder', help='run: write the scores to this folder and leave the lists of the app alone')
    ap.add_argument('--out', default='numbers')
    ap.add_argument('--numbers', default='numbers')
    ap.add_argument('--model', default='filter_model.npz')
    ap.add_argument('--scores', default='scores.csv')
    a = ap.parse_args()
    if a.step == 'run':
        if not a.job:
            ap.error('give the job folder')
        run(a.job, a.folder)
        if not a.folder:
            import write_hidden_lists
            write_hidden_lists.main()
        sys.exit()
    {'numbers': lambda: numbers(a.out), 'test': lambda: test(a.numbers), 'fit': lambda: train(a.numbers, a.model, a.scores),
     'score': lambda: score(a.numbers, a.model, a.scores)}[a.step]()
