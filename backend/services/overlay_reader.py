"""Reads speed and position from the dashcam's GPS text (VIOFO layout), character by character.

The text always sits on the same grid at the bottom left of the frame ("48 KM/H S13.010844 E30.657133"), so a
small neural network names the character in each cell. General OCR (gps_parser.py) misread a digit in about 1 of 40
frames, mostly 5 for 9 and 3 for 8, which moved markers by up to 77 km. Training, tests and limits: evaluation/gps_check.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

CHARS, TEMPLATE = "0123456789SE. KM/H", " KM/H S##.###### E##.######"
FIRST, PITCH = 10.3, 6.75        # centre of the first character and distance between characters, in a frame 960 wide
W, H = 11, 16                    # size of one cell
NUM = [i for i, c in enumerate(TEMPLATE) if c == "#"]
FIX = [i for i, c in enumerate(TEMPLATE) if c != "#"]
_net = {k: v.astype(np.float32) for k, v in np.load(Path(__file__).with_name("overlay_reader.npz")).items()}


@dataclass
class OverlayText:
    latitude: float
    longitude: float
    speed_kmh: int
    found: bool    # the frame has GPS text at the usual place
    sure: bool     # and every digit is clear


def _chars(strip, centres):
    """Probability of each character in the cells with these centres."""
    x = np.asarray(centres)[:, None] + np.arange(W) - (W - 1) / 2
    f = np.floor(x).astype(int)
    a, n = (x - f).astype(np.float32), strip.shape[1] - 1
    rows = strip[6:6 + H]
    v = (rows[:, np.clip(f, 0, n)] * (1 - a) + rows[:, np.clip(f + 1, 0, n)] * a).transpose(1, 0, 2).reshape(len(x), -1)
    v = v - v.mean(1, keepdims=True)
    v /= v.std(1, keepdims=True) + 4
    z = np.maximum(v @ _net["w1"] + _net["b1"], 0) @ _net["w2"] + _net["b2"]
    z = np.exp(z - z.max(1, keepdims=True))
    return z / z.sum(1, keepdims=True)


def read_position(frame: np.ndarray) -> OverlayText:
    if frame.shape[1] != 960:
        frame = cv2.resize(frame, (960, round(frame.shape[0] * 960 / frame.shape[1])), interpolation=cv2.INTER_LINEAR)
    grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    h = grey.shape[0]
    strip = grey[h - 26:h - 2, :216].astype(np.float32)
    best = None
    for n in (1, 2, 3):  # digits of the speed: they shift the rest of the line
        q = _chars(strip, [FIRST + PITCH * (n + i) for i in range(len(TEMPLATE))])
        fit = float(np.log(q[FIX, [CHARS.index(TEMPLATE[i]) for i in FIX]] + 1e-9).mean())
        if best is None or fit > best[0]:
            best = fit, n, q[NUM][:, :10]
    fit, n, q = best
    d = "".join(map(str, q.argmax(1)))
    speed = "".join(map(str, _chars(strip, [FIRST + PITCH * i for i in range(n)])[:, :10].argmax(1)))
    lat, lon = -int(d[:8]) / 1e6, int(d[8:]) / 1e6
    sure = fit > -0.1 and float(q.max(1).min()) > 0.99 and -18.6 <= lat <= -8.0 and 21.8 <= lon <= 33.8
    return OverlayText(lat, lon, int(speed), fit > -1.5, sure)


def strip(frame):
    """Two lines: speed and position (bottom left of the frame), then date and time (bottom right)."""
    k, h = frame.shape[1] / 960, frame.shape[0]  # places below are for a frame 960 wide
    y0, y1 = round(h - 25 * k), round(h - 2 * k)
    first, right = frame[y0:y1, round(2 * k):round(218 * k)], frame[y0:y1, round(816 * k):]
    second = np.zeros_like(first)
    second[:, :right.shape[1]] = right[:, :first.shape[1]]
    return cv2.resize(np.vstack([first, second]), (540, 116), interpolation=cv2.INTER_AREA if k >= 2.5 else cv2.INTER_CUBIC)
