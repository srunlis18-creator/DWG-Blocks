"""Build the factory production-building drawing (DXF) from an approved/assumed model JSON.

Base drawing = a COPY of the user's library DWG "Name Production in Factory" (converted to DXF):
it already holds the house blocks (steel, Rolling door, window, Door, Exit, LE, Alarm, ...),
the area-name tags, the dimstyles and the A3 layouts with the SHEET title block.
The library model space is cleared; layouts other than the production sheet are removed.

Usage:
    python -m ENGINE.factory_from_sketch.build --model DATA/projects/IMG1787/model.json
Writes OUTPUT/DXF/<id>_production.dxf and OUTPUT/DXF/<id>_build_report.json
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import re
from pathlib import Path

import ezdxf
from ezdxf import bbox
from ezdxf.document import Drawing

from ENGINE.factory_from_sketch.geometry import (
    arrows, centred_insert, choose_scale, corridor_outline, corridor_rects, cumulative,
    distances_to_exits, split_network, subtract_openings)

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
BASE_DXF = ROOT / "OUTPUT" / "WORK" / "dwg2dxf" / "Name_Production_in_Factory.dxf"

# ANSI31 as AutoCAD draws it when MEASUREMENT=0 (acad.pat, 0.125 spacing): house hatch scales
# (700 / 1000) only give the house look with this definition.
ANSI31_IMPERIAL = [[45.0, (0.0, 0.0), (-0.0883883476, 0.0883883476), []]]

KH = r"\fLimon S1 L|b0|i0|c0|p2;"
EN = r"\fTimes New Roman|b0|i0|c0|p18;"

# Tags not in the "Name Production" library: Khmer composed from strings used in our own
# Kniteracy sheets (kariyal½y = office, rdæ)al = admin, plitkmµ = production,
# BinitüKuNPaB = quality inspection, Rckecj = exit). Status INFERRED.
EXTRA_TAGS = {
    "admin_office": ("kariyal½yrdæ)al", "Admin Office"),
    "qc_office": ("kariyal½yBinitüKuNPaB", "QC Office"),
    "pd_office": ("kariyal½yplitkmµ", "PD Office"),
}
LEGEND = [  # (block key, Khmer (Limon S1 L), English) - wording from Kniteracy R04 legend
    ("electrical_switch", "DIsugT½rGKÁisnI", "Electrical switch"),
    ("fire_extinguisher", "bMBg;Bnøt;GKÁiP½y", "Fire extinguisher"),
    ("fire_alarm", "saEr:nGasnñ", "Emergency alarm"),
    ("emergency_light", "GMBUlGasnñ", "Emergency light"),
    ("first_aid", "RbGb;seRgÁaHbzm", "First aid kit"),
    ("arrow", "TisedACemøós", "Evacuate direction"),
    ("exit_sign", "Rckecj", "Exit"),
    ("route", "pøÚvCemøós", "Evacuation path"),
]


# House yellow (Kniteracy DWG): evacuation-path edges and production-zone outlines
YELLOW = {"layer": "0", "color": 40, "true_color": 0xF8D731, "lineweight": 13}


class Builder:
    dim_right = (4700.0, 6500.0)        # Y chain / overall offsets from the east wall (mm)
    def __init__(self, doc: Drawing, model: dict):
        self.doc, self.m = doc, model
        self.msp = doc.modelspace()
        self.report: dict = {"blocks": {}, "counts": {}, "assumptions": []}
        self._ext: dict[str, tuple[float, float, float, float]] = {}
        g = model["grid"]
        self.X = cumulative(g["x_spacing"])
        self.Y = cumulative(g["y_spacing"])           # F .. A (south to north)
        self.xn = dict(zip(g["x_names"], self.X))
        self.yn = dict(zip(g["y_names_south_to_north"], self.Y))
        self.S = 250                                    # replaced by fit_scale()
        self.wall_rects: list[tuple[float, float, float, float]] = []   # internal partition pieces
        self.zone_rects: list[tuple[float, float, float, float]] = []

    # ------------------------------------------------------------------ utilities
    def count(self, key: str, n: int = 1) -> None:
        self.report["counts"][key] = self.report["counts"].get(key, 0) + n

    def ext(self, name: str) -> tuple[float, float, float, float]:
        if name not in self._ext:
            if name not in self.doc.blocks:
                raise KeyError(f"block {name!r} missing from base drawing")
            b = bbox.extents(self.doc.blocks.get(name), fast=False)
            self._ext[name] = (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)
        return self._ext[name]

    def place(self, name: str, target, *, height: float | None = None, width: float | None = None,
              scale: float | None = None, rotation: float = 0.0, layer: str = "0", **attrs):
        """Insert a block so its geometry centre lands on target (handles far base points)."""
        x0, y0, x1, y1 = self.ext(name)
        if scale is None:
            scale = height / (y1 - y0) if height else width / (x1 - x0)
        ins = centred_insert(target, ((x0 + x1) / 2, (y0 + y1) / 2), scale, rotation)
        e = self.msp.add_blockref(name, ins, dxfattribs={
            "xscale": scale, "yscale": scale, "zscale": abs(scale), "rotation": rotation, "layer": layer,
            **attrs})
        self.report["blocks"][name] = self.report["blocks"].get(name, 0) + 1
        return e

    def layer(self, name: str, color: int, lw: int = -3, plot: bool = True, linetype: str = "Continuous"):
        if not self.doc.layers.has_entry(name):
            self.doc.layers.add(name, color=color, lineweight=lw, linetype=linetype)
        lay = self.doc.layers.get(name)
        if not plot:
            lay.dxf.plot = 0
        return lay

    def grid_style(self) -> tuple[str, dict]:
        """Grid layer + line attributes. House rule (user, reconfirmed 2026-12-15): grid on DEFPOINTS (never
        plotted), drawn light grey ACI 9 DASHDOT so it is easy to see on screen. Model keys: layer, color,
        linetype, ltscale."""
        g = self.m["grid"]
        lay = g.get("layer", "DEFPOINTS")
        if lay != "DEFPOINTS":
            L = self.layer(lay, g.get("color", 9), g.get("lineweight", 13))
            L.color, L.dxf.plot = g.get("color", 9), 1
        line = {"layer": lay}
        if g.get("color") is not None:
            line["color"] = g["color"]                      # entity colour: DEFPOINTS layer colour stays as is
        if g.get("linetype"):
            line.update(linetype=g["linetype"], ltscale=g.get("ltscale", 300))   # PSLTSCALE 1, LTSCALE 0.001
        return lay, line

    def rect(self, x0, y0, x1, y1, layer, **attrs):
        return self.msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True,
                                       dxfattribs={"layer": layer, **attrs})

    def rounded_rect(self, x0, y0, x1, y1, r, attrs=None):
        b = math.tan(math.radians(90) / 4)
        pts = [(x0 + r, y0, 0), (x1 - r, y0, b), (x1, y0 + r, 0), (x1, y1 - r, b), (x1 - r, y1, 0),
               (x0 + r, y1, b), (x0, y1 - r, 0), (x0, y0 + r, b)]
        self.zone_rects.append((x0, y0, x1, y1))
        return self.msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs=dict(attrs or YELLOW))

    def tag(self, key_or_pair, x, y, h=None, layer="EVAC 1", width=None):
        kh, en = self.tags[key_or_pair] if isinstance(key_or_pair, str) else key_or_pair
        h = h or self.text_h
        body = (r"\pxqc;{" + KH + kh + r"\P" + EN + en + "}") if kh else (r"\pxqc;{" + EN + en + "}")
        auto_w = (max(len(en), 0.6 * len(kh)) * 0.6 + 2) * h        # one line per language
        t = self.msp.add_mtext(body, dxfattribs={"layer": layer, "char_height": h,
                                                 "attachment_point": 5, "width": max(width or 0, auto_w)})
        t.dxf.insert = (x, y)
        self.count("tags")
        return t

    # ------------------------------------------------------------------ steps
    def prepare(self) -> None:
        """Clear the library model space and keep only the production layout."""
        lib = self.library_tags()
        for e in list(self.msp):
            self.msp.delete_entity(e)
        for name in [lay.name for lay in self.doc.layouts if lay.name not in ("Model", self.m["sheet"]["layout"])]:
            self.doc.layouts.delete(name)
        self.tags = {**lib, **EXTRA_TAGS}
        for name, col, lw in [("02-Wall", 7, 13), ("01-Wall", 7, 5), ("00", 7, 5), ("EVAC 1", 7, -3),
                              ("FC-DIM", 7, -3), ("FC-EQUIP", 7, -3)]:
            self.layer(name, col, lw)
        self.layer("DEFPOINTS", 7, plot=False)
        if "FC_EVAC" not in self.doc.linetypes:
            self.doc.linetypes.add("FC_EVAC", pattern=[4.5, 3.0, -1.5], description="Evac route __ __")
        self.layer("FC-EVAC-ROUTE", 3, 30)
        self.thin_symbol_layers()

    def thin_symbol_layers(self) -> None:
        """Safety symbols plot hairline (user 2026-12-15: 'emergency block doesn't have much line weight').
        Block contents are ByLayer on 0 / their own layers, so the insert layer (EVAC 1) and every layer used
        inside the symbol blocks get lineweight 0.00 mm (was Default = 0.25 mm on the plot)."""
        names = set(self.m.get("emergency_set", {}).get("blocks", {}).values())
        for k in self.m.get("emergency_set", {}).get("full_set", {}).get("children", []):
            names.add(k["block"])
        names |= {"kkuk", "Smoke", "hom"}
        layers, todo, seen = {"EVAC 1"}, [n for n in names if n in self.doc.blocks], set()
        while todo:
            n = todo.pop()
            if n in seen:
                continue
            seen.add(n)
            for e in self.doc.blocks.get(n):
                layers.add(e.dxf.layer)
                if e.dxftype() == "INSERT" and e.dxf.name in self.doc.blocks:
                    todo.append(e.dxf.name)
        layers.discard("0")                  # 0 already 0.00 mm in the base; keep it untouched
        for name in sorted(layers):
            if self.doc.layers.has_entry(name):
                self.doc.layers.get(name).dxf.lineweight = 0
        self.report["thin_symbol_layers"] = sorted(layers)

    def library_tags(self) -> dict[str, tuple[str, str]]:
        """Area tags from the user's 'Name Production in Factory' model space: key -> (Khmer, English)."""
        out = {}
        for e in self.msp.query("MTEXT"):
            kh = re.search(r"\\fLimon S1 L\|[^;]*;(?:\\C\d+;)*([^\\{}]+)", e.text)
            en = re.search(r"\\fTimes New Roman\|[^;]*;(?:\\C\d+;)*(?: \\C\d+;)?([^\\{}]+)\}?\s*$", e.text)
            if kh and en:
                english = en.group(1).strip()
                out[re.sub(r"\W+", "_", english.lower()).strip("_")] = (kh.group(1).strip(), english)
        log.info("library tags: %d (%s ...)", len(out), ", ".join(list(out)[:6]))
        return out

    def fit_scale(self) -> None:
        sh = self.m["sheet"]
        x0, y0, x1, y1 = self.extents()
        self.S = choose_scale(x1 - x0, y1 - y0, tuple(sh["usable_paper_mm"]), sh["scales"])
        self.text_h = sh["text_factor"] * self.S
        self.report["scale"] = f"1:{self.S}"
        self.report["tag_text_height"] = self.text_h
        log.info("sheet scale 1:%d, tag height %.0f", self.S, self.text_h)

    def extents(self):
        """Drawing extents incl. dimensions/bubbles (depends on S only through margins)."""
        X, Y = self.X, self.Y
        return (X[0] - 5600, Y[0] - 5400, X[-1] + 7200, Y[-1] + 5600)

    def grid(self) -> None:
        X, Y, S = self.X, self.Y, self.S
        r, th = 4 * S, 2.4 * S
        lay, line = self.grid_style()
        top, bot, left, right = Y[-1] + 4500, Y[0] - 2600, X[0] - 4500, X[-1] + 2600
        for name, x in zip(self.m["grid"]["x_names"], X):
            self.msp.add_line((x, bot), (x, top - r), dxfattribs=line)
            self.msp.add_circle((x, top), r, dxfattribs={"layer": lay})
            self.msp.add_text(name, height=th, dxfattribs={"layer": lay}).set_placement(
                (x, top), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
        for name, y in zip(self.m["grid"]["y_names_south_to_north"], Y):
            self.msp.add_line((left + r, y), (right, y), dxfattribs=line)
            self.msp.add_circle((left, y), r, dxfattribs={"layer": lay})
            self.msp.add_text(name, height=th, dxfattribs={"layer": lay}).set_placement(
                (left, y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
        self.count("grid_lines", len(X) + len(Y))

    def columns(self) -> None:
        c = self.m["columns"]
        for x in self.X:
            for y in self.Y:
                self.place(c["block"], (x, y), scale=1.0, rotation=c["rotation_deg"])
        self.count("columns", len(self.X) * len(self.Y))

    def wall(self, a: float, b: float, at: float, horizontal: bool, t: float, layer: str, hscale: float,
             openings: list[tuple[float, float]]):
        for p0, p1 in subtract_openings(a, b, openings):
            if horizontal:
                pts = [(p0, at - t / 2), (p1, at - t / 2), (p1, at + t / 2), (p0, at + t / 2)]
            else:
                pts = [(at - t / 2, p0), (at + t / 2, p0), (at + t / 2, p1), (at - t / 2, p1)]
            self.msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})
            if layer != "02-Wall":
                xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                self.wall_rects.append((min(xs), min(ys), max(xs), max(ys)))
            h = self.msp.add_hatch(dxfattribs={"layer": self.m["walls"]["hatch"].get("layer", "00"), "lineweight": 0})
            h.set_pattern_fill("ANSI31", scale=hscale, definition=ANSI31_IMPERIAL)
            h.paths.add_polyline_path(pts, is_closed=True)
            self.count(f"wall_{int(t)}_pieces")

    def walls_doors_windows(self) -> None:
        X, Y, S = self.X, self.Y, self.S
        w = self.m["walls"]
        tb, ti = w["boundary"]["thickness"], w["internal"]["thickness"]
        hs200 = w["hatch"]["scale_per_sheet_scale"]["200"] * S
        hs100 = w["hatch"]["scale_per_sheet_scale"]["100"] * S
        rd = "Rolling door"
        x0r, _, x1r, _ = self.ext(rd)
        dh = (x1r - x0r) / 2                                 # half rolling-door width (1720)
        wh = (self.ext("window")[2] - self.ext("window")[0]) / 2
        self.exits = []                                       # (id, door centre, wall dir, inward normal)
        sides = {"F": (Y[0], True, (0, 1)), "A": (Y[-1], True, (0, -1)),
                 "1": (X[0], False, (1, 0)), "11": (X[-1], False, (-1, 0))}
        doors = {k: [] for k in sides}
        for e in self.m["exits"]:
            at = e.get("at_x", e.get("at_y"))
            doors[e["wall"]].append(at)
            at_line, horiz, n = sides[e["wall"]]
            c = (at, at_line) if horiz else (at_line, at)
            self.exits.append((e["id"], c, (1, 0) if horiz else (0, 1), n))
        for side, (at_line, horiz, n) in sides.items():
            lines = X if horiz else Y
            span = (X[0] - tb / 2, X[-1] + tb / 2) if horiz else (Y[0] + tb / 2, Y[-1] - tb / 2)
            openings = [(d - dh, d + dh) for d in doors[side]]
            for a, b in zip(lines, lines[1:]):
                mid = (a + b) / 2
                if any(a < d < b for d in doors[side]):
                    continue
                openings.append((mid - wh, mid + wh))
                # library 'window': sash in local -Y half -> local -Y = OUTWARD normal, so the sash
                # lines up with the outside face of the wall (user 2026-12-15)
                rot = (math.degrees(math.atan2(n[1], n[0])) - 90.0) % 360.0
                self.place("window", (mid, at_line) if horiz else (at_line, mid), scale=1.0,
                           rotation=rot, layer="02-Wall")
                self.count("windows")
            self.wall(*span, at_line, horiz, tb, "02-Wall", hs200, openings)
            for d in doors[side]:
                self.place(rd, (d, at_line) if horiz else (at_line, d), scale=1.0,
                           rotation=0 if horiz else 90, layer="02-Wall")
        # offices: 100 mm partitions on grid 2 and on the row lines, swing doors into rooms
        o = self.m["offices"]
        xa, xb = self.xn[o["bay"][0]] + tb / 2, self.xn[o["bay"][1]]
        rows = sorted({self.yn[r] for room in o["rooms"] for r in room["rows"]})
        door_iv = [tuple(room["door_y"]) for room in o["rooms"]]
        self.wall(rows[0] - ti / 2, Y[-1] - tb / 2, xb, False, ti, "01-Wall", hs100, door_iv)
        for y in rows:
            if y < Y[-1]:
                self.wall(xa, xb - ti / 2, y, True, ti, "01-Wall", hs100, [])
        for y0, y1 in door_iv:
            # Door block: opening along local +X (-50..850) at y=0, leaf swings to local +Y.
            # rotation 90 -> opening runs north along the wall, swing goes west into the office.
            self.msp.add_blockref("Door", (xb - ti / 2, y0 + 50), dxfattribs={"rotation": 90, "layer": "0"})
            self.count("office_doors")
        # warehouse partition with rolling doors
        wh_ = self.m["warehouse"]
        px = wh_["partition_x"]
        self.wall(Y[0] + tb / 2, Y[-1] - tb / 2, px, False, ti, "01-Wall", hs100,
                  [(y - dh, y + dh) for y in wh_["partition_doors_y"]])
        for y in wh_["partition_doors_y"]:
            self.place(rd, (px, y), scale=1.0, rotation=90, layer="01-Wall")
        self.count("rolling_doors", len(self.m["exits"]) + len(wh_["partition_doors_y"]))

    def _strip_obstacles(self, c, u, n, half_wall, band: float = 1600.0) -> list[tuple[float, float]]:
        """Along-intervals (relative to c) of obstacles in the inside strip next to the wall.

        self.obstacles: boxes (x0, y0, x1, y1) of symbols drawn before the exit sets;
        self.cross_lines: segments (fire lines) - only those crossing the wall strip count.
        """
        out = []
        boxes = list(getattr(self, "obstacles", []))
        for (ax, ay), (bx, by) in getattr(self, "cross_lines", []):
            L = math.hypot(bx - ax, by - ay) or 1.0
            if abs((bx - ax) / L * u[0] + (by - ay) / L * u[1]) > 0.5:
                continue                                 # runs along the wall: not in the way
            boxes.append((min(ax, bx) - 150, min(ay, by) - 150, max(ax, bx) + 150, max(ay, by) + 150))
        for x0, y0, x1, y1 in boxes:
            pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            al = [(px - c[0]) * u[0] + (py - c[1]) * u[1] for px, py in pts]
            de = [(px - c[0]) * n[0] + (py - c[1]) * n[1] for px, py in pts]
            if max(de) > half_wall and min(de) < half_wall + band and min(al) < 9000 and max(al) > -9000:
                out.append((min(al), max(al)))
        return out

    def emergency_sets(self) -> None:
        """User's 'Full-set' block layout (Factory Block.dwg) at every exit, symbols kept upright.

        Full-set frame: wall centre line at local x = wall_centre_local_x, door centre y = 0,
        +X into the building. 'along' = offset along the wall, 'depth' = offset into the building.
        """
        fs = self.m["emergency_set"]["full_set"]
        half_wall = self.m["walls"]["boundary"]["thickness"] / 2
        mid = ((self.X[0] + self.X[-1]) / 2, (self.Y[0] + self.Y[-1]) / 2)
        kids = [k for k in fs["children"] if k["role"] not in fs["skip_roles"]]
        for eid, (cx, cy), u, n in self.exits:
            horiz = abs(u[0]) >= abs(u[1])              # wall runs (mostly) along X
            sgn = 1 if (mid[0] - cx) * u[0] + (mid[1] - cy) * u[1] >= 0 else -1   # long side -> middle
            # occupied signed along-intervals: inside strip (fire points / crossing fire lines already drawn,
            # symbols of this set) and outside (Exit sign, hose reel) -> nothing is drawn on top of another
            occ = {True: self._strip_obstacles((cx, cy), u, n, half_wall), False: []}
            for k in sorted(kids, key=lambda k: abs(k["along"])):
                bx0, by0, bx1, by1 = self.ext(k["block"])
                size = max(k["size_w"], k["size_h"])
                scale = size / max(bx1 - bx0, by1 - by0)
                if k["role"] == "exit_sign":
                    rot = 0.0 if horiz else 90.0        # parallel to the wall, readable
                else:
                    rot = 0.0                           # upright icons (house sheets)
                w, h = (bx1 - bx0) * scale, (by1 - by0) * scale
                if rot % 180:
                    w, h = h, w
                ext_along, ext_depth = (w, h) if horiz else (h, w)
                inside = k["depth"] > 0
                gap = 50.0 if inside else 300.0
                depth = (half_wall + gap + ext_depth / 2) * (1 if inside else -1)
                along = k["along"] * sgn
                if k["role"] != "exit_sign" and abs(k["along"]) > 1:   # slide away from the door until clear
                    side = 1 if along > 0 else -1
                    clear = 50.0 if inside else 150.0
                    lo = abs(along) - ext_along / 2
                    moved = True
                    while moved:
                        moved = False
                        for a0, a1 in occ[inside]:
                            b0, b1 = sorted((a0 * side, a1 * side))
                            if b1 + clear > lo and b0 - clear < lo + ext_along:
                                lo, moved = b1 + clear, True
                    along = side * (lo + ext_along / 2)
                occ[inside].append((along - ext_along / 2, along + ext_along / 2))
                p = (cx + u[0] * along + n[0] * depth, cy + u[1] * along + n[1] * depth)
                self.place(k["block"], p, scale=scale, rotation=rot, layer="EVAC 1")
            self.count("emergency_sets")
        self.report["emergency_set_source"] = fs["source"]

    def evacuation(self) -> None:
        """House evacuation path: two yellow edge lines (path width), arrows on the centre line."""
        ev, S = self.m["evacuation"], self.S
        segs = [(tuple(g["a"]), tuple(g["b"])) for g in ev["segments"]]
        exits = [c for _, c, _, _ in self.exits]
        edges = split_network(segs, exits)
        dist = distances_to_exits(edges, exits)
        rects = []
        for g, (a, b) in zip(ev["segments"], segs):
            rects += corridor_rects([(a, b)], g["width"])
        tb = self.m["walls"]["boundary"]["thickness"]
        inside = (self.X[0] + tb / 2, self.Y[0] + tb / 2, self.X[-1] - tb / 2, self.Y[-1] - tb / 2)
        st = ev["style"]
        attrs = {"layer": st["layer"], "color": st["color"], "true_color": int(st["true_color"], 16),
                 "lineweight": st["lineweight"]}
        lines = corridor_outline(rects, inside, self.wall_rects + self.zone_rects)
        for p, q in lines:
            self.msp.add_line(p, q, dxfattribs=attrs)
        blk, ph = self.m["emergency_set"]["blocks"]["arrow"], self.m["emergency_set"]["paper_height_mm"]["arrow"]
        arr = arrows(edges, dist, ev["arrow_pitch"])
        for a in arr:
            # house 'arrow' block points to local -Y
            self.place(blk, (a.x, a.y), height=ph * S, rotation=a.angle_deg + 90, layer="EVAC 1")
        unreachable = [n for n, d in dist.items() if math.isinf(d)]
        self.report["evacuation"] = {"segments": len(segs), "edges": len(edges), "arrows": len(arr),
                                     "path_edge_lines": len(lines),
                                     "unreachable_nodes": len(unreachable),
                                     "longest_route_m": round(max(dist.values()) / 1000, 1)}

    def production(self) -> None:
        sl = self.m["sewing_lines"]
        x0z, x1z = sl["zone_x"]
        cx = (x0z + x1z) / 2
        bx0, by0, bx1, by1 = self.ext(sl["block"])
        half_l, half_w = (bx1 - bx0) / 2, (by1 - by0) / 2
        for i, y in enumerate(sorted(sl["centres_y"], reverse=True), start=1):
            self.place(sl["block"], (cx, y), scale=1.0, layer="0")
            self.tag(("", f"L{i}"), cx - half_l - 900, y, h=self.text_h)
        # zone outlines (house yellow, rounded) - one per line, kept off the evacuation paths
        pad = sl.get("zone_pad", 150)
        for y in sl["centres_y"]:
            self.rounded_rect(cx - half_l - pad, y - half_w - pad, cx + half_l + pad, y + half_w + pad, 500)
        self.tag("sewing_line", cx, (self.yn["C"] + self.yn["D"]) / 2 + 1700)
        # warehouse racks
        r = self.m["warehouse"]["racks"]
        (rx0, rx1), (_, rh) = r["x"], r["size"]
        for y in r["centres_y"]:
            self.rect(rx0, y - rh / 2, rx1, y + rh / 2, "FC-EQUIP")
            for k in range(1, int((rx1 - rx0) // 1500)):
                xk = rx0 + k * 1500
                self.msp.add_line((xk, y - rh / 2), (xk, y + rh / 2), dxfattribs={"layer": "FC-EQUIP"})
            self.count("racks")
        # rack zones: one per group of racks between horizontal evacuation paths
        pad = r.get("zone_pad", 300)
        cuts = sorted(g["a"][1] for g in self.m["evacuation"]["segments"]
                      if g["a"][1] == g["b"][1] and min(g["a"][0], g["b"][0]) < rx0 < max(g["a"][0], g["b"][0]))
        groups: dict[int, list[float]] = {}
        for y in r["centres_y"]:
            groups.setdefault(sum(1 for c in cuts if c < y), []).append(y)
        for ys_ in groups.values():
            self.rounded_rect(rx0 - pad, min(ys_) - rh / 2 - pad, rx1 + pad, max(ys_) + rh / 2 + pad, 500)
        self.tag(self.m["warehouse"]["tag"], (rx0 + rx1) / 2, (self.yn["C"] + self.yn["D"]) / 2 + 2900)
        # office tags
        o = self.m["offices"]
        xm = (self.xn[o["bay"][0]] + self.xn[o["bay"][1]]) / 2
        for room in o["rooms"]:
            ym = sum(self.yn[r] for r in room["rows"]) / 2
            self.tag(room["tag"], xm, ym, width=6000)
        self.stair()

    def stair(self) -> None:
        x0, y0, x1, y1 = self.m["stair"]["box"]
        xm = (x0 + x1) / 2
        land = y1 - 1200
        self.rect(x0, y0, x1, y1, "01-Wall")
        self.msp.add_line((xm - 50, y0), (xm - 50, land), dxfattribs={"layer": "01-Wall"})
        self.msp.add_line((xm + 50, y0), (xm + 50, land), dxfattribs={"layer": "01-Wall"})
        n = 12
        for k in range(n + 1):
            y = y0 + k * (land - y0) / n
            self.msp.add_line((x0, y), (xm - 50, y), dxfattribs={"layer": "0"})
            self.msp.add_line((xm + 50, y), (x1, y), dxfattribs={"layer": "0"})
        q1, q2 = (x0 + xm) / 2, (xm + x1) / 2
        self.msp.add_lwpolyline([(q1, y0 + 200), (q1, land + 600), (q2, land + 600), (q2, y0 + 600)],
                                dxfattribs={"layer": "0"})
        self.msp.add_solid([(q2 - 150, y0 + 600), (q2 + 150, y0 + 600), (q2, y0 + 250)],
                           dxfattribs={"layer": "0"})
        self.tag(("", "UP"), q1, y0 - 450, h=self.text_h * 0.8)
        self.tag(("", "STAIR"), xm, y0 - 1300)

    def dimensions(self) -> None:
        S = self.S
        name = next((d.dxf.name for d in self.doc.dimstyles
                     if abs((d.dxf.get("dimscale") or 0) - S) < 1e-6 and d.dxf.name.startswith("1-")), None)
        if name is None:
            name = f"FC-1-{S}"
            src = self.doc.dimstyles.get("1-300")
            new = self.doc.dimstyles.duplicate_entry("1-300", name)
            new.dxf.dimscale = S
            log.info("created dimstyle %s from %s", name, src.dxf.name)
        self.report["dimstyle"] = name
        X, Y, tb = self.X, self.Y, self.m["walls"]["boundary"]["thickness"]
        lay = {"layer": "FC-DIM"}
        yb, xr = Y[0] - tb / 2, X[-1] + tb / 2
        ds = self.doc.dimstyles.get(name)
        fxl = (ds.dxf.get("dimfxl") or 2.5) if ds.dxf.get("dimfxlon") else None

        def dim(base, p1, p2, gap, angle=0.0):
            # House dimstyles use fixed-length extension lines (DIMFXLON=1). ezdxf renders those
            # wrongly (lines run across the plan), so emulate them: DIMFXLON off and DIMEXO set
            # so the extension line starts DIMFXL (paper mm) before the dimension line.
            ov = {"dimfxlon": 0, "dimexo": (gap / S) - fxl} if fxl else {}
            self.msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle=name,
                                    override=ov, dxfattribs=lay).render()

        sy, sx = getattr(self, "_dim_shift", (0.0, 0.0))     # push chains clear of annex rooms
        for a, b in zip(X, X[1:]):
            dim((a, yb - 2900 - sy), (a, yb), (b, yb), 2900 + sy)
        dim((X[0], yb - 4700 - sy), (X[0], yb), (X[-1], yb), 4700 + sy)
        for a, b in zip(Y, Y[1:]):
            dim((xr + self.dim_right[0] + sx, a), (xr, a), (xr, b), self.dim_right[0] + sx, 90)
        dim((xr + self.dim_right[1] + sx, Y[0]), (xr, Y[0]), (xr, Y[-1]), self.dim_right[1] + sx, 90)
        self.count("dimensions", len(X) + len(Y))

    def legend(self) -> tuple[float, float, float, float]:
        """Safety legend + notes in model space, far below the plan. Returns legend window."""
        S, es = self.S, self.m["emergency_set"]
        ox, oy = 0.0, -40000.0
        h = self.text_h
        cell_w, row_h = 11000.0, 3400.0
        t = self.msp.add_mtext(r"{\fLimon R1 L|b0|i0|c0|p2;smÁal;³}" + r"\P{" + EN + "Legend}",
                               dxfattribs={"layer": "EVAC 1", "char_height": h * 1.3, "attachment_point": 4})
        t.dxf.insert = (ox + 300, oy + row_h)
        for i, (key, kh, en) in enumerate(LEGEND):
            c, r = i % 4, i // 4
            x = ox + 5000 + c * cell_w
            y = oy + row_h * (1.5 - r)
            if key == "route":
                for dy in (-450, 450):
                    self.msp.add_line((x - 1000, y + dy), (x + 1000, y + dy), dxfattribs=dict(YELLOW))
                self.place(es["blocks"]["arrow"], (x, y), height=600, rotation=90, layer="EVAC 1")
            elif key == "exit_sign":
                self.place(es["blocks"][key], (x, y), width=es["paper_height_mm"]["exit_sign_width"] * S * 0.6,
                           layer="EVAC 1")
            else:
                rot = 90 if key == "arrow" else 0
                self.place(es["blocks"][key], (x, y), height=es["paper_height_mm"][key] * S, rotation=rot,
                           layer="EVAC 1")
            m = self.msp.add_mtext("{" + KH + kh + r"\P" + EN + en + "}",
                                   dxfattribs={"layer": "EVAC 1", "char_height": h, "attachment_point": 4})
            m.dxf.insert = (x + 1700, y)
        self.legend_box = (ox, oy, ox + 5000 + 4 * cell_w, oy + 2 * row_h)
        # notes (assumptions) for the second legend viewport
        notes = [
            "NOTES - drawn from sketch IMG_1787; values marked INFERRED/DEFAULT are assumptions:",
            "1. Grid X 7000 + 8 x 8000 + 7000 = 78000 (sketch). Grid Y 5 x 7500 = 37500 (INFERRED). Grid on DEFPOINTS.",
            "2. Steel column block 'steel' at every grid intersection (DEFAULT). Boundary wall 200 centred on grid,",
            "   window 1500 in every bay; office and warehouse partitions 100 (HS-01).",
            "3. All exit and internal doors: Rolling door 3440 (user). Office doors 900 swing (DEFAULT).",
            "4. 8 sewing lines = house block 'Sewing line' 23818 x 2600; 6 racks 9000 x 1200 (INFERRED).",
            "5. Each exit: user's 'Full-set' arrangement (alarm, extinguisher, switch | light, first aid; Exit sign",
            "   + hose reel outside). Evacuation paths: yellow edge lines, main 2000 / secondary 1200 (INFERRED).",
        ]
        self.notes = notes          # written in paper space by sheet() (fixed position, not clipped)
        return self.legend_box

    def sheet(self) -> None:
        """Point the template viewports at the plan / legend / notes, update title-block text."""
        lay = self.doc.layouts.get(self.m["sheet"]["layout"])
        S = self.S
        x0, y0, x1, y1 = self.extents()
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        vps = [e for e in lay.query("VIEWPORT")]
        main = max(vps, key=lambda v: v.dxf.width * v.dxf.height if v.dxf.width < 420 else 0)
        legend_r = [v for v in vps if v is not main and 300 < v.dxf.center.x < 420 and v.dxf.width < 300]
        legend_l = [v for v in vps if v is not main and v.dxf.center.x < 200 and v.dxf.width < 300]
        for v in vps:
            if v.dxf.center.x > 420 or v.dxf.center.x < 0:          # off-sheet helper viewports
                lay.delete_entity(v)
        usable_top = main.dxf.center.y + main.dxf.height / 2
        usable_bot = 85.0                                          # above the legend strip
        shift = ((usable_top + usable_bot) / 2 - main.dxf.center.y) * S
        self._aim(main, (cx, cy - shift), main.dxf.height * S)
        lb = self.legend_box
        if legend_r:
            v = legend_r[0]
            ls = getattr(self, "legend_scale", None) or \
                max((lb[2] - lb[0]) / v.dxf.width, (lb[3] - lb[1]) / v.dxf.height) * 1.04
            if (lb[2] - lb[0]) / ls > v.dxf.width or (lb[3] - lb[1]) / ls > v.dxf.height:
                log.warning("legend %.0f x %.0f does not fit the %.0f x %.0f mm viewport at 1:%g",
                            lb[2] - lb[0], lb[3] - lb[1], v.dxf.width, v.dxf.height, ls)
            self._aim(v, ((lb[0] + lb[2]) / 2, (lb[1] + lb[3]) / 2), v.dxf.height * ls)
            self.report["legend_viewport_scale"] = f"1:{ls:g}"
        box = (28.0, 84.0, 225.0)   # fallback: insert x, y, width (paper mm)
        for v in legend_l:          # template's left legend viewport -> replaced by paper-space notes
            c, w, h = v.dxf.center, v.dxf.width, v.dxf.height
            box = (c.x - w / 2 + 3.0, c.y + h / 2 - 3.0, w - 6.0)
            clip = v.dxf.get("clipping_boundary_handle")
            if clip and clip != "0" and clip in self.doc.entitydb:
                lay.delete_entity(self.doc.entitydb[clip])
            lay.delete_entity(v)
        # anchor the notes to the template's left legend frame (closed LWPOLYLINE left of the legend)
        frames = []
        for e in lay.query("LWPOLYLINE"):
            fb = bbox.extents([e], fast=True)
            if fb.has_data and fb.extmin.x < 100 and 20 < fb.size.y < 45 and fb.size.x > 100:
                frames.append(fb)
        if frames:
            fb = min(frames, key=lambda f: f.extmin.x)
            box = (fb.extmin.x + 3.0, fb.extmax.y - 3.0, fb.size.x - 6.0)
        if self.notes:              # empty list = no English notes on the sheet (user 2026-12-15)
            nt = lay.add_mtext(r"\P".join(self.notes), dxfattribs={
                "layer": "0", "char_height": 1.8, "attachment_point": 1, "width": box[2]})
            nt.dxf.insert = (box[0], box[1])
            self.report["notes_box_paper"] = [round(v, 1) for v in box]
        p = self.m["project"]
        title_mt = None
        for e in lay.query("MTEXT"):
            if re.search(r";1/\d+\}", e.text):
                e.text = re.sub(r"1/\d+", f"1/{S}", e.text)
            elif "ExSRcvak" in e.text:
                e.text = (r"\pxqc;{\fLimon R1 L|b0|i0|c0|p2;\C7;"
                          + p.get("title_kh", r"bøg;ExSRcvak;plitkmµ\Pnig bøg;RbB½n§bgáarGKÁiP½y") + "}")
                title_mt = e
        sheet_blk = self.doc.blocks.get("SHEET")
        ins = next((i for i in lay.query("INSERT") if i.dxf.name == "SHEET"), None)
        cells = self._cell_lines(ins) if ins is not None else None
        if title_mt is not None and cells:
            # drawing title centred in its title-block cell (user 2026-12-15)
            x0, y0, x1, y1 = self._cell(cells, (title_mt.dxf.insert.x + 2.0, title_mt.dxf.insert.y - 2.0))
            title_mt.dxf.attachment_point = 5
            title_mt.dxf.insert = ((x0 + x1) / 2, (y0 + y1) / 2)
            title_mt.dxf.width = (x1 - x0) - 2.0
            self.report["title_cell"] = [round(v, 1) for v in (x0, y0, x1, y1)]
        mts = list(sheet_blk.query("MTEXT"))
        # 'measured by' (vas;eday) and 'drawn by' (KUseday) rows both carry the drafter's name
        name_rows = [e.dxf.insert.y for e in mts if "KUseday" in e.text or "vas;eday" in e.text]
        for e in mts:
            if "SEIN TOGETHER" in e.text:
                kh = p.get("company_kh", "eragcRkkat;edrsemøokbMBak;")              # Limon R1
                e.text = (r"\pxqc;{\fLimon R1 L|b0|i0|c0|p2;\H0.55332x;\C7;" + kh +
                          r"\P\fArial|b1|i0|c0|p34;\H0.8x;\C256;" + p["company_en"] + "}")
            elif "Le Urban" in e.text:
                body = (KH + r"\C7;" + p["address_kh"]) if p.get("address_kh") else (EN + r"\C7;" + p["address_note"])
                e.text = (r"{\fLimon S1 L|b0|i0|c0|p2;\C7;        \C256;Gasydæan³ " + body + "}")
                if cells:                       # vertically centred in its row (user 2026-12-15)
                    o = ins.dxf.insert
                    x0, y0, x1, y1 = self._cell(cells, (e.dxf.insert.x + o.x + 2.0, e.dxf.insert.y + o.y - 2.0))
                    e.dxf.attachment_point = 4
                    e.dxf.insert = (e.dxf.insert.x, (y0 + y1) / 2 - o.y)
            elif re.search(r"\d\d ?-\d\d-20\d\d", e.text):
                e.text = re.sub(r"\d\d ?-\d\d-20\d\d", p["date"], e.text)
            elif (p.get("drawn_by_kh") and "Limon" in e.text and 225 < e.dxf.insert.x < 270   # name column
                  and any(abs(e.dxf.insert.y - r) < 2.0 for r in name_rows)
                  and "KUseday" not in e.text and "vas;eday" not in e.text):
                e.text = r"{\fLimon S1 L|b0|i0|c0|p2;\C7;" + p["drawn_by_kh"] + "}"
                self.report.setdefault("name_rows_set", []).append(round(e.dxf.insert.y, 1))
        self.report["viewports"] = {"main_scale": f"1:{S}", "legend": bool(legend_r), "notes": "paper space"}

    @staticmethod
    def _cell_lines(ins):
        H, V = [], []
        for e in ins.virtual_entities():
            segs = []
            if e.dxftype() == "LINE":
                segs = [(e.dxf.start, e.dxf.end)]
            elif e.dxftype() == "LWPOLYLINE":
                q = list(e.vertices_in_wcs())
                segs = list(zip(q, q[1:] + ([q[0]] if e.closed else [])))
            for a, b in segs:
                if abs(a.y - b.y) < 0.01:
                    H.append((a.y, min(a.x, b.x), max(a.x, b.x)))
                elif abs(a.x - b.x) < 0.01:
                    V.append((a.x, min(a.y, b.y), max(a.y, b.y)))
        return H, V

    @staticmethod
    def _cell(lines, pt):
        """Bounds (x0, y0, x1, y1) of the title-block cell holding paper point pt."""
        H, V = lines
        x, y = pt
        left = max((v for v, a, b in V if v < x and a <= y <= b), default=x - 10)
        right = min((v for v, a, b in V if v > x and a <= y <= b), default=x + 10)
        xm = (left + right) / 2
        below = max((h for h, a, b in H if h < y and a <= xm <= b), default=y - 5)
        above = min((h for h, a, b in H if h > y and a <= xm <= b), default=y + 5)
        return left, below, right, above

    @staticmethod
    def _aim(vp, centre, view_height):
        vp.dxf.view_target_point = (0, 0, 0)
        vp.dxf.view_direction_vector = (0, 0, 1)
        vp.dxf.view_twist_angle = 0
        vp.dxf.view_center_point = centre
        vp.dxf.view_height = view_height


def build(model_path: Path, base: Path = BASE_DXF, out_dir: Path = ROOT / "OUTPUT" / "DXF") -> Path:
    model = json.loads(model_path.read_text(encoding="utf-8"))
    log.info("loading base %s", base.name)
    doc = ezdxf.readfile(base)
    b = Builder(doc, model)
    b.prepare()
    b.fit_scale()
    b.grid()
    b.columns()
    b.walls_doors_windows()
    b.emergency_sets()
    b.production()                  # zones first: evacuation path edges are cut at them
    b.evacuation()
    b.dimensions()
    b.legend()
    b.sheet()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{model['project']['id']}_production.dxf"
    doc.saveas(out)
    b.report["model"] = str(model_path.relative_to(ROOT))
    b.report["base"] = str(base.relative_to(ROOT))
    (out_dir / f"{model['project']['id']}_build_report.json").write_text(
        json.dumps(b.report, indent=1), encoding="utf-8")
    log.info("wrote %s", out)
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--base", type=Path, default=BASE_DXF)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    build(a.model.resolve(), a.base.resolve())


if __name__ == "__main__":
    main()
