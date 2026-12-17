"""Unit tests for ENGINE.factory_from_sketch.geometry and the IMG1787 build outputs."""
import json
import math
from pathlib import Path

import pytest

from ENGINE.factory_from_sketch.geometry import (
    arrows, centred_insert, choose_scale, corridor_outline, corridor_rects, cumulative,
    distances_to_exits, split_network, subtract_openings)

ROOT = Path(__file__).resolve().parents[1]
SCALES = [100, 125, 150, 200, 250, 300, 400, 500]


def test_cumulative_grid():
    assert cumulative([7000] + [8000] * 8 + [7000]) [-1] == 78000
    assert cumulative([7500] * 5) == [0, 7500, 15000, 22500, 30000, 37500]


def test_choose_scale_picks_largest_that_fits():
    # 91 m x 49 m building on 388 x 208 mm usable paper -> 1:250 fits, 1:200 does not
    assert choose_scale(91000, 49000, (388, 208), SCALES) == 250
    assert choose_scale(30000, 15000, (388, 208), SCALES) == 100


def test_subtract_openings():
    assert subtract_openings(0, 10, [(2, 3), (5, 7)]) == [(0, 2), (3, 5), (7, 10)]
    assert subtract_openings(0, 10, []) == [(0, 10)]


def test_network_reaches_every_node_and_arrows_point_to_exit():
    segs = [((0, 0), (10000, 0)), ((5000, 0), (5000, 8000))]
    exits = [(0, 0)]
    edges = split_network(segs, exits)
    dist = distances_to_exits(edges, exits)
    assert all(not math.isinf(d) for d in dist.values())
    arr = arrows(edges, dist, 3000)
    on_x = [a for a in arr if abs(a.y) < 1e-6]
    # horizontal arrows point -X (towards the exit at x=0)
    assert on_x and all(abs(abs(a.angle_deg % 360) - 180) < 1e-6 for a in on_x)


def test_exit_not_on_network_raises():
    edges = split_network([((0, 0), (1000, 0))], [])
    with pytest.raises(Exception):
        distances_to_exits(edges, [(5000, 5000)])


def test_centred_insert_far_base_block():
    # geometry centre (1000, 0), scale 1, rotation 90 -> insert so centre lands on target
    ins = centred_insert((0, 0), (1000, 0), 1.0, 90.0)
    assert ins[0] == pytest.approx(0) and ins[1] == pytest.approx(-1000)


def test_corridor_outline_is_open_at_wall_and_merged_at_junction():
    inside = (0, 0, 10000, 10000)
    rects = corridor_rects([((5000, 0), (5000, 10000)), ((0, 5000), (10000, 5000))], 2000)
    lines = corridor_outline(rects, inside)
    # no edge lies on the building boundary (paths open at doors / walls)
    for (ax, ay), (bx, by) in lines:
        assert not (ay == by and ay in (0, 10000)) and not (ax == bx and ax in (0, 10000))
    # crossing: no edge passes through the junction square 4000..6000
    for (ax, ay), (bx, by) in lines:
        if ay == by and 4000 < ay < 6000:
            pytest.fail("horizontal edge inside junction")
    assert len(lines) == 8          # 4 arms x 2 edges


def test_corridor_cut_by_partition():
    inside = (0, 0, 10000, 10000)
    rects = corridor_rects([((0, 5000), (10000, 5000))], 1200)
    wall = (4950, 0, 5050, 10000)
    lines = corridor_outline(rects, inside, [wall])
    assert all(not (min(a[0], b[0]) < 5000 < max(a[0], b[0])) for a, b in lines)


@pytest.mark.skipif(not (ROOT / "OUTPUT/DXF/IMG1787_build_report.json").exists(), reason="build not run")
def test_img1787_build_report():
    r = json.loads((ROOT / "OUTPUT/DXF/IMG1787_build_report.json").read_text(encoding="utf-8"))
    m = json.loads((ROOT / "DATA/projects/IMG1787/model.json").read_text(encoding="utf-8"))
    assert r["evacuation"]["unreachable_nodes"] == 0
    assert r["counts"]["emergency_sets"] == len(m["exits"])
    assert r["blocks"]["Rolling door"] == r["counts"]["rolling_doors"]
    s = int(r["scale"].split(":")[1])
    assert 100 <= s <= 500 and r["tag_text_height"] == pytest.approx(1.5 * s)
    for k in ("Alarm", "A$C41437C33", "A$C30A24CF6", "sign 13", "LE", "Exit"):
        assert r["blocks"][k] >= len(m["exits"])
