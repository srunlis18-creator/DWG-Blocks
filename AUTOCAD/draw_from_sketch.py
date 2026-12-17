"""Draw the site plan + production building plan from DATA/sketch_IMG_1675_model.json
into a COPY of the template, live in AutoCAD 2023 (COM). PROPOSAL - not for issue.

- Never modifies INPUT/TEMPLATE; works on OUTPUT/DWG/<name>_PROPOSAL.dwg (copied once).
- Uses the template's layers, dimstyles (1-200, 1-500), text style 'arial' and blocks
  (Door, Slidding door, Exit, Fire extinguisher, Fire Alarm Button, Generator1, AIR COMPRESSOR TOP).
  Template blocks whose geometry sits far from their base point are inserted "centred":
  insertion = target - R(rot) * geometric_centre.
- Never scans ModelSpace (template has 40k+ objects). One undo group; saves the COPY only.

Usage:  python AUTOCAD/draw_from_sketch.py [--fresh]
"""
import os
import argparse
import json
import math
import shutil
from pathlib import Path

import pythoncom
import win32com.client

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "DATA" / "sketch_IMG_1675_model.json"
OUT = ROOT / "OUTPUT" / "DWG" / "SeinTogether_from_sketch_IMG1675_PROPOSAL_v2.dwg"
MC = 10                                   # acAlignmentMiddleCenter


def V(x, y):
    return win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, (float(x), float(y), 0.0))


def V2(coords):
    return win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(c) for p in coords for c in p])


def subtract(span, cuts):
    pieces = [span]
    for c0, c1 in sorted(cuts):
        nxt = []
        for a, b in pieces:
            if c1 <= a or c0 >= b:
                nxt.append((a, b))
                continue
            if c0 > a:
                nxt.append((a, c0))
            if c1 < b:
                nxt.append((c1, b))
        pieces = nxt
    return [(a, b) for a, b in pieces if b - a > 1e-6]


class Pen:
    """Drawing helpers working in local coords (ox, oy offset)."""

    def __init__(self, doc, ox, oy, lay):
        self.doc, self.ms, self.ox, self.oy, self.L = doc, doc.ModelSpace, ox, oy, lay
        self.count = 0
        self._centres = {}

    def P(self, x, y):
        return V(x + self.ox, y + self.oy)

    def _done(self, e, layer):
        e.Layer = layer
        e.color = 256                      # ByLayer, whatever the file's CECOLOR is
        self.count += 1
        return e

    def line(self, p, q, layer, ltype=None, ltscale=None):
        e = self.ms.AddLine(self.P(*p), self.P(*q))
        try:
            if ltype:
                e.Linetype = ltype
            if ltscale:
                e.LinetypeScale = ltscale
        except Exception:
            pass                           # linetype not loaded: keep continuous
        return self._done(e, layer)

    def poly(self, pts, layer, closed=True):
        e = self.ms.AddLightWeightPolyline(V2([(x + self.ox, y + self.oy) for x, y in pts]))
        e.Closed = closed
        return self._done(e, layer)

    def rect(self, xa, ya, xb, yb, layer, hatch=None, hscale=1.0, hlayer=None, user=None):
        pl = self.poly([(xa, ya), (xb, ya), (xb, yb), (xa, yb)], layer)
        if hatch or user:
            self.hatch(pl, hatch, hscale, hlayer or layer, user)
        return pl

    def hatch(self, outline, pattern, scale, layer, user=None):
        if user:                                     # parallel lines: predefined LINE (3.175 spacing)
            space, angle = user
            h = self.ms.AddHatch(1, "LINE", True)
            h.PatternScale = space / 3.175
            h.PatternAngle = angle
        else:
            h = self.ms.AddHatch(1, pattern, True)
            h.PatternScale = scale
        h.AppendOuterLoop(win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, [outline]))
        h.Evaluate()
        return self._done(h, layer)

    def circle(self, x, y, r, layer):
        return self._done(self.ms.AddCircle(self.P(x, y), r), layer)

    def text(self, s, x, y, h, layer, rot=0.0, attach=5):
        """MText (attach 5 = middle centre, 4 = middle left). Unlike single-line TEXT, MText is
        placed from its attachment point at display time, so it is correct when written via
        ObjectDBX where no editor regen recomputes TEXT alignment."""
        t = self.ms.AddMText(self.P(x, y), 0.0, s)
        try:
            t.StyleName = "arial"
        except Exception:
            pass
        t.Height = h
        t.AttachmentPoint = attach
        t.InsertionPoint = self.P(x, y)
        t.Rotation = rot
        return self._done(t, layer)

    def dim(self, p1, p2, loc, rot, style, layer, scale_mult=1.0):
        d = self.ms.AddDimRotated(self.P(*p1), self.P(*p2), self.P(*loc), rot)
        d.StyleName = style
        if scale_mult != 1.0:                       # per-dimension override, style untouched
            d.ScaleFactor = d.ScaleFactor * scale_mult
            d.PrimaryUnitsPrecision = 0
        return self._done(d, layer)

    def centre(self, name):
        if name not in self._centres:
            b = self.doc.Blocks.Item(name)
            xs, ys = [], []
            for i in range(b.Count):
                try:
                    mn, mx = b.Item(i).GetBoundingBox()
                    xs += [mn[0], mx[0]]
                    ys += [mn[1], mx[1]]
                except Exception:
                    pass
            self._centres[name] = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        return self._centres[name]

    def block_centred(self, name, x, y, rot_deg, layer, ref=None):
        """Put the block's geometric centre (or local point `ref`) at local (x, y)."""
        cx, cy = ref if ref else self.centre(name)
        r = math.radians(rot_deg)
        ix = x - (cx * math.cos(r) - cy * math.sin(r))
        iy = y - (cx * math.sin(r) + cy * math.cos(r))
        br = self.ms.InsertBlock(self.P(ix, iy), name, 1.0, 1.0, 1.0, r)
        return self._done(br, layer)


