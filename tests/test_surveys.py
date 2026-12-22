"""Latest-survey and comparison rules on a small invented road network (python -m pytest tests/test_surveys.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from services.surveys import KX, KY, Run, compare, is_dark, not_road, superseded, verdict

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


def test_boxes_that_cannot_be_potholes_are_left_out_of_comparisons_only():
    fitting, scenery, hole = [648, 1074, 700, 1095], [0, 0, 1300, 900], [900, 700, 1000, 740]
    boxes = [fitting] * 6 + [scenery, hole]
    dets = [{"id": f"d{i}", "timestamp": "2024-12-05T13:36:00", "bbox": b} for i, b in enumerate(boxes)]
    assert not_road(dets) == {f"d{i}" for i in range(7)}
    assert not_road(dets[1:6]) == set()  # five alike: only four others each
    assert not_road(dets[:3] + [{**d, "timestamp": "2024-12-06T13:36:00"} for d in dets[3:6]]) == set()  # other day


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
