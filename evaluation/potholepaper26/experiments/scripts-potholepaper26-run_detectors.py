"""Run pothole detectors over the blurred test frames and write COCO-format detections (session 04, December 6, 2026).
Run from the paper repository root with the system Python (needs only numpy, opencv and onnxruntime, as the live app):
  python3 experiments/scripts-potholepaper26-run_detectors.py [--models samdutse,keremberke,rdd2022]
      [--threads 1] [--limit N] [--bench N] [--tiles 3x1 [--tile-top 0.45] [--tile-overlap 0.2]]
Every test frame in the split that has a blurred image is run (labels are not needed), so detections can be produced
before labelling ends. Detections are keyed by frame_id; the evaluation script maps them onto whichever ground truth
it scores. Re-running resumes: frames already in a model's detection file are skipped (results/*.partial.jsonl). Images are read from datasets/evalset/blurred/frames (the EgoBlur-anonymised frames, as released).

Inference mirrors the live app (code/pothole_detector/backend/services/pothole_detector.py): letterbox to 640 with grey
114 padding, RGB / 255, ONNX Runtime on CPU, arg-max class, keep the pothole class only (RDD2022: class 3 'pothole',
i.e. D40), cv2 NMS at IoU 0.7. For mAP the confidence floor is 0.001 with at most 100 boxes per frame; precision and
recall at the app's operating threshold (0.4) are computed by the evaluation script.
--tiles CxR (session 11, December 8, 2026; decision D44): higher-resolution inference without re-exporting the static
640 ONNX files. The road part of the frame (from --tile-top of the height down to the bottom) is cut into C columns
and R rows of overlapping tiles (--tile-overlap of a tile's width and height); each tile is run as above (letterboxed
to 640), so a 2560 x 1440 frame is seen at about 0.65 of full resolution with 3x1 tiles instead of 0.25. The tile
boxes (up to 300 per tile) are kept raw in the .partial.jsonl file and, when the JSON is written, pooled with the
model's full-frame detections (taken from dets-potholepaper26-<model>.json when it covers the frame, otherwise run
here) and merged greedily by score: a box is dropped when it overlaps a kept box with IoU >= --merge-iou (0.5);
--merge-ios X also drops a box lying at least X inside a kept box or containing one (off by default: in session 11
it removed correct full-frame boxes). At most 100 boxes per frame. Output tag: <model>-tiles<CxR>; --tiles-only
leaves out the full-frame boxes (tag <model>-tiles<CxR>only).
--bench N times N frames after 5 warm-up frames, one frame at a time (end to end: read JPEG, preprocess, forward,
decode), and appends to experiments/results/throughput-potholepaper26-<host>.csv. Run it on the T14 itself.

Models (ONNX, opset 12, 640x640, exported on December 6, 2026 with Ultralytics 8.4.228 from the Hugging Face weights;
git-ignored, in models/zeroshot/; sha256 in experiments/README-potholepaper26-experiments.md):
  samdutse   Samdutse/pothole-yolov8 (the live app's model: models/pothole.onnx)
  keremberke keremberke/yolov8s-pothole-segmentation (segmentation head; only the boxes are used)
  rdd2022    dronefreak/rdd2022-yolov8s (RDD2022, AGPL-3.0)
  any other value: a path to an Ultralytics ONNX export (e.g. the fine-tuned YOLO11 from the Kaggle notebook)
"""
import argparse, ast, csv, json, os, platform, socket, time

import cv2
import numpy as np
import onnxruntime as ort

MODELS = {'samdutse': 'models/pothole.onnx',
          'keremberke': 'models/zeroshot/keremberke_yolov8s-pothole-segmentation.onnx',
          'rdd2022': 'models/zeroshot/dronefreak_rdd2022-yolov8s.onnx'}
FRAMES = 'datasets/evalset/blurred/frames'
SPLIT = 'datasets/evalset/db-potholepaper26-evalset-split.csv'
OUT = 'experiments/results'


