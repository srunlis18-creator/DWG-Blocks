"""Client shell redraw (sloped-wall building, KH_FACTORY_0821)."""
import json
import math
from pathlib import Path

import pytest

from ENGINE.client_redraw.build import _line_x, dist_to_segment, point_in_polygon

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "DATA" / "projects" / "KH_FACTORY_0821" / "model.json"


def test_mitre_corner_of_sloped_wall():
    # outer face of the south wall (y=-100) meets the outer face of the sloped east wall
    a, b = (51230, 0), (59660, 46440)
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (u[1], -u[0])
    p = _line_x((0, -100), (1, 0), (a[0] + 100 * n[0], a[1] + 100 * n[1]), u)
    assert p[1] == pytest.approx(-100)
    perp = (p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1]     # distance from the infinite slope line
    assert perp == pytest.approx(100, abs=1)
    assert dist_to_segment((55000, 20000), a, b) > 0


def test_outline_and_grid_agree():
    m = json.loads(MODEL.read_text(encoding="utf-8"))
    xs = [0]
    for s in m["grid"]["x_spacing"]:
        xs.append(xs[-1] + s)
    assert xs[-1] == 59660 and xs[5] == 51230          # slope runs 6/A -> 8/F
    poly = [tuple(p) for p in m["outline"]["points"]]
    assert poly[1] == (xs[5], 0) and poly[2] == (xs[-1], sum(m["grid"]["y_spacing"]))
    assert not point_in_polygon((59000, 1000), poly) and point_in_polygon((30000, 20000), poly)


@pytest.mark.parametrize("floor,cols,exits", [("1F", 41, 5), ("2F", 30, 2)])
def test_build_report(floor, cols, exits):
    rep = ROOT / "OUTPUT" / "DXF" / f"KH_FACTORY_0821_{floor}_build_report.json"
    if not rep.exists():
        pytest.skip("build not run")
    r = json.loads(rep.read_text(encoding="utf-8"))
    assert r["scale"] == "1:300"
    assert r["counts"]["columns"] == cols
    assert r["counts"]["emergency_sets"] == exits
    assert r["evacuation"]["unreachable_nodes"] == 0


@pytest.mark.parametrize("floor", ["1F", "2F"])
def test_boundary_wall_stops_at_column_faces(floor):
    """HK Meitai template rule: one hatched piece per span, never through a column (300x300 C1)."""
    dxf = ROOT / "OUTPUT" / "DXF" / f"KH_FACTORY_0821_{floor}.dxf"
    if not dxf.exists():
        pytest.skip("build not run")
    import ezdxf
    from ezdxf import bbox
    doc = ezdxf.readfile(dxf)
    msp = doc.modelspace()
    fill = [e for e in doc.blocks.get("C1") if e.dxftype() == "HATCH"]
    b = bbox.extents(fill, fast=False)
    assert b.extmax.x - b.extmin.x == pytest.approx(300, abs=1)          # library C1 square = 300
    cols = [e for e in msp.query('INSERT[name=="C1"]')]
    assert all(e.dxf.xscale == pytest.approx(1.0) for e in cols)
    hatches = [h for h in msp.query("HATCH") if h.dxf.layer == "1.wall"]
    assert hatches and all(h.dxf.pattern_name == "ANSI31" and h.dxf.pattern_scale == pytest.approx(1000)
                           for h in hatches)
    assert not [h for h in msp.query("HATCH") if h.dxf.layer == "00"]   # old layer gone
    for h in hatches:                     # no wall-hatch vertex inside a column square (+-150, 2 mm slack)
        pts = [v[:2] for p in h.paths for v in p.vertices]
        for c in cols:
            cx, cy = c.dxf.insert.x, c.dxf.insert.y
            r = math.radians(c.dxf.rotation)
            for x, y in pts:
                lx = (x - cx) * math.cos(r) + (y - cy) * math.sin(r)
                ly = -(x - cx) * math.sin(r) + (y - cy) * math.cos(r)
                assert not (abs(lx) < 148 and abs(ly) < 148), (floor, (x, y), (cx, cy))
