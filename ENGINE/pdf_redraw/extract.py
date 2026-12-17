"""Extract a house-style production sheet (AutoCAD-plotted vector PDF) into a JSON model.

Works on our own plotted sheets (Kniteracy R04 style): A3, 1:S, colour plot. What is read:
- calibration: grid dimension chain texts ("5000 5000 ... 5500") -> pt -> mm (least squares)
- walls:     black 45/135 deg ANSI31 hatch segments; their square bboxes give 100 / 200 strips
- detail:    every other black stroke inside the drawing area (furniture, doors, equipment,
             stairs, toilets) as polylines in model mm - traced, INFERRED
- yellow:    house evacuation-path / zone polylines (F8D731)
- symbols:   colour clusters -> house block roles (smoke, hose reel, light, extinguisher, alarm,
             switch, first aid, exit sign, assembly)
- arrows:    evacuate-direction arrows (centre + direction)
- texts:     Limon S1 L (Khmer, legacy 8-bit font: bytes kept as Latin-1) + English spans

Usage:
    python -m ENGINE.pdf_redraw.extract --pdf "<file.pdf>" --page 1 --out DATA/projects/<id>/pdf_extract.json
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import pymupdf as fitz

log = logging.getLogger(__name__)

BLACK = (0.0, 0.0, 0.0)
YELLOW = (0.97, 0.84, 0.19)
# stroke/fill colour (rounded to 2 dp) -> symbol role (learned from Kniteracy R04, page 2/3)
SYMBOL_COLOURS = {
    (0.8, 0.41, 0.16): "smoke_detector",
    (0.5, 0.5, 0.5): "fire_hose_reel",
    (0.36, 0.05, 0.06): "fire_hose_reel",
    (1.0, 0.5, 0.0): "emergency_light",
    (1.0, 0.0, 0.0): "red",                 # extinguisher or alarm: split by shape
    (0.9, 0.0, 0.0): "red",
    (0.87, 0.87, 0.0): "electrical_switch",
    (0.0, 1.0, 0.0): "first_aid",
    (0.0, 0.87, 0.43): "exit_sign",
    (0.18, 0.72, 0.0): "assembly_area",
}
ARROW_COLOURS = {(0.35, 0.73, 0.28), (0.5, 1.0, 0.87)}
NUM = re.compile(r"^\d{3,6}$")


def rgb(c) -> tuple | None:
    return tuple(round(v, 2) for v in c) if c else None


def _items_to_polylines(items) -> list[list[tuple[float, float]]]:
    """PyMuPDF path items -> polylines (pt). Beziers flattened to 6 segments."""
    out: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []

    def push(a, b):
        nonlocal cur
        if cur and abs(cur[-1][0] - a[0]) < 1e-3 and abs(cur[-1][1] - a[1]) < 1e-3:
            cur.append(b)
        else:
            if len(cur) > 1:
                out.append(cur)
            cur = [a, b]

    for it in items:
        k = it[0]
        if k == "l":
            push((it[1].x, it[1].y), (it[2].x, it[2].y))
        elif k == "c":
            p0, p1, p2, p3 = it[1], it[2], it[3], it[4]
            prev = (p0.x, p0.y)
            for i in range(1, 7):
                t = i / 6
                x = (1-t)**3*p0.x + 3*(1-t)**2*t*p1.x + 3*(1-t)*t**2*p2.x + t**3*p3.x
                y = (1-t)**3*p0.y + 3*(1-t)**2*t*p1.y + 3*(1-t)*t**2*p2.y + t**3*p3.y
                push(prev, (x, y))
                prev = (x, y)
        elif k == "re":
            r = it[1]
            pts = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1), (r.x0, r.y0)]
            for a, b in zip(pts, pts[1:]):
                push(a, b)
        elif k == "qu":
            q = it[1]
            pts = [(q.ul.x, q.ul.y), (q.ur.x, q.ur.y), (q.lr.x, q.lr.y), (q.ll.x, q.ll.y), (q.ul.x, q.ul.y)]
            for a, b in zip(pts, pts[1:]):
                push(a, b)
    if len(cur) > 1:
        out.append(cur)
    return out


def merge_collinear(polys: list[list], tol: float = 2.0) -> list[list]:
    """Join axis-aligned 2-point strokes that touch on the same line (plots split long lines
    into ~10 mm fragments: 230k strokes on Kniteracy sheet 03)."""
    lines = {"H": defaultdict(list), "V": defaultdict(list)}
    rest = []
    for pl in polys:
        if len(pl) == 2:
            (x1, y1), (x2, y2) = pl
            if abs(y1 - y2) < 0.5:
                lines["H"][round((y1 + y2) / 2)].append((min(x1, x2), max(x1, x2)))
                continue
            if abs(x1 - x2) < 0.5:
                lines["V"][round((x1 + x2) / 2)].append((min(y1, y2), max(y1, y2)))
                continue
        rest.append(pl)
    out = rest
    for d, groups in lines.items():
        for c, ivs in groups.items():
            ivs.sort()
            a, b = ivs[0]
            for s, e in ivs[1:]:
                if s <= b + tol:
                    b = max(b, e)
                else:
                    out.append([(a, c), (b, c)] if d == "H" else [(c, a), (c, b)])
                    a, b = s, e
            out.append([(a, c), (b, c)] if d == "H" else [(c, a), (c, b)])
    return out


class Extractor:
    def __init__(self, page: fitz.Page, x_spacing=None, y_spacing=None, scale: int | None = None):
        self.page = page
        self.spans = self._spans()
        self.drawings = page.get_drawings()
        self.x_spacing, self.y_spacing = x_spacing, y_spacing
        self.scale = scale

    # ------------------------------------------------------------------ text
    def _spans(self) -> list[dict]:
        out = []
        for b in self.page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for s in ln["spans"]:
                    t = "".join(c["c"] for c in s["chars"])
                    if t.strip():
                        out.append({"text": t, "font": s["font"], "size": s["size"],
                                    "bbox": tuple(s["bbox"]), "dir": tuple(round(v, 3) for v in ln["dir"])})
        return out

    # ------------------------------------------------------------------ calibration
    def calibrate(self) -> dict:
        """Fit pt -> mm from the bottom (X) and right (Y) grid dimension chains."""
        horiz = [s for s in self.spans if NUM.match(s["text"].strip()) and s["dir"] == (1.0, 0.0)]
        rows = defaultdict(list)
        for s in horiz:
            rows[round((s["bbox"][1] + s["bbox"][3]) / 2)].append(s)
        chain = max(rows.values(), key=len)
        chain.sort(key=lambda s: s["bbox"][0])
        xs = [int(s["text"]) for s in chain]
        xc = [(s["bbox"][0] + s["bbox"][2]) / 2 for s in chain]
        self.dim_row_y = min((s["bbox"][1] for s in chain))
        if self.x_spacing:
            assert xs == list(self.x_spacing), (xs, self.x_spacing)
        X = np.concatenate([[0], np.cumsum(xs)])
        mids = (X[:-1] + X[1:]) / 2
        kx, bx = np.polyfit(xc, mids, 1)            # mm = kx*pt + bx
        res = {"x_spacing": xs, "mm_per_pt": float(kx), "x0_pt": float(-bx / kx),
               "x_residual_mm": float(np.abs(np.polyval([kx, bx], xc) - mids).max())}
        vert = [s for s in self.spans if NUM.match(s["text"].strip()) and abs(s["dir"][1]) == 1.0]
        cols = defaultdict(list)
        for s in vert:
            cols[round((s["bbox"][0] + s["bbox"][2]) / 2)].append(s)
        self.dim_col_x = None
        if cols and max(len(v) for v in cols.values()) >= 2:
            chain = max(cols.values(), key=len)
            chain.sort(key=lambda s: -s["bbox"][1])         # bottom (south) first
            ys = [int(s["text"]) for s in chain]
            yc = [(s["bbox"][1] + s["bbox"][3]) / 2 for s in chain]
            Y = np.concatenate([[0], np.cumsum(ys)])
            mids = (Y[:-1] + Y[1:]) / 2
            ky, by = np.polyfit(yc, mids, 1)            # ky negative (pdf y down)
            res.update({"y_spacing": ys, "y0_pt": float(-by / ky), "mm_per_pt_y": float(-ky),
                        "y_residual_mm": float(np.abs(np.polyval([ky, by], yc) - mids).max())})
            self.dim_col_x = min(s["bbox"][0] for s in chain)
        self.k = res["mm_per_pt"]
        self.x0 = res["x0_pt"]
        self.y0 = res.get("y0_pt")
        self.cal = res
        return res

    def set_y_origin(self, y0_pt: float, y_spacing: list[int], how: str) -> None:
        self.y0 = y0_pt
        self.cal.update({"y_spacing": y_spacing, "y0_pt": y0_pt, "y_method": how})

    def mm(self, x: float, y: float) -> tuple[float, float]:
        return (round((x - self.x0) * self.k, 1), round((self.y0 - y) * self.k, 1))

    # ------------------------------------------------------------------ area
    def area(self) -> fitz.Rect:
        """Drawing area: above the X dimension chain, left of the Y chain, inside the frame."""
        bottom = self.dim_row_y - 6
        right = (self.dim_col_x - 4) if self.dim_col_x else self.page.rect.width - 40
        return fitz.Rect(40, 30, right, bottom)

    # ------------------------------------------------------------------ geometry
    def run(self) -> dict:
        area = self.area()
        hatch_sq = []                 # (x0,y0,x1,y1) pt of wall hatch segments
        black_polys = []
        fills = []
        yellow_polys = []
        sym_parts = defaultdict(list)
        arrow_parts = []
        for g in self.drawings:
            r = g["rect"]
            # not Rect.intersects(): a single horizontal/vertical line has an EMPTY rect and
            # would be dropped (all machine outlines on Kniteracy sheet 03 were lost that way)
            if r.x1 < area.x0 or r.x0 > area.x1 or r.y1 < area.y0 or r.y0 > area.y1:
                continue
            col = rgb(g.get("color")) or rgb(g.get("fill"))
            polys = _items_to_polylines(g["items"])
            if col == BLACK and g.get("fill") is None:
                for pl in polys:
                    if len(pl) == 2:
                        (ax, ay), (bx, by) = pl
                        L = math.hypot(bx - ax, by - ay)
                        if L > 0.05:
                            ang = round(math.degrees(math.atan2(by - ay, bx - ax)) % 180)
                            if ang in (45, 135) and L < 3.0:
                                hatch_sq.append((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by), L))
                                continue
                    black_polys.append(pl)
            elif col == YELLOW:
                yellow_polys += polys
            elif col in ARROW_COLOURS:
                arrow_parts.append((r, polys))
            elif col in SYMBOL_COLOURS:
                sym_parts[SYMBOL_COLOURS[col]].append(r)
            elif col == BLACK:
                black_polys += polys            # filled black (machines, column webs, handles)
                fills += [pl for pl in polys if len(pl) >= 4]
        walls = self._extend(self._walls(hatch_sq), black_polys)
        detail = self._detail(black_polys, walls)
        out = {
            "calibration": self.cal,
            "area_pt": list(area),
            "walls": walls,
            "detail": detail,
            "yellow": [[self.mm(*p) for p in pl] for pl in yellow_polys],
            "fills": list({tuple(round(v) for p in pl for v in self.mm(*p)): [self.mm(*p) for p in pl]
                           for pl in fills}.values()),
            "symbols": self._symbols(sym_parts),
            "arrows": self._arrows(arrow_parts),
            "texts": self._texts(area),
            "counts": {"hatch_segments": len(hatch_sq), "black_polylines": len(black_polys)},
        }
        return out

    def _walls(self, sq) -> list[dict]:
        """Group hatch squares into straight wall strips (thickness from the square size)."""
        k = self.k
        strips = []
        def snap(vals: list[float], tol: float) -> dict[float, float]:
            """Map each value to the first value of its cluster (sorted, gap < tol)."""
            out, ref = {}, None
            for v in sorted(set(vals)):
                if ref is None or v - ref > tol:
                    ref = v
                out[v] = ref
            return out

        for horizontal in (True, False):
            groups = defaultdict(list)
            cand = []
            for x0, y0, x1, y1, L in sq:
                t = (y1 - y0) if horizontal else (x1 - x0)
                if 80 < t * k < 230:
                    cand.append((x0, y0, x1, y1))
            lo = snap([(c[1] if horizontal else c[0]) for c in cand], 0.3)
            for x0, y0, x1, y1 in cand:
                c0 = lo[y0 if horizontal else x0]
                t = (y1 - y0) if horizontal else (x1 - x0)
                key = (c0, c0 + (200 if t * k > 150 else 100) / k)
                key = (round(key[0] * k / 25), round(key[1] * k / 25))
                groups[key].append((x0, x1) if horizontal else (y0, y1))
            for key, ivs in groups.items():
                ivs.sort()
                run = [ivs[0]]
                for a, b in ivs[1:]:
                    if a - run[-1][1] < 5.0:           # hatch drawn in fragments: bridge < ~530 mm (doors are wider)
                        run.append((a, max(b, run[-1][1])))
                    else:
                        strips.append((horizontal, key, run))
                        run = [(a, b)]
                strips.append((horizontal, key, run))
        out = []
        for horizontal, key, run in strips:
            if len(run) < 3:
                continue
            a, b = run[0][0], max(r[1] for r in run)
            c0, c1 = key[0] * 25 / k, key[1] * 25 / k
            t = (c1 - c0) * k
            t = 200 if t > 150 else 100
            if horizontal:
                (x0, ya), (x1, yb) = self.mm(a, c1), self.mm(b, c0)
                cy = (ya + yb) / 2
                out.append({"t": t, "dir": "H", "a": min(x0, x1), "b": max(x0, x1), "at": round(cy, 1)})
            else:
                (xa, y0), (xb, y1) = self.mm(c0, b), self.mm(c1, a)
                cx = (xa + xb) / 2
                out.append({"t": t, "dir": "V", "a": min(y0, y1), "b": max(y0, y1), "at": round(cx, 1)})
        uniq = {}
        for w in out:                     # sheets drawn twice (overlapping copies) give duplicates
            if w["b"] - w["a"] > 250:
                uniq.setdefault((w["dir"], w["t"], round(w["a"] / 20), round(w["b"] / 20), round(w["at"] / 20)), w)
        return list(uniq.values())

    def _extend(self, walls: list[dict], polys) -> list[dict]:
        """Hatch stops short of wall ends: extend each strip along its two outline edges
        (intersection of both edges' contiguous coverage), then snap ends onto a crossing wall."""
        edges = {"H": defaultdict(list), "V": defaultdict(list)}
        for pl in polys:
            for p, q in zip(pl, pl[1:]):
                (x1, y1), (x2, y2) = self.mm(*p), self.mm(*q)
                if abs(y1 - y2) < 3 and abs(x1 - x2) > 20:
                    edges["H"][round(y1 / 10)].append((min(x1, x2), max(x1, x2)))
                elif abs(x1 - x2) < 3 and abs(y1 - y2) > 20:
                    edges["V"][round(x1 / 10)].append((min(y1, y2), max(y1, y2)))

        def coverage(d, c, a, b):
            ivs = sorted(iv for k in (round(c / 10) - 1, round(c / 10), round(c / 10) + 1) for iv in edges[d].get(k, []))
            lo, hi = a, b
            changed = True
            while changed:
                changed = False
                for s, e in ivs:
                    if s < lo - 1 and e >= lo - 40:
                        lo, changed = s, True
                    if e > hi + 1 and s <= hi + 40:
                        hi, changed = e, True
            return lo, hi

        for w in walls:
            h = w["t"] / 2
            l1, h1 = coverage(w["dir"], w["at"] - h, w["a"], w["b"])
            l2, h2 = coverage(w["dir"], w["at"] + h, w["a"], w["b"])
            w["a"], w["b"] = round(max(l1, l2), 1), round(min(h1, h2), 1)
        for w in walls:                                   # close corners / T-junctions
            for o in walls:
                if o["dir"] == w["dir"] or not (o["a"] - 300 < w["at"] < o["b"] + 300):
                    continue
                lo, hi = o["at"] - o["t"] / 2, o["at"] + o["t"] / 2
                if lo - 350 < w["b"] < hi:            # end b stops short of / inside o -> run into it
                    w["b"] = round(hi, 1)
                if lo < w["a"] < hi + 350:
                    w["a"] = round(lo, 1)
        return walls

    def _detail(self, polys, walls) -> list[list]:
        """Black linework that is not a wall edge -> model polylines."""
        def on_wall(p, q) -> bool:
            (x1, y1), (x2, y2) = p, q
            for w in walls:
                h = w["t"] / 2 + 30
                if w["dir"] == "H" and abs(y1 - y2) < 5 and abs((y1 + y2) / 2 - w["at"]) < h \
                        and min(x1, x2) > w["a"] - 400 and max(x1, x2) < w["b"] + 400:
                    return True
                if w["dir"] == "V" and abs(x1 - x2) < 5 and abs((x1 + x2) / 2 - w["at"]) < h \
                        and min(y1, y2) > w["a"] - 400 and max(y1, y2) < w["b"] + 400:
                    return True
                # short end caps across a strip
                if w["dir"] == "H" and abs(x1 - x2) < 5 and min(y1, y2) >= w["at"] - h and max(y1, y2) <= w["at"] + h \
                        and w["a"] - 60 < x1 < w["b"] + 60:
                    return True
                if w["dir"] == "V" and abs(y1 - y2) < 5 and min(x1, x2) >= w["at"] - h and max(x1, x2) <= w["at"] + h \
                        and w["a"] - 60 < y1 < w["b"] + 60:
                    return True
            return False

        out = []
        seen = set()
        for pl in polys:
            pts = [self.mm(*p) for p in pl]
            key = tuple((round(x / 5), round(y / 5)) for x, y in pts)
            if key in seen or key[::-1] in seen:          # same stroke drawn twice / reversed
                continue
            seen.add(key)
            if len(pts) == 2:
                if math.dist(*pts) < 1:
                    continue
                if on_wall(*pts):
                    continue
                out.append(pts)
            else:
                # split a polyline where it runs along a wall edge
                cur = [pts[0]]
                for p, q in zip(pts, pts[1:]):
                    if on_wall(p, q):
                        if len(cur) > 1:
                            out.append(cur)
                        cur = [q]
                    else:
                        cur.append(q)
                if len(cur) > 1:
                    out.append(cur)
        return merge_collinear(out)

    def _symbols(self, parts) -> list[dict]:
        out = []
        for role, rects in parts.items():
            rects = sorted(rects, key=lambda r: (r.x0, r.y0))
            tol = 1.5 if role == "red" else 0.8     # extinguisher body is split by a white band
            if role == "red":                       # thin red strokes (door leaves, outlines) are not symbols
                rects = [r for r in rects if min(r.width, r.height) * self.k > 40 or r.width * r.height * self.k ** 2 > 4000]
            clusters: list[fitz.Rect] = []
            for r in rects:
                for i, c in enumerate(clusters):
                    if (c + (-tol, -tol, tol, tol)).intersects(r):
                        clusters[i] = c | r
                        break
                else:
                    clusters.append(fitz.Rect(r))
            # merge again (chains)
            merged = True
            while merged:
                merged = False
                for i in range(len(clusters)):
                    for j in range(i + 1, len(clusters)):
                        if (clusters[i] + (-tol, -tol, tol, tol)).intersects(clusters[j]):
                            clusters[i] |= clusters[j]
                            del clusters[j]
                            merged = True
                            break
                    if merged:
                        break
            for c in clusters:
                w, h = c.width * self.k, c.height * self.k
                if max(w, h) < 120:
                    continue
                kind = role
                if role == "first_aid" and (max(w, h) > 1300 or max(w, h) > 1.6 * min(w, h)):
                    continue                            # green pipework (fire fighting system), not a kit
                if role == "red":                   # size rules measured on Kniteracy R04 (mm)
                    lo, hi = min(w, h), max(w, h)
                    if 600 < hi < 1300 and hi > 2 * lo and lo > 200:
                        kind = "fire_extinguisher"
                    elif 750 < lo and hi < 1200:
                        kind = "fire_hose_reel"         # red frame around the grey coil
                    elif 250 < lo < 500 and 500 < hi < 800:
                        kind = "fire_alarm"
                    else:
                        continue                        # red linework (door leaves etc.) - not a symbol
                x, y = self.mm((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2)
                out.append({"role": kind, "x": x, "y": y, "w": round(w), "h": round(h),
                            "vertical": h > w})
        # one symbol found by two colours (hose reel: red frame + grey coil) -> keep the larger
        out.sort(key=lambda o: -max(o["w"], o["h"]))
        keep = []
        for o in out:
            if not any(q["role"] == o["role"] and math.dist((q["x"], q["y"]), (o["x"], o["y"])) < 0.6 * max(q["w"], q["h"])
                       for q in keep):
                keep.append(o)
        return keep

    def _arrows(self, parts) -> list[dict]:
        """Arrow = cluster of arrow-colour paths; direction from the head (wider end)."""
        rects = []
        for r, polys in parts:
            pts = [p for pl in polys for p in pl]
            rects.append((fitz.Rect(r), pts))
        clusters: list[tuple[fitz.Rect, list]] = []
        for r, pts in rects:
            for i, (c, cp) in enumerate(clusters):
                if (c + (-0.3, -0.3, 0.3, 0.3)).intersects(r):
                    clusters[i] = (c | r, cp + pts)
                    break
            else:
                clusters.append((r, list(pts)))
        out = []
        for c, pts in clusters:
            if len(pts) < 3:
                continue
            P = np.array([self.mm(*p) for p in pts])
            ctr = P.mean(axis=0)
            w, h = np.ptp(P[:, 0]), np.ptp(P[:, 1])
            axis = np.array([1.0, 0.0]) if w >= h else np.array([0.0, 1.0])
            perp = np.array([-axis[1], axis[0]])
            t = (P - ctr) @ axis
            s = np.abs((P - ctr) @ perp)
            lo, hi = t.min(), t.max()
            # head = the end whose points spread wider across the axis
            near_hi = s[t > hi - 0.35 * (hi - lo)].max(initial=0)
            near_lo = s[t < lo + 0.35 * (hi - lo)].max(initial=0)
            d = axis if near_hi >= near_lo else -axis
            out.append({"x": round(float(ctr[0]), 1), "y": round(float(ctr[1]), 1),
                        "angle": round(math.degrees(math.atan2(d[1], d[0])) % 360, 1),
                        "len": round(float(max(w, h)))})
        out.sort(key=lambda a: -a["len"])          # fill + outline of one arrow -> keep one
        keep = []
        for a in out:
            if a["len"] > 300 and not any(math.dist((a["x"], a["y"]), (q["x"], q["y"])) < 0.5 * q["len"] for q in keep):
                keep.append(a)
        return keep

    def _texts(self, area) -> list[dict]:
        out = []
        for s in self.spans:
            x0, y0, x1, y1 = s["bbox"]
            if not area.contains(fitz.Point((x0 + x1) / 2, (y0 + y1) / 2)):
                continue
            t = s["text"]
            # Limon (legacy Khmer) glyph codes come back as cp1252 characters: keep them as-is,
            # AutoCAD stores the same characters in the MTEXT.
            cx, cy = self.mm((x0 + x1) / 2, (y0 + y1) / 2)
            rot = round(math.degrees(math.atan2(-s["dir"][1], s["dir"][0])) % 360)
            out.append({"text": t.strip(), "font": s["font"], "size_pt": round(s["size"], 2),
                        "x": cx, "y": cy, "rot": rot,
                        "w": round((x1 - x0) * self.k), "h": round((y1 - y0) * self.k)})
        return out


def legend_rows(page: fitz.Page) -> list[dict]:
    """Numbered room list in the sheet legend strip: '(n) Khmer / English' rows."""
    spans = Extractor(page).spans
    nums = [s for s in spans if re.fullmatch(r"\d", s["text"].strip()) and s["bbox"][1] > page.rect.height * 0.72]
    out = []
    for n in nums:
        x1, yc = n["bbox"][2], (n["bbox"][1] + n["bbox"][3]) / 2
        near = [s for s in spans if s is not n and 2 < s["bbox"][0] - x1 < 40 and abs((s["bbox"][1] + s["bbox"][3]) / 2 - yc) < 14]
        kh = next((s["text"] for s in near if s["font"].startswith("Limon")), "")
        en = next((s["text"] for s in near if not s["font"].startswith("Limon")), "")
        if en:
            out.append({"no": int(n["text"]), "kh": kh, "en": en.strip()})
    return sorted(out, key=lambda r: r["no"])


def detect_y_grid(ex: Extractor, x_lines_mm: list[float]) -> list[float]:
    """Y positions (mm, pdf-down sign) of column rows: steel I-columns = clusters of short black
    strokes centred on the X grid lines. Returns pt y-centres of rows found on >= 3 X lines."""
    k = ex.k
    hits = defaultdict(int)
    for g in ex.drawings:
        if rgb(g.get("color")) != BLACK:
            continue
        r = g["rect"]
        if r.width * k > 400 or r.height * k > 400 or r.width * k < 150:
            continue
        cx = (r.x0 + r.x1) / 2
        xm = (cx - ex.x0) * k
        if min(abs(xm - X) for X in x_lines_mm) < 60:
            hits[round((r.y0 + r.y1) / 2 * 2) / 2] += 1
    return sorted(y for y, n in hits.items() if n >= 3)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--page", type=int, required=True, help="0-based page index")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--y-spacing", help="Y bays when the sheet has no Y dimension chain, e.g. 5000*8")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    doc = fitz.open(a.pdf)
    ex = Extractor(doc[a.page])
    cal = ex.calibrate()
    if "y_spacing" not in cal:
        if not a.y_spacing:
            raise SystemExit("no Y dimension chain on this sheet: pass --y-spacing, e.g. 5000*8")
        n, _, m = a.y_spacing.partition("*")
        ys = [int(n)] * int(m or 1)
        ex.y0 = ex.page.rect.height                          # provisional origin
        ex.cal["y0_pt"] = ex.y0
        prov = ex.run()["walls"]
        hz = sorted({w["at"] for w in prov if w["dir"] == "H" and w["t"] == 200 and w["b"] - w["a"] > 8000})
        mid = (hz[0] + hz[-1]) / 2                            # perimeter wall centre lines
        y_first = mid - sum(ys) / 2
        ex.set_y_origin(ex.y0 - y_first / ex.k, ys,
                        f"INFERRED: {a.y_spacing} centred between the north/south 200 walls "
                        f"({hz[-1] - hz[0]:.0f} mm apart)")
    log.info("calibration %s", ex.cal)
    data = ex.run()
    data["legend_rows"] = legend_rows(doc[a.page])
    data["source"] = {"pdf": str(a.pdf), "page": a.page}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    log.info("walls %d, detail %d, yellow %d, symbols %d, arrows %d, texts %d",
             len(data["walls"]), len(data["detail"]), len(data["yellow"]), len(data["symbols"]),
             len(data["arrows"]), len(data["texts"]))


if __name__ == "__main__":
    main()
