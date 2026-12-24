"""Repeat surveys: which detections are the latest for their piece of road, and how periods compare.

The unit is a place on the road, never a whole trip, so trips that share only some roads are handled
road by road (HOWTO §32):
- A detection is superseded when a LATER run drove within RADIUS_M of it in the same direction (within
  60 degrees), whether or not that run detected anything there. Opposite-direction drives do not count:
  on repeat drives they re-detect earlier potholes no better than chance.
- Two periods are compared on road stretches of about STRETCH_M that both drove in the same direction.
  Stretches follow the driven route, so nearby parallel roads are never pooled. Counts use the latest
  survey within each period. A difference is flagged only when it is larger than drives a few weeks apart
  produce (see MIN_TOTAL and MIN_Z); a missing detection is not evidence of a repair.

- Footage read at more keyframes per second gives more detections of the same road (2023 and 2024: 2 per
  second; 2026: 1). Verdicts therefore use counts adjusted to the lower rate: a detection seen in n
  keyframes at twice the rate is expected to be found with probability min(1, n / 2).
- Boxes that are almost never a pothole (hidden_rules, HOWTO §36 and §37) are hidden everywhere: maps, totals and
  comparisons. They stay in the database and the downloads, with the rule.
- Comparisons do not judge stretches whose detections in either period were mostly filmed in the dark (§33).

Pure Python (runs on the small server at publishing time, through build_surveys.py).
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime
from collections import defaultdict
from pathlib import Path

RADIUS_M = 20.0
COS_MIN = 0.5          # same direction: headings within 60 degrees
STEP_M = 10.0          # route sampling
STRETCH_M = 500.0
MIN_TOTAL = 6          # detections in both periods together, below which a stretch is "too few to judge"
MIN_Z = 2.5            # |a - b| / sqrt(a + b)
SAME_IOU = 0.8         # boxes this alike are at the same place on the screen
SAME_MIN = 5           # this many others on the same day and trip: part of the car, not of the road
BIG_BOX = 0.1          # share of the frame above which a box is scenery (trees, walls, sky)
ROAD_TOP = 600         # a box that ends above this row (of 1,440) is above the road: sky, trees, street lamps
FRAME_PX = 2560 * 1440  # all footage so far; bbox is in these pixels
ON_VEHICLE = frozenset(json.loads(Path(__file__).with_name("on_vehicle.json").read_text(encoding="utf-8"))["ids"])  # looked at one by one
NO_DAMAGE = json.loads(Path(__file__).with_name("false_markers.json").read_text(encoding="utf-8"))
NO_DAMAGE = {i: k for k in ("filter", "checked") for i in NO_DAMAGE[k]}  # id -> how it was found
KX, KY = 107300.0, 110600.0  # metres per degree at Zambian latitudes (as thin_line)


def sample(lines):
    """Route lines [[lon, lat], ...] -> list of lines of (x, y, ux, uy) every STEP_M, unit heading included."""
    out = []
    for line in lines:
        pts, prev = [], None
        for lon, lat in ((c[0], c[1]) for c in line):
            q = (lon * KX, lat * KY)
            if prev is None:
                prev = q
                continue
            dx, dy = q[0] - prev[0], q[1] - prev[1]
            d = math.hypot(dx, dy)
            if d < 5:  # standing still: wait until the car has moved
                continue
            n = max(1, math.ceil(d / STEP_M))
            for k in range(n):
                pts.append((prev[0] + dx * k / n, prev[1] + dy * k / n, dx / d, dy / d))
            prev = q
        if pts:
            pts.append((prev[0], prev[1], pts[-1][2], pts[-1][3]))
            out.append(pts)
    return out


def iou(a, b):
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - w * h)


RULES = {"same_place": "same place on the screen", "very_large": "very large box", "above_road": "above the road",
         "on_vehicle": "on a vehicle (photo checked)",
         "checked": "no road damage (photo checked)", "filter": "no road damage (photo filter)"}


def hidden_rules(detections):
    """{id: [rules]} for one run's detections that are almost never a pothole:
    same_place: at least SAME_MIN others that day are at the same place on the screen while the car moved on (each
      detection is already merged within 15 m), so it is part of the car, such as a dashboard fitting;
    very_large: the box covers more than BIG_BOX of the frame (trees, walls, verges);
    above_road: the box ends above row ROAD_TOP;
    on_vehicle: its photo was looked at and shows a car, lorry or bicycle (on_vehicle.json, a list and not a rule);
    checked, filter: its photo shows no road damage, as seen by a person or as found by the false marker filter
      (false_markers.json; the filter runs outside the app, evaluation/false_marker_filter)."""
    out, days = defaultdict(list), defaultdict(list)
    for d in detections:
        if d["id"] in ON_VEHICLE:
            out[d["id"]].append("on_vehicle")
        if d["id"] in NO_DAMAGE:
            out[d["id"]].append(NO_DAMAGE[d["id"]])
        b = d.get("bbox")
        if not b:
            continue
        if (b[2] - b[0]) * (b[3] - b[1]) > BIG_BOX * FRAME_PX:
            out[d["id"]].append("very_large")
        if b[3] < ROAD_TOP:
            out[d["id"]].append("above_road")
        days[str(d["timestamp"])[:10]].append((b, d["id"]))
    for boxes in days.values():
        boxes.sort()
        n = defaultdict(int)
        for i, (a, da) in enumerate(boxes):
            for b, db in boxes[i + 1:]:
                if b[0] - a[0] > (1 - SAME_IOU) * (a[2] - a[0]):  # too far right for SAME_IOU, as are all after it
                    break
                if iou(a, b) >= SAME_IOU:
                    n[da] += 1
                    n[db] += 1
        for did, k in n.items():
            if k >= SAME_MIN:
                out[did].insert(0, "same_place")
    return dict(out)


def bands(confidences):
    """Counts of low (under 50%), medium (50-69%) and high (70% and above) certainty."""
    n = [0, 0, 0]
    for c in confidences:
        n[2 if c >= 0.7 else 1 if c >= 0.5 else 0] += 1
    return n


def split(detections):
    """One run's detections to show, and how many are hidden as [low, medium, high]."""
    off = hidden_rules(detections)
    return [d for d in detections if d["id"] not in off], bands(d["confidence"] for d in detections if d["id"] in off)