def draw_production(pen, m, L):
    pr = m["production"]
    xs = [0.0]
    for b in pr["grid_x"]["bays"]:
        xs.append(xs[-1] + b)
    ylab = pr["grid_y"]["labels_top_to_bottom"]                   # A..E, A on top
    bays_tb = pr["grid_y"]["bays_top_to_bottom"]
    depth = sum(bays_tb)
    ys = [depth]
    for b in bays_tb:
        ys.append(ys[-1] - b)
    gx = dict(zip(pr["grid_x"]["labels"], xs))
    gy = dict(zip(ylab, ys))
    XL, YT = xs[-1], depth
    T, C = pr["perimeter_wall"]["thickness"], pr["columns"]["size"][0]
    ext, br, bt = 3000, 800, 600

    # grids + bubbles
    for lab, x in gx.items():
        pen.line((x, -ext), (x, YT + ext), L["grid"])
        for yb in (-ext - br, YT + ext + br):
            pen.circle(x, yb, br, L["grid"])
            pen.text(lab, x, yb, bt, L["grid"])
    for lab, y in gy.items():
        pen.line((-ext, y), (XL + ext, y), L["grid"])
        for xb in (-ext - br, XL + ext + br):
            pen.circle(xb, y, br, L["grid"])
            pen.text(lab, xb, y, bt, L["grid"])

    # dimensions (template style 1-200)
    ye, xe = -ext - 2 * br, -ext - 2 * br
    for a, b in zip(xs, xs[1:]):
        pen.dim((a, ye), (b, ye), (a, ye - 1000), 0.0, "1-200", L["dim"])
    pen.dim((xs[0], ye), (xs[-1], ye), (0, ye - 2200), 0.0, "1-200", L["dim"])
    ysa = sorted(ys)
    for a, b in zip(ysa, ysa[1:]):
        pen.dim((xe, a), (xe, b), (xe - 1000, a), math.pi / 2, "1-200", L["dim"])
    pen.dim((xe, ysa[0]), (xe, ysa[-1]), (xe - 2200, 0), math.pi / 2, "1-200", L["dim"])

    # columns
    cols = [((x - C / 2, x + C / 2), (y - C / 2, y + C / 2)) for x in xs for y in ys]
    for (xa, xb), (ya, yb) in cols:
        pen.rect(xa, ya, xb, yb, L["columns"], "SOLID", 1.0, L["columns"])

    def wall(axis, line, t, s0, s1, cuts, hatch=True):
        """Wall strip centred on `line`; axis 'x' = runs along X."""
        a0, a1 = line - t / 2, line + t / 2
        cc = list(cuts)
        for (cx0, cx1), (cy0, cy1) in cols:
            if axis == "x" and cy0 < a1 and cy1 > a0:
                cc.append((cx0, cx1))
            if axis == "y" and cx0 < a1 and cx1 > a0:
                cc.append((cy0, cy1))
        n = 0
        for p, q in subtract((s0, s1), cc):
            if axis == "x":
                pen.rect(p, a0, q, a1, L["walls"], "ANSI31" if hatch else None, 40.0, L["walls"])
            else:
                pen.rect(a0, p, a1, q, L["walls"], "ANSI31" if hatch else None, 40.0, L["walls"])
            n += 1
        return n

    # openings
    dw = pr["exit_door"]["clear_width"]
    exits = []                                   # (axis, line, centre, inward sign)
    for ex in pr["exits"]:
        g = ex["grid"]
        if g in gy:                              # wall along X
            c = (gx[ex["bay"][0]] + gx[ex["bay"][1]]) / 2
            exits.append(("x", gy[g], c, -1 if gy[g] == YT else 1, ex["id"]))
        else:
            c = (gy[ex["bay"][0]] + gy[ex["bay"][1]]) / 2
            exits.append(("y", gx[g], c, 1 if gx[g] == 0 else -1, ex["id"]))
    cut = {k: [] for k in ("x0", "xT", "y0", "yL")}
    for axis, line, c, s, _ in exits:
        key = ("x0" if line == 0 else "xT") if axis == "x" else ("y0" if line == 0 else "yL")
        cut[key].append((c - dw / 2, c + dw / 2))
    nw = wall("x", 0, T, 0, XL, cut["x0"]) + wall("x", YT, T, 0, XL, cut["xT"])
    nw += wall("y", 0, T, 0, YT, cut["y0"]) + wall("y", XL, T, 0, YT, cut["yL"])

    # warehouse separating wall + door (INFERRED)
    wh = pr["warehouse"]
    wx = gx[wh["separating_wall"]["grid"]]
    wb = wh["separating_wall"]["door"]["bay"]
    wyc = (gy[wb[0]] + gy[wb[1]]) / 2
    nw += wall("y", wx, T, 0, YT, [(wyc - dw / 2, wyc + dw / 2)])
    pen.block_centred(pr["exit_door"]["block"], wx, wyc, 0, L["doors"])

    # office partitions 100 + doors on grid 2
    of = pr["office"]
    t2 = of["wall_thickness"]
    ox0, ox1 = gx[of["bay"][0]], gx[of["bay"][1]]
    door_w = of["door"]["width"]
    door_cuts, door_pts = [], []
    for rm in of["rooms_top_to_bottom"]:
        ya_, yb_ = gy[rm["between"][0]], gy[rm["between"][1]]          # top, bottom
        near = gy[rm["door_near"]]
        sign = 1 if near == yb_ else -1                                   # door near bottom/top
        yc = near + sign * (C / 2 + 150 + door_w / 2)
        door_cuts.append((yc - door_w / 2, yc + door_w / 2))
        door_pts.append(yc)
        pen.text(rm["name"], (ox0 + ox1) / 2, (ya_ + yb_) / 2 + 1000, 500, L["text"])  # clear of exit signs
    nw += wall("y", ox1, t2, 0, YT, door_cuts)
    for lab in ("B", "C", "D"):
        nw += wall("x", gy[lab], t2, ox0, ox1, [])
    for yc in door_pts:                       # 'Door': hinge at origin, opening along +x, swing +y
        pen.block_centred(of["door"]["block"], ox1 - t2 / 2, yc, 90, L["doors"], ref=(400, 0))  # opening x -50..850

    # exit doors + safety symbols (DEFAULT offsets)
    for axis, line, c, s, eid in exits:
        if axis == "x":
            pen.block_centred(pr["exit_door"]["block"], c, line, 90, L["doors"])
            pen.block_centred("Exit", c, line + s * 1000, 0, L["safety"])
            pen.block_centred("Fire extinguisher", c - dw / 2 - 600, line + s * 700, 0, L["safety"])
            pen.block_centred("Fire Alarm Button", c + dw / 2 + 600, line + s * 700, 0, L["safety"])
            pen.text(eid, c, line - s * 900, 400, L["safety"])
        else:
            pen.block_centred(pr["exit_door"]["block"], line, c, 0, L["doors"])
            pen.block_centred("Exit", line + s * 1100, c, 0, L["safety"])
            pen.block_centred("Fire extinguisher", line + s * 700, c - dw / 2 - 600, 0, L["safety"])
            pen.block_centred("Fire Alarm Button", line + s * 700, c + dw / 2 + 600, 0, L["safety"])
            pen.text(eid, line - s * 1100, c, 400, L["safety"])

    # sewing lines: 8 bands between 1500 aisles along both long walls
    sw = pr["sewing_lines"]
    x0s, x1s = gx[sw["from_grid"]] + sw["end_clearance"], gx[sw["to_grid"]] - sw["end_clearance"]
    aisle, band, n = 1500.0, sw["band_width"], sw["count"]
    pitch = (YT - 2 * aisle) / n
    for k in range(n):
        yc = aisle + pitch * (k + 0.5)
        pen.rect(x0s, yc - band / 2, x1s, yc + band / 2, L["sewing"])
        pen.line((x0s, yc), (x1s, yc), L["sewing"])
        pen.text(f"SEWING LINE {n - k:02d}", x0s + 2500, yc + 300, 300, L["text"])

    pen.text(wh["name"], (gx[wh["bays_x"][0]] + gx[wh["bays_x"][1]]) / 2, YT / 2 + 1500, 700, L["text"])
    pen.text("PRODUCTION BUILDING PLAN  1:200  -  PROPOSAL FROM SKETCH IMG_1675 (NOT FOR ISSUE)",
             XL / 2, -ext - 2 * br - 4500, 900, L["text"])
    return {"columns": len(cols), "wall_pieces": nw, "exits": len(exits), "sewing_pitch": round(pitch, 1),
            "xs": xs, "ys": sorted(ys)}


