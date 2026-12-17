"""House-style redraw of a client building shell (any straight-sided outline, e.g. a sloped wall).

Model = DATA/projects/<id>/model.json with an "outline" polygon (CCW, mm) and one entry per floor.
Reuses factory_from_sketch.Builder for the library base drawing, sheet, title block, dimensions,
exit sets (user's Full-set) and evacuation paths; adds polygon walls with mitred corners, windows /
doors on any edge, stairs, goods lift, canopies, fire cabinets and the client's fire lines.

Usage:
    python -m ENGINE.client_redraw.build --model DATA/projects/KH_FACTORY_0821/model.json [--floor 1F]
Writes OUTPUT/DXF/<id>_<floor>.dxf and OUTPUT/DXF/<id>_<floor>_build_report.json
"""
from __future__ import annotations

import argparse
import json
import logging
import math
from pathlib import Path

import ezdxf
import ezdxf.bbox
from ezdxf import xref

from ENGINE.factory_from_sketch.build import (
    ANSI31_IMPERIAL, BASE_DXF, EN, KH, LEGEND, ROOT, YELLOW, Builder)
from ENGINE.factory_from_sketch.geometry import subtract_openings
from ENGINE.pdf_redraw.build import _sheet_number

log = logging.getLogger(__name__)
Pt = tuple[float, float]

EXTRA_LEGEND = [
    ("fire_hose_reel", "TueyaBnøt;GKÁiP½y", "Firefighting cabinet / hose reel"),
    ("fire_line", "", "Fire-fighting line (client drawing)"),
]


def _unit(a: Pt, b: Pt) -> tuple[Pt, float]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    return (dx / L, dy / L), L


def _line_x(p: Pt, d: Pt, q: Pt, e: Pt) -> Pt:
    """Intersection of lines p + t d and q + s e."""
    den = d[0] * e[1] - d[1] * e[0]
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + t * d[0], p[1] + t * d[1])


def point_in_polygon(p: Pt, poly: list[Pt]) -> bool:
    x, y, inside = p[0], p[1], False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def dist_to_segment(p: Pt, a: Pt, b: Pt) -> float:
    (ux, uy), L = _unit(a, b)
    t = max(0.0, min(L, (p[0] - a[0]) * ux + (p[1] - a[1]) * uy))
    return math.hypot(p[0] - a[0] - t * ux, p[1] - a[1] - t * uy)


