"""Latest-survey and comparison rules on a small invented road network (python -m pytest tests/test_surveys.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from services.surveys import KX, KY, Run, compare, is_dark, hidden_rules, superseded, verdict

P = lambda x, y: [28 + x / KX, -15 + y / KY]  # metres east and north of a corner
SHARED, NORTH, SOUTH = [P(0, 0), P(1000, 0)], [P(1000, 0), P(1000, 1000), P(2000, 1000)], [P(1000, 0), P(2000, 0)]
VIA_NORTH, VIA_SOUTH = SHARED + NORTH[1:], SHARED + SOUTH[1:]


def run(name, day, line, spots, fps=30):
    dets = [{"id": f"{name}{i}", "longitude": P(*s)[0], "latitude": P(*s)[1], "timestamp": f"{day}T08:00:00",
             "confidence": 0.5} for i, s in enumerate(spots)]
    return Run({"id": name, "created_at": day, "stats": {"fps": fps, "frame_interval": 30}}, dets, [line])


def test_only_the_shared_road_is_replaced():
    old = run("old", "2023-06-01", VIA_NORTH, [(500, 0), (1500, 1000)])
    new = run("new", "2026-06-01", VIA_SOUTH, [])
    assert superseded([old, new]) == {"old0": "new"}  # shared road: hidden although the new trip found nothing


def test_opposite_direction_does_not_replace():
    old = run("old", "2023-06-01", VIA_NORTH, [(500, 0)])
    assert superseded([old, run("new", "2026-06-01", VIA_NORTH[::-1], [])]) == {}


def test_crossing_a_road_does_not_replace():
    old = run("old", "2023-06-01", VIA_NORTH, [(500, 0)])
    assert superseded([old, run("new", "2026-06-01", [P(500, -500), P(500, 500)], [])]) == {}


def test_newest_of_several_trips_wins():
    a, b, c = (run(n, d, VIA_NORTH, [(500, 0)]) for n, d in (("a", "2023-06-01"), ("b", "2024-06-01"), ("c", "2026-06-01")))
    assert superseded([a, b, c]) == {"a0": "c", "b0": "c"}


def test_compare_uses_only_road_driven_in_both_periods_and_counts_it_once():
    old = run("old", "2023-06-01", VIA_NORTH, [(100 + 40 * i, 0) for i in range(9)] + [(1500, 1000)])
    new = [run("n1", "2026-06-01", VIA_SOUTH, [(200, 0)]), run("n2", "2026-07-01", VIA_SOUTH, [(1500, 0)])]
    st = compare([old], new)
    assert 900 <= sum(s["m"] for s in st) <= 1050  # the shared kilometre, once
    assert sum(len(s["a"]) for s in st) == 9 and sum(len(s["b"]) for s in st) == 0
    assert st[0]["verdict"] == "fewer" and st[0]["dateB"] == ("2026-07-01", "2026-07-01")


def test_parallel_roads_are_not_pooled():
    old = [run("o1", "2023-06-01", [P(0, 0), P(450, 0)], [(100, 0)]), run("o2", "2023-06-02", [P(0, 60), P(450, 60)], [(100, 60)])]
    new = [run("n1", "2026-06-01", [P(0, 0), P(450, 0)], []), run("n2", "2026-06-02", [P(0, 60), P(450, 60)], [])]
    assert sorted(len(s["a"]) for s in compare(old, new)) == [1, 1]


def test_verdict_needs_enough_detections():
    assert [verdict(3, 2), verdict(5, 5), verdict(8, 0), verdict(0, 8)] == ["few", "similar", "fewer", "more"]


def test_counts_are_adjusted_to_the_lower_frame_rate():
    spots = [(100 + 40 * i, 0) for i in range(8)]
    old, new = run("old", "2023-06-01", SHARED, spots, fps=60), run("new", "2026-06-01", SHARED, spots[:2])
    s = compare([old], [new])[0]
    assert (len(s["a"]), s["adjA"], s["adjB"], s["verdict"]) == (8, 4.0, 2.0, "similar")


def test_boxes_that_are_almost_never_potholes():
    fitting, scenery, hole, lamp = [648, 1074, 700, 1095], [0, 0, 1300, 900], [900, 700, 1000, 740], [900, 500, 1000, 599]
    boxes = [fitting] * 6 + [scenery, hole, lamp, [900, 500, 1000, 600]]
    dets = [{"id": f"d{i}", "timestamp": "2024-12-05T13:36:00", "bbox": b} for i, b in enumerate(boxes)]
    assert hidden_rules(dets) == {**{f"d{i}": ["same_place"] for i in range(6)}, "d6": ["very_large"], "d8": ["above_road"]}
    assert hidden_rules(dets[1:6]) == {}  # five alike: only four others each
    assert hidden_rules(dets[:3] + [{**d, "timestamp": "2024-12-06T13:36:00"} for d in dets[3:6]]) == {}  # other day


def test_photo_checked_vehicles_are_hidden():
    from services.surveys import ON_VEHICLE
    known = min(ON_VEHICLE)
    assert hidden_rules([{"id": known, "timestamp": "2024-12-05T13:36:00", "bbox": [900, 700, 1000, 740]}]) == {known: ["on_vehicle"]}


def test_dark():
    assert [is_dark(f"2024-12-06T{t}", -15.41, 28.29) for t in ("04:39:00", "13:36:00", "21:00:00")] == [True, False, True]
    assert not is_dark("unknown", -15.41, 28.29)


def test_stretch_filmed_in_the_dark_is_not_judged():
    spots = [(100 + 40 * i, 0) for i in range(8)]
    dets = [{"id": str(i), "longitude": P(*s)[0], "latitude": P(*s)[1], "timestamp": "2024-12-06T04:39:00", "confidence": 0.5}
            for i, s in enumerate(spots)]
    old = Run({"id": "old", "stats": {}}, dets, [SHARED])
    s = compare([old], [run("new", "2026-06-01", SHARED, [])])[0]
    assert (len(s["a"]), s["verdict"], s["out"]) == (8, "dark", [0, 0])


def test_hidden_boxes_are_in_no_total_but_in_the_downloads():
    from services.downloads import detections_csv
    from services.surveys import build
    dets = [{"id": str(i), "longitude": P(100 + 40 * i, 0)[0], "latitude": P(100, 0)[1], "timestamp": "2026-06-01T10:00:00",
             "confidence": 0.6, "bbox": b} for i, b in enumerate([[900, 700, 1000, 740], [900, 300, 1000, 400]])]
    out = build([{"id": "r", "stats": {}}], {"r": dets}, {"r": [SHARED]})
    assert (out["totals"]["all"], out["totals"]["latest"], out["totals"]["hidden"]) == ([0, 1, 0], [0, 1, 0], [0, 1, 0])
    assert sum(sum(a[4:]) for a in out["latestAreas"]) == 1
    rows = detections_csv([("r", dets)]).splitlines()
    assert len(rows) == 3 and rows[1].endswith(",") and rows[2].endswith("above the road")


def test_markers_without_road_damage_are_hidden():
    from services.surveys import NO_DAMAGE, ON_VEHICLE, RULES
    assert set(NO_DAMAGE.values()) == {"checked", "filter"} <= set(RULES) and not ON_VEHICLE & set(NO_DAMAGE)
    for how in ("checked", "filter"):
        known = min(i for i, k in NO_DAMAGE.items() if k == how)
        assert hidden_rules([{"id": known, "timestamp": "2024-12-05T13:36:00", "bbox": [900, 700, 1000, 740]}]) == {known: [how]}