def draw_site(pen, m, L):
    st = m["site"]
    W, H = st["boundary"]["x"], st["boundary"]["y"]
    rd, sw = st["national_road_4"]["width"], st["national_road_4"]["sidewalk"]
    aw = st["access_road_west"]["width"]
    gw = st["gate"]["width"]
    gy0, gy1 = H - 14000, H - 14000 + gw                     # gate on west boundary near NW

    # boundary with gate gap
    pen.poly([(0, gy1), (0, H), (W, H), (W, 0), (0, 0), (0, gy0)], L["site"], closed=False)
    pen.line((0, gy0), (-aw, gy0), L["site"])
    pen.line((0, gy1), (-aw, gy1), L["site"])
    pen.text("MAIN GATE", -aw / 2, (gy0 + gy1) / 2, 1250, L["text"], math.pi / 2)

    # National Road 4 + sidewalk (south), west access road
    pen.line((-aw - 20000, -sw), (W + 20000, -sw), L["site"])
    pen.line((-aw - 20000, -sw - rd), (W + 20000, -sw - rd), L["site"])
    pen.line((-aw - 20000, -sw - rd / 2), (W + 20000, -sw - rd / 2), L["site"], "CENTER", 500)
    pen.text("NATIONAL ROAD 4", W / 2, -sw - rd / 2 - 2500, 2500, L["text"])
    pen.text("SIDEWALK", W / 2, -sw / 2, 1250, L["text"])
    pen.line((-aw, -sw), (-aw, H + 15000), L["site"])
    pen.text("ACCESS ROAD", -aw / 2, H / 2, 1250, L["text"], math.pi / 2)

    tags = []
    # security post
    sp = st["security_post"]["size"]
    pen.rect(1000, gy1 + 1000, 1000 + sp[0], gy1 + 1000 + sp[1], L["site"])
    tags.append(("SECURITY POST 3x3 m", 1000 + sp[0] / 2, gy1 + 1000 + sp[1] / 2))

    # service strip (north)
    sv = st["service_strip_north"]
    x = sv["x_start"]
    for rm in sv["rooms_west_to_east"]:
        pen.rect(x, H - sv["depth"], x + rm["width"], H, L["site"])
        cx, cy = x + rm["width"] / 2, H - sv["depth"] / 2
        if rm["name"] == "GENERATOR":
            pen.block_centred("Generator1", cx, cy - 1000, 0, L["equip"])
        if rm["name"] == "AIR COMPRESSOR":
            pen.block_centred("AIR COMPRESSOR TOP", cx, cy - 1000, 0, L["equip"])
        tags.append((rm["name"], cx, cy + 1500))
        x += rm["width"]

    # car parking (west)
    cp = st["car_parking"]
    d, wdt = cp["stall"]
    y0 = 60000
    for k in range(cp["count"]):
        pen.rect(1000, y0 + k * wdt, 1000 + d, y0 + (k + 1) * wdt, L["site"])
    tags.append(("CAR PARKING", 1000 + d / 2, y0 + cp["count"] * wdt / 2))

    # production building footprint + metal roof
    pb = st["production_building"]
    pr = m["production"]
    L_ = sum(pr["grid_x"]["bays"])
    D_ = sum(pr["grid_y"]["bays_top_to_bottom"])
    bx1 = W - pb["east_setback"]
    bx0, by1 = bx1 - L_, H - pb["north_setback"]
    by0 = by1 - D_
    roof = pen.rect(bx0, by0, bx1, by1, L["site"])
    pen.hatch(roof, None, 1, L["roof"], user=(1000.0, math.pi / 2))
    pen.line((bx0, (by0 + by1) / 2), (bx1, (by0 + by1) / 2), L["roof"], "CENTER", 500)
    tags.insert(0, ("PRODUCTION BUILDING (METAL SHEET ROOF)", (bx0 + bx1) / 2, by1 + 2500))

    # site dimensions: template style 1-200 scaled x2.5 for 1:500 (template 1-500 shows 4 decimals)
    k = dict(scale_mult=2.5)
    pen.dim((0, H), (W, H), (0, H + 8000), 0.0, "1-200", L["dim"], **k)
    pen.dim((W, 0), (W, H), (W + 8000, 0), math.pi / 2, "1-200", L["dim"], **k)
    pen.dim((bx1, by0), (W, by0), (bx1, by0 - 6000), 0.0, "1-200", L["dim"], **k)
    pen.dim((bx1, by1), (bx1, H), (bx1 + 4000, by1), math.pi / 2, "1-200", L["dim"], **k)
    pen.dim((bx0, by0), (bx1, by0), (bx0, by0 - 6000), 0.0, "1-200", L["dim"], **k)
    pen.dim((bx0, by0), (bx0, by1), (bx0 - 6000, by0), math.pi / 2, "1-200", L["dim"], **k)

    # numbered tags + schedule
    sx, sy = W + 25000, H
    pen.text("SITE FACILITIES", sx + 20000, sy, 2000, L["text"])
    for i, (name, cx, cy) in enumerate(tags, start=1):
        pen.circle(cx, cy, 1500, L["text"])
        pen.text(str(i), cx, cy, 1500, L["text"])
        pen.circle(sx, sy - 5000 * i, 1500, L["text"])
        pen.text(str(i), sx, sy - 5000 * i, 1500, L["text"])
        pen.text(name, sx + 3000, sy - 5000 * i, 1500, L["text"], attach=4)   # middle-left

    # north arrow + title
    pen.poly([(W + 25000, -10000), (W + 27000, -4000), (W + 29000, -10000), (W + 27000, -8500)], L["text"])
    pen.text("N", W + 27000, -2000, 2500, L["text"])
    pen.text("OVERALL SITE PLAN  1:500  -  PROPOSAL FROM SKETCH IMG_1675 (NOT FOR ISSUE)",
             W / 2, -sw - rd - 9000, 3000, L["text"])
    return {"facilities": len(tags), "building_xy": (bx0, by0, bx1, by1)}


