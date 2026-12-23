"""New factory from the user's FACTORY TEMPLATE flows (KNOWLEDGE/FACTORY_TEMPLATE.md).

One DXF with three layouts (01-SITE, 02-<bldg A>, 03-<bldg B>) built from a model JSON, then AutoCAD
(AUTOCAD/dxf_to_dwg_plot.py) writes the native DWG.

Base drawing  : copy of the library "Name Production in Factory" (SHEET title block, layout 2, dimstyles).
Blocks        : FACTORY TEMPLATE.dwg (steel column សសរដែក, Arrow2, symbols) + Blocks.dwg (exit doors, gates,
                boilers, compressors, equipment) + Pallet Rack.dwg, imported by name.
Flow A order  : outline/grid -> doors -> offices/rooms -> production areas -> routes -> symbols -> equipment
                + yellow outlines -> bilingual tags -> notes -> sheet.
Flow B order  : boundary -> roads -> sidewalk -> buildings -> roof hatch -> utilities/parking/garden/trees ->
                number tags -> schedule -> location map + QR -> north arrow.

Usage:
    python -m ENGINE.new_factory.build --model DATA/projects/SAIER/model.json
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
from ezdxf.addons import Importer
from ezdxf.enums import TextEntityAlignment

from ENGINE.factory_from_sketch.geometry import centred_insert, cumulative

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "OUTPUT" / "WORK" / "dwg2dxf"
BASE_DXF = WORK / "Name_Production_in_Factory.dxf"
LIBS = {"template": WORK / "FACTORY_TEMPLATE.dxf", "blocks": WORK / "Blocks.dxf", "pallet": WORK / "Pallet_Rack.dxf"}

ANSI31_IMPERIAL = [[45.0, (0.0, 0.0), (-0.0883883476, 0.0883883476), []]]
KH = r"\fLimon S1 L|b0|i0|c0|p2;"
KHR = r"\fLimon R1 L|b0|i0|c0|p2;"
EN = r"\fTimes New Roman|b0|i0|c0|p18;"
YELLOW = {"layer": "0", "color": 40, "true_color": 0xF8D731, "lineweight": 13}
GREEN = {"layer": "EVAC 1", "color": 3}

# real-size symbol heights (mm) measured on the LANG LANG example in FACTORY TEMPLATE.dwg
# insert scales copied from FACTORY TEMPLATE.dwg (most used value per block); all on layer 0 (hairline), as there
SYM = {"alarm": ("Alarm", 0.535), "extinguisher": ("A$C41437C33", 35.451), "first_aid": ("sign 13", 4.228),
       "light": ("EMERGENCY LIGHT", 2120.0), "hose": ("kkuk", 0.38), "exit": ("Exit", 1.914), "arrow": ("Arrow2", 1.0)}
SYM_LAYER = "0"
# Lis 23-12: use the template's own symbols. The evacuation arrow is the dynamic block "arrow" (points -Y, scale
# 0.948) and the emergency light the dynamic block "LE" (scale 1786); both are placed by AutoCAD after the DXF.
DYN_SYM = {"arrow": ("arrow", 0.948, 180.0), "light": ("LE", 1786.0, 0.0)}


def spacing(expr):
    """'2@5000 + 4@6000' or [5000, 6000] -> list of bay sizes (mm)."""
    if isinstance(expr, list):
        return [float(v) for v in expr]
    out = []
    for part in str(expr).replace(" ", "").split("+"):
        n, _, v = part.partition("@")
        out += [float(v)] * int(n) if v else [float(n)]
    return out


def rot(p, a):
    c, s = math.cos(a), math.sin(a)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


class Factory:
    def __init__(self, doc, model):
        self.doc, self.m = doc, model
        self.msp = doc.modelspace()
        self._ext = {}
        self.cols = []
        self.report = {"blocks": {}, "counts": {}, "inferred": list(model.get("assumptions", []))}
        self.dyn = []                       # dynamic template symbols for the AutoCAD step
        self._emergency_light()

    def _emergency_light(self):
        """Emergency light = the orange twin-lamp symbol of the safety legend (its anonymous *U1), copied into a named
        block. A$C30A24CF6 (yellow triangle with a bolt) is the electrical symbol and must not stand for it."""
        if "EMERGENCY LIGHT" in self.doc.blocks:
            return
        src = ezdxf.readfile(ROOT / "DATA" / "house_style" / "assets" / "safety_legend_note.dxf")
        blk = self.doc.blocks.new("EMERGENCY LIGHT")
        for e in src.blocks["*U1"]:
            c = e.copy()
            c.dxf.layer = "0"
            if c.dxf.color == 256:
                c.dxf.color = 30
            blk.add_entity(c)

    # ------------------------------------------------------------ utilities
    def count(self, k, n=1):
        self.report["counts"][k] = self.report["counts"].get(k, 0) + n

    def ext(self, name):
        if name not in self._ext:
            b = bbox.extents(self.doc.blocks.get(name), fast=False)
            self._ext[name] = (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)
        return self._ext[name]

    def place(self, name, target, *, height=None, width=None, scale=None, rotation=0.0, layer="0", centred=True, **kw):
        if name not in self.doc.blocks:
            self.report.setdefault("missing_blocks", []).append(name)
            return None
        x0, y0, x1, y1 = self.ext(name)
        if scale is None:
            scale = height / max(y1 - y0, 1e-6) if height else (width / max(x1 - x0, 1e-6) if width else 1.0)
        ins = centred_insert(target, ((x0 + x1) / 2, (y0 + y1) / 2), scale, rotation) if centred else target
        e = self.msp.add_blockref(name, ins, dxfattribs={"xscale": scale, "yscale": scale, "zscale": abs(scale),
                                                          "rotation": rotation, "layer": layer, **kw})
        self.report["blocks"][name] = self.report["blocks"].get(name, 0) + 1
        return e

    def layer(self, name, color, lw=-3, plot=True, linetype="Continuous"):
        if not self.doc.layers.has_entry(name):
            self.doc.layers.add(name, color=color, lineweight=lw, linetype=linetype)
        L = self.doc.layers.get(name)
        if not plot:
            L.dxf.plot = 0
        return L

    def poly(self, pts, layer="0", close=True, **kw):
        return self.msp.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer, **kw})

    def rect(self, r, layer="0", **kw):
        x0, y0, x1, y1 = r
        return self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, **kw)

    def hatch(self, pts, pattern="ANSI31", scale=1000.0, angle=0.0, layer="00", color=256, definition=None):
        h = self.msp.add_hatch(color=color, dxfattribs={"layer": layer})
        if pattern == "SOLID":
            h.set_solid_fill(color=color)
        else:
            h.set_pattern_fill(pattern, scale=scale, angle=angle, definition=definition, color=color)
        h.paths.add_polyline_path(pts, is_closed=True)
        return h

    def tag(self, kh, en, x, y, h, layer="EVAC 1", rotation=0.0, en_ratio=0.8, one_line=False):
        """Khmer (Limon) first, English under it and smaller (Flow A step 9)."""
        parts = []
        if kh:
            parts.append(KH + kh.replace("{EN}", EN))
        if en:
            parts.append(r"\H%.3fx;" % en_ratio + EN + en)
        body = r"\pxqc;{" + ("  " if one_line else r"\P").join(parts) + "}"
        w = (max(len(en or "") * 0.55 * en_ratio, len(kh or "") * 0.5, 2) * h + h) * 1.3   # no stray wraps
        if one_line:
            w = (len(en or "") * 0.55 * en_ratio + len(kh or "") * 0.5 + 2) * h
        t = self.msp.add_mtext(body, dxfattribs={"layer": layer, "char_height": h, "attachment_point": 5,
                                                 "width": w, "rotation": rotation})
        t.dxf.insert = (x, y)
        self.count("tags")
        return t

    def text(self, s, x, y, h, layer="EVAC 1", align=5, font=EN):
        t = self.msp.add_mtext("{" + font + s + "}", dxfattribs={"layer": layer, "char_height": h,
                                                               "attachment_point": align})
        t.dxf.insert = (x, y)
        return t

    # ------------------------------------------------------------ preparation
    def prepare(self):
        for e in list(self.msp):
            self.msp.delete_entity(e)
        for name in [l.name for l in self.doc.layouts if l.name not in ("Model", "2")]:
            self.doc.layouts.delete(name)
        for name, col, lw in [("02-Wall", 7, 13), ("01-Wall", 7, 5), ("00", 7, 0), ("EVAC 1", 7, 0),
                              ("WINDOW", 4, 0), ("COLUMN", 9, -3), ("DIM", 1, -3), ("SITE-BOUNDARY", 1, 30),
                              ("SITE-ROAD", 8, 13), ("SITE-ROOF", 175, 0), ("SITE-GARDEN", 3, 0),
                              ("SITE-TEXT", 7, 0), ("SITE-IMAGE", 7, 0), ("ZONE", 40, 13)]:
            self.layer(name, col, lw)
        self.layer("DEFPOINTS", 7, plot=False)
        self.import_libraries()

    def import_libraries(self):
        want = self.m["blocks_to_import"]
        for key, names in want.items():
            src = ezdxf.readfile(LIBS[key])
            imp = Importer(src, self.doc)
            got = []
            for n in names:
                if n in self.doc.blocks and key == "blocks" and n in src.blocks:
                    self.doc.blocks.rename_block(n, f"{n} (base)")
                    self.report.setdefault("renamed_base_blocks", []).append(n)
                if n in self.doc.blocks:
                    continue
                if n not in src.blocks:
                    self.report.setdefault("missing_in_library", []).append(f"{key}:{n}")
                    continue
                imp.import_block(n)
                got.append(n)
            imp.import_tables("dimstyles")
            imp.finalize()
            if key == "template":           # same-named dimstyles: the template's settings win (user 2026-12-21)
                for ds in src.dimstyles:
                    n = ds.dxf.name
                    if n in self.doc.dimstyles and n.startswith("1-"):
                        tgt = self.doc.dimstyles.get(n)
                        for k, v in ds.dxf.all_existing_dxf_attribs().items():
                            if k.startswith("dim") and not k.endswith("_handle") and k not in ("dimtxsty", "dimblk", "dimldrblk", "dimblk1", "dimblk2"):
                                tgt.dxf.set(k, v)
            self.report.setdefault("imported", {})[key] = got
            log.info("imported %d blocks from %s", len(got), key)

    # ------------------------------------------------------------ Flow A: production building
    def building(self, b):
        ox, oy = b["origin"]
        X = [ox + v for v in cumulative(spacing(b["grid"]["x"]))]
        Y = [oy + v for v in cumulative(spacing(b["grid"]["y"]))]
        b["_X"], b["_Y"] = X, Y
        S = b["scale"]
        th = S * 1.5
        b["_th"] = th
        self.grid(b, X, Y, S)
        # steel columns at every grid point (user: steel column for both buildings)
        hx, hy = self.m["columns"]["half"]
        for x in X:
            for y in Y:
                self.place(self.m["columns"]["block"], (x, y), scale=1.0, rotation=self.m["columns"].get("rotation", 0),
                           layer="0", color=0)
                self.cols.append((x, y, hx, hy))
        self.count("steel_columns", len(X) * len(Y))
        # step 01 + 02: W1 walls span by span with doors by type, window in every other bay
        self.perimeter(b, X, Y)
        # step 03: offices and rooms
        for w in b.get("walls100", []):
            self.wall100(w)
        for w in b.get("walls200", []):
            self.wall200_free(w)
        for d in b.get("room_doors", []):
            self.door(d)
        for r in b.get("rooms", []):
            if not r.get("skip_tag"):
                self.tag(r.get("kh"), r["en"], r["at"][0], r["at"][1], r.get("h", 1.5 * S), rotation=r.get("rot", 0))
            for f in r.get("blocks", []):
                self.equipment(f)
            for o in r.get("outlines", []):     # machine with no library block: plain outline on layer 0
                self.rect(tuple(o), layer="0")
        # step 04/08: production areas, equipment and yellow outlines
        for z in b.get("zones", []):
            ents = []
            for f in z.get("equipment", []):
                ents += self.equipment(f) or []
            if z.get("item_rects"):
                self.item_rects(ents, gap=z.get("item_gap", 600))
            x0, y0, x1, y1 = z["rect"]
            if z.get("outline", True):          # False = reference area only (Lis flow 04: delete after)
                self.rect((x0, y0, x1, y1), **YELLOW)
            self.count("production_zones")
            if z.get("en"):
                tx, ty = z.get("tag_at", ((x0 + x1) / 2, (y0 + y1) / 2))
                self.tag(z.get("kh"), z["en"], tx, ty, z.get("h", 2.0 * S), rotation=z.get("tag_rot", 0),
                         one_line=z.get("one_line", False))
        # step 05: evacuation routes door to door + arrows to the nearest exit
        for a in b.get("aisles", []):
            self.aisle(a)
        # step 07: emergency symbols at every exit + along the walls
        for d in b["_exits"]:
            self.exit_set(d)
        for p in b.get("wall_symbols", []):
            self.wall_symbol(p)
        self.dims(b, X, Y, S)
        # building title under the plan
        self.tag(b.get("title_kh"), b["title_en"], (X[0] + X[-1]) / 2, b["_bub"][1] - b["_bub"][4] - 10.5 * S, 3.0 * S,
                 en_ratio=0.7)

    def grid(self, b, X, Y, S):
        r, h = 4 * S, 2.4 * S
        line = {"layer": "DEFPOINTS", "color": 9, "linetype": "DASHDOT", "ltscale": 300}
        if "DASHDOT" not in self.doc.linetypes:
            self.doc.linetypes.add("DASHDOT", pattern=[25.4, 12.7, -6.35, 0.0, -6.35],
                                   description="Dash dot __ . __ . __")
        cl = b.get("bubble_clear", {})
        top = Y[-1] + max(3 * S, cl.get("top", 0)) + r
        bot = Y[0] - max(3 * S, cl.get("bottom", 0)) - r
        left = X[0] - max(3 * S, cl.get("left", 0)) - r
        right = X[-1] + max(3 * S, cl.get("right", 0)) + r
        b["_bub"] = (left, bot, right, top, r)
        for name, x in zip(b["grid"]["x_names"], X):
            self.msp.add_line((x, bot + r), (x, top - r), dxfattribs=line)
            for yy in (top, bot):
                self.msp.add_circle((x, yy), r, dxfattribs={"layer": "DEFPOINTS"})
                self.msp.add_text(name, height=h, dxfattribs={"layer": "DEFPOINTS"}).set_placement(
                    (x, yy), align=TextEntityAlignment.MIDDLE_CENTER)
        for name, y in zip(b["grid"]["y_names"], Y):
            self.msp.add_line((left + r, y), (right - r, y), dxfattribs=line)
            for xx in (left, right):
                self.msp.add_circle((xx, y), r, dxfattribs={"layer": "DEFPOINTS"})
                self.msp.add_text(name, height=h, dxfattribs={"layer": "DEFPOINTS"}).set_placement(
                    (xx, y), align=TextEntityAlignment.MIDDLE_CENTER)
        self.count("grid_lines", len(X) + len(Y))

    # -- walls ----------------------------------------------------------------
    def wall_piece(self, p0, p1, t, layer, hscale):
        """Closed outline + ANSI31 hatch for one straight wall piece (centre line p0-p1)."""
        (x0, y0), (x1, y1) = p0, p1
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1:
            return
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy * t / 2, ux * t / 2
        pts = [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]
        self.poly(pts, layer, lineweight=5)
        self.hatch(pts, "ANSI31", hscale, 0.0, "0", color=0, definition=ANSI31_IMPERIAL)
        self.count(f"wall_{int(t)}_pieces")

    # FACTORY TEMPLATE.dwg W1 sample (x 1748..3748, wall centre y 43260): local x along the wall from the window
    # centre, local y across the wall from the wall centre line, +y = the face the sashes sit on.
    W1_LEN = 2000.0
    W1_LINES = [[(-955, 60), (955, 60)], [(-955, 30), (955, 30)], [(-970, 0), (970, 0)]]
    W1_POLYS = [[(-1000, 60), (-955, 60), (-955, 30), (-970, 30), (-970, 0), (-1000, 0)],
                [(1000, 60), (955, 60), (955, 30), (970, 30), (970, 0), (1000, 0)],
                [(-1000, 100), (-1000, -100)], [(1000, 100), (1000, -100)]]

    def window_w1(self, c, u, length=None, t=200):
        """W1 in-wall sliding window, entity for entity as in the template (layer 0, ByLayer)."""
        n = (-u[1], u[0])

        def w(p):
            return (c[0] + u[0] * p[0] + n[0] * p[1], c[1] + u[1] * p[0] + n[1] * p[1])
        for a, b in self.W1_LINES:
            self.msp.add_line(w(a), w(b), dxfattribs={"layer": "0"})
        for i, pl in enumerate(self.W1_POLYS):
            self.poly([w(p) for p in pl], "0", close=i < 2)
        # wall faces run through the window like the template's single wall outline
        L = self.W1_LEN / 2
        for side in (-t / 2, t / 2):
            self.msp.add_line(w((-L, side)), w((L, side)), dxfattribs={"layer": "02-Wall", "lineweight": 5})
        self.count("windows_W1")

    def perimeter(self, b, X, Y):
        t, halves = 200.0, self.m["columns"]["half"]
        hs = self.m["walls"]["hatch_scale_200"]
        sides = {  # name: (points along the side, fixed coordinate, horizontal?, outward normal)
            "S": (X, Y[0], True, (0, -1)), "N": (X, Y[-1], True, (0, 1)),
            "W": (Y, X[0], False, (-1, 0)), "E": (Y, X[-1], False, (1, 0))}
        doors = {}
        for d in b.get("doors", []):
            doors.setdefault((d["side"], d["bay"]), []).append(d)
        b["_exits"] = []
        skip = {tuple(s) for s in b.get("no_window_bays", [])}
        open_bays = {tuple(s) for s in b.get("open_bays", [])}
        for side, (pts, at, horiz, outn) in sides.items():
            half_col = halves[0] if horiz else halves[1]
            for i in range(len(pts) - 1):
                a, c = pts[i] + half_col, pts[i + 1] - half_col
                if (side, i) in open_bays:
                    continue
                openings = []
                for d in doors.get((side, i), []):
                    mid = (pts[i] + pts[i + 1]) / 2 + d.get("offset", 0)
                    w = d["width"]
                    openings.append((mid - w / 2, mid + w / 2, d))
                if not openings and (side, i) not in skip and (c - a) > 2500:
                    wl = self.W1_LEN
                    mid = (a + c) / 2
                    openings.append((mid - wl / 2, mid + wl / 2, None))
                cur = a
                for o0, o1, d in sorted(openings, key=lambda o: o[0]):
                    self._seg(cur, o0, at, horiz, t, hs)
                    cen = (o0 + o1) / 2
                    cpt = (cen, at) if horiz else (at, cen)
                    u = (1, 0) if horiz else (0, 1)
                    if d is None:
                        self._seg(o0, o1, at, horiz, t, hs, hatch_only_outline=True)
                        self.window_w1(cpt, u, o1 - o0, t)
                    else:
                        face = (cpt[0] + outn[0] * t / 2, cpt[1] + outn[1] * t / 2)
                        ang = math.degrees(math.atan2(-outn[1], -outn[0])) - 90   # local +Y points inward
                        self.place(d["block"], face, scale=1.0, rotation=ang, centred=False, layer="0")
                        self.count("doors")
                        if d.get("exit", True):
                            b["_exits"].append({"c": cpt, "u": u, "n": (-outn[0], -outn[1]), "w": o1 - o0, "t": t,
                                                "sym_side": d.get("sym_side", 1)})
                    cur = o1
                self._seg(cur, c, at, horiz, t, hs)

    def _seg(self, s0, s1, at, horiz, t, hs, hatch_only_outline=False):
        if s1 - s0 < 1:
            return
        p0, p1 = ((s0, at), (s1, at)) if horiz else ((at, s0), (at, s1))
        if hatch_only_outline:          # sill under the window: outline only (W1 shows the window lines)
            return
        self.wall_piece(p0, p1, t, "02-Wall", hs)

    def wall100(self, w):
        """Inner 100 wall [x0,y0,x1,y1] (axis aligned) with door openings [[centre, width], ...]."""
        x0, y0, x1, y1 = w["line"]
        horiz = abs(y1 - y0) < 1
        a, c = (min(x0, x1), max(x0, x1)) if horiz else (min(y0, y1), max(y0, y1))
        at = y0 if horiz else x0
        t = w.get("t", 100)
        ops = [tuple(o) for o in w.get("openings", [])]
        for cx, cy, hx, hy in self.cols:               # stop the wall at column faces
            along, across, ha, hc = (cx, cy, hx, hy) if horiz else (cy, cx, hy, hx)
            if abs(across - at) < hc + t / 2 and a - ha < along < c + ha:
                ops.append((along, 2 * ha))
        cur = a
        for cen, wd in sorted(ops):
            self._piece100(cur, cen - wd / 2, at, horiz, t)
            cur = max(cur, cen + wd / 2)
        self._piece100(cur, c, at, horiz, t)

    def _piece100(self, s0, s1, at, horiz, t):
        if s1 - s0 < 1:
            return
        p0, p1 = ((s0, at), (s1, at)) if horiz else ((at, s0), (at, s1))
        self.wall_piece(p0, p1, t, "01-Wall" if t < 150 else "02-Wall",
                        self.m["walls"]["hatch_scale_100"] if t < 150 else self.m["walls"]["hatch_scale_200"])

    def wall200_free(self, w):
        """200 W1 wall without columns (annex / accommodation): windows every `window_every` mm."""
        x0, y0, x1, y1 = w["line"]
        horiz = abs(y1 - y0) < 1
        a, c = (min(x0, x1), max(x0, x1)) if horiz else (min(y0, y1), max(y0, y1))
        at = y0 if horiz else x0
        ops = [(cen - wd / 2, cen + wd / 2) for cen, wd in w.get("openings", [])]
        wins = []
        if w.get("windows", True):
            step = w.get("window_every", 6000)
            k = a + step / 2
            while k < c - 1000:
                if all(not (o0 - 800 < k < o1 + 800) for o0, o1 in ops):
                    wins.append((k - 750, k + 750))
                k += step
        cur = a
        for s0, s1, kind in sorted([(o0, o1, "o") for o0, o1 in ops] + [(w0, w1, "w") for w0, w1 in wins]):
            self._piece100(cur, s0, at, horiz, 200)
            if kind == "w":
                cen = (s0 + s1) / 2
                self.window_w1((cen, at) if horiz else (at, cen), (1, 0) if horiz else (0, 1), s1 - s0, 200)
            cur = s1
        self._piece100(cur, c, at, horiz, 200)

    def door(self, d):
        """Room / annex door from Blocks.dwg at an opening. d: at [x,y], inward [nx,ny] (swing side = -inward)."""
        nx, ny = d["inward"]
        ang = math.degrees(math.atan2(ny, nx)) - 90
        x, y = d["at"]
        t = d.get("t", 100)
        face = (x - nx * t / 2, y - ny * t / 2)
        self.place(d["block"], face, scale=d.get("scale", 1.0), rotation=ang, centred=False)
        self.count("room_doors")
        if d.get("exit"):
            u = (abs(ny), abs(nx))
            self.report.setdefault("_extra_exits", []).append(d)
            self.exit_set({"c": (x, y), "u": u, "n": (nx, ny), "w": d.get("width", 1200), "t": t, "sym_side": d.get("sym_side", 1)})

    def equipment(self, f):
        """Equipment block(s): at [x,y] centre, rot, count n with step [dx,dy]."""
        n = f.get("n", 1)
        dx, dy = f.get("step", (0, 0))
        out = []
        for k in range(n):
            x, y = f["at"][0] + dx * k, f["at"][1] + dy * k
            out.append(self.place(f["block"], (x, y), scale=f.get("scale"), height=f.get("height"), width=f.get("width"),
                       rotation=f.get("rot", 0), layer=f.get("layer", "0"), centred=f.get("centred", True)))
        self.count("equipment", n)
        return [e for e in out if e is not None]

    def item_rects(self, ents, gap=600, off=150):
        """Lis flow 08: a yellow rectangle round each production line / item group (blocks closer than `gap`
        are one group), offset slightly out."""
        from ezdxf import bbox as _bb
        boxes = []
        for e in ents:
            b = _bb.extents([e], fast=True)
            if b.has_data:
                boxes.append([b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y])
        merged = True
        while merged:
            merged = False
            for i in range(len(boxes)):
                for j in range(i + 1, len(boxes)):
                    A, B = boxes[i], boxes[j]
                    if A[0] - gap < B[2] and B[0] - gap < A[2] and A[1] - gap < B[3] and B[1] - gap < A[3]:
                        boxes[i] = [min(A[0], B[0]), min(A[1], B[1]), max(A[2], B[2]), max(A[3], B[3])]
                        del boxes[j]
                        merged = True
                        break
                if merged:
                    break
        for b in boxes:
            self.rect((b[0] - off, b[1] - off, b[2] + off, b[3] + off), **YELLOW)
        self.count("item_rects", len(boxes))

    # -- evacuation -------------------------------------------------------------
    def aisle(self, a):
        """Yellow route (two edge lines) + Arrow2 every 6 m pointing to the nearest exit along the aisle."""
        (x0, y0), (x1, y1) = a["from"], a["to"]
        w = a.get("width", 2000)
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy, ux
        for s in ((-1, 1) if a.get("lines", True) else ()):   # route along the wall: arrows only (flow 05)
            self.msp.add_line((x0 + nx * w / 2 * s, y0 + ny * w / 2 * s), (x1 + nx * w / 2 * s, y1 + ny * w / 2 * s),
                              dxfattribs=dict(YELLOW))
        exits = a.get("exits_at", [0.0, L])          # distances along the aisle where it meets an exit
        k = 3000.0
        while k < L - 1500:
            if all(abs(k - s) > 1500 for s in a.get("skip_at", [])):
                tgt = min(exits, key=lambda s: abs(s - k))
                sgn = 1 if tgt > k else -1
                ang = math.degrees(math.atan2(uy * sgn, ux * sgn)) - 90        # Arrow2 points +Y
                self.sym("arrow", (x0 + ux * k, y0 + uy * k), rotation=ang)
                self.count("arrows")
            k += a.get("pitch", 6000)
        self.count("route_segments")

    def exit_set(self, d):
        """Exit sign outside; alarm, extinguisher, first aid, emergency light along the inner wall face on one
        side of the door; hose reel on the other side (house Full-set order, template symbols)."""
        (cx, cy), (ux, uy), (nx, ny), w, t = d["c"], d["u"], d["n"], d["w"], d["t"]
        s = d.get("sym_side", 1)
        off_in = t / 2 + 450
        # Exit sign outside, parallel to the wall
        ex = (cx - nx * (t / 2 + 900), cy - ny * (t / 2 + 900))
        ang = math.degrees(math.atan2(uy, ux))
        if ang > 90 or ang <= -90:
            ang += 180
        self.place(SYM["exit"][0], ex, scale=SYM["exit"][1], rotation=ang, layer=SYM_LAYER, color=0)
        seq = ["alarm", "extinguisher", "first_aid", "light"]
        k = w / 2 + 600
        for key in seq:
            p = (cx + ux * s * k + nx * off_in, cy + uy * s * k + ny * off_in)
            self.sym(key, p)
            k += 1000
        if self.m.get("hose_reels", True):     # Lis 23-12: hose reels only where the sketch draws them
            p = (cx - ux * s * (w / 2 + 900) + nx * (off_in + 100), cy - uy * s * (w / 2 + 900) + ny * (off_in + 100))
            self.sym("hose", p)
        self.count("exit_sets")

    def sym(self, key, p, rotation=0.0):
        """Safety symbol: template dynamic block via the AutoCAD step when the model asks for it, else a static insert."""
        if key in DYN_SYM and self.m.get("dynamic_symbols"):
            name, sc, rot0 = DYN_SYM[key]
            self.dyn.append({"block": name, "at": [round(p[0], 1), round(p[1], 1)], "scale": sc,
                             "rot": round((rotation + rot0) % 360, 2), "src": "template"})
            self.count("dynamic_" + name)
            return
        name, h = SYM[key]
        kw = {"color": 0} if key == "arrow" else {}
        self.place(name, p, scale=h, rotation=rotation, layer=SYM_LAYER, **kw)

    def wall_symbol(self, p):
        for key in p["keys"]:
            self.sym(key, (p["at"][0] + p.get("dx", 0) * p["keys"].index(key),
                           p["at"][1] + p.get("dy", 0) * p["keys"].index(key)))
        self.count("wall_symbol_groups")

    def dims(self, b, X, Y, S):
        ds = f"1-{S}" if f"1-{S}" in self.doc.dimstyles else "1-400"
        left, bot, right, top, r = b["_bub"]
        base_y = bot - r - 1.5 * S
        for i in range(len(X) - 1):
            self.msp.add_linear_dim(base=(X[0], base_y), p1=(X[i], Y[0]), p2=(X[i + 1], Y[0]), dimstyle=ds,
                                    dxfattribs={"layer": "0", "color": 0}).render()
        self.msp.add_linear_dim(base=(X[0], base_y - 3 * S), p1=(X[0], Y[0]), p2=(X[-1], Y[0]), dimstyle=ds,
                                dxfattribs={"layer": "0", "color": 0}).render()
        base_x = right + r + 1.5 * S
        for i in range(len(Y) - 1):
            self.msp.add_linear_dim(base=(base_x, Y[0]), p1=(X[-1], Y[i]), p2=(X[-1], Y[i + 1]), angle=90,
                                    dimstyle=ds, dxfattribs={"layer": "0", "color": 0}).render()
        self.msp.add_linear_dim(base=(base_x + 3 * S, Y[0]), p1=(X[-1], Y[0]), p2=(X[-1], Y[-1]), angle=90,
                                dimstyle=ds, dxfattribs={"layer": "0", "color": 0}).render()
        self.count("dimension_chains", 4)

    # ------------------------------------------------------------ Flow B: site
    def site(self):
        st = self.m["site"]
        S = st["scale"]
        th = 1.5 * S
        B = st["boundary"]
        # 01 land boundary: red double line (land line + inner face)
        self.poly(B, "SITE-BOUNDARY", color=1, lineweight=30)
        inner = offset_polygon(B, -250)
        self.poly(inner, "SITE-BOUNDARY", color=1, lineweight=30)
        # 03 roads with arrow heads and "towards ..." labels; 04 sidewalk
        if "DASHED" not in self.doc.linetypes:
            self.doc.linetypes.add("DASHED", pattern=[19.05, 12.7, -6.35], description="Dashed __ __")
        rd = st["roads"]
        for ln in rd["edges"]:
            self.poly(ln, "SITE-ROAD", close=False)
        for ln in rd.get("centres", []):
            self.poly(ln, "SITE-ROAD", close=False, linetype="DASHED", ltscale=60, color=8)
        for hd in rd.get("heads", []):
            self.poly(hd, "SITE-ROAD", close=False)
        for lb in rd.get("labels", []):
            self.tag(lb.get("kh"), lb["en"], lb["at"][0], lb["at"][1], lb.get("h", th), layer="SITE-TEXT",
                     rotation=lb.get("rot", 0))
        for sw in st.get("sidewalks", []):
            self.poly(sw, "SITE-ROAD", close=False, color=8)
        # 05/06 buildings with roof hatch
        for bd in st["buildings"]:
            self.rect(bd["rect"], "SITE-ROOF", color=7, lineweight=30)
            x0, y0, x1, y1 = bd["rect"]
            self.hatch([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "PLASTI", st["roof_hatch_scale"], 90.0,
                       "SITE-ROOF", color=175)
            if bd.get("no") is not None:
                self.number(bd["no"], bd["at"][0], bd["at"][1], S, big=True)
            if bd.get("en"):
                self.tag(bd.get("kh"), bd["en"], bd["tag"][0], bd["tag"][1], bd.get("h", th), layer="SITE-TEXT")
        # 07 other items
        for f in st["facilities"]:
            if f.get("rect"):
                self.rect(f["rect"], "SITE-TEXT", color=7)
            for blk in f.get("blocks", []):
                self.equipment(blk)
            for ln in f.get("lines", []):
                self.poly(ln, "SITE-TEXT", close=False)
            if f.get("no") is not None:
                for tg in (f["tag"] if isinstance(f["tag"][0], list) else [f["tag"]]):
                    self.number(f["no"], tg[0], tg[1], S)
        for g in st.get("gardens", []):
            self.poly(g, "SITE-GARDEN", color=3)
            self.hatch(g, "GRASS", st.get("grass_scale", 300), 0.0, "SITE-GARDEN", color=3)
        for p in st.get("trees", []):
            self.place("uuk", p, height=st.get("tree_size", 4000), layer="SITE-GARDEN")
        self.count("trees", len(st.get("trees", [])))
        if st.get("assembly"):
            x, y = st["assembly"]
            self.place("hom", (x, y), height=4000, layer=SYM_LAYER)
            self.tag("kEnøgRbmUlpþúM", "Assembly area", x, y - 3500, th * 0.7, layer="SITE-TEXT")
        for t in st.get("texts", []):
            self.tag(t.get("kh"), t["en"], t["at"][0], t["at"][1], t.get("h", th), layer="SITE-TEXT",
                     rotation=t.get("rot", 0))
        self.north(st["north"]["at"], st["north"]["angle_deg"], S)
        self.schedule(st)

    def number(self, no, x, y, S, big=False):
        r = (2.6 if big else 1.9) * S
        self.msp.add_circle((x, y), r, dxfattribs={"layer": "SITE-TEXT"})
        self.msp.add_text(f"{no:02d}" if big else str(no), height=(2.0 if big else 1.6) * S,
                          dxfattribs={"layer": "SITE-TEXT"}).set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)
        self.count("number_tags")

    def north(self, at, ang, S):
        """North arrow turned to true north (Google map north) + N."""
        x, y = at
        L = 8 * S
        a = math.radians(ang)
        tip = (x + L / 2 * math.cos(a), y + L / 2 * math.sin(a))
        tail = (x - L / 2 * math.cos(a), y - L / 2 * math.sin(a))
        lft = (x + 0.3 * L * math.cos(a + 2.6), y + 0.3 * L * math.sin(a + 2.6))
        rgt = (x + 0.3 * L * math.cos(a - 2.6), y + 0.3 * L * math.sin(a - 2.6))
        self.msp.add_circle((x, y), L * 0.45, dxfattribs={"layer": "SITE-TEXT"})
        self.poly([tip, lft, (x, y), rgt], "SITE-TEXT")
        self.hatch([tip, lft, (x, y)], "SOLID", layer="SITE-TEXT", color=7)
        self.msp.add_line(tail, tip, dxfattribs={"layer": "SITE-TEXT"})
        n = (x + (L / 2 + 2 * S) * math.cos(a), y + (L / 2 + 2 * S) * math.sin(a))
        self.msp.add_text("N", height=3 * S, dxfattribs={"layer": "SITE-TEXT"}).set_placement(
            n, align=TextEntityAlignment.MIDDLE_CENTER)

    def schedule(self, st):
        """Flow B step 10: facility schedule សម្គាល់ in its own model area (shown by the left viewport)."""
        ox, oy = st["schedule_origin"]
        S = st["scale"]
        h = 1.2 * S
        self.msp.add_mtext("{" + KHR + "smÁal;³}", dxfattribs={"layer": "SITE-TEXT", "char_height": h * 1.3,
                                                              "attachment_point": 4}).dxf.insert = (ox, oy)
        items = st["schedule"]
        per_col = math.ceil(len(items) / 4)
        for i, it in enumerate(items):
            c, r = divmod(i, per_col)
            x = ox + 9 * S + c * 50 * S
            y = oy - r * 5.2 * S
            self.number(it["no"], x, y, S) if it.get("no") is not None else None
            t = self.msp.add_mtext("{" + KH + it["kh"] + r"\P" + r"\H0.85x;" + EN + it["en"] + "}",
                                   dxfattribs={"layer": "SITE-TEXT", "char_height": h, "attachment_point": 4})
            t.dxf.insert = (x + 3 * S, y)
        rows = per_col
        st["_schedule_box"] = (ox - S, oy - rows * 5.2 * S, ox + 9 * S + 4 * 50 * S, oy + 3 * S)

    def images(self, st):
        """Location crop (Google map) with the requested plot box + QR of the map link (Flow B 11/12)."""
        out = []
        for im in st.get("images", []):
            p = (ROOT / im["file"]).resolve()
            from PIL import Image
            w, h = Image.open(p).size
            idef = self.doc.add_image_def(filename=str(p), size_in_pixel=(w, h))
            W = im["width"]
            H = W * h / w
            self.msp.add_image(idef, insert=im["at"], size_in_units=(W, H), rotation=0,
                               dxfattribs={"layer": "SITE-IMAGE"})
            out.append((im["at"][0], im["at"][1], im["at"][0] + W, im["at"][1] + H))
            for bx in im.get("boxes", []):        # requested plot outline in image fractions
                pts = [(im["at"][0] + fx * W, im["at"][1] + (1 - fy) * H) for fx, fy in bx]
                self.poly(pts, "SITE-BOUNDARY", color=1, lineweight=35)
            if im.get("caption"):
                c = im["caption"]
                self.tag(c.get("kh"), c["en"], im["at"][0] + W / 2, im["at"][1] - c.get("dy", 1500), c["h"],
                         layer="SITE-TEXT")
        st["_image_boxes"] = out

    # ------------------------------------------------------------ legend (user's pasted note)
    def legend(self, at):
        src = ezdxf.readfile(ROOT / "DATA" / "house_style" / "assets" / "safety_legend_note.dxf")
        imp = Importer(src, self.doc)
        ents = list(src.modelspace())
        before = set(e.dxf.handle for e in self.msp)
        imp.import_entities(ents, self.msp)
        imp.finalize()
        new = [e for e in self.msp if e.dxf.handle not in before]
        bb0 = bbox.extents(new, fast=True)
        for e in new:
            e.translate(at[0] - bb0.extmin.x, at[1] - bb0.extmin.y, 0)
        self.count("legend_entities", len(new))
        bb = bbox.extents(new, fast=True)
        return (bb.extmin.x - 300, bb.extmin.y - 300, bb.extmax.x + 300, bb.extmax.y + 300)

    def note_list(self, at, title_kh, title_en, rows, h):
        """Production note (Flow A step 10): numbered list of areas, Khmer + English."""
        x, y = at
        self.msp.add_mtext("{" + KHR + title_kh + r"\P" + r"\H0.8x;" + EN + title_en + "}",
                           dxfattribs={"layer": "EVAC 1", "char_height": h * 1.2, "attachment_point": 7}
                           ).dxf.insert = (x, y)
        per_col = math.ceil(len(rows) / 4)
        for i, (kh, en) in enumerate(rows):
            c, r = divmod(i, per_col)
            t = self.msp.add_mtext("{" + EN + f"{i + 1:02d}. " + KH + kh + "  " + r"\H0.8x;" + EN + en + "}",
                                   dxfattribs={"layer": "EVAC 1", "char_height": h, "attachment_point": 7})
            t.dxf.insert = (x + c * 32 * h, y - (r + 1.6) * 1.9 * h)
        return (x - h, y - (per_col + 2) * 1.9 * h, x + 4 * 32 * h, y + 3 * h)

    # ------------------------------------------------------------ sheets
    def sheets(self):
        base = self.doc.layouts.get("2")
        specs = self.m["sheets"]
        clips = {v.dxf.get("clipping_boundary_handle") for v in base.query("VIEWPORT")}
        for sp in specs[1:]:
            lay = self.doc.layouts.new(sp["name"])
            self.copy_sheet(base, lay, clips)
        self.doc.layouts.rename("2", specs[0]["name"])
        for sp in specs:
            self.setup_sheet(self.doc.layouts.get(sp["name"]), sp)
        self.title_block()
        self.report["layouts"] = [s["name"] for s in specs]

    def copy_sheet(self, src, dst, clips):
        ps = src.dxf_layout.dxf
        for k in ("plot_configuration_file", "paper_size", "plot_rotation", "left_margin", "bottom_margin",
                  "right_margin", "top_margin", "paper_width", "paper_height", "plot_paper_units", "plot_type",
                  "current_style_sheet", "plot_layout_flags", "standard_scale_type", "scale_factor",
                  "plot_origin_x_offset", "plot_origin_y_offset", "print_scale_numerator",
                  "print_scale_denominator", "plot_window_x1", "plot_window_y1", "plot_window_x2", "plot_window_y2",
                  "scale_numerator", "scale_denominator", "unit_factor", "paper_image_origin_x",
                  "paper_image_origin_y", "limmin", "limmax", "extmin", "extmax", "ucs_type"):
            if ps.hasattr(k):
                dst.dxf_layout.dxf.set(k, ps.get(k))
        m = src.main_viewport()
        dst.reset_main_viewport(center=m.dxf.center, size=(m.dxf.width, m.dxf.height))
        for e in src:
            if e.dxftype() == "VIEWPORT":
                if e.dxf.id == 1:
                    continue
                v = dst.add_viewport(center=e.dxf.center, size=(e.dxf.width, e.dxf.height),
                                     view_center_point=e.dxf.view_center_point, view_height=e.dxf.view_height)
                v.dxf.layer = e.dxf.layer
                v.dxf.flags = e.dxf.flags
                v.dxf.status = e.dxf.status
                continue
            if e.dxf.handle in clips:
                continue
            try:
                dst.add_entity(e.copy())
            except Exception as ex:                       # pragma: no cover - logged for QC
                self.report.setdefault("sheet_copy_skipped", []).append(f"{e.dxftype()}: {ex}")

    @staticmethod
    def _aim(vp, centre, view_height):
        vp.dxf.view_target_point = (0, 0, 0)
        vp.dxf.view_direction_vector = (0, 0, 1)
        vp.dxf.view_twist_angle = 0
        vp.dxf.view_center_point = centre
        vp.dxf.view_height = view_height

    def setup_sheet(self, lay, sp):
        S = sp["scale"]
        vps = [v for v in lay.query("VIEWPORT") if v.dxf.id != 1]
        main = max(vps, key=lambda v: v.dxf.width * v.dxf.height if v.dxf.width < 420 else 0)
        rep = self.report.setdefault("viewports", {})[sp["name"]] = {}
        for v in vps:
            c = v.dxf.center
            if v is main:
                if sp.get("main_width"):         # narrower window keeps the neighbouring building out
                    v.dxf.width = sp["main_width"]
                self._aim(v, tuple(sp["view_centre"]), main.dxf.height * S)
                rep["main"] = f"1:{S}"
            elif c.x > 420 or c.x < 0:                          # off-sheet helper viewports
                lay.delete_entity(v)
            elif 300 < c.x < 420 and v.dxf.width < 300:          # right box: safety legend (user's note)
                v.dxf.center, v.dxf.width = (344.7, c.y), 180.0             # template clip 254.7..434.7
                lb = self.legend_box
                ls = max((lb[2] - lb[0]) / v.dxf.width, (lb[3] - lb[1]) / v.dxf.height) * 1.04
                self._aim(v, ((lb[0] + lb[2]) / 2, (lb[1] + lb[3]) / 2), v.dxf.height * ls)
                rep["legend"] = f"1:{ls:.0f}"
            elif v.dxf.width < 300:                             # left box: production note / site schedule
                v.dxf.center, v.dxf.width = (150.7, c.y), 208.0             # template clip 46.7..254.7
                nb = sp["note_box"]
                k = max((nb[2] - nb[0]) / v.dxf.width, (nb[3] - nb[1]) / v.dxf.height) * 1.04
                self._aim(v, ((nb[0] + nb[2]) / 2, (nb[1] + nb[3]) / 2), v.dxf.height * k)
                rep["note"] = f"1:{k:.0f}"
        for e in lay.query("MTEXT"):
            t = e.plain_text().strip()
            if re.fullmatch(r"1/\d+", t):
                e.text = re.sub(r"1/\d+", f"1/{S}", e.text)
            elif re.fullmatch(r"\d\d", t):
                e.text = e.text.replace(t, sp["no"])
            elif "ExSRcvak" in e.text:
                e.text = r"\pxqc;{" + KHR + r"\C7;" + sp["title_kh"].replace("{EN}", EN) + "}"

    def title_block(self):
        p = self.m["project"]
        mts = list(self.doc.blocks.get("SHEET").query("MTEXT"))
        name_rows = [e.dxf.insert.y for e in mts if "KUseday" in e.text or "vas;eday" in e.text]
        for e in mts:
            if "SEIN TOGETHER" in e.text:         # English name first, Khmer name behind it (user 2026-12-21)
                e.text = (r"\pxqc;{\fArial|b1|i0|c0|p34;\H0.44266x;\C256;" + p["company_en"] +
                          r"\P" + KHR + r"\H1.25x;\C7;" + p["company_kh"] + "}")
            elif "Le Urban" in e.text:            # address in Khmer (user 2026-12-21)
                e.text = (r"{" + KH + r"\C7;        \C256;Gasydæan³ \C7;" + p["address_kh"] + "}")
            elif re.search(r"\d\d ?-\d\d-20\d\d", e.text):
                e.text = re.sub(r"\d\d ?-\d\d-20\d\d", p["date"], e.text)
            elif ("Limon" in e.text and 225 < e.dxf.insert.x < 270
                  and any(abs(e.dxf.insert.y - r) < 2.0 for r in name_rows)
                  and "KUseday" not in e.text and "vas;eday" not in e.text):
                e.text = r"{" + KH + r"\C7;" + p["drawn_by_kh"] + "}"


def offset_polygon(pts, d):
    """Offset a simple closed polygon by d (negative = inwards), mitred corners."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2
    sgn = 1 if area > 0 else -1                  # CCW: outward normal is (dy, -dx)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0)
        nx, ny = (y1 - y0) / L * sgn * d, -(x1 - x0) / L * sgn * d
        lines.append(((x0 + nx, y0 + ny), (x1 + nx, y1 + ny)))
    out = []
    for i in range(n):
        (a, b), (c, e) = lines[i - 1], lines[i]
        d1 = (b[0] - a[0], b[1] - a[1])
        d2 = (e[0] - c[0], e[1] - c[1])
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            out.append(c)
            continue
        t = ((c[0] - a[0]) * d2[1] - (c[1] - a[1]) * d2[0]) / den
        out.append((a[0] + d1[0] * t, a[1] + d1[1] * t))
    return out


def build(model_path: Path) -> Path:
    model = json.loads(model_path.read_text(encoding="utf-8"))
    doc = ezdxf.readfile(BASE_DXF)
    f = Factory(doc, model)
    f.prepare()
    f.site()
    st = model["site"]
    f.images(st)
    for b in model["buildings"]:
        f.building(b)
    f.legend_box = f.legend(tuple(model["legend_at"]))
    for sp in model["sheets"]:
        if sp.get("note"):
            n = sp["note"]
            sp["note_box"] = f.note_list(n["at"], n["title_kh"], n["title_en"], n["rows"], n["h"])
        elif sp.get("schedule"):
            sp["note_box"] = st["_schedule_box"]
    f.sheets()
    out = ROOT / "OUTPUT" / "WORK" / "dxf" / f"{model['project']['id']}.dxf"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.header["$INSUNITS"] = 4
    doc.saveas(out)
    f.report["dynamic_inserts"] = f.dyn
    (out.parent / f"{model['project']['id']}_build_report.json").write_text(
        json.dumps(f.report, indent=1, ensure_ascii=False), encoding="utf-8")
    log.info("wrote %s", out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", type=Path, required=True)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    build(a.model.resolve())


if __name__ == "__main__":
    main()
