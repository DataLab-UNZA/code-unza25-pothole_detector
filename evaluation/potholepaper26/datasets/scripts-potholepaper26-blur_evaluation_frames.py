"""Anonymise evaluation frames with EgoBlur Gen1 (faces and number plates) before any upload (session 03, December 5, 2026).
Run from the repository root:
  python3 datasets/scripts-potholepaper26-blur_evaluation_frames.py <set> [max_seconds]   set = frames | g2
  (max_seconds 0 = no limit)
Inputs:  datasets/evalset/frames/*.jpg (test + tune), datasets/evalset/g2/frames/<stretch>/*.jpg
Outputs: datasets/evalset/blurred/<same relative path> and a log of every blurred box
         (datasets/evalset/db-potholepaper26-evalset-blur_log.csv: set, path, kind, score, x1, y1, x2, y2).
Models: models/egoblur/ego_blur_face_gen1.jit and ego_blur_lp_gen1.jit (Meta EgoBlur, Apache 2.0, downloaded
December 5, 2026 from https://www.projectaria.com/tools/egoblur/). Inference follows EgoBlur's gen1 demo
(BGR CHW uint8 tensor in, boxes/labels/scores out, NMS 0.3), with thresholds lowered from the demo's 0.9 to 0.5 for
recall (privacy first), detection on a copy resized to a 1280 px long side, and boxes enlarged 1.15x before an elliptical blur. Frames are resumable (skips existing outputs)."""
import csv, glob, os, sys, time
import cv2, numpy as np, torch, torchvision

torch.set_num_threads(os.cpu_count() or 1)
SETS = {'frames': 'datasets/evalset/frames/*.jpg', 'g2': 'datasets/evalset/g2/frames/*/*.jpg'}
OUT = 'datasets/evalset/blurred'
LOG = 'datasets/evalset/db-potholepaper26-evalset-blur_log.csv'
THR = {'face': 0.5, 'plate': 0.5}
NMS, SCALE = 0.3, 1.15
DET_LONG = int(os.environ.get('DET_LONG', '1280'))   # detection runs on a copy resized to this long side (about 4x faster on CPU); boxes are mapped back to full size
MODELS = {'face': 'models/egoblur/ego_blur_face_gen1.jit', 'plate': 'models/egoblur/ego_blur_lp_gen1.jit'}


def detect(model, img, thr):
    f = min(1.0, DET_LONG / max(img.shape[:2]))
    small = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else img
    with torch.no_grad():
        boxes, _, scores, _ = model(torch.from_numpy(np.transpose(small, (2, 0, 1)).copy()))
    boxes = boxes / f
    keep = torchvision.ops.nms(boxes, scores, NMS)
    boxes, scores = boxes[keep].numpy(), scores[keep].numpy()
    return [(b, s) for b, s in zip(boxes, scores) if s > thr]


def blur(img, boxes):
    h, w = img.shape[:2]
    fg, mask = img.copy(), np.zeros((h, w), np.uint8)
    for b in boxes:
        x1, y1, x2, y2 = b
        cx, cy, bw, bh = (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) * SCALE, (y2 - y1) * SCALE
        x1, y1, x2, y2 = int(max(cx - bw / 2, 0)), int(max(cy - bh / 2, 0)), int(min(cx + bw / 2, w)), int(min(cy + bh / 2, h))
        if x2 <= x1 or y2 <= y1:
            continue
        fg[y1:y2, x1:x2] = cv2.blur(fg[y1:y2, x1:x2], (max(1, h // 2), max(1, w // 2)))
        cv2.ellipse(mask, ((x1 + x2) // 2, (y1 + y2) // 2), ((x2 - x1) // 2, (y2 - y1) // 2), 0, 0, 360, 255, -1)
    m3 = cv2.merge([mask] * 3) > 0
    return np.where(m3, fg, img)


def main(which, max_s):
    t0 = time.time()
    models = {k: torch.jit.load(p, map_location='cpu').eval() for k, p in MODELS.items()}
    new = not os.path.exists(LOG)
    logf = open(LOG, 'a', newline='')
    log = csv.writer(logf)
    if new:
        log.writerow(['set', 'path', 'kind', 'score', 'x1', 'y1', 'x2', 'y2'])
    n = 0
    only = set(open(os.environ['ONLY']).read().split()) if os.environ.get('ONLY') else None  # optional list of frame ids (session 06)
    for p in sorted(glob.glob(SETS[which])):
        if only is not None and os.path.splitext(os.path.basename(p))[0] not in only:
            continue
        rel = os.path.relpath(p, 'datasets/evalset')
        out = os.path.join(OUT, rel)
        if os.path.exists(out):
            continue
        if max_s and time.time() - t0 > max_s:
            break
        img = cv2.imread(p)
        found = []
        for k, m in models.items():
            for b, s in detect(m, img, THR[k]):
                found.append(b)
                log.writerow([which, rel, k, f'{s:.3f}'] + [f'{v:.1f}' for v in b])
        os.makedirs(os.path.dirname(out), exist_ok=True)
        cv2.imwrite(out + '.tmp.jpg', blur(img, found) if found else img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        os.replace(out + '.tmp.jpg', out)
        logf.flush()
        n += 1
        if n % 25 == 0:
            print(f'{which}: {n} blurred, {time.time() - t0:.0f} s', flush=True)
    left = sum(not os.path.exists(os.path.join(OUT, os.path.relpath(p, 'datasets/evalset'))) for p in glob.glob(SETS[which]))
    print(f'{which}: blurred {n} in {time.time() - t0:.0f} s, {left} left')


if __name__ == '__main__':
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 160)
