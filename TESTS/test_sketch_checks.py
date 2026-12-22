"""Checks of a drawing against the sketch reading form: a correct plan passes, each known mistake is caught."""
import copy

import ezdxf
import pytest

from ENGINE.house_style.block_registry import load, role_of
from ENGINE.new_factory.build import SYM, YELLOW
from ENGINE.qc.sketch_checks import run_checks, segment_hits

COLUMN = "សសរដែក"
# 4 x 3 bays of 6 m; sketch line y=1 is the top wall, as on Lis's sketches
MODEL = {"buildings": [{"id": "A", "origin": [0, 0], "annex_rects": [[6000, 18000, 12000, 21000]],
                        "grid": {"x": "4@6000", "y": "3@6000", "x_names": ["1", "2", "3", "4", "5"],
                                 "y_names": ["4", "3", "2", "1"]}}],
         "dynamic_inserts": [{"block": "Linking line", "at": [4000, y]} for y in (7000, 10000)]}
FORM = {"buildings": {"A": {
    "pages": [{"page": 1, "x_grows": "right", "y_grows": "down", "unread": []}],
    "rooms": [{"page": 1, "en": "CAD office", "x": ["2", "3"], "side": "outside"},
              {"page": 1, "en": "Cutting", "x": ["4", "5"], "y": ["1", "4"], "side": "inside"}],
    "counts": [{"page": 1, "block": "Linking line", "count": 2}]}}}


def drawing(symbol="EMERGENCY LIGHT", symbol_at=(3000, 17200), route_y=(15900, 13900), office=(9000, 19500), rack=(20000, 9000)):
    doc = ezdxf.new()
    msp = doc.modelspace()
    for name, w, h in ((symbol, 800, 800), (COLUMN, 300, 300), ("Rack", 2000, 1000)):
        doc.blocks.new(name).add_lwpolyline([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], close=True)
    for x in range(0, 24001, 6000):
        for y in range(0, 18001, 6000):
            msp.add_blockref(COLUMN, (x, y))
    msp.add_blockref(symbol, symbol_at)
    msp.add_blockref("Rack", rack)
    for y in route_y:
        msp.add_line((1500, y), (22500, y), dxfattribs=dict(YELLOW))
    msp.add_mtext("CAD office").dxf.insert = office
    msp.add_mtext("Cutting").dxf.insert = (21000, 9000)
    msp.add_text("Emergency light", dxfattribs={"insert": (90000, 0)})
    return doc


def failed(doc, model=MODEL, form=FORM):
    return {c.name.split(": ")[1] for c in run_checks(doc, model, form) if not c.passed}


def test_correct_plan_passes():
    assert failed(drawing()) == set()


@pytest.mark.parametrize("change, check", [
    ({"symbol_at": (24500, 17200)}, "symbols_inside_building"),        # exit set ran past the corner
    ({"route_y": (17700, 13900)}, "route_offset_from_wall"),
    ({"route_y": (17000, 13900)}, "route_lines_clear"),                # through the symbol at the wall
    ({"office": (9000, 15000)}, "rooms_match_sketch"),                 # annex room drawn inside grid 1
    ({"office": (15000, 19500)}, "rooms_match_sketch"),                # right side, wrong bay
    ({"rack": (18000, 6000)}, "equipment_clear_of_columns"),
    ({"symbol": "A$C30A24CF6"}, "symbols_in_legend"),                  # switch used, legend explains the light
])
def test_each_mistake_is_caught(change, check):
    assert check in failed(drawing(**change))


def test_sewing_block_copied_along_the_line_is_caught():
    model = copy.deepcopy(MODEL)
    model["dynamic_inserts"].append({"block": "Linking line", "at": [9000, 7000]})
    assert failed(drawing(), model) == {"block_counts_match_sketch"}


def test_missing_form_page_direction_and_unknown_grid_fail():
    assert failed(drawing(), form={}) == {"reading_form_exists"}
    form = copy.deepcopy(FORM)
    form["buildings"]["A"]["pages"][0].pop("y_grows")
    assert failed(drawing(), form=form) == {"page_direction_recorded"}
    form = copy.deepcopy(FORM)
    form["buildings"]["A"]["rooms"][0]["x"] = ["2", "9"]
    assert failed(drawing(), form=form) == {"rooms_match_sketch"}


def test_segment_hits():
    r = (0, 0, 10, 10)
    assert segment_hits((-5, 5), (15, 5), r) and segment_hits((-5, -5), (15, 15), r)
    assert not segment_hits((-5, 12), (15, 12), r) and not segment_hits((-5, 5), (-2, 5), r)


def test_generator_symbols_have_the_meaning_in_the_registry():
    want = {"alarm": "fire_alarm", "extinguisher": "fire_extinguisher", "first_aid": "first_aid",
            "light": "emergency_light", "hose": "hose_reel", "exit": "exit_sign", "arrow": "evacuation_arrow"}
    assert {k: role_of(v[0]) for k, v in SYM.items()} == want
    assert all(e["status"] in {"APPROVED", "SOURCE", "INFERRED"} for e in load().values())
