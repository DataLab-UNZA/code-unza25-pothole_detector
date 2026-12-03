"""GPS overlay OCR + tolerant parsing for dashcam frames.

Handles both overlay layouts seen so far:
  * everything bottom-left:  "49 KM/H S15.39546 E28.34733 29/03/2024 08:35:17"
  * speed/coords bottom-left, date/time bottom-right:
        "52 KM/H S15.305353 E28.321301" ...  "09/02/2026 13:14:16"
OCR commonly confuses S/5/$, E/F, 0/O, 1/l/I/T and '.' with ':' or ',';
the regexes below absorb those errors.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Optional

import cv2
import numpy as np
import pytesseract

# Generous bounding box for Zambia (used to reject nonsense readings)
ZM_LAT = (-18.6, -8.0)
ZM_LON = (21.8, 33.8)

_D = r"[0-9OoQDlI|iTt]"          # characters OCR returns for digits
_CD = r"[0-9OoQDlI|iTt/]"        # coordinate digits: also '/' which Tesseract returns for '7'
_SEP = r"\s*(?:[.:,;·'\-+~%]{1,2}|\s)\s*"  # what OCR returns for the decimal point ('.', '..', ':', ' ')
LAT_RE = re.compile(rf"([SsNn5$§8])\s*({_CD}{{1,2}}){_SEP}({_CD}{{3,7}})")
LON_RE = re.compile(rf"([EeFfWw3£€B])\s*({_CD}{{1,3}}){_SEP}({_CD}{{3,7}})")
# Fallback when the hemisphere letters are lost: two decimal numbers in a row
PAIR_RE = re.compile(rf"({_CD}{{1,2}}){_SEP}({_CD}{{4,7}})\s+\S?\s*({_CD}{{2,3}}){_SEP}({_CD}{{4,7}})")
TS_RE = re.compile(rf"({_D}{{2}})\s*[/\\|1Il\-.]\s*({_D}{{2}})\s*[/\\|1Il\-.]\s*({_D}{{4}})\s+"
                   rf"({_D}{{2}})\s*[:.;,]\s*({_D}{{2}})\s*[:.;,]\s*({_D}{{2}})")
SPEED_RE = re.compile(rf"({_D}{{1,3}})\s*[KkX][MmNn]\s*[/\\|lI1]?\s*[HhN]")

_DIGIT_MAP = str.maketrans({"O": "0", "o": "0", "Q": "0", "D": "0",
                            "l": "1", "I": "1", "|": "1", "i": "1", "T": "1", "t": "1", "/": "7"})


def _fix_int(intpart: str, lo: float, hi: float) -> str:
    """Repair the whole-degree part when OCR swapped 3<->8 (e.g. 'E82.63' for 'E32.63')."""
    if lo <= abs(float(intpart)) <= hi:
        return intpart
    for a, b in (("8", "3"), ("3", "8"), ("0", "6"), ("6", "0")):
        cand = intpart.replace(a, b)
        if lo <= abs(float(cand)) <= hi:
            return cand
    return intpart


def _num(s: str) -> str:
    return s.translate(_DIGIT_MAP)


@dataclass
class GPSReading:
    latitude: float
    longitude: float
    timestamp: Optional[str]   # ISO-8601, e.g. 2026-02-09T13:14:16
    speed_kmh: Optional[int]
    raw_text: str

    def dict(self):
        return asdict(self)


def parse_overlay_text(text: str) -> Optional[GPSReading]:
    """Parse OCR text of the overlay. Returns None if no plausible coordinates."""
    t = " ".join(text.split())
    lat = lon = None
    # The overlay is often read twice (left and right copies) and the first copy may be garbled,
    # so try every latitude candidate with the nearest longitude after it, and keep the first
    # pair that falls inside Zambia.
    for m_lat in LAT_RE.finditer(t):
        m_lon = LON_RE.search(t, m_lat.end(), m_lat.end() + 25)
        if not m_lon:
            continue
        try:
            la = float(f"{_fix_int(_num(m_lat.group(2)), 8.0, 18.6)}.{_num(m_lat.group(3))}")
            lo = float(f"{_fix_int(_num(m_lon.group(2)), 21.8, 33.8)}.{_num(m_lon.group(3))}")
        except ValueError:
            continue
        la = la if m_lat.group(1) in "Nn" else -la   # S, 5, $, §, 8 -> south
        lo = -lo if m_lon.group(1) in "Ww" else lo
        if ZM_LAT[0] <= la <= ZM_LAT[1] and ZM_LON[0] <= lo <= ZM_LON[1]:
            lat, lon = la, lo
            break
    if lat is None:
        m = PAIR_RE.search(t)
        if m:  # assume S/E (Zambia) when letters were lost
            lat = -float(f"{_num(m.group(1))}.{_num(m.group(2))}")
            lon = float(f"{_num(m.group(3))}.{_num(m.group(4))}")
    if lat is None or not (ZM_LAT[0] <= lat <= ZM_LAT[1] and ZM_LON[0] <= lon <= ZM_LON[1]):
        return None

    ts = None
    m_ts = TS_RE.search(t)
    if m_ts:
        dd, mm, yyyy, HH, MM, SS = (_num(g) for g in m_ts.groups())
        if 1 <= int(dd) <= 31 and 1 <= int(mm) <= 12 and int(HH) < 24 and int(MM) < 60 and int(SS) < 60:
            ts = f"{yyyy}-{mm}-{dd}T{HH}:{MM}:{SS}"
    m_sp = SPEED_RE.search(t)
    speed = int(_num(m_sp.group(1))) if m_sp else None
    return GPSReading(lat, lon, ts, speed, t)


def _prep(gray: np.ndarray, thresh: int = 140) -> np.ndarray:
    """Upscale and binarise; overlay text is bright white on a darker dashboard."""
    big = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    if thresh:
        _, bw = cv2.threshold(big, thresh, 255, cv2.THRESH_BINARY)
    else:
        _, bw = cv2.threshold(big, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return 255 - bw  # dark text on light background for Tesseract


def _ocr(img: np.ndarray, psm: int) -> str:
    # Tesseract occasionally crashes on an odd frame (e.g. TesseractError -8, SIGFPE); treat that
    # frame as unreadable instead of stopping a long batch run.
    for _ in range(2):
        try:
            return pytesseract.image_to_string(img, config=f"--psm {psm}")
        except (pytesseract.TesseractError, RuntimeError):
            continue
    return ""


def read_overlay(frame_bgr: np.ndarray, strip_frac: float = 0.055) -> tuple[Optional[GPSReading], str]:
    """OCR the bottom strip of a frame and parse it. Returns (reading, raw_text)."""
    h, w = frame_bgr.shape[:2]
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    strip = gray[int(h * (1 - strip_frac)):h, :]
    attempts, best = [], None
    # Try a few binarisation thresholds on the full-width strip (covers both layouts),
    # then left/right halves separately. Stop at the first reading with a timestamp.
    for thresh in (140, 180, 110, 0):
        txt = _ocr(_prep(strip, thresh), 6).strip()
        attempts.append(txt)
        r = parse_overlay_text(txt)
        if r and r.timestamp:
            return r, txt
        best = best or r
    left = _ocr(_prep(strip[:, : int(w * 0.6)]), 7).strip()
    right = _ocr(_prep(strip[:, int(w * 0.6):]), 7).strip()
    txt = f"{left} {right}"
    attempts.append(txt)
    r = parse_overlay_text(txt)
    if r and (r.timestamp or not best):
        best = r
    return best, " || ".join(attempts)


if __name__ == "__main__":
    import json
    import sys
    for p in sys.argv[1:]:
        img = cv2.imread(p)
        reading, raw = read_overlay(img)
        print(p)
        print("  OCR text :", raw)
        print("  Parsed   :", json.dumps(reading.dict() if reading else None, indent=None))