def is_dark(ts, lat, lon):
    """Was the sun below the horizon? The footage clock is Zambian time (UTC+2)."""
    try:
        t = datetime.fromisoformat(str(ts))
    except ValueError:
        return False
    b = 2 * math.pi * (t.timetuple().tm_yday - 81) / 364
    eq = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)  # equation of time, minutes
    dec = math.radians(23.45 * math.sin(b))
    hour = math.radians(15 * (t.hour + t.minute / 60 + (4 * (lon - 30) + eq) / 60 - 12))
    la = math.radians(lat)
    return math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(hour) < 0


class Index:
    """Points with headings in RADIUS_M grid cells."""

    def __init__(self):
        self.g = defaultdict(list)

    def add(self, p, tag=None):
        self.g[int(p[0] // RADIUS_M), int(p[1] // RADIUS_M)].append(p if tag is None else (*p, tag))

    def near(self, p):
        """(distance², tag) of points within RADIUS_M heading the same way as p."""
        cx, cy = int(p[0] // RADIUS_M), int(p[1] // RADIUS_M)
        for i in (cx - 1, cx, cx + 1):
            for j in (cy - 1, cy, cy + 1):
                for q in self.g.get((i, j), ()):
                    d = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2
                    if d <= RADIUS_M ** 2 and q[2] * p[2] + q[3] * p[3] >= COS_MIN:
                        yield d, q[4] if len(q) > 4 else None

    def covers(self, p):
        return next(self.near(p), None) is not None


class Run:
    def __init__(self, job, detections, lines):
        self.id = job["id"]
        ts = sorted(d["timestamp"][:10] for d in detections if "T" in str(d["timestamp"]))
        if not ts:  # a trip that found nothing still replaces older detections: take its date from the job
            m = re.search(r"(20\d\d)-?(\d\d)-?(\d\d)", f"{job['id']} {job.get('created_at') or ''}")
            ts = ["-".join(m.groups())] if m else [""]
        self.start, self.end = ts[0], ts[-1]
        st = job.get("stats") or {}
        self.rate = float(st.get("fps") or 0) / float(st.get("frame_interval") or 1) or 1.0  # keyframes per second
        self.seen = {d["id"]: d.get("seen") or 1 for d in detections}
        self.off = hidden_rules(detections)
        self.dark = {d["id"] for d in detections if is_dark(d["timestamp"], d["latitude"], d["longitude"])}
        self.lines = sample(lines)
        self.index = Index()
        for line in self.lines:
            for p in line:
                self.index.add(p)
        # Heading of each detection: that of the nearest point of its own route
        self.dets = []
        for d in detections:
            x, y = d["longitude"] * KX, d["latitude"] * KY
            best = None
            for i in range(int(x // RADIUS_M) - 1, int(x // RADIUS_M) + 2):
                for j in range(int(y // RADIUS_M) - 1, int(y // RADIUS_M) + 2):
                    for q in self.index.g.get((i, j), ()):
                        dd = (q[0] - x) ** 2 + (q[1] - y) ** 2
                        if best is None or dd < best[0]:
                            best = (dd, q)
            # no route nearby (stray position): zero heading, never matched, so never hidden or compared
            ux, uy = (best[1][2], best[1][3]) if best else (0.0, 0.0)
            self.dets.append((d["id"], (x, y, ux, uy)))


def superseded(runs):
    """{detection id: id of the newest later run that drove there}. runs in survey order, oldest first."""
    out = {}
    for i, r in enumerate(runs):
        for did, p in r.dets:
            for later in reversed(runs[i + 1:]):
                if later.end > r.end and later.index.covers(p):
                    out[did] = later.id
                    break
    return out


def driven(runs, p):
    """Did any of these runs drive past p in the same direction?"""
    return any(r.index.covers(p) for r in runs)


def verdict(a, b):
    if a + b < MIN_TOTAL:
        return "few"
    if abs(a - b) / math.sqrt(a + b) < MIN_Z:
        return "similar"
    return "fewer" if b < a else "more"


def compare(ra, rb, area=None):
    """Compare two groups of runs (earlier, later). Returns stretches of road that both drove."""
    olda, oldb = superseded(ra), superseded(rb)
    low = min(r.rate for r in (*ra, *rb))
    weight = {did: min(1.0, n * low / r.rate) for r in (*ra, *rb) for did, n in r.seen.items()}
    # Walk the later period's routes, newest run first, and claim each piece of road once per direction
    claimed, stretches = Index(), []

    def close(cur):
        if len(cur) > 1:
            stretches.append(cur)

    for r in reversed(rb):
        for line in r.lines:
            cur, length, fresh = [], 0.0, []
            for p in line:
                ok = driven(ra, p) and not claimed.covers(p)
                if ok:
                    if cur:
                        length += math.hypot(p[0] - cur[-1][0], p[1] - cur[-1][1])
                    cur.append(p)
                    fresh.append((p, len(stretches)))
                if cur and (not ok or length >= STRETCH_M):
                    close(cur)
                    # Claim a finished stretch only now, or its own points would block each other
                    if len(cur) > 1:
                        for q, n in fresh:
                            claimed.add(q, n)
                    # Start the next piece where this one ended, so the drawn lines join up
                    cur, length, fresh = ([p], 0.0, []) if ok else ([], 0.0, [])
            close(cur)
            if len(cur) > 1:
                for q, n in fresh:
                    claimed.add(q, n)

    def assign(rs, old, others):
        got, left_out = defaultdict(list), defaultdict(int)
        for r in rs:
            for did, p in r.dets:
                if did in old or not driven(others, p):
                    continue
                hit = min(claimed.near(p), default=None, key=lambda t: t[0])
                if hit and did in r.off:
                    left_out[hit[1]] += 1
                elif hit:
                    got[hit[1]].append(did)
        return got, left_out

    (da, xa), (db, xb) = assign(ra, olda, rb), assign(rb, oldb, ra)
    dark = set().union(*(r.dark for r in (*ra, *rb)))
    out = []
    for n, pts in enumerate(stretches):
        m = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(pts, pts[1:]))
        mid = pts[len(pts) // 2]
        a, b = da.get(n, []), db.get(n, [])
        wa, wb = sum(weight[i] for i in a), sum(weight[i] for i in b)
        v = verdict(wa, wb)
        if v != "few" and any(ids and 2 * sum(i in dark for i in ids) >= len(ids) for ids in (a, b)):
            v = "dark"
        # Newest survey of each period on this stretch
        when = [next(((r.start, r.end) for r in reversed(rs) if r.index.covers(mid)), None) for rs in (ra, rb)]
        line = [[round(p[0] / KX, 5), round(p[1] / KY, 5)] for p in thin(pts)]
        out.append({"line": line, "m": round(m), "a": a, "b": b, "adjA": round(wa, 1), "adjB": round(wb, 1),
                    "verdict": v, "out": [xa.get(n, 0), xb.get(n, 0)],
                    "dateA": when[0], "dateB": when[1],
                    "area": area(mid[1] / KY, mid[0] / KX) if area else None})
    return out


def thin(pts, tol=25.0):
    """Every point where the heading has turned or tol metres have passed (drawing only)."""
    out = [pts[0]]
    for p in pts[1:-1]:
        q = out[-1]
        if p[2] * q[2] + p[3] * q[3] < 0.995 or math.hypot(p[0] - q[0], p[1] - q[1]) >= 4 * tol:
            out.append(p)
    return out + [pts[-1]]


def build(jobs, detections_by_job, tracks_by_job, area=None):
    """Payload of GET /api/surveys. Periods are the calendar years in which footage was recorded."""
    runs = sorted((Run(j, detections_by_job[j["id"]], tracks_by_job[j["id"]]) for j in jobs),
                  key=lambda r: (r.end, r.start, r.id))
    ids = [r.id for r in runs]
    # Hidden boxes come out before the latest survey is worked out, so they are in no total
    off = {did: rules for r in runs for did, rules in r.off.items()}
    old = {k: v for k, v in superseded(runs).items() if k not in off}
    conf = {d["id"]: d["confidence"] for ds in detections_by_job.values() for d in ds}
    count = lambda keep: bands(c for did, c in conf.items() if keep(did))

    areas = defaultdict(lambda: [0, 0, 0])  # latest survey only, per ward, for the Statistics page
    for ds in detections_by_job.values():
        for d in ds:
            if d["id"] not in old and d["id"] not in off:
                c = d["confidence"]
                areas[tuple(d.get(k) for k in ("province", "district", "constituency", "ward"))][
                    2 if c >= 0.7 else 1 if c >= 0.5 else 0] += 1

    periods = defaultdict(list)
    for r in runs:
        periods[r.end[:4]].append(r)
    names = sorted(p for p in periods if p)
    pairs = {f"{a}-{b}": compare(periods[a], periods[b], area)
             for i, a in enumerate(names) for b in names[i + 1:]}
    return {"rule": {"radiusM": RADIUS_M, "stretchM": STRETCH_M, "minTotal": MIN_TOTAL, "minZ": MIN_Z,
                     "sameIou": SAME_IOU, "sameMin": SAME_MIN, "bigBox": BIG_BOX, "roadTop": ROAD_TOP},
            "runs": [{"id": r.id, "start": r.start, "end": r.end} for r in runs],
            "superseded": {k: ids.index(v) for k, v in old.items()},
            "totals": {"all": count(lambda d: d not in off), "latest": count(lambda d: d not in old and d not in off),
                       "hidden": count(lambda d: d in off),
                       "hiddenByRule": {k: count(lambda d, k=k: k in off.get(d, ())) for k in RULES}},
            "latestAreas": [[*k, *v] for k, v in areas.items()], "periods": names, "pairs": pairs}
