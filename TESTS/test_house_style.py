"""House-style extractor: viewport maths, block geometry, centred insertion, DXFOUT script."""
import json
from pathlib import Path

import ezdxf
import pytest

from ENGINE.house_style.catalogue import fit_insert
from ENGINE.house_style.dwg_convert import ConversionError, dwg_to_dxf, dxfout_script
from ENGINE.house_style.profile import (block_geometry, block_usage, entities_in, hatch_usage,
                                        viewport_windows)

ROOT = Path(__file__).resolve().parents[1]


def _doc_with_viewport():
    doc = ezdxf.new("R2018")
    lay = doc.layouts.new("2")
    # 388 x 238 mm viewport at 1:500 looking at model point (72281, 12453)
    vp = lay.add_viewport(center=(241, 174), size=(388, 238), view_center_point=(-3707042, 1666000),
                          view_height=238 * 500)
    vp.dxf.view_target_point = (3779323, -1653547, 0)
    return doc


def test_viewport_window_is_target_plus_centre():
    w = [w for w in viewport_windows(_doc_with_viewport()) if w.layout == "2"][0]
    assert w.scale == 500
    assert (round(w.cx), round(w.cy)) == (72281, 12453)
    assert (round(w.width), round(w.height)) == (194000, 119000)


def test_twisted_viewport_rejected():
    doc = _doc_with_viewport()
    vp = [v for v in doc.layouts.get("2").query("VIEWPORT") if v.dxf.view_height > 1000][0]
    vp.dxf.view_twist_angle = 0.3
    with pytest.raises(ValueError, match="twisted"):
        viewport_windows(doc)


def _far_block(doc):
    blk = doc.blocks.new("FAR")
    blk.add_lwpolyline([(431939, -158292), (432239, -158292), (432239, -157942), (431939, -157942)], close=True)
    return blk


def test_block_geometry_flags_far_base_point():
    doc = ezdxf.new()
    _far_block(doc)
    near = doc.blocks.new("NEAR")
    near.add_lwpolyline([(-150, -150), (150, -150), (150, 150), (-150, 150)], close=True)
    g = block_geometry(doc, "FAR")
    assert g["far_from_base"] and (g["width"], g["height"]) == (300, 350)
    assert not block_geometry(doc, "NEAR")["far_from_base"]
    assert block_geometry(doc, "MISSING") == {"defined": False}


def test_fit_insert_puts_geometry_centre_on_target():
    doc = ezdxf.new()
    _far_block(doc)
    g = block_geometry(doc, "FAR")
    x, y, s = fit_insert(g, 500, -500)
    ins = doc.modelspace().add_blockref("FAR", (x, y), dxfattribs={"xscale": s, "yscale": s})
    b = ezdxf.bbox.extents([ins])
    assert b.center.isclose((500, -500, 0), abs_tol=1e-6)
    assert max(b.size.x, b.size.y) == pytest.approx(700)


def test_usage_counters_and_window_filter():
    doc = ezdxf.new()
    _far_block(doc)
    msp = doc.modelspace()
    for i in range(3):
        msp.add_blockref("FAR", (-431939 + i * 1000, 158292), dxfattribs={"layer": "01-Wall"})
    h = msp.add_hatch(dxfattribs={"layer": "00"})
    h.set_pattern_fill("ANSI31", scale=700)
    h.paths.add_polyline_path([(0, 0), (200, 0), (200, 3300), (0, 3300)])
    msp.add_line((900000, 0), (900100, 0))                     # far away: outside window
    ents = entities_in(doc, (-1000, -1000, 5000, 5000))
    assert len(ents) == 4
    rows = block_usage(doc, ents)
    assert rows[0]["block"] == "FAR" and rows[0]["count"] == 3 and rows[0]["layers"] == {"01-Wall": 3}
    assert hatch_usage(ents) == [{"layer": "00", "pattern": "ANSI31", "scale": 700, "angle": 0.0,
                                  "color": 7, "count": 1}]  # ezdxf add_hatch default colour


def test_dxfout_script_is_crlf_and_quits():
    s = dxfout_script(Path(r"C:\w\a.dxf"))
    assert "\r\n" in s and "\n" not in s.replace("\r\n", "")
    assert s.split("\r\n")[:2] == ['(setvar "FILEDIA" 0)', "_.DXFOUT"]
    assert "_.QUIT\r\n_Y" in s


