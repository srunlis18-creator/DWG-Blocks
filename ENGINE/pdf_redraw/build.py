"""Redraw one production sheet from our plotted PDF as a house-style DXF (then DWG via AutoCAD).

Input: DATA/projects/<id>/model.json  (+ pdf_extract.json written by ENGINE.pdf_redraw.extract)
What is redrawn in house style: grid (DEFPOINTS), steel columns, 200/100 walls + ANSI31 hatch,
safety symbols as library blocks, evacuate arrows, yellow paths/zones, Khmer+English tags,
grid dimensions, legend, A3 layout 2 with the SHEET title block.
What is traced (INFERRED): furniture / equipment / doors / stairs / toilets linework -> layer FC-DETAIL.

Usage:
    python -m ENGINE.pdf_redraw.build --model DATA/projects/KNITERACY_A/model.json
"""
from __future__ import annotations

import argparse
import json
import logging
import math
from pathlib import Path

import ezdxf

from ENGINE.factory_from_sketch.build import (
    ANSI31_IMPERIAL, BASE_DXF, EN, KH, LEGEND, ROOT, YELLOW, Builder)
from ENGINE.factory_from_sketch.geometry import choose_scale

log = logging.getLogger(__name__)

# role -> library block (Name Production in Factory)
SYMBOL_BLOCKS = {
    "smoke_detector": "Smoke",
    "fire_hose_reel": "kkuk",
    "emergency_light": "LE",
    "fire_extinguisher": "A$C41437C33",
    "fire_alarm": "Alarm",
    "electrical_switch": "A$C30A24CF6",
    "first_aid": "sign 13",
    "exit_sign": "Exit",
    "assembly_area": "hom",
}
LEGEND_EXTRA = [  # wording from the Kniteracy R04 legend
    ("smoke_detector", "]bkrN_cab;EpSg", "Smoke detector"),
    ("fire_hose_reel", "TueyaBnøt;GKÁiP½y", "Fire hose reel"),
    ("assembly_area", "kEnøgRbmUlpþúM", "Assembly area"),
]


def _span_kind(t: dict) -> str:
    if t["font"].startswith(("Limon", "Lmn")):          # Limon S1 L / R1 L, LmnTTFantBig
        return "kh"
    if t["font"].startswith("Times"):
        return "en"
    return "other"


def group_labels(texts: list[dict]) -> list[dict]:
    """Stack Khmer / English spans that belong to one area label (same column, small gaps)."""
    items = [t for t in texts if _span_kind(t) in ("kh", "en") and not t["text"].isdigit()]
    used: set[int] = set()
    groups = []
    for i, t in sorted(enumerate(items), key=lambda it: (it[1]["rot"], -it[1]["y"] if it[1]["rot"] == 0 else it[1]["x"])):
        if i in used:
            continue
        g = [t]
        used.add(i)
        grew = True
        while grew:
            grew = False
            last = g[-1]
            for j, u in enumerate(items):
                if j in used or u["rot"] != t["rot"]:
                    continue
                if _span_kind(last) == "en" and _span_kind(u) == "kh":
                    continue                       # a label is Khmer line(s) then English line(s)
                if t["rot"] == 0:
                    gap = last["y"] - u["y"]
                    same_col = abs(u["x"] - last["x"]) < 0.3 * max(u["w"], last["w"]) + 400
                    if same_col and 0 < gap < 1.7 * max(u["h"], last["h"]):
                        g.append(u); used.add(j); grew = True
                        break
                else:
                    gap = u["x"] - last["x"]
                    same_row = abs(u["y"] - last["y"]) < 0.3 * max(u["h"], last["h"]) + 400
                    if same_row and 0 < gap < 1.7 * max(u["w"], last["w"]):
                        g.append(u); used.add(j); grew = True
                        break
        kh = " ".join(s["text"] for s in g if _span_kind(s) == "kh")
        en = " ".join(s["text"] for s in g if _span_kind(s) == "en")
        xs = [s["x"] for s in g]
        ys = [s["y"] for s in g]
        en_size = max((s["size_pt"] for s in g if _span_kind(s) == "en"), default=6.98)
        groups.append({"kh": kh, "en": en, "x": sum(xs) / len(xs), "y": (max(ys) + min(ys)) / 2,
                       "rot": t["rot"], "size_ratio": en_size / 6.98})
    return groups


