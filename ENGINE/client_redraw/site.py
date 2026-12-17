"""Overall site plan (sheet 01) for a client-redraw project, Kniteracy sheet-01 convention.

Model space: red land-boundary wall (200 band, SOLID), gate opening + Entrance/Exit marker, road + sidewalk
along the gate side, building roof (PLASTI) on the production-plan outline, numbered facilities, assembly
area, boundary edge lengths. Paper space (layout '1' of the library): main viewport at 1:<scale>, location
map image + QR code + north arrow + numbered facility legend on the right, title block filled by Builder.sheet().

Usage:
    python -m ENGINE.client_redraw.site --model DATA/projects/KH_FACTORY_0821/model.json \
        --site DATA/projects/KH_FACTORY_0821/site/site.json
Writes OUTPUT/DXF/<id>_SITE.dxf (+ _build_report.json)
"""
from __future__ import annotations

import argparse
import json
import logging
import math
from pathlib import Path

import ezdxf
import ezdxf.bbox

from ENGINE.client_redraw.build import dist_to_segment
from ENGINE.factory_from_sketch.build import BASE_DXF, EN, KH, ROOT, Builder

log = logging.getLogger(__name__)
RED = {"layer": "02-Wall", "color": 1}


def offset_polygon(pts, d):
    """Offset a CCW/CW simple polygon by d (positive = to the left of each edge)."""
    n = len(pts)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        lines.append(((x0 + nx * d, y0 + ny * d), (x1 - x0, y1 - y0)))
    out = []
    for i in range(n):
        (p, u), (q, v) = lines[i - 1], lines[i]
        den = u[0] * v[1] - u[1] * v[0]
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        out.append((p[0] + t * u[0], p[1] + t * u[1]))
    return out


def signed_area(pts):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])) / 2


