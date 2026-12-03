"""Run from the project root:  python tests/test_gps_parser.py
Checks the OCR + parser on the real dashcam frame and on typical OCR misreadings."""
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from services.gps_parser import parse_overlay_text, read_overlay  # noqa: E402

r, raw = read_overlay(cv2.imread(str(ROOT / "tests" / "frame_sample.png")))
print("OCR :", raw)
print("GPS :", r.dict() if r else None)
assert r and abs(r.latitude + 15.305353) < 1e-6 and abs(r.longitude - 28.321301) < 1e-6
assert r.timestamp == "2026-02-09T13:14:16" and r.speed_kmh == 52

cases = {
    "|| 17 KM/H 813.638757-E32.649512 VIOFO": (-13.638757, 32.649512, None),
    "513. 63090 Nema 16/06/2026 10:38:31 || 7 KM/H 813. 703766 £32+604944 VIOFO": (-13.703766, 32.604944, "2026-06-16T10:38:31"),
    "49 KM/H S15.39546 E28.34733 29/03/2024 08:35:17": (-15.39546, 28.34733, "2024-03-29T08:35:17"),
    "49 KM/H 5I5.39546 F28,34733 29/O3/2024 O8:35:17": (-15.39546, 28.34733, "2024-03-29T08:35:17"),
    "52 KMH $15: 305353 E28:32130T x 09/02/2026 13:14:16": (-15.305353, 28.321301, "2026-02-09T13:14:16"),
}
for text, (la, lo, ts) in cases.items():
    p = parse_overlay_text(text)
    assert p and abs(p.latitude - la) < 1e-6 and abs(p.longitude - lo) < 1e-6 and p.timestamp == ts, (text, p)
assert parse_overlay_text("no gps here") is None
print("All GPS parser tests passed.")
