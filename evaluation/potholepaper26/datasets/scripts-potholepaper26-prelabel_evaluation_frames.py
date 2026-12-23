"""OCR, region assignment and detector pre-labelling for the evaluation set (session 02, December 4, 2026).
Resumable: appends one row per frame to datasets/evalset/db-potholepaper26-evalset-prelabels.csv and skips
frames already there. Run from the repository root:  python3 datasets/scripts-potholepaper26-prelabel_evaluation_frames.py [max_seconds]
Uses the app's own code (submodule code/pothole_detector, d03852b): gps_parser.read_overlay and PotholeDetector (ONNX)."""
import csv, json, os, sys, time
import cv2
sys.path.insert(0, 'code/pothole_detector/backend')
from services.gps_parser import read_overlay            # noqa: E402
from services.pothole_detector import PotholeDetector   # noqa: E402

FR = 'datasets/evalset/frames'
PLAN = 'datasets/evalset/db-potholepaper26-evalset-sample_plan.csv'
OUT = 'datasets/evalset/db-potholepaper26-evalset-prelabels.csv'
COLS = ['frame_id', 'source', 'unit', 'clip', 't_s', 'width', 'height', 'brightness', 'ocr_lat', 'ocr_lon', 'ocr_time',
        'ocr_speed', 'ocr_text', 'region_ocr', 'region_title', 'n_det', 'max_conf', 'boxes_json']


TEST_PLACES = {'lusaka': 'test_lusaka', 'chipata': 'test_eastern', 'katete': 'test_eastern', 'sinda': 'test_eastern',
               'mpika': 'test_muchinga', 'chinsali': 'test_muchinga', 'kasama': 'test_muchinga', 'serenje': 'test_muchinga'}


def region_from_title(unit):
    """For YouTube frames without a readable overlay (2020-2022 uploads have none): place named in the title."""
    place = unit.split(':', 1)[1] if ':' in unit else ''
    return TEST_PLACES.get(place, 'tune') if place and place != 'unknown' else ''


def region(lat, lon):
    """Geographic test/tune rule (protocol section 2, as revised December 4, 2026: all of Lusaka is test).
    Returns test_eastern | test_muchinga | test_lusaka | tune | ''."""
    if lat is None or lon is None:
        return ''
    if lon >= 31.5 and lat <= -13.0:
        return 'test_eastern'
    if lat >= -13.4 and lon >= 29.8:
        return 'test_muchinga'
    if -15.55 <= lat <= -15.25 and 28.1 <= lon <= 28.55:
        return 'test_lusaka'
    return 'tune'


def main(max_s):
    t0 = time.time()
    done = set()
    if os.path.exists(OUT):
        done = {r['frame_id'] for r in csv.DictReader(open(OUT))}
    else:
        with open(OUT, 'w', newline='') as f:
            csv.writer(f).writerow(COLS)
    det = PotholeDetector('models/pothole.onnx', conf=0.10)
    plan = list(csv.DictReader(open(PLAN)))
    n = 0
    for p in plan:
        fid = p['frame_id']
        path = f'{FR}/{fid}.jpg'
        if fid in done or not os.path.exists(path):
            continue
        if time.time() - t0 > max_s:
            break
        img = cv2.imread(path)
        if img is None:
            continue
        h, w = img.shape[:2]
        bright = round(float(cv2.cvtColor(img[: int(h * 0.6)], cv2.COLOR_BGR2GRAY).mean()), 1)
        try:
            g, txt = read_overlay(img)
        except Exception as e:  # keep batch alive
            g, txt = None, f'ERR {e}'
        lat = g.latitude if g else None
        lon = g.longitude if g else None
        ds, _ = det.detect(img)
        boxes = [{'xyxy': [round(float(v), 1) for v in d['bbox']], 'conf': round(float(d['confidence']), 3)} for d in ds]
        row = [fid, p['source'], p['unit'], p['clip'], p['t_s'], w, h, bright, lat, lon, g.timestamp if g else '',
               g.speed_kmh if g else '', (txt or '').replace('\n', ' ')[:160], region(lat, lon),
               region_from_title(p['unit']) if p['source'] == 'youtube' else '', len(boxes),
               max([b['conf'] for b in boxes], default=''), json.dumps(boxes)]
        with open(OUT, 'a', newline='') as f:
            csv.writer(f).writerow(row)
        n += 1
    print('processed', n, 'in', round(time.time() - t0), 's')


if __name__ == '__main__':
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 1e9)