def wait_ready(acad, timeout=300.0):
    """Big drawings keep AutoCAD busy after Open(); COM calls are then rejected
    (RPC_E_CALL_REJECTED). Wait until it is quiescent and model space answers."""
    import time
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if acad.GetAcadState().IsQuiescent:
                doc = acad.ActiveDocument
                _ = doc.ModelSpace.Count
                return doc
        except Exception:
            pass
        time.sleep(1.0)
    raise TimeoutError("AutoCAD stayed busy after opening the drawing")


def save_copy(acad) -> None:
    """Save the proposal copy (never the template). Late binding sometimes hides Save():
    fall back to QSAVE on the command line and wait for the file to update."""
    import time
    before = OUT.stat().st_mtime
    d = wait_ready(acad)
    if Path(d.FullName) != OUT:
        raise RuntimeError(f"Active drawing is {d.FullName}, not the proposal copy - not saving")
    try:
        d.Save()
    except AttributeError:
        d.SendCommand("_.QSAVE\n")
    t0 = time.time()
    while OUT.stat().st_mtime == before and time.time() - t0 < 120:
        time.sleep(1.0)
    wait_ready(acad)
    print("Saved:", OUT.relative_to(ROOT), f"({OUT.stat().st_size / 1e6:.1f} MB)")