class SiteBuilder(Builder):
    def __init__(self, doc, model, site):
        model = {**model, "sheet": {**model["sheet"], "layout": site["sheet"]["layout"]}}
        super().__init__(doc, model)
        self.site = site
        self.S = site["sheet"]["scale"]
        self._ctx = None
        fits = lambda ex: next(k for k in site["sheet"]["scales"]
                               if (ex[2] - ex[0]) / k <= self.MAIN_VP[0] and (ex[3] - ex[1]) / k <= self.MAIN_VP[1])
        # S = annotation scale of our plot (text, symbols, hatch: sized as a 1:S plot drawing);
        # VS = main viewport / title-block scale. sheet.fit 'park' (user 2026-12-15): the viewport shows the whole
        # master plan, our plot keeps its detail-size annotation (as the user's own zoomed screenshot).
        if self.S == "auto":                              # largest listed scale whose plot fills the main viewport
            self.S = fits(self._extents(site))
        self.VS = fits(self.extents()) if site["sheet"].get("fit") == "park" else self.S
        self.text_h = 2.0 * self.S
        self.report["scale"] = f"1:{self.VS}"
        self.report["annotation_scale"] = f"1:{self.S}"

    def label(self, kh, en, x, y, h=None, rot=0.0, attach=5):
        h = h or self.text_h
        body = (r"\pxqc;{" + KH + kh + r"\P" + EN + en + "}") if kh else (r"\pxqc;{" + EN + en + "}")
        t = self.msp.add_mtext(body, dxfattribs={"layer": "EVAC 1", "char_height": h, "attachment_point": attach,
                                                 "rotation": rot})
        t.dxf.insert = (x, y)
        return t

    def tagnum(self, no, x, y):
        r = 1.6 * self.S
        self.msp.add_circle((x, y), r, dxfattribs={"layer": "EVAC 1"})
        t = self.msp.add_mtext(str(no), dxfattribs={"layer": "EVAC 1", "char_height": 1.8 * self.S,
                                                   "attachment_point": 5})
        t.text = r"{" + EN + str(no) + "}"
        t.dxf.insert = (x, y)

    # ------------------------------------------------------------------ model space
    def boundary(self):
        b = self.site["boundary"]
        pts = [tuple(p) for p in b["points"]]
        t = b["wall_thickness"]
        ccw = signed_area(pts) > 0
        inner = offset_polygon(pts, (t if ccw else -t))          # wall band inside the land line
        gx0, gx1 = self.site["gate"]["x"]
        ny = pts[0][1]
        # band pieces: north edge is split by the gate opening
        outer_ring = pts + [pts[0]]
        inner_ring = inner + [inner[0]]
        n = len(pts)
        for i in range(n):
            a, b2 = outer_ring[i], outer_ring[i + 1]
            ia, ib = inner_ring[i], inner_ring[i + 1]
            quads = [(a, b2, ib, ia)]
            if i == 0:                                     # north edge (W -> E): cut the gate
                quads = [((a[0], ny), (gx0, ny), (gx0, ny - t), (ia[0], ny - t)),
                         ((gx1, ny), (b2[0], ny), (ib[0], ny - t), (gx1, ny - t))]
            ls = self.site["boundary"].get("line_style")
            for q in quads:
                if ls and not ls.get("fill", True):
                    # template (HK Meitai) land line: red double line (land line + inner wall face), lw 0.30, no fill
                    att = {"layer": "02-Wall", "color": ls.get("color", 1), "lineweight": ls.get("lineweight", 30),
                           "linetype": ls.get("linetype", "Continuous")}
                    self.msp.add_line(q[0], q[1], dxfattribs=att)
                    self.msp.add_line(q[3], q[2], dxfattribs=att)
                    continue
                self.msp.add_lwpolyline(q, close=True, dxfattribs=RED)
                h = self.msp.add_hatch(color=1, dxfattribs={"layer": "02-Wall"})
                h.paths.add_polyline_path(q, is_closed=True)
        self.count("boundary_wall_pieces", n + 1)
        # gate: sliding/retractable gate line + entrance marker
        self.msp.add_line((gx0, ny - t / 2), (gx1, ny - t / 2),
                          dxfattribs={"layer": "02-Wall", "color": 1, "linetype": "DASHED", "ltscale": self.S / 2})
        xm = (gx0 + gx1) / 2
        tri = [(xm - 900, ny + 2600), (xm + 900, ny + 2600), (xm, ny + 900)]
        self.msp.add_solid(tri, dxfattribs={"layer": "EVAC 1", "color": 1})
        g = self.site["gate"]
        self.label(g["kh"], g["en"], xm, ny + 4300)
        # edge lengths
        for i in range(n):
            (x0, y0), (x1, y1) = outer_ring[i], outer_ring[i + 1]
            L = math.hypot(x1 - x0, y1 - y0)
            ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
            nx, ny_ = (y1 - y0) / L, -(x1 - x0) / L           # right-hand normal = outside for CCW
            if not ccw:
                nx, ny_ = -nx, -ny_
            off = 1300 if i else 1300 + self.site["road"]["sidewalk"] * 0 - 2600   # north: label inside
            mx, my = (x0 + x1) / 2 + nx * off, (y0 + y1) / 2 + ny_ * off
            rot = ang if -90 < ang <= 90 else ang + 180
            self.label("", f"{L / 1000:.2f} m", mx, my, h=self.text_h * 0.9, rot=rot)
        self.boundary_pts, self.inner_pts = pts, inner

    def road(self):
        r = self.site["road"]
        ny = self.boundary_pts[0][1]
        x0, x1 = r["extend"]
        y_sw = ny + r["sidewalk"]
        y_far = y_sw + r["width"]
        if r["sidewalk"] > 0:
            self.msp.add_line((x0, y_sw), (x1, y_sw), dxfattribs={"layer": "0", "color": 8})
        self.msp.add_line((x0, y_far), (x1, y_far), dxfattribs={"layer": "0", "color": 8})
        self.msp.add_line((x0, ny), (x1, ny), dxfattribs={"layer": "0", "color": 8})
        self.msp.add_line((x0, (y_sw + y_far) / 2), (x1, (y_sw + y_far) / 2),
                          dxfattribs={"layer": "0", "color": 8, "linetype": "CENTER", "ltscale": self.S / 2})
        if r.get("label_at_view_scale"):
            self.label(r["kh"], r["en"], r.get("label_x", (x0 + x1) / 2), (y_sw + y_far) / 2 + 300, h=1.5 * self.VS)
        else:
            self.label(r["kh"], r["en"], (x0 + x1) / 2 + 12000, (y_sw + y_far) / 2 + 1700)
        self.count("road")

    def road_arrows(self):
        """Template (HK Meitai) road convention: the road's two edges end in an open arrow head pointing where the
        road goes, with a 'towards ...' label past the tip. Drawn at the view scale (readable on the sheet)."""
        att = {"layer": "0", "color": 7, "lineweight": 30}
        for a in self.site.get("road_arrows", []):
            y0, y1 = a["band_y"]
            xa, xb = a["x"]
            d = a.get("dir", 1)
            w = y1 - y0
            fl, tip = 0.30 * w, 0.55 * w                       # flare and head length (as the template arrow)
            ym = (y0 + y1) / 2
            pts = [(xa, y1), (xb, y1), (xb, y1 + fl), (xb + d * tip, ym), (xb, y0 - fl), (xb, y0), (xa, y0)]
            self.msp.add_lwpolyline(pts, dxfattribs=att)
            tx = xb + d * (tip + 1.0 * self.VS)
            t = self.msp.add_mtext(r"{" + KH + a["kh"] + r"\P" + EN + a["en"] + "}",
                                   dxfattribs={"layer": "EVAC 1", "char_height": 1.5 * self.VS,
                                               "attachment_point": 4 if d > 0 else 6})
            t.dxf.insert = (tx, ym)
            self.count("road_arrows")

    def garden(self):
        g = self.site.get("garden")
        if not g:
            return
        poly = [tuple(p) for p in g["polygon"]]
        self.layer("SITE-GARDEN", 3, 0)
        self.msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "SITE-GARDEN", "color": 3})
        hc = g["hatch"]
        h = self.msp.add_hatch(color=hc.get("color", 3), dxfattribs={"layer": "SITE-GARDEN"})
        h.set_pattern_fill(hc["pattern"], scale=hc.get("scale_per_view", 0.4) * self.VS, angle=0)
        h.paths.add_polyline_path(poly, is_closed=True)
        cx = sum(p[0] for p in poly) / len(poly)
        cy = sum(p[1] for p in poly) / len(poly)
        self.label(g["kh"], g["en"], cx, cy, h=self.text_h)
        # trees: library block centred on each point (block geometry is far from its base point)
        tr = g["trees"]
        blk = self.doc.blocks.get(tr["block"])
        from ezdxf import bbox as _bb
        ext = _bb.extents(blk)
        bw = ext.extmax.x - ext.extmin.x
        sc = tr["canopy_mm"] / bw
        bc = ((ext.extmin.x + ext.extmax.x) / 2, (ext.extmin.y + ext.extmax.y) / 2)
        pts = []
        for row in tr.get("rows", []):
            (ax, ay), (bx, by), st = row["from"], row["to"], row["step"]
            n = max(1, int(math.hypot(bx - ax, by - ay) // st))
            pts += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n + 1)]
        es = tr.get("east_strip")
        if es:
            poly_b = self.boundary_pts
            bo = [tuple(p) for p in self.m["outline"]["points"]]
            (sx, sy), (nx_, ny_) = poly_b[2], poly_b[1]              # east land line SE -> NE
            (bsx, bsy), (bnx, bny) = bo[1], bo[2]                   # building east face
            y = es["y"][0]
            while y <= es["y"][1]:
                xw = sx + (y - sy) * (nx_ - sx) / (ny_ - sy)
                xbld = bsx + (y - bsy) * (bnx - bsx) / (bny - bsy)
                pts.append(((xw + xbld) / 2, y))
                y += es["step"]
        for (x, y) in pts:
            self.msp.add_blockref(tr["block"], (x - sc * bc[0], y - sc * bc[1]),
                                  dxfattribs={"xscale": sc, "yscale": sc, "layer": "SITE-GARDEN"})
        self.count("trees", len(pts))

    def building(self):
        poly = [tuple(p) for p in self.m["outline"]["points"]]
        roof = offset_polygon(poly, -100 if signed_area(poly) > 0 else 100)   # outer wall face
        self.msp.add_lwpolyline(roof, close=True, dxfattribs={"layer": "02-Wall"})
        rf = self.site["roof"]
        h = self.msp.add_hatch(color=rf["color"], dxfattribs={"layer": "0"})
        h.set_pattern_fill(rf["pattern"], scale=rf["scale_at_650"] * self.S / 650, angle=rf["angle"])
        h.paths.add_polyline_path(roof, is_closed=True)
        # canopies / awnings of the ground floor (outline only)
        for cp in self.m["floors"]["1F"].get("canopies", []):
            x0, y0, x1, y1 = cp["box"]
            self.rect(x0, y0, x1, y1, "FC-CANOPY" if self.doc.layers.has_entry("FC-CANOPY") else "0")
        cx = sum(p[0] for p in poly) / len(poly)
        cy = sum(p[1] for p in poly) / len(poly)
        self.label("GKarplitkmµ", "Production building", cx, cy + 2000, h=self.text_h * 1.4)
        self.label("", "2 storeys", cx, cy - 2200, h=self.text_h)
        self.count("buildings")

    def facilities(self):
        f_out = []
        e = self.boundary_pts
        for f in self.site["facilities"]:
            if "box" in f:
                x0, y0, x1, y1 = f["box"]
                self.rect(x0, y0, x1, y1, "02-Wall")
                c = ((x0 + x1) / 2, (y0 + y1) / 2)
                self.tagnum(f["no"], c[0] + 4500, c[1] - 2600)
            else:
                # strip along the east boundary between two y values, depth inward
                (ax, ay), (bx, by) = e[2], e[1]                  # SE -> NE (east line)
                ux, uy = bx - ax, by - ay
                L = math.hypot(ux, uy)
                ux, uy = ux / L, uy / L
                nx, ny = -uy, ux                                  # left of SE->NE = inside
                t = self.site["boundary"]["wall_thickness"]
                ys = f["along_east"]["y"]
                d = f["along_east"]["depth"]
                q = []
                for yy, dd in ((ys[0], t), (ys[1], t), (ys[1], t + d), (ys[0], t + d)):
                    s = (yy - ay) / uy
                    q.append((ax + ux * s + nx * dd, ay + uy * s + ny * dd))
                self.msp.add_lwpolyline(q, close=True, dxfattribs={"layer": "02-Wall"})
                nseg = 5
                for k in range(1, nseg):
                    p0 = (q[0][0] + (q[1][0] - q[0][0]) * k / nseg, q[0][1] + (q[1][1] - q[0][1]) * k / nseg)
                    p1 = (q[3][0] + (q[2][0] - q[3][0]) * k / nseg, q[3][1] + (q[2][1] - q[3][1]) * k / nseg)
                    self.msp.add_line(p0, p1, dxfattribs={"layer": "02-Wall", "color": 8})
                c = (sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4)
                self.tagnum(f["no"], c[0] - 4200, c[1] - 1000)
            f_out.append(f)
            self.count("facilities")
        aa = self.site["assembly_area"]["at"]
        self.place(self.m["emergency_set"]["blocks"].get("assembly", "hom"), tuple(aa),
                   height=8.0 * self.S, layer="EVAC 1")
        self.facility_list = f_out

    def context(self):
        """Park master plan traced around our plot (grey, thin) + key-plan marks (layer frozen in the main view)."""
        mp = self.site.get("master_plan")
        if not mp:
            return
        from ENGINE.client_redraw.context import fit_similarity, page_segments, point_in_poly
        rms, f, segs, labels = self.master_plan_segments()
        self.layer(mp["layer"], mp.get("color", 8), 0)
        kp = mp["key_plan"]
        plot = [tuple(p) for p in self.site["boundary"]["points"]]
        grow = offset_polygon(plot, -500 if signed_area(plot) < 0 else 500)          # 0.5 m outside the land line
        n = 0
        xs, ys = [], []
        for a, b in segs:
            A, B = f(a), f(b)
            xs += [A[0], B[0]]
            ys += [A[1], B[1]]
            mid = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
            if point_in_poly(A, grow) and point_in_poly(B, grow) and point_in_poly(mid, grow):
                continue                                   # inside our plot: we draw it ourselves
            if all(min(dist_to_segment(q, e0, e1) for e0, e1 in zip(plot, plot[1:] + plot[:1])) < 1500
                   for q in (A, B, mid)):
                continue                                   # the master plan's own plot line under our red line
            self.msp.add_line(A, B, dxfattribs={"layer": mp["layer"]})
            n += 1
        self.context_ext = (min(xs), min(ys), max(xs), max(ys))
        # key-plan scale: largest of the list whose park fits the 122 x 78 mm key viewport
        w, h = self.context_ext[2] - self.context_ext[0], self.context_ext[3] - self.context_ext[1]
        self.key_scale = next((k for k in kp["scales"] if w / k <= 120 and h / k <= 76), kp["scales"][-1])
        K = self.key_scale
        if not kp.get("enabled", True):                   # user 2026-12-15: key plan box removed
            self.report["master_plan"] = {"segments": n, "fit_rms_mm": round(rms, 1), "key_plan": "off"}
            self.count("context_lines", n)
            return
        self.layer(kp["layer"], 1, 0)
        # our plot: red fill + label; neighbours: building letters
        hh = self.msp.add_hatch(color=1, dxfattribs={"layer": kp["layer"]})
        hh.paths.add_polyline_path(plot, is_closed=True)
        cx = sum(p[0] for p in plot) / len(plot)
        cy = min(p[1] for p in plot)
        t = self.msp.add_mtext(r"\pxqc;{" + KH + kp["ours_kh"] + r"\P" + EN + kp["ours_en"] + "}",
                               dxfattribs={"layer": kp["layer"], "char_height": 2.0 * K, "attachment_point": 2,
                                           "color": 1})
        t.dxf.insert = (cx, cy - 1.0 * K)
        t.dxf.width = 45.0 * K                                  # one line per language
        for letter, pos in labels:
            if letter == mp.get("ours"):
                continue
            q = f(pos)
            tl = self.msp.add_mtext(r"{" + EN + f"Building {letter}" + "}",
                                    dxfattribs={"layer": kp["layer"], "char_height": 1.8 * K, "attachment_point": 5,
                                                "color": 8})
            tl.dxf.insert = q
        self.report["master_plan"] = {"segments": n, "fit_rms_mm": round(rms, 1), "key_scale": f"1:{K}",
                                      "labels": [l for l, _ in labels]}
        self.count("context_lines", n)

    MAIN_VP = (251.5, 234.5)                               # main viewport paper size (mm)

    @staticmethod
    def _extents(site):
        pts = site["boundary"]["points"]
        r = site["road"]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return (min(xs) - 3000, min(ys) - 2000, max(xs) + 3000, max(ys) + r["sidewalk"] + r["width"] + 1000)

    def master_plan_segments(self):
        """(fit rms, page->model transform, page segments, building labels), read once."""
        if self._ctx is None:
            from ENGINE.client_redraw.context import fit_similarity, page_segments
            mp = self.site["master_plan"]
            _, rms, f = fit_similarity(mp["fit"]["page"], mp["fit"]["model"])
            segs, labels = page_segments(ROOT / mp["pdf"], mp)
            self._ctx = (rms, f, segs, labels)
        return self._ctx

    def extents(self):
        """sheet.fit 'park' (user 2026-12-15): the whole traced master plan fills the main viewport."""
        if self.site["sheet"].get("fit") == "park" and self.site.get("master_plan"):
            _, f, segs, _ = self.master_plan_segments()
            pts = [f(q) for sg in segs for q in sg]
            xs = [q[0] for q in pts]
            ys = [q[1] for q in pts]
            m = 5000
            return (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)
        return self._extents(self.site)

    # ------------------------------------------------------------------ paper space
    def paper(self):
        lay = self.doc.layouts.get(self.site["sheet"]["layout"])
        S = self.S
        # drop off-sheet helpers of the library layout
        for e in list(lay):
            if e.dxftype() in ("MTEXT", "INSERT"):
                p = e.dxf.insert
                if not (0 <= p.x <= 440 and 0 <= p.y <= 300):
                    lay.delete_entity(e)
        vps = list(lay.query("VIEWPORT"))
        main = max((v for v in vps if v.dxf.width < 420), key=lambda v: v.dxf.width * v.dxf.height)
        self.report["viewport_ids"] = [v.dxf.get("id") for v in vps]
        # library layout '1' was never activated: its viewports carry id 0 / status 0 (off). Give it a proper
        # overall paper viewport (id 1) and switch the main viewport on (id 2).
        others = [v for v in vps if v is not main]
        for v in others[1:]:
            lay.delete_entity(v)
        if others:
            ov = others[0]
            ov.dxf.id, ov.dxf.status = 1, 1
            ov.dxf.center, ov.dxf.width, ov.dxf.height = (210.0, 148.5, 0), 1700.0, 835.0
            ov.dxf.view_center_point, ov.dxf.view_height = (210.0, 148.5, 0), 835.0
        main.dxf.id, main.dxf.status = 2, 2
        # main viewport = left part of the sheet
        x0, x1, y0, y1 = 48.5, 300.0, 56.5, 291.0
        main.dxf.center = ((x0 + x1) / 2, (y0 + y1) / 2)
        main.dxf.width, main.dxf.height = x1 - x0, y1 - y0
        ex = self.extents()
        self._aim(main, ((ex[0] + ex[2]) / 2, (ex[1] + ex[3]) / 2), main.dxf.height * S)
        if (ex[2] - ex[0]) / S > main.dxf.width or (ex[3] - ex[1]) / S > main.dxf.height:
            log.warning("site extents %.0f x %.0f do not fit the viewport at 1:%d", ex[2] - ex[0], ex[3] - ex[1], S)
        main.dxf.flags = main.dxf.get("flags", 0) | 16384      # display locked
        self.report["main_viewport"] = {"paper": [x0, y0, x1, y1], "scale": f"1:{S}", "locked": True}
        mp = self.site.get("master_plan")
        if mp and mp["key_plan"].get("enabled", True):
            main.frozen_layers = [mp["key_plan"]["layer"]]
        # divider between the plan and the right column
        lay.add_line((302.5, 54.6), (302.5, 292.6), dxfattribs={"layer": "0", "color": 8})
        # location map
        st = self.site["sheet"]
        t = lay.add_mtext(r"{\fLimon R1 L|b0|i0|c0|p2;\L" + st["location_title_kh"] + "}",
                          dxfattribs={"layer": "0", "char_height": 4.0, "attachment_point": 7})
        t.dxf.insert = (308.0, 280.0)
        img_path = (ROOT / self.site["location"]["image"]).resolve()
        from PIL import Image
        w, h = Image.open(img_path).size
        iw = 80.0                                          # map beside the QR; key plan below
        ih = iw * h / w
        idef = self.doc.add_image_def(filename=str(img_path), size_in_pixel=(w, h))
        lay.add_image(idef, insert=(308.0, 276.0 - ih), size_in_units=(iw, ih), rotation=0,
                      dxfattribs={"layer": "0"})
        self.report["location_image"] = str(img_path)
        # north arrow (top right of the map title)
        na = (424.0, 282.0)
        rot = math.radians(st.get("north_arrow", {}).get("rotation_deg", 0.0))

        def rp(dx, dy):                                    # arrow geometry turned to true north
            return (na[0] + dx * math.cos(rot) - dy * math.sin(rot), na[1] + dx * math.sin(rot) + dy * math.cos(rot))
        left = [rp(0, 5), rp(-2.2, -3), rp(0, -1.5)]
        right = [rp(0, 5), rp(2.2, -3), rp(0, -1.5)]
        lay.add_lwpolyline(left, close=True, dxfattribs={"layer": "0"})
        hn = lay.add_hatch(color=7, dxfattribs={"layer": "0"})
        hn.paths.add_polyline_path(left, is_closed=True)
        lay.add_lwpolyline(right, close=True, dxfattribs={"layer": "0"})
        tn = lay.add_mtext(r"{" + EN + "N}", dxfattribs={"layer": "0", "char_height": 3.0, "attachment_point": 5})
        tn.dxf.insert = rp(0, 8.0)
        self.report["north_arrow_deg"] = st.get("north_arrow", {}).get("rotation_deg", 0.0)
        # QR code -> location link
        import qrcode
        qr_png = img_path.with_name("location_qr.png")
        qrcode.make(self.site["location"]["map_url"]).save(qr_png)
        qdef = self.doc.add_image_def(filename=str(qr_png.resolve()), size_in_pixel=Image.open(qr_png).size)
        qx, qy = 393.0, 244.0
        lay.add_image(qdef, insert=(qx, qy), size_in_units=(32.0, 32.0), rotation=0, dxfattribs={"layer": "0"})
        tq = lay.add_mtext(r"{" + EN + "Scan for location}", dxfattribs={"layer": "0", "char_height": 2.5,
                                                                        "attachment_point": 4})
        tq.dxf.attachment_point = 1
        tq.dxf.insert = (qx, qy - 2.0)
        loc = self.site["location"]
        tc = lay.add_mtext(r"{" + EN + f"{loc['lat']:.6f}, {loc['lon']:.6f}" + "}",
                           dxfattribs={"layer": "0", "char_height": 2.2, "attachment_point": 4})
        tc.dxf.char_height = 1.8
        tc.dxf.attachment_point = 1
        tc.dxf.insert = (qx, qy - 7.0)
        # key plan: the whole park at 1:K, our plot in red
        qy = 276.0 - ih - 2.0                               # legend right below the map when no key plan
        if mp and mp["key_plan"].get("enabled", True):
            kp = mp["key_plan"]
            ky = 276.0 - ih - 6.0
            tk = lay.add_mtext(r"{\fLimon R1 L|b0|i0|c0|p2;\L" + kp["title_kh"] + r"}\P{" + EN + r"\H0.55x;" +
                               kp["title_en"] + f"  1:{self.key_scale}" + "}",
                               dxfattribs={"layer": "0", "char_height": 4.0, "attachment_point": 1})
            tk.dxf.insert = (308.0, ky)
            kx0, kx1, ky1 = 307.0, 429.0, ky - 11.0
            ky0 = ky1 - 78.0
            ce = self.context_ext
            kv = lay.add_viewport(center=((kx0 + kx1) / 2, (ky0 + ky1) / 2), size=(kx1 - kx0, ky1 - ky0),
                                  view_center_point=((ce[0] + ce[2]) / 2, (ce[1] + ce[3]) / 2),
                                  view_height=(ky1 - ky0) * self.key_scale)
            kv.dxf.id, kv.dxf.status = 3, 3
            lay.add_lwpolyline([(kx0, ky0), (kx1, ky0), (kx1, ky1), (kx0, ky1)], close=True,
                               dxfattribs={"layer": "0", "color": 8})
            qy = ky0 - 2.0                                  # legend below the key plan
            self.report["key_plan_viewport"] = {"paper": [kx0, ky0, kx1, ky1], "scale": f"1:{self.key_scale}"}
        # numbered facility legend (same list as the tags)
        ly = qy - 4.0
        hd = lay.add_mtext(r"{\fLimon R1 L|b0|i0|c0|p2;\Lsm" + "Áal;³}",
                           dxfattribs={"layer": "0", "char_height": 3.5, "attachment_point": 7})
        hd.dxf.insert = (308.0, ly)
        y = ly - 9.0
        col_x = [312.0, 372.0]
        for i, f in enumerate(self.facility_list):
            cx = col_x[i % 2]
            cy = y - (i // 2) * 11.0
            lay.add_circle((cx, cy), 2.6, dxfattribs={"layer": "0"})
            tn_ = lay.add_mtext(r"{" + EN + str(f["no"]) + "}", dxfattribs={"layer": "0", "char_height": 2.6,
                                                                             "attachment_point": 5})
            tn_.dxf.insert = (cx, cy)
            tl = lay.add_mtext(r"{" + KH + f["kh"] + r"\P" + EN + f["en"] + "}",
                               dxfattribs={"layer": "0", "char_height": 2.5, "attachment_point": 4})
            tl.dxf.insert = (cx + 5.0, cy)
        # assembly area symbol in the legend
        k = len(self.facility_list)
        cx, cy = col_x[k % 2], y - (k // 2) * 11.0
        blk = self.m["emergency_set"]["blocks"].get("assembly", "hom")
        bx0, by0, bx1, by1 = self.ext(blk)
        sc = 6.0 / (by1 - by0)
        from ENGINE.factory_from_sketch.geometry import centred_insert
        lay.add_blockref(blk, centred_insert((cx, cy), ((bx0 + bx1) / 2, (by0 + by1) / 2), sc, 0.0),
                         dxfattribs={"xscale": sc, "yscale": sc, "layer": "0"})
        ta = lay.add_mtext(r"{" + KH + "kEnøgRbmUlpþúM" + r"\P" + EN + "Assembly area}",
                           dxfattribs={"layer": "0", "char_height": 2.5, "attachment_point": 4})
        ta.dxf.insert = (cx + 5.0, cy)
        # drawing title (centred in its title-block cell)
        ins = next((i for i in lay.query("INSERT") if i.dxf.name == "SHEET"), None)
        for e in lay.query("MTEXT"):
            if "bgðajTItaMg" in e.text and e.dxf.insert.y < 54:
                e.text = r"\pxqc;{\fLimon R1 L|b0|i0|c0|p2;\C7;" + st["title_kh"] + "}"
                if ins is not None:
                    cells = self._cell_lines(ins)
                    cx0, cy0, cx1, cy1 = self._cell(cells, (e.dxf.insert.x + 2.0, e.dxf.insert.y - 2.0))
                    e.dxf.attachment_point = 5
                    e.dxf.insert = ((cx0 + cx1) / 2, (cy0 + cy1) / 2)
                    e.dxf.width = cx1 - cx0 - 2.0
            elif e.dxf.insert.x > 420 and e.dxf.insert.y < 25 and e.dxf.insert.y > 5:
                e.text = r"{" + EN + r"\C7;" + st["sheet_no"] + "}"


def build(model_path: Path, site_path: Path, base: Path = BASE_DXF, out_dir: Path = ROOT / "OUTPUT" / "WORK" / "dxf") -> Path:
    model = json.loads(model_path.read_text(encoding="utf-8"))
    site = json.loads(site_path.read_text(encoding="utf-8"))
    doc = ezdxf.readfile(base)
    for lt in ("DASHED", "CENTER"):
        if lt not in doc.linetypes:
            pat = {"DASHED": [0.75, 0.5, -0.25], "CENTER": [2.0, 1.25, -0.25, 0.25, -0.25]}[lt]
            doc.linetypes.add(lt, pattern=pat)
    b = SiteBuilder(doc, model, site)
    b.prepare()
    b.layer("FC-CANOPY", 8, 13)
    b.context()                                            # grey park first: our red land line draws on top
    b.boundary()
    b.road()
    b.building()
    b.facilities()
    b.garden()
    b.road_arrows()
    b.legend_box = (0, 0, 1, 1)
    b.notes = []
    lay = doc.layouts.get(site["sheet"]["layout"])
    # Builder.sheet() re-aims the main viewport and fills the title block (company, address, names, date, scale)
    _ext = b.extents
    b.S = b.VS                                             # paper side: viewport + title block at the view scale
    b.sheet()
    b.extents = _ext
    b.paper()
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"{model['project']['id']}_SITE"
    out = out_dir / f"{name}.dxf"
    doc.saveas(out)
    b.report["site_model"] = str(site_path.relative_to(ROOT)) if site_path.is_relative_to(ROOT) else str(site_path)
    (out_dir / f"{name}_build_report.json").write_text(json.dumps(b.report, indent=1), encoding="utf-8")
    log.info("wrote %s %s", out, b.report["counts"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--site", type=Path, required=True)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    build(a.model.resolve(), a.site.resolve())


if __name__ == "__main__":
    main()