class ShellBuilder(Builder):
    def __init__(self, doc, model: dict, floor: str):
        model = dict(model)
        fs = json.loads((ROOT / model["emergency_set"]["full_set_from"]).read_text(encoding="utf-8"))
        model["emergency_set"] = {**model["emergency_set"], "full_set": fs["emergency_set"]["full_set"]}
        super().__init__(doc, model)
        self.floor, self.f = floor, model["floors"][floor]
        self.poly: list[Pt] = [tuple(p) for p in model["outline"]["points"]]
        self.edges = model["outline"]["edge_names"]
        self.t = model["walls"]["boundary"]["thickness"]
        self.obstacles: list[tuple[float, float, float, float]] = []   # drawn symbols the exit sets avoid
        self.cross_lines: list[tuple[Pt, Pt]] = []                       # fire lines (crossing ones avoided)
        n = len(self.poly)
        self.u, self.L, self.nout = [], [], []
        for i in range(n):
            u, L = _unit(self.poly[i], self.poly[(i + 1) % n])
            self.u.append(u), self.L.append(L), self.nout.append((u[1], -u[0]))   # CCW -> outward
        h = self.t / 2
        self.mo, self.mi = [], []                       # mitred outer / inner vertices
        for i in range(n):
            j = i - 1
            for sign, out in ((1, self.mo), (-1, self.mi)):
                p = (self.poly[i][0] + sign * h * self.nout[j][0], self.poly[i][1] + sign * h * self.nout[j][1])
                q = (self.poly[i][0] + sign * h * self.nout[i][0], self.poly[i][1] + sign * h * self.nout[i][1])
                out.append(_line_x(p, self.u[j], q, self.u[i]))

    # ------------------------------------------------------------------ helpers
    def edge(self, name: str) -> int:
        return self.edges.index(name)

    def s_of(self, i: int, p: Pt) -> float:
        a = self.poly[i]
        return (p[0] - a[0]) * self.u[i][0] + (p[1] - a[1]) * self.u[i][1]

    def on_edge(self, i: int, s: float, off: float = 0.0) -> Pt:
        a, u, n = self.poly[i], self.u[i], self.nout[i]
        return (a[0] + u[0] * s + n[0] * off, a[1] + u[1] * s + n[1] * off)

    def edge_point(self, name: str, at: float) -> tuple[int, float]:
        """Wall name + coordinate (x on horizontal walls, y otherwise) -> (edge index, s)."""
        i = self.edge(name)
        a, b = self.poly[i], self.poly[(i + 1) % len(self.poly)]
        if abs(a[1] - b[1]) < 1e-6:                    # horizontal edge: 'at' is x
            p = (at, a[1])
        else:                                            # vertical / sloped: 'at' is y
            p = (a[0] + (at - a[1]) * (b[0] - a[0]) / (b[1] - a[1]), at)
        return i, self.s_of(i, p)

    def slope_x(self, y: float) -> float:
        i = self.edge("east")
        a, b = self.poly[i], self.poly[(i + 1) % len(self.poly)]
        return a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])

    def place_xy(self, name: str, target: Pt, sx: float, sy: float, rot: float, layer: str):
        x0, y0, x1, y1 = self.ext(name)
        cx, cy = (x0 + x1) / 2 * sx, (y0 + y1) / 2 * sy
        r = math.radians(rot)
        ins = (target[0] - (cx * math.cos(r) - cy * math.sin(r)), target[1] - (cx * math.sin(r) + cy * math.cos(r)))
        self.report["blocks"][name] = self.report["blocks"].get(name, 0) + 1
        return self.msp.add_blockref(name, ins, dxfattribs={"xscale": sx, "yscale": sy, "zscale": 1,
                                                            "rotation": rot, "layer": layer})

    # ------------------------------------------------------------------ steps
    def prepare(self) -> None:
        super().prepare()
        self.layer("FC-FIRE-LINE", 1, 25)
        self.layer("FC-CANOPY", 8, 13)
        hc = self.m["walls"]["hatch"]
        self.layer(hc["layer"], hc.get("layer_color", 7)).dxf.lineweight = 0     # hatch: no line weight
        if "HIDDEN2" not in self.doc.linetypes:
            self.doc.linetypes.add("HIDDEN2", pattern=[4.0, 2.5, -1.5], description="Hidden __ __")

    def extents(self):
        X, Y = self.X, self.Y
        return (X[0] - 5600, Y[0] - 8200, X[-1] + 7200, Y[-1] + 5800)

    def grid(self) -> None:
        X, Y, S = self.X, self.Y, self.S
        r, th = 4 * S, 2.4 * S
        g = self.m["grid"]
        lay, line = self.grid_style()
        top, bot, left, right = Y[-1] + 4500, Y[0] - 6800, X[0] - 4500, X[-1] + 2600
        for name, x in zip(g["x_names"], X):
            at_bottom = name in g.get("bottom_bubbles", [])
            cy = bot if at_bottom else top
            p0, p1 = ((x, bot + r), (x, Y[-1] + 1500)) if at_bottom else ((x, Y[0] - 1500), (x, top - r))
            self.msp.add_line(p0, p1, dxfattribs=line)
            self.msp.add_circle((x, cy), r, dxfattribs={"layer": lay})
            self.msp.add_text(name, height=th, dxfattribs={"layer": lay}).set_placement(
                (x, cy), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
        for name, y in zip(g["y_names_south_to_north"], Y):
            self.msp.add_line((left + r, y), (right, y), dxfattribs=line)
            self.msp.add_circle((left, y), r, dxfattribs={"layer": lay})
            self.msp.add_text(name, height=th, dxfattribs={"layer": lay}).set_placement(
                (left, y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
        self.count("grid_lines", len(X) + len(Y))

    def column_points(self) -> list[tuple[Pt, float]]:
        """(position, rotation) of every column on this floor; slope columns are turned to the wall."""
        interior = set(self.f["column_lines_interior"])
        ie = self.edge("east")
        a, b = self.poly[ie], self.poly[(ie + 1) % len(self.poly)]
        slope_rot = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) - 90.0
        cx = sum(q[0] for q in self.poly) / len(self.poly)
        cy = sum(q[1] for q in self.poly) / len(self.poly)
        pts = []
        for y in self.Y:
            pts.append(((self.slope_x(y), y), slope_rot))
            for name, x in zip(self.m["grid"]["x_names"], self.X):
                p = (x, y)
                if dist_to_segment(p, a, b) < 1500:                 # on / next to the sloped wall
                    continue
                k = 20.0 / math.hypot(cx - x, cy - y)             # nudge 20 mm towards the middle
                if not point_in_polygon((x + (cx - x) * k, y + (cy - y) * k), self.poly):
                    continue
                on_perimeter = y in (self.Y[0], self.Y[-1]) or x == self.X[0]
                if on_perimeter or name in interior:
                    pts.append((p, 0.0))
        return pts

    def column_size(self) -> float:
        """Side of the column square as drawn (block hatch extent; the C1 centre ticks reach further)."""
        c = self.m["columns"]
        fill = [e for e in self.doc.blocks.get(c["block"]) if e.dxftype() == "HATCH"]
        b = ezdxf.bbox.extents(fill, fast=False) if fill else None
        x0, y0, x1, y1 = (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y) if b and b.has_data else self.ext(c["block"])
        return max(x1 - x0, y1 - y0) * c["scale"]

    def columns(self) -> None:
        c = self.m["columns"]
        pts = self.column_points()
        for p, rot in pts:
            self.place(c["block"], p, scale=c["scale"], rotation=rot, layer="0")
        self.count("columns", len(pts))

    def _column_cut(self, i: int, c: Pt, rot: float, h: float) -> tuple[float, float]:
        """Interval along edge i covered by the (possibly rotated) column square on either wall face,
        so a square-ended wall piece stops at the column without entering it (sloped-wall corners)."""
        r = math.radians(rot)
        ax, ay = math.cos(r), math.sin(r)                 # column local x / y axes in world
        bx, by = -ay, ax
        a, u, nv = self.poly[i], self.u[i], self.nout[i]
        lo, hi = math.inf, -math.inf
        for off in (-self.t / 2, 0.0, self.t / 2):
            # p(s) = a + u s + n off ; local coords l(s) = k s + q along each column axis
            px, py = a[0] + nv[0] * off - c[0], a[1] + nv[1] * off - c[1]
            s0, s1 = -math.inf, math.inf
            for dx, dy in ((ax, ay), (bx, by)):
                k, q = u[0] * dx + u[1] * dy, px * dx + py * dy
                if abs(k) < 1e-12:
                    if abs(q) > h:
                        s0, s1 = math.inf, -math.inf
                    continue
                e0, e1 = sorted(((-h - q) / k, (h - q) / k))
                s0, s1 = max(s0, e0), min(s1, e1)
            if s0 <= s1:
                lo, hi = min(lo, s0), max(hi, s1)
        return lo, hi

    def _piece(self, i: int, s0: float, s1: float, hs: float) -> None:
        h = self.t / 2
        n = len(self.poly)
        o0 = self.mo[i] if s0 <= 1e-6 else self.on_edge(i, s0, h)
        i0 = self.mi[i] if s0 <= 1e-6 else self.on_edge(i, s0, -h)
        o1 = self.mo[(i + 1) % n] if s1 >= self.L[i] - 1e-6 else self.on_edge(i, s1, h)
        i1 = self.mi[(i + 1) % n] if s1 >= self.L[i] - 1e-6 else self.on_edge(i, s1, -h)
        pts = [o0, o1, i1, i0]
        hc = self.m["walls"]["hatch"]
        self.msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": self.m["walls"]["boundary"]["layer"]})
        hatch = self.msp.add_hatch(dxfattribs={"layer": hc["layer"], "color": hc.get("color", 256), "lineweight": 0})
        hatch.set_pattern_fill(hc["pattern"], scale=hs, definition=ANSI31_IMPERIAL)
        hatch.paths.add_polyline_path(pts, is_closed=True)
        self.count("wall_200_pieces")

    def walls_doors_windows(self) -> None:
        """Boundary wall span by span: closed piece + its own hatch between column faces and openings
        (HK Meitai template: the wall stops at each column face, the column's own fill shows in the gap)."""
        S, w, f = self.S, self.m["walls"], self.f
        hc = w["hatch"]
        hs = hc["model_scale"] if "model_scale" in hc else hc["scale_per_sheet_scale"]["200"] * S
        win = self.m["windows"]
        openings = {i: [] for i in range(len(self.poly))}
        self.exits = []
        # windows: (edge, s centre)
        wins = []
        skip, extra = f.get("skip_windows", {}), f.get("extra_windows", {})
        for name, key in (("north", "north_x"), ("south", "south_x"), ("west", "west_y")):
            for at in sorted(set(win[key] + extra.get(name, [])) - set(skip.get(name, []))):
                wins.append(self.edge_point(name, at))
        for y in win["east_bay_mid_y"]:
            wins.append(self.edge_point("east", y))
        sx = win["width"] / win["block_width"]
        for i, s in wins:
            openings[i].append((s - win["width"] / 2, s + win["width"] / 2))
            # sash in the block's local -Y half -> local -Y = outward: flush with the outside wall face
            n_out = self.nout[i]
            rot = (math.degrees(math.atan2(n_out[1], n_out[0])) + 90.0) % 360.0
            self.place_xy(win["block"], self.on_edge(i, s), sx, 1.0, rot, "02-Wall")
            self.count("windows")
        # doors
        for d in f.get("doors", []):
            i, s = self.edge_point(d["wall"], d["at"])
            openings[i].append((s - d["width"] / 2, s + d["width"] / 2))
            c = self.on_edge(i, s)
            u, nout = self.u[i], self.nout[i]
            ang = math.degrees(math.atan2(u[1], u[0]))
            if d["block"] == "Rolling door":
                bw = self.ext("Rolling door")[2] - self.ext("Rolling door")[0]
                horiz = abs(u[1]) < 1e-6
                self.place_xy("Rolling door", c, d["width"] / bw, 1.0, 0.0 if horiz else 90.0, "02-Wall")
                self.count("rolling_doors")
            else:
                # 'Door': opening along local +X (-50..850) at y=0, leaf swings to local +Y.
                # Exit doors open outwards: local +Y = outward normal -> rotation = angle(outward) - 90.
                sc = d["width"] / 900.0
                rot = math.degrees(math.atan2(nout[1], nout[0])) - 90.0
                r = math.radians(rot)
                ox, oy = 400 * sc, 0.0                       # opening centre in block units x scale
                face = (c[0] + nout[0] * self.t / 2, c[1] + nout[1] * self.t / 2)
                ins = (face[0] - (ox * math.cos(r) - oy * math.sin(r)), face[1] - (ox * math.sin(r) + oy * math.cos(r)))
                self.msp.add_blockref("Door", ins, dxfattribs={"xscale": sc, "yscale": sc, "rotation": rot,
                                                               "layer": "02-Wall"})
                self.count("swing_doors")
            if d.get("ramp"):
                rw, rd = d["ramp"]
                o = self.t / 2
                q = [self.on_edge(i, s - rw / 2, o), self.on_edge(i, s + rw / 2, o),
                     self.on_edge(i, s + d["width"] / 2, o + rd), self.on_edge(i, s - d["width"] / 2, o + rd)]
                self.msp.add_lwpolyline(q, close=True, dxfattribs={"layer": "FC-EQUIP"})
                for k in range(1, 4):
                    t_ = o + rd * k / 4
                    self.msp.add_line(self.on_edge(i, s - d["width"] / 2, t_), self.on_edge(i, s + d["width"] / 2, t_),
                                      dxfattribs={"layer": "FC-EQUIP", "color": 8})
                self.count("ramps")
            if d.get("exit"):
                horiz = abs(u[1]) < 1e-6
                self.exits.append((d["id"], c, (1, 0) if horiz else (0, 1), (-nout[0], -nout[1])))
        for se in f.get("stair_exits", []):
            self.exits.append((se["id"], tuple(se["at"]), (1, 0), (0, -1)))
        # column faces: every perimeter column cuts the wall (column face to column face)
        half_c = self.column_size() / 2
        n = len(self.poly)
        for p, rot in self.column_points():
            for i in range(n):
                a = self.poly[i]
                s = self.s_of(i, p)
                off = (p[0] - a[0]) * self.nout[i][0] + (p[1] - a[1]) * self.nout[i][1]
                if abs(off) < 1.0 and -half_c <= s <= self.L[i] + half_c:
                    openings[i].append(self._column_cut(i, p, rot, half_c))
                    self.count("wall_column_cuts")
        for i in range(len(self.poly)):
            for s0, s1 in subtract_openings(0.0, self.L[i], openings[i]):
                if s1 - s0 > 1:
                    self._piece(i, s0, s1, hs)

    def _stair_wall_frame(self, exit_):
        """Exit frame on the outer wall nearest a stair exit: c on the wall centre line, 1.6 m back towards
        the stair from its front line, u along the wall towards the building middle, n into the building."""
        eid, at, _, _ = exit_
        i = min(range(len(self.poly)),
                key=lambda j: dist_to_segment(at, self.poly[j], self.poly[(j + 1) % len(self.poly)]))
        u, nin = self.u[i], (-self.nout[i][0], -self.nout[i][1])
        s = self.s_of(i, at)
        mid = ((self.X[0] + self.X[-1]) / 2, (self.Y[0] + self.Y[-1]) / 2)
        w = self.on_edge(i, s)
        away = 1 if (mid[0] - w[0]) * u[0] + (mid[1] - w[1]) * u[1] >= 0 else -1
        c = self.on_edge(i, s - away * 1600.0)
        self.report.setdefault("stair_symbol_walls", {})[eid] = self.edges[i]
        return (eid, c, (u[0] * away, u[1] * away), nin)

    def emergency_sets(self) -> None:
        """Base Full-set placement; stair exits: Exit sign at the stair, other symbols along the outer wall."""
        fs = self.m["emergency_set"]["full_set"]
        stair_ids = {se["id"] for se in self.f.get("stair_exits", [])}
        doors = [e for e in self.exits if e[0] not in stair_ids]
        stairs = [e for e in self.exits if e[0] in stair_ids]
        all_exits, base_children, base_skip = self.exits, fs["children"], fs["skip_roles"]
        try:
            self.exits = doors
            if doors:
                super().emergency_sets()
            if stairs:
                # Exit sign at the stair opening; the other symbols in one column on the nearest outer
                # wall, starting just past the stair front (user 2026-12-15: "near stair or next to the wall")
                fs["children"] = [k for k in base_children if k["role"] == "exit_sign"]
                self.exits = stairs
                super().emergency_sets()
                fs["children"] = [{**k, "along": abs(k["along"])} for k in base_children
                                  if k["role"] not in ("exit_sign", "fire_hose_reel", "arrow")]
                self.exits = [self._stair_wall_frame(e) for e in stairs]
                super().emergency_sets()
        finally:
            self.exits, fs["children"], fs["skip_roles"] = all_exits, base_children, base_skip

    def stairs_lift_canopies(self) -> None:
        S = self.S
        for st in self.m["stairs"]:
            x0, y0, x1, y1 = st["box"]
            xm, land = (x0 + x1) / 2, y1 - 1300
            self.rect(x0, y0, x1, y1, "01-Wall")
            for dx in (-50, 50):
                self.msp.add_line((xm + dx, y0), (xm + dx, land), dxfattribs={"layer": "01-Wall"})
            for k in range(13):
                y = y0 + k * (land - y0) / 12
                self.msp.add_line((x0, y), (xm - 50, y), dxfattribs={"layer": "0"})
                self.msp.add_line((xm + 50, y), (x1, y), dxfattribs={"layer": "0"})
            q1, q2 = (x0 + xm) / 2, (xm + x1) / 2
            self.msp.add_lwpolyline([(q1, y0 + 200), (q1, land + 650), (q2, land + 650), (q2, y0 + 600)],
                                    dxfattribs={"layer": "0"})
            self.msp.add_solid([(q2 - 150, y0 + 600), (q2 + 150, y0 + 600), (q2, y0 + 250)],
                               dxfattribs={"layer": "0"})
            self.tag((st["kh"], st["en"]), xm, self.Y[-1] + 1900)
            self.count("stairs")
        lf = self.m["lift"]
        x0, y0, x1, y1 = lf["box"]
        self.rect(x0, y0, x1, y1, "01-Wall")
        self.msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": "0"})
        self.msp.add_line((x0, y1), (x1, y0), dxfattribs={"layer": "0"})
        self.tag((lf["kh"], lf["en"]), x1 + 1500, (y0 + y1) / 2)          # east of the lift, clear of exit sets
        for cp in self.f.get("canopies", []):
            x0, y0, x1, y1 = cp["box"]
            if cp["style"] == "overhead":
                self.rect(x0, y0, x1, y1, "FC-CANOPY", linetype="HIDDEN2", ltscale=S)
            else:
                self.rect(x0, y0, x1, y1, "FC-CANOPY")
                vertical = (y1 - y0) > (x1 - x0)
                n = int(((y1 - y0) if vertical else (x1 - x0)) // 300)
                for k in range(1, n):
                    if vertical:
                        y = y0 + k * (y1 - y0) / n
                        self.msp.add_line((x0, y), (x1, y), dxfattribs={"layer": "FC-CANOPY"})
                    else:
                        x = x0 + k * (x1 - x0) / n
                        self.msp.add_line((x, y0), (x, y1), dxfattribs={"layer": "FC-CANOPY"})
            self.count("canopies")
        # one label per canopy kind, next to the first one
        seen = set()
        for cp in self.f.get("canopies", []):
            if cp["en"] in seen:
                continue
            seen.add(cp["en"])
            x0, y0, x1, y1 = cp["box"]
            if x1 < 0:
                self.tag(("", cp["en"]), x0 - 300, (y0 + y1) / 2, h=self.text_h * 0.8, width=3000).dxf.attachment_point = 6
            else:
                self.tag(("", cp["en"]), (x0 + x1) / 2, y1 + 900 if y0 > 0 else y0 - 900, h=self.text_h * 0.8)

    def fire(self) -> None:
        fb = self.m["fire_blocks"]
        for fp in self.f.get("fire_points", []):
            blk = fb[fp["type"]]
            x, y = fp["at"]
            if fp.get("wall") == "north":
                y -= self.t / 2 + 650
            elif fp.get("wall") == "south":
                y += self.t / 2 + 650
            bx0, by0, bx1, by1 = self.ext(blk)
            sc = fb["sizes_mm"][blk] / max(bx1 - bx0, by1 - by0)
            self.place(blk, (x, y), scale=sc, layer="EVAC 1")
            w, h = (bx1 - bx0) * sc / 2, (by1 - by0) * sc / 2
            self.obstacles.append((x - w, y - h, x + w, y + h))      # exit-set symbols keep clear of it
            self.count(fp["type"])
        for line in self.f.get("fire_lines", []):
            self.msp.add_lwpolyline([tuple(p) for p in line], dxfattribs={"layer": "FC-FIRE-LINE"})
            self.cross_lines += [(tuple(a), tuple(b)) for a, b in zip(line, line[1:])]
            self.count("fire_lines")

    def evacuation(self) -> None:
        self.m["evacuation"] = {"segments": self.f["evacuation"], "style": self.m["evacuation_style"],
                                "arrow_pitch": self.m["arrow_pitch"]}
        super().evacuation()

    def labels(self) -> None:
        x, y = self.f["zone_tag"]
        self.tag(("tMbn;plitkmµ", "Production area"), x, y, h=self.text_h * 1.3)

    def dimensions(self) -> None:
        self._dim_shift = (1400.0, 0.0)                       # chains below the south awnings / ramps
        super().dimensions()

    def legend(self):
        """Safety legend = the user's own note (pasted 2026-12-15, asset DXF), copied 1:1 into model
        space far below the plan and shown in the legend viewport at scale = note text height / 2
        (user rule: text height 800 -> viewport 1:400). No English notes on the sheet."""
        lg = self.m.get("legend_note")
        if not lg:
            return self._legend_generated()
        src = ezdxf.readfile(ROOT / lg["asset"])
        ox, oy = lg.get("model_origin", (0.0, -42000.0))
        before = {e.dxf.handle for e in self.msp}
        xref.load_modelspace(src, self.doc)
        new = [e for e in self.msp if e.dxf.handle not in before]
        for e in new:
            e.translate(ox, oy, 0)
        b = ezdxf.bbox.extents(new, fast=False)
        pad = lg.get("pad_mm", 600)
        self.legend_box = (b.extmin.x - pad, b.extmin.y - pad, b.extmax.x + pad, b.extmax.y + pad)
        self.legend_scale = lg["text_height"] / 2
        self.count("legend_note_entities", len(new))
        self.report["legend_note"] = {"asset": lg["asset"], "scale": f"1:{self.legend_scale:g}"}
        self.notes = []                                     # English notes removed (user 2026-12-15)
        return self.legend_box

    def _legend_generated(self):
        S, es = self.S, self.m["emergency_set"]
        ox, oy = 0.0, -40000.0
        h = self.text_h
        cell_w, row_h = 11000.0, 3400.0
        t = self.msp.add_mtext(r"{\fLimon R1 L|b0|i0|c0|p2;smÁal;³}" + r"\P{" + EN + "Legend}",
                               dxfattribs={"layer": "EVAC 1", "char_height": h * 1.3, "attachment_point": 4})
        t.dxf.insert = (ox + 300, oy + row_h)
        items = LEGEND + EXTRA_LEGEND
        for i, (key, kh, en) in enumerate(items):
            c, r = i % 4, i // 4
            x = ox + 5000 + c * cell_w
            y = oy + row_h * (1.5 - r)
            if key == "route":
                for dy in (-450, 450):
                    self.msp.add_line((x - 1000, y + dy), (x + 1000, y + dy), dxfattribs=dict(YELLOW))
                self.place(es["blocks"]["arrow"], (x, y), height=600, rotation=90, layer="EVAC 1")
            elif key == "fire_line":
                self.msp.add_line((x - 1000, y), (x + 1000, y), dxfattribs={"layer": "FC-FIRE-LINE"})
            elif key == "exit_sign":
                self.place(es["blocks"][key], (x, y), width=es["paper_height_mm"]["exit_sign_width"] * S * 0.6,
                           layer="EVAC 1")
            else:
                rot = 90 if key == "arrow" else 0
                self.place(es["blocks"][key], (x, y), height=es["paper_height_mm"][key] * S, rotation=rot,
                           layer="EVAC 1")
            body = ("{" + KH + kh + r"\P" + EN + en + "}") if kh else ("{" + EN + en + "}")
            m = self.msp.add_mtext(body, dxfattribs={"layer": "EVAC 1", "char_height": h, "attachment_point": 4})
            m.dxf.insert = (x + 1700, y)
        rows = (len(items) + 3) // 4
        self.legend_box = (ox, oy + row_h * (2 - rows), ox + 5000 + 4 * cell_w, oy + 2 * row_h)
        self.notes = self.f["notes"]
        return self.legend_box


def build(model_path: Path, floor: str, base: Path = BASE_DXF, out_dir: Path = ROOT / "OUTPUT" / "WORK" / "dxf") -> Path:
    model = json.loads(model_path.read_text(encoding="utf-8"))
    log.info("loading base %s", base.name)
    doc = ezdxf.readfile(base)
    p = model["project"]
    model["project"] = {**p, "title_kh": model["floors"][floor]["title_kh"],
                        "sheet_no": model["floors"][floor]["sheet_no"]}
    b = ShellBuilder(doc, model, floor)
    b.prepare()
    b.fit_scale()
    b.grid()
    b.columns()
    b.walls_doors_windows()
    b.stairs_lift_canopies()
    b.fire()
    b.emergency_sets()
    b.evacuation()
    b.labels()
    b.dimensions()
    b.legend()
    b.sheet()
    _sheet_number(b)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"{p['id']}_{floor}"
    out = out_dir / f"{name}.dxf"
    doc.saveas(out)
    b.report["model"] = str(model_path.relative_to(ROOT))
    b.report["floor"] = floor
    (out_dir / f"{name}_build_report.json").write_text(json.dumps(b.report, indent=1), encoding="utf-8")
    log.info("wrote %s  %s", out, b.report["counts"])
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--floor", action="append", help="floor key (default: every floor)")
    ap.add_argument("--base", type=Path, default=BASE_DXF)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    model = json.loads(a.model.read_text(encoding="utf-8"))
    for fl in a.floor or list(model["floors"]):
        build(a.model.resolve(), fl, a.base.resolve())


if __name__ == "__main__":
    main()