ACCORE = os.environ.get("ACCORE_EXE", r"C:\Program Files\Autodesk\AutoCAD 2023\accoreconsole.exe")  # override per machine


def model_extents(dwg: Path):
    """True MODEL-space extents via the headless console (TILEMODE 1 + ZOOM E).
    The template is saved on a layout tab, so its EXTMIN/EXTMAX header values are paper space."""
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        tmp, out, scr = Path(td) / "x.dwg", Path(td) / "ext.txt", Path(td) / "ext.scr"
        shutil.copy2(dwg, tmp)
        scr.write_text('(setvar "TILEMODE" 1)\n(command "_.ZOOM" "_E")\n'
                       f'(setq f (open "{out.as_posix()}" "w"))\n'
                       '(setq a (getvar "EXTMIN") b (getvar "EXTMAX"))\n'
                       '(write-line (strcat (rtos (car a) 2 0) "," (rtos (cadr a) 2 0) ","'
                       ' (rtos (car b) 2 0) "," (rtos (cadr b) 2 0)) f)\n(close f)\n_.QUIT\n_Y\n')
        subprocess.run([ACCORE, "/i", str(tmp), "/s", str(scr), "/l", "en-US"], capture_output=True, timeout=600)
        x0, y0, x1, y1 = (float(v) for v in out.read_text().strip().split(","))
    return x0, y0, x1, y1


