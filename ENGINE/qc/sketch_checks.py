"""Check a new-factory DXF against the sketch reading form, before anyone is shown the drawing.

The reading form (DATA/projects/<ID>/sketch_reading.json) is written from the sketch, page by page, BEFORE the
model. Checking against the model alone would only repeat a misreading. Form layout: KNOWLEDGE/SKETCH_READING_FORM.md.

Geometry is read from the DXF. Dynamic blocks are added later by AutoCAD (place_dynamic.py), so for those only the
number of inserts in the model is checked, not their final outline.

Usage (project root):
    python -m ENGINE.qc.sketch_checks --model DATA/projects/<ID>/model.json \
        --reading DATA/projects/<ID>/sketch_reading.json --dxf OUTPUT/WORK/dxf/<ID>.dxf
Exit code 1 when a CRITICAL or MAJOR check fails.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import ezdxf
from ezdxf import bbox
from ezdxf.document import Drawing

from ENGINE.factory_from_sketch.geometry import cumulative
from ENGINE.house_style.block_registry import load, role_of
from ENGINE.new_factory.build import YELLOW, spacing

HALF_WALL = 100.0
ROUTE_OFFSET = 1000.0            # route edge to inner wall face (LESSONS 22-12-2026: at least 1 m)
TOL = 1.0
SYMBOL_ROLES = {"fire_alarm", "fire_extinguisher", "first_aid", "emergency_light", "electrical_switch",
                "smoke_detector", "hose_reel"}
NOT_OBSTACLES = {"evacuation_arrow", "exit_sign", "exit_door", "steel_column", "smoke_detector"}

Rect = tuple[float, float, float, float]


@dataclass
class Check:
    name: str
    severity: str                # CRITICAL / MAJOR / MINOR
    passed: bool
    detail: str = ""
    data: list = field(default_factory=list)


def _in(p, r: Rect, margin: float = 0.0) -> bool:
    return r[0] + margin <= p[0] <= r[2] - margin and r[1] + margin <= p[1] <= r[3] - margin


def _overlap(a: Rect, b: Rect) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) > TOL and min(a[3], b[3]) - max(a[1], b[1]) > TOL


def segment_hits(p, q, r: Rect) -> bool:
    """True when segment p-q passes through the inside of rectangle r (Liang-Barsky)."""
    t0, t1 = 0.0, 1.0
    for d, s, lo, hi in ((q[0] - p[0], p[0], r[0] + TOL, r[2] - TOL), (q[1] - p[1], p[1], r[1] + TOL, r[3] - TOL)):
        if abs(d) < 1e-9:
            if not lo < s < hi:
                return False
            continue
        a, b = sorted(((lo - s) / d, (hi - s) / d))
        t0, t1 = max(t0, a), min(t1, b)
    return t0 < t1


class Building:
    """Grid positions and outer rectangle of one building in the model."""

    def __init__(self, b: dict):
        ox, oy = b["origin"]
        self.model = b
        self.xs = [ox + v for v in cumulative(spacing(b["grid"]["x"]))]
        self.ys = [oy + v for v in cumulative(spacing(b["grid"]["y"]))]
        self.x = dict(zip(map(str, b["grid"]["x_names"]), self.xs))
        self.y = dict(zip(map(str, b["grid"]["y_names"]), self.ys))
        self.rect: Rect = (self.xs[0], self.ys[0], self.xs[-1], self.ys[-1])
        self.annexes: list[Rect] = [tuple(r) for r in b.get("annex_rects", [])]
        pad = 15000.0                                    # Exit signs and annexes around the building
        self.area: Rect = (self.rect[0] - pad, self.rect[1] - pad, self.rect[2] + pad, self.rect[3] + pad)

    def span(self, names: list, axis: dict) -> tuple[float, float]:
        missing = [n for n in names if str(n) not in axis]
        if missing:
            raise KeyError(f"grid {missing} is not in the model")
        v = [axis[str(n)] for n in names]
        return min(v), max(v)


def _box(e) -> Rect | None:
    bb = bbox.extents([e], fast=True)
    return (bb.extmin.x, bb.extmin.y, bb.extmax.x, bb.extmax.y) if bb.has_data else None


def _centre(r: Rect):
    return (r[0] + r[2]) / 2, (r[1] + r[3]) / 2


def check_building(doc: Drawing, b: Building, dynamic: list[dict], reading: dict) -> list[Check]:
    msp = doc.modelspace()
    inserts = []
    for e in msp.query("INSERT"):
        box = _box(e)                       # outline, not insert point: some blocks have a far base point
        if box and _in(_centre(box), b.area):
            inserts.append((e.dxf.name, box))
    routes = [((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)) for e in msp.query("LINE")
              if e.dxf.get("true_color") == YELLOW["true_color"] and _in(e.dxf.start, b.area)]
    out: list[Check] = []

    # 1. symbols inside the walls
    bad = []
    for name, box in inserts:
        if load().get(name, {}).get("place") != "inside" or role_of(name) not in SYMBOL_ROLES:
            continue
        rooms = [b.rect, *b.annexes]
        if not any(_in((box[0], box[1]), r, HALF_WALL - TOL) and _in((box[2], box[3]), r, HALF_WALL - TOL) for r in rooms):
            bad.append({"block": name, "role": role_of(name), "at": [round(v) for v in _centre(box)]})
    out.append(Check("symbols_inside_building", "CRITICAL", not bad, f"{len(bad)} symbols outside or on a wall", bad))

    # 2. evacuation route set in from the boundary wall (lines that run along a wall; a route may meet a wall at a door)
    bad = []
    x0, y0, x1, y1 = b.rect
    need = HALF_WALL + b.model.get("route_offset", ROUTE_OFFSET)
    for p, q in routes:
        if abs(p[1] - q[1]) <= abs(p[0] - q[0]):
            gap = min(abs(v - w) for v in (p[1], q[1]) for w in (y0, y1))
        else:
            gap = min(abs(v - w) for v in (p[0], q[0]) for w in (x0, x1))
        if gap < need - TOL:
            bad.append({"line": [p, q], "gap_to_wall_face": round(gap - HALF_WALL)})
    out.append(Check("route_offset_from_wall", "MAJOR", not bad, f"{len(bad)} of {len(routes)} route lines too close", bad))

    # 3. route lines do not cross symbols, equipment or doors swung into them
    bad = [{"block": n, "at": [round(v) for v in _centre(box)]} for n, box in inserts
           if role_of(n) not in NOT_OBSTACLES and not n.startswith("Exit Door")
           and any(segment_hits(p, q, box) for p, q in routes)]
    out.append(Check("route_lines_clear", "MAJOR", not bad, f"{len(bad)} blocks crossed by a route line", bad))

    # 4. rooms on the right side of the outer grid and between the right grid lines
    labels = [(t.plain_text(), (t.dxf.insert.x, t.dxf.insert.y)) for t in msp.query("MTEXT") if _in(t.dxf.insert, b.area)]
    bad = []
    for room in reading.get("rooms", []):
        found = [at for text, at in labels if " ".join(room["en"].lower().split()) in " ".join(text.lower().split())]
        if not found:
            bad.append({"room": room["en"], "page": room["page"], "problem": "label not in the drawing"})
            continue
        try:
            spans = [b.span(room["x"], b.x) if room.get("x") else None, b.span(room["y"], b.y) if room.get("y") else None]
        except KeyError as err:
            bad.append({"room": room["en"], "page": room["page"], "problem": err.args[0]})
            continue

        def fits(at) -> bool:
            if _in(at, b.rect) != (room["side"] == "inside"):
                return False
            return all(s is None or s[0] - TOL <= at[i] <= s[1] + TOL for i, s in enumerate(spans))

        if not any(map(fits, found)):
            bad.append({"room": room["en"], "page": room["page"], "problem": f"should be {room['side']}, grid x {room.get('x')} y {room.get('y')}",
                        "drawn_at": [[round(v) for v in at] for at in found]})
    out.append(Check("rooms_match_sketch", "CRITICAL", not bad, f"{len(bad)} of {len(reading.get('rooms', []))} rooms wrong", bad))

    # 5. block counts from the sketch ("x6"): one sewing line = one block
    bad = []
    for want in reading.get("counts", []):
        got = sum(n == want["block"] for n, _ in inserts) + sum(
            it["block"] == want["block"] and _in(it["at"], b.area) for it in dynamic)
        if got != want["count"]:
            bad.append({**want, "drawn": got})
    out.append(Check("block_counts_match_sketch", "CRITICAL", not bad, f"{len(bad)} counts differ", bad))

    # 6. equipment standing on a column: allowed only because Lis sees the list
    cols = [box for n, box in inserts if role_of(n) == "steel_column"]
    bad = [{"block": n, "at": [round(v) for v in _centre(box)]} for n, box in inserts
           if role_of(n) != "steel_column" and role_of(n) not in SYMBOL_ROLES | NOT_OBSTACLES | {"person"}
           and not n.startswith("Exit Door") and any(_overlap(box, c) for c in cols)]
    out.append(Check("equipment_clear_of_columns", "MINOR", not bad, f"{len(bad)} blocks on a column", bad))

    # 7. every safety symbol on the plan is known and explained in the legend text
    all_text = " ".join(t.plain_text().lower() for t in msp.query("MTEXT")) + " " + " ".join(
        t.dxf.text.lower() for t in msp.query("TEXT"))
    used = {n for n, _ in inserts if role_of(n) in SYMBOL_ROLES}
    bad = [{"block": n, "role": role_of(n), "legend_text": load()[n]["legend"]} for n in sorted(used)
           if load()[n]["legend"].lower() not in all_text]
    out.append(Check("symbols_in_legend", "MINOR", not bad, f"{len(bad)} symbols without a legend entry", bad))
    return out


def check_reading(reading: dict) -> list[Check]:
    """The form itself: each page has its direction, and what could not be read is listed for Lis."""
    pages = reading.get("pages", [])
    bad = [p.get("page") for p in pages if not p.get("x_grows") or not p.get("y_grows")]
    used = {r["page"] for r in reading.get("rooms", [])} | {c["page"] for c in reading.get("counts", [])}
    bad += sorted(used - {p.get("page") for p in pages})
    unread = [{"page": p["page"], "unread": u} for p in pages for u in p.get("unread", [])]
    return [Check("page_direction_recorded", "CRITICAL", bool(pages) and not bad, f"pages without a direction: {bad}"),
            Check("nothing_unread", "MINOR", not unread, f"{len(unread)} words to ask Lis about", unread)]


def run_checks(doc: Drawing, model: dict, readings: dict) -> list[Check]:
    """readings: {"buildings": {<building id>: form}}; a building without a form fails."""
    out: list[Check] = []
    for i, b in enumerate(model["buildings"]):
        bid = str(b.get("id", i))
        form = readings.get("buildings", {}).get(bid)
        if form is None:
            out.append(Check(f"{bid}: reading_form_exists", "CRITICAL", False, "no sketch reading form for this building"))
            continue
        for c in [*check_reading(form), *check_building(doc, Building(b), model.get("dynamic_inserts", []), form)]:
            c.name = f"{bid}: {c.name}"
            out.append(c)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--reading", type=Path, required=True)
    ap.add_argument("--dxf", type=Path, required=True)
    ap.add_argument("--out", type=Path, help="write the full result as JSON")
    a = ap.parse_args(argv)
    model, reading = (json.loads(p.read_text(encoding="utf-8")) for p in (a.model, a.reading))
    checks = run_checks(ezdxf.readfile(a.dxf), model, reading)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps([asdict(c) for c in checks], indent=1, ensure_ascii=False), encoding="utf-8")
    for c in checks:
        print(f"{'ok  ' if c.passed else 'FAIL'} {c.severity:8} {c.name}: {c.detail}")
        for row in [] if c.passed else c.data[:10]:
            print("       ", json.dumps(row, ensure_ascii=False))
    blocking = [c for c in checks if not c.passed and c.severity != "MINOR"]
    print(f"{len(checks)} checks, {len(blocking)} blocking, {sum(not c.passed for c in checks) - len(blocking)} to list for Lis")
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