class PdfBuilder(Builder):
    dim_right = (2600.0, 4200.0)        # tighter than sketch sheets: our PDFs fill the viewport
    def __init__(self, doc, model: dict, ex: dict):
        cal = ex["calibration"]
        g = model["grid"]
        g.setdefault("x_spacing", cal["x_spacing"])
        g.setdefault("y_spacing", cal["y_spacing"])
        nx, ny = len(g["x_spacing"]) + 1, len(g["y_spacing"]) + 1
        g.setdefault("x_names", [str(i + 1) for i in range(nx)])
        g.setdefault("y_names_south_to_north", [chr(ord("A") + ny - 1 - i) for i in range(ny)])
        super().__init__(doc, model)
        self.ex = ex

    # ------------------------------------------------------------------ extents / scale
    def _extents_detail(self):
        xs, ys = [], []
        for pl in self.ex["detail"]:
            for x, y in pl:
                xs.append(x); ys.append(y)
        X, Y = self.X, self.Y
        xs += [X[0] - 1000, X[-1]]
        ys += [Y[0] - 5400, Y[-1] + 1000]        # bottom: X dimension chains
        xs.sort(); ys.sort()
        cut = max(1, len(xs) // 2000)            # ignore stray far-away strokes
        return (xs[cut], ys[cut], xs[-cut - 1], ys[-cut - 1])

    # ------------------------------------------------------------------ house layers
    def prepare(self) -> None:
        super().prepare()
        self.layer("FC-DETAIL", 7, 9)

    def columns(self) -> None:
        self.col_pts = []
        X, Y = self.X, self.Y
        for x in X:
            for y in Y:
                n = sum(1 for pl in self.ex["detail"]
                        if all(abs(p[0] - x) < 220 and abs(p[1] - y) < 220 for p in pl))
                if n >= self.m["columns"].get("min_strokes", 9):
                    self.place(self.m["columns"]["block"], (x, y), scale=1.0, rotation=0)
                    self.col_pts.append((x, y))
        self.count("columns", len(self.col_pts))

    def walls(self) -> None:
        S = self.S
        hs = {200: self.m["walls"]["hatch"]["scale_per_sheet_scale"]["200"] * S,
              100: self.m["walls"]["hatch"]["scale_per_sheet_scale"]["100"] * S}
        for w in self.ex["walls"]:
            t, h = w["t"], w["t"] / 2
            if w["dir"] == "H":
                pts = [(w["a"], w["at"] - h), (w["b"], w["at"] - h), (w["b"], w["at"] + h), (w["a"], w["at"] + h)]
            else:
                pts = [(w["at"] - h, w["a"]), (w["at"] + h, w["a"]), (w["at"] + h, w["b"]), (w["at"] - h, w["b"])]
            layer = "02-Wall" if t == 200 else "01-Wall"
            self.msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})
            hat = self.msp.add_hatch(dxfattribs={"layer": "00"})
            hat.set_pattern_fill("ANSI31", scale=hs[t], definition=ANSI31_IMPERIAL)
            hat.paths.add_polyline_path(pts, is_closed=True)
            self.count(f"wall_{t}_pieces")

    def detail(self) -> None:
        cols = self.col_pts
        # black outlines / hoses that belong to a safety symbol -> replaced by the block
        boxes = []
        for s in self.ex["symbols"]:
            f = 0.75 if s["role"] == "fire_extinguisher" else 0.65
            hw, hh = max(s["w"], s["h"]) * f, max(s["w"], s["h"]) * f
            boxes.append((s["x"] - hw, s["y"] - hh, s["x"] + hw, s["y"] + hh))
        for pl in self.ex["detail"]:
            if any(all(abs(p[0] - x) < 220 and abs(p[1] - y) < 220 for p in pl) for x, y in cols):
                continue                                   # column strokes -> steel block
            if any(all(b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3] for p in pl) for b in boxes):
                self.count("detail_in_symbols_dropped")
                continue
            self.msp.add_lwpolyline(pl, dxfattribs={"layer": "FC-DETAIL"})
            self.count("detail_polylines")
        for pl in self.ex.get("fills", []):            # solid black (knitting machines, handles)
            if any(all(b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3] for p in pl) for b in boxes):
                continue
            h = self.msp.add_hatch(color=7, dxfattribs={"layer": "FC-DETAIL"})
            h.paths.add_polyline_path(pl, is_closed=True)
            self.count("detail_solids")
        for pl in self.ex["yellow"]:
            closed = len(pl) > 3 and math.dist(pl[0], pl[-1]) < 1
            self.msp.add_lwpolyline(pl[:-1] if closed else pl, close=closed, dxfattribs=dict(YELLOW))
            self.count("yellow_polylines")

    def symbols(self) -> None:
        for s in self.ex["symbols"]:
            name = SYMBOL_BLOCKS[s["role"]]
            x0, y0, x1, y1 = self.ext(name)
            bw, bh = x1 - x0, y1 - y0
            rot = 0.0
            if s["role"] in ("fire_extinguisher", "exit_sign") and (bw > bh) != (s["w"] > s["h"]):
                rot = 90.0
            size = max(s["w"], s["h"])
            self.place(name, (s["x"], s["y"]), scale=size / max(bw, bh), rotation=rot, layer="EVAC 1")
            self.count(s["role"])
        for a in self.ex["arrows"]:
            # library 'arrow' points along local -Y: rotation = direction + 90
            self.place("arrow", (a["x"], a["y"]), height=a["len"], rotation=(a["angle"] + 90) % 360,
                       layer="EVAC 1")
            self.count("arrows")

    def labels(self) -> None:
        h0 = self.text_h
        for g in group_labels(self.ex["texts"]):
            h = h0 * min(1.0, max(0.75, g["size_ratio"]))
            t = self.tag((g["kh"], g["en"]) if g["kh"] else ("", g["en"]) if g["en"] else (g["kh"], ""),
                         g["x"], g["y"], h=h)
            if g["rot"]:
                t.dxf.rotation = g["rot"]
        for t in self.ex["texts"]:
            if t["text"].isdigit() and t["font"].startswith("Times"):       # room numbers in circles
                e = self.msp.add_text(t["text"], height=t["h"] * 0.72, dxfattribs={"layer": "EVAC 1", "style": "Standard"})
                e.set_placement((t["x"], t["y"]), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
                self.count("room_numbers")
            elif _span_kind(t) == "other":
                th = t["w"] if t["rot"] % 180 == 90 else t["h"]              # bbox across the line
                e = self.msp.add_text(t["text"], height=max(th, 60) * 0.72, rotation=t["rot"],
                                      dxfattribs={"layer": "FC-DETAIL"})
                e.set_placement((t["x"], t["y"]), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
                self.count("small_texts")

    def tag(self, key_or_pair, x, y, h=None, layer="EVAC 1", width=None):
        kh, en = key_or_pair
        if kh and not en:
            h = h or self.text_h
            t = self.msp.add_mtext(r"\pxqc;{" + KH + kh + "}", dxfattribs={
                "layer": layer, "char_height": h, "attachment_point": 5, "width": (0.6 * len(kh) * 0.6 + 2) * h})
            t.dxf.insert = (x, y)
            self.count("tags")
            return t
        return super().tag((kh, en), x, y, h=h, layer=layer, width=width)

    # ------------------------------------------------------------------ legend / notes
    def legend(self):
        S, es = self.S, self.m["emergency_set"]
        items = [it for it in LEGEND if it[0] != "exit_sign"] + LEGEND_EXTRA
        ox, oy = 0.0, -60000.0
        h = self.text_h
        cell_w, row_h, ncol = 11000.0, 3400.0, 4
        rows = math.ceil(len(items) / ncol)
        t = self.msp.add_mtext(r"{\fLimon R1 L|b0|i0|c0|p2;smÁal;³}" + r"\P{" + EN + "Legend}",
                               dxfattribs={"layer": "EVAC 1", "char_height": h * 1.3, "attachment_point": 4})
        t.dxf.insert = (ox + 300, oy + row_h * (rows - 1) / 2 + row_h * 0.5)
        blocks = {**es["blocks"], **SYMBOL_BLOCKS}
        for i, (key, kh, en) in enumerate(items):
            c, r = i % ncol, i // ncol
            x = ox + 5000 + c * cell_w
            y = oy + row_h * (rows - 1 - r)
            if key == "route":
                for dy in (-450, 450):
                    self.msp.add_line((x - 1000, y + dy), (x + 1000, y + dy), dxfattribs=dict(YELLOW))
                self.place(blocks["arrow"], (x, y), height=600, rotation=90, layer="EVAC 1")
            else:
                rot = 90 if key == "arrow" else 0
                self.place(blocks[key], (x, y), height=self.m["legend_symbol_paper_mm"].get(key, 3.0) * S,
                           rotation=rot, layer="EVAC 1")
            m = self.msp.add_mtext("{" + KH + kh + r"\P" + EN + en + "}",
                                   dxfattribs={"layer": "EVAC 1", "char_height": h, "attachment_point": 4})
            m.dxf.insert = (x + 1700, y)
        self.legend_box = (ox, oy - row_h * 0.6, ox + 5000 + ncol * cell_w, oy + row_h * (rows - 0.4))
        rows = [f"{r['no']} {r['en']}" for r in self.ex.get("legend_rows", [])]
        half = (len(rows) + 1) // 2
        self.notes = self.m["notes"] + ([";  ".join(rows[:half]), ";  ".join(rows[half:])] if rows else [])
        return self.legend_box

    def fit_scale(self) -> None:
        self.dim_shift()
        super().fit_scale()

    def dim_shift(self) -> None:
        """Grid chains below / right of everything drawn (annex rooms sit outside the grid)."""
        X, Y, tb = self.X, self.Y, self.m["walls"]["boundary"]["thickness"]
        inside = [p for pl in self.ex["detail"] for p in pl
                  if X[0] - 300 <= p[0] <= X[-1] + 300 and Y[0] - 8000 <= p[1] <= Y[-1] + 300]
        low = min([Y[0] - tb / 2] + [p[1] for p in inside])
        right = max([X[-1] + tb / 2] + [p[0] for p in inside if Y[0] <= p[1] <= Y[-1]])
        self._dim_shift = (Y[0] - tb / 2 - low, right - (X[-1] + tb / 2))

    def extents(self):
        x0, y0, x1, y1 = self._extents_detail()
        sy, sx = getattr(self, "_dim_shift", (0.0, 0.0))
        return (x0, min(y0, self.Y[0] - 5400 - sy), max(x1, self.X[-1] + self.dim_right[1] + 1000 + sx), y1)


def _sheet_number(b: PdfBuilder) -> None:
    lay = b.doc.layouts.get(b.m["sheet"]["layout"])
    for e in lay.query("MTEXT"):
        if e.text.endswith(";02}") and "Times New Roman" in e.text:
            e.text = e.text[:-3] + b.m["project"]["sheet_no"] + "}"


def build(model_path: Path, base: Path = BASE_DXF, out_dir: Path = ROOT / "OUTPUT" / "DXF") -> Path:
    model = json.loads(model_path.read_text(encoding="utf-8"))
    ex = json.loads((model_path.parent / model["extract"]).read_text(encoding="utf-8"))
    doc = ezdxf.readfile(base)
    b = PdfBuilder(doc, model, ex)
    b.prepare()
    b.fit_scale()
    b.grid()
    b.columns()
    b.walls()
    b.detail()
    b.symbols()
    b.labels()
    b.dimensions()
    b.legend()
    b.sheet()
    _sheet_number(b)
    out_dir.mkdir(parents=True, exist_ok=True)
    pid = model["project"]["id"]
    out = out_dir / f"{pid}_production.dxf"
    doc.saveas(out)
    b.report["model"] = str(model_path.relative_to(ROOT))
    b.report["calibration"] = ex["calibration"]
    (out_dir / f"{pid}_build_report.json").write_text(json.dumps(b.report, indent=1), encoding="utf-8")
    log.info("wrote %s  %s", out, b.report["counts"])
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--base", type=Path, default=BASE_DXF)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    build(a.model.resolve(), a.base.resolve())


if __name__ == "__main__":
    main()