def main() -> None:
    """Draw invisibly with ObjectDBX into a fresh copy of the template (the user's AutoCAD
    window and active drawing are never touched), then SaveAs the copy."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--at", help="site plan origin X,Y (default: right of template model extents)")
    a = ap.parse_args()
    m = json.loads(MODEL.read_text(encoding="utf-8"))
    L = dict(m["drafting"]["template_layers"])
    L["equip"] = L.pop("equipment")

    tpl = ROOT / m["template"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(tpl, OUT)                                   # always start from the clean template
    print("Copied template ->", OUT.relative_to(ROOT))

    if a.at:
        sx0, sy0 = (float(v) for v in a.at.split(","))
    else:
        ex = model_extents(tpl)
        print("Template model extents:", ex)
        sx0, sy0 = math.ceil(ex[2] / 10000) * 10000 + 100000, 0.0

    acad = win32com.client.GetActiveObject("AutoCAD.Application")
    doc = acad.GetInterfaceObject("ObjectDBX.AxDbDocument." + acad.Version.split(".")[0])
    doc.Open(str(OUT))
    site_pen = Pen(doc, sx0, sy0, L)
    prod_pen = Pen(doc, sx0 + m["site"]["boundary"]["x"] + 120000, sy0 + 40000, L)
    site_pen._centres = prod_pen._centres                       # share block-centre cache

    try:
        doc.Linetypes.Item("CENTER")
    except Exception:
        try:
            doc.Linetypes.Load("CENTER", "acadiso.lin")
        except Exception:
            print("CENTER linetype not available - centre lines drawn continuous")
    rp = draw_production(prod_pen, m, L)
    rs = draw_site(site_pen, m, L)
    doc.SaveAs(str(OUT))
    print("Saved:", OUT.relative_to(ROOT), f"({OUT.stat().st_size / 1e6:.1f} MB)")
    print(f"Site plan origin  ({sx0:g}, {sy0:g}) | facilities tagged {rs['facilities']} | building {rs['building_xy']}")
    print(f"Production origin ({prod_pen.ox:g}, {prod_pen.oy:g}) | grids X {rp['xs']} | Y {rp['ys']}")
    print(f"Columns {rp['columns']} | wall pieces {rp['wall_pieces']} | exits {rp['exits']} | sewing pitch {rp['sewing_pitch']}")
    print(f"Objects added: site {site_pen.count}, production {prod_pen.count} | saved COPY: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