class Detector:
    def __init__(self, path, threads=1):
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        self.sess = ort.InferenceSession(path, so, providers=['CPUExecutionProvider'])
        meta = self.sess.get_modelmeta().custom_metadata_map
        self.names = {int(k): v for k, v in ast.literal_eval(meta.get('names', "{0: 'pothole'}")).items()}
        self.imgsz = int(ast.literal_eval(meta.get('imgsz', '[640]'))[0])
        self.nc = len(self.names)
        self.keep = [i for i, n in self.names.items() if 'pothole' in n.lower()]
        if not self.keep:
            raise SystemExit(f'no pothole class in {path}: {self.names}')
        self.inp = self.sess.get_inputs()[0].name

    def __call__(self, frame, conf=0.001, iou=0.7, max_det=100):
        h, w = frame.shape[:2]
        s = self.imgsz / max(h, w)
        nh, nw = round(h * s), round(w * s)
        img = np.full((self.imgsz, self.imgsz, 3), 114, np.uint8)
        top, left = (self.imgsz - nh) // 2, (self.imgsz - nw) // 2
        img[top:top + nh, left:left + nw] = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        blob = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        out = self.sess.run(None, {self.inp: blob})[0][0].T          # (8400, 4 + nc [+ 32 mask coefficients])
        scores = out[:, 4:4 + self.nc]
        cls, sc = scores.argmax(1), scores.max(1)
        k = (sc >= conf) & np.isin(cls, self.keep)
        box, sc = out[k, :4], sc[k]
        if not len(sc):
            return []
        xywh = np.stack([(box[:, 0] - box[:, 2] / 2 - left) / s, (box[:, 1] - box[:, 3] / 2 - top) / s,
                         box[:, 2] / s, box[:, 3] / s], 1)
        idx = np.array(cv2.dnn.NMSBoxes(xywh.tolist(), sc.tolist(), conf, iou)).flatten()
        idx = idx[np.argsort(-sc[idx])][:max_det]
        res = []
        for i in idx:
            x, y, bw, bh = xywh[i]
            x, y, bw, bh = float(x), float(y), float(bw), float(bh)
            x1, y1 = max(0.0, x), max(0.0, y)
            x2, y2 = min(float(w), x + bw), min(float(h), y + bh)
            res.append(([round(x1, 1), round(y1, 1), round(x2 - x1, 1), round(y2 - y1, 1)], round(float(sc[i]), 5)))
        return res


def merge(boxes, iou=0.5, ios=2.0, max_det=100):
    """Greedy merge of pooled [x, y, w, h], score boxes (full frame plus tiles)."""
    boxes = sorted(boxes, key=lambda b: -b[1])
    kept = []
    for b, sc in boxes:
        x1, y1, x2, y2 = b[0], b[1], b[0] + b[2], b[1] + b[3]
        a = max(b[2] * b[3], 1e-9)
        ok = True
        for k, _ in kept:
            kx1, ky1, kx2, ky2 = k[0], k[1], k[0] + k[2], k[1] + k[3]
            inter = max(0.0, min(x2, kx2) - max(x1, kx1)) * max(0.0, min(y2, ky2) - max(y1, ky1))
            ka = max(k[2] * k[3], 1e-9)
            if inter / (a + ka - inter) >= iou or inter / min(a, ka) >= ios:
                ok = False
                break
        if ok:
            kept.append((b, sc))
            if len(kept) == max_det:
                break
    return kept


