"""SMOKE TEST ONLY: builds a short synthetic clip from one real dashcam frame, with the GPS overlay
redrawn so the coordinates move along a road in Lusaka. It exercises keyframe extraction, OCR,
GPS parsing, detection, SQLite, GeoJSON and map.html. It is NOT evidence that potholes are detected.

  python tests/make_smoke_test_video.py tests/frame_sample.png /tmp/smoke.mp4
"""
import sys

import cv2

src, out = sys.argv[1], sys.argv[2]
base = cv2.imread(src)
base = cv2.resize(base, (1280, 720))
h, w = base.shape[:2]
fps, seconds = 30, 12
vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
lat0, lon0 = -15.405400, 28.322500   # moving roughly east along Great East Road
for i in range(fps * seconds):
    t = i / fps
    f = base.copy()
    f[h - 34:h, :] = (f[h - 34:h, :] * 0.35).astype("uint8")  # darken old overlay
    lat, lon = lat0 + 0.00002 * t, lon0 + 0.00012 * t
    txt_l = f"52 KM/H S{abs(lat):.6f} E{lon:.6f}"
    txt_r = f"09/02/2026 13:14:{16 + int(t):02d}"
    for txt, x in ((txt_l, 10), (txt_r, w - 300)):
        cv2.putText(f, txt, (x, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 2, cv2.LINE_AA)
    vw.write(f)
vw.release()
print("wrote", out)
