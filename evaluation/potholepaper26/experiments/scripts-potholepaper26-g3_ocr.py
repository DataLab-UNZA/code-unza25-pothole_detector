"""G3: read each overlay strip with raw Tesseract (one pass, the pipeline's first attempt: threshold 140, psm 6) and with
the full pipeline reader (gps_parser.read_overlay: four thresholds, then left/right halves, error-correcting parser).
Usage: python3 scripts-potholepaper26-g3_ocr.py <strip dir> <out.jsonl> [shard k/n]"""
import json, os, sys
import cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'code', 'pothole_detector', 'backend', 'services'))
import gps_parser as gp
d, out = sys.argv[1], sys.argv[2]
k, n = (map(int, sys.argv[3].split('/')) if len(sys.argv) > 3 else (0, 1))
files = sorted(f for f in os.listdir(d) if f.endswith('.png'))[k::n]
with open(out, 'w') as fo:
    for f in files:
        g = cv2.imread(os.path.join(d, f), cv2.IMREAD_GRAYSCALE)
        raw = gp._ocr(gp._prep(g, 140), 6).strip()
        r, txt = gp.read_overlay(cv2.cvtColor(g, cv2.COLOR_GRAY2BGR), strip_frac=1.0)
        fo.write(json.dumps({'id': f[:-4], 'raw': raw, 'parsed': r.dict() if r else None}) + '\n')