def test_dwg_to_dxf_rejects_non_dwg(tmp_path):
    bad = tmp_path / "x.dwg"
    bad.write_bytes(b"not a dwg")
    with pytest.raises(ConversionError, match="bad header"):
        dwg_to_dxf(bad, tmp_path / "w")


def test_house_style_file_is_consistent():
    hs = json.loads((ROOT / "DATA" / "house_style" / "house_style.json").read_text(encoding="utf-8"))
    for key in ["walls", "columns", "doors", "safety_symbols", "sheets", "annotation", "open_questions", "assumptions"]:
        assert key in hs
    assert hs["walls"]["gable_wall"]["thickness_mm"] == 200
    assert hs["columns"]["steel"]["block"] == "column1"
    # roles are not approved until the user confirms them
    assert all(v.get("role_status") != "APPROVED" for v in hs["safety_symbols"].values() if isinstance(v, dict))
    for ref in hs["references"].values():
        for k in ("file", "dwg", "pdf", "our_dwg", "client_pdf"):
            if k in ref:
                assert (ROOT / ref[k]).is_file(), ref[k]


def test_full_redraw_decision_recorded():
    hs = json.loads((ROOT / "DATA" / "house_style" / "house_style.json").read_text(encoding="utf-8"))
    d = {x["id"]: x for x in hs["decisions"]}
    assert d["HS-04"]["status"] == "APPROVED" and "Full redraw" in d["HS-04"]["answer"]
    assert not any(q.startswith("HS-04") for q in hs["open_questions"])


def test_wall_thickness_decision_recorded():
    hs = json.loads((ROOT / "DATA" / "house_style" / "house_style.json").read_text(encoding="utf-8"))
    w = hs["walls"]
    assert w["gable_wall"]["thickness_mm"] == w["long_side_wall"]["thickness_mm"] == 200
    assert w["internal_partition"]["thickness_mm"] == 100
    assert {x["id"] for x in hs["decisions"]} >= {"HS-01", "HS-04"}
    reg = json.loads((ROOT / "DATA" / "approval_register.json").read_text(encoding="utf-8"))
    status = {i["id"]: i["status"] for i in reg["items"]}
    assert status["A-020"] == status["A-062"] == "APPROVED"
    assert status["A-023"] != "APPROVED"          # wall position on grid not answered


def test_kniteracy_reference_learned():
    hs = json.loads((ROOT / "DATA" / "house_style" / "house_style.json").read_text(encoding="utf-8"))
    ref = hs["references"]["complete_set_reference"]
    assert (ROOT / ref["profile"]).is_file() and (ROOT / ref["measure"]).is_file()
    col = hs["columns"]["steel_i_300"]
    assert col["block"] == "steel" and col["definition_mm"] == [300, 300]
    # the walls seen in Kniteracy agree with the approved HS-01 thicknesses
    assert "200" in hs["walls"]["observed_kniteracy"]["perimeter"]
    assert "100" in hs["walls"]["observed_kniteracy"]["internal_rooms"]
    assert hs["annotation"]["dimstyles"]["1-300"]["dimscale"] == 600
    assert set(hs["sheets"]["set_structure"]) >= {"01", "02", "03", "04"}
    # learning passes leave no verification questions behind
    assert hs["open_questions"] == []
    assert {a["id"] for a in hs["assumptions"]} == {"HS-02", "HS-03", "HS-05"}


def test_kniteracy_grid_matches_dimension_strings():
    m = json.loads((ROOT / "DATA" / "house_style" / "kniteracy_measure.json").read_text(encoding="utf-8"))
    dims = {v: n for v, n in m["A"]["dim_values"]}
    # X string 11x5000 + 7x5500 = 93500; Y string 8x5000 + 6000 = 46000
    assert dims[5000] == 11 + 8 and dims[5500] == 7 and dims[6000] == 1
    assert 11 * 5000 + 7 * 5500 == 93500 in dims and 8 * 5000 + 6000 == 46000 in dims
    assert 99000 in {v for v, _ in m["B"]["dim_values"]}
    assert m["B"]["dx"][:18] == [5500] * 18