def tile_boxes(det, frame, cols, rows, top, ov):
    """Detections from overlapping tiles over the lower part of the frame, in frame coordinates."""
    h, w = frame.shape[:2]
    y0 = int(round(top * h))
    tw = int(round(w / (cols - (cols - 1) * ov))) if cols > 1 else w
    th = int(round((h - y0) / (rows - (rows - 1) * ov))) if rows > 1 else h - y0
    xs = [round(i * (w - tw) / (cols - 1)) if cols > 1 else 0 for i in range(cols)]
    ys = [y0 + round(j * (h - y0 - th) / (rows - 1)) if rows > 1 else y0 for j in range(rows)]
    out = []
    for ty in ys:
        for tx in xs:
            for (x, y, bw, bh), sc in det(frame[ty:ty + th, tx:tx + tw], max_det=300):
                out.append(([round(x + tx, 1), round(y + ty, 1), bw, bh], sc))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', default='samdutse,keremberke,rdd2022')
    ap.add_argument('--threads', type=int, default=1, help='ONNX Runtime threads (the app uses 1)')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--bench', type=int, default=0)
    ap.add_argument('--tiles', default='', help='CxR, e.g. 3x1: tiled higher-resolution inference (D44)')
    ap.add_argument('--tile-top', type=float, default=0.45, help='tiles cover the frame from this fraction of its height')
    ap.add_argument('--tile-overlap', type=float, default=0.2)
    ap.add_argument('--merge-iou', type=float, default=0.5)
    ap.add_argument('--merge-ios', type=float, default=2.0, help='e.g. 0.8; above 1 is off')
    ap.add_argument('--tiles-only', action='store_true')
    args = ap.parse_args()
    test = sorted(r['frame_id'] for r in csv.DictReader(open(SPLIT)) if r['split'] == 'test')
    imgs = [{'frame_id': f, 'file_name': f'{f}.jpg'} for f in test if os.path.exists(f'{FRAMES}/{f}.jpg')]
    print(f'{len(imgs)} of {len(test)} test frames blurred')
    os.makedirs(OUT, exist_ok=True)
    host, bench = socket.gethostname(), []
    for name in args.models.split(','):
        path = MODELS.get(name, name)
        tag = name if name in MODELS else os.path.splitext(os.path.basename(name))[0]
        det = Detector(path, args.threads)
        full = {}
        if args.tiles:
            cols, rows = (int(v) for v in args.tiles.lower().split('x'))
            fp = f'{OUT}/dets-potholepaper26-{tag}.json'
            if os.path.exists(fp):
                for d in json.load(open(fp))['detections']:
                    full.setdefault(d['frame_id'], []).append((d['bbox'], d['score']))
                full_run = set(json.load(open(fp))['frames_run'])
            else:
                full_run = set()
            tag = f'{tag}-tiles{cols}x{rows}'
            raw_part = f'{OUT}/dets-potholepaper26-{tag}.partial.jsonl'
            if args.tiles_only:
                tag += 'only'
        if args.bench:
            times = []
            for i, im in enumerate(imgs[:args.bench + 5]):
                t = time.perf_counter()
                det(cv2.imread(f'{FRAMES}/{im["file_name"]}'), conf=0.4)
                if i >= 5:
                    times.append(time.perf_counter() - t)
            times.sort()
            med = times[len(times) // 2]
            bench.append([tag, det.imgsz, args.threads, len(times), round(med * 1000, 1), round(1 / med, 2),
                          round(1000 * sum(times) / len(times), 1), host, platform.machine(), os.cpu_count(),
                          ort.__version__, time.strftime('%Y-%m-%d')])
            print(f'{tag}: median {med * 1000:.0f} ms per frame ({1 / med:.2f} frames/s), {args.threads} thread(s)')
            continue
        part = raw_part if args.tiles else f'{OUT}/dets-potholepaper26-{tag}.partial.jsonl'
        done = set()
        if os.path.exists(part):
            done = {json.loads(l)['frame_id'] for l in open(part) if l.strip()}
        todo = [im for im in imgs if im['frame_id'] not in done][:args.limit or None]
        t0 = time.perf_counter()
        with open(part, 'a') as f:
            for im in todo:
                frame = cv2.imread(f'{FRAMES}/{im["file_name"]}')
                if args.tiles:
                    rec = {'frame_id': im['frame_id'],
                           'tiles': tile_boxes(det, frame, cols, rows, args.tile_top, args.tile_overlap)}
                    if im['frame_id'] not in full_run:
                        rec['full'] = det(frame)
                else:
                    rec = {'frame_id': im['frame_id'], 'dets': det(frame)}
                f.write(json.dumps(rec) + '\n')
                f.flush()
        allrec = {}
        for l in open(part):
            if l.strip():
                r = json.loads(l)
                if args.tiles:
                    fb = [] if args.tiles_only else r.get('full', full.get(r['frame_id'], []))
                    allrec[r['frame_id']] = merge([tuple(x) for x in fb] + [tuple(x) for x in r['tiles']],
                                                  args.merge_iou, args.merge_ios)
                else:
                    allrec[r['frame_id']] = r['dets']
        dets = [{'frame_id': fid, 'category_id': 1, 'bbox': b, 'score': s} for fid, ds in sorted(allrec.items())
                for b, s in ds]
        p = f'{OUT}/dets-potholepaper26-{tag}.json'
        json.dump({'model': tag, 'weights': path, 'frames_run': sorted(allrec), 'detections': dets}, open(p, 'w'))
        print(f'{tag}: {len(todo)} frames run in {time.perf_counter() - t0:.0f} s; {len(allrec)} of {len(imgs)} done,'
              f' {len(dets)} detections -> {p}')
    if bench:
        p = f'{OUT}/throughput-potholepaper26-{host}.csv'
        new = not os.path.exists(p)
        with open(p, 'a', newline='') as f:
            w = csv.writer(f)
            if new:
                w.writerow(['model', 'imgsz', 'threads', 'frames', 'median_ms', 'frames_per_s', 'mean_ms', 'host',
                            'arch', 'logical_cpus', 'onnxruntime', 'date'])
            w.writerows(bench)
        print('->', p)


if __name__ == '__main__':
    main()
