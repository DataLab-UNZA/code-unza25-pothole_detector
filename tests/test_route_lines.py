"""Cleaning of the route lines (python -m pytest tests/test_route_lines.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from services.exporter import clean_lines

P = lambda x, y: [28 + x / 107300, -15 + y / 110600]  # metres east and north of a corner
ROAD = [P(15 * i, 0) for i in range(60)]


def test_misread_points_are_dropped():
    line = [P(15 * i, 330 if i in (10, 11, 12, 40) else 0) for i in range(60)]
    assert clean_lines(line) == [[p for i, p in enumerate(ROAD) if i not in (10, 11, 12, 40)]]


def test_a_turn_and_a_way_back_are_kept():
    line = ROAD + [P(885, 15 * i) for i in range(1, 30)] + [P(885, 15 * i) for i in range(28, -1, -1)] + ROAD[-2::-1]
    assert clean_lines(line) == [line]


def test_text_that_stood_still_then_caught_up_is_kept():
    line = ROAD[:20] + [ROAD[19]] * 8 + ROAD[28:]
    assert clean_lines(line) == [line]


def test_no_hole_is_cut_into_the_line():
    line = [P(15 * i, 400 if 10 <= i < 40 else 0) for i in range(60)]
    assert len(clean_lines(line)[0]) == 60


def test_a_jump_at_the_end_is_dropped():
    assert clean_lines([P(0, 300)] + ROAD + [P(900, 500), P(915, 500)]) == [ROAD]
