"""Stage-2 DXF writer: grid, bubbles, grid dimensions, columns, perimeter walls.

DXF is an intermediate format (CLAUDE.md): native DWG comes from AutoCAD in Stage 6.

Usage (project root):
    .venv\\Scripts\\python -m ENGINE.dxf_writer.writer                 # prototype (default)
    .venv\\Scripts\\python -m ENGINE.dxf_writer.writer --mode issue    # refuses while items are open
"""
from __future__ import annotations

import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path

import ezdxf
from ezdxf.document import Drawing
from ezdxf.layouts import Modelspace

from ENGINE.model.loader import blocking_refs, load, require_issue_ready
from ENGINE.model.schema import ProductionBuilding, Tracked

from . import standards as S
from .shapes import column_outline, wall_outline

log = logging.getLogger("dxf_writer")
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "OUTPUT" / "DXF" / "stage2_production_grid_columns_walls.dxf"


# ----------------------------------------------------------------- setup
def new_document() -> Drawing:
    doc = ezdxf.new("R2018", setup=True, units=4)            # 4 = millimetres
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LTSCALE"] = 1.0
    doc.header["$PSLTSCALE"] = 1
    doc.appids.add(S.APPID)
    for spec in S.LAYERS.values():
        doc.layers.add(spec.name, color=spec.color, linetype=spec.linetype,
                       lineweight=spec.lineweight).dxf.plot = int(spec.plot)
    doc.styles.add(S.TEXTSTYLE, font=S.TEXT_FONT)
    ds = doc.dimstyles.new(S.DIMSTYLE)
    ds.dxf.dimscale = S.ANNOTATION_SCALE
    ds.dxf.dimtxt = S.PAPER["dim_text"]
    ds.dxf.dimtxsty = S.TEXTSTYLE
    ds.dxf.dimtsz = 1.5                  # oblique ticks instead of arrows
    ds.dxf.dimasz = 1.5
    ds.dxf.dimexo = 1.5
    ds.dxf.dimexe = 1.5
    ds.dxf.dimgap = 1.0
    ds.dxf.dimdec = 0
    ds.dxf.dimtad = 1                    # text above dimension line
    ds.dxf.dimtix = 1                    # force text between extension lines
    ds.dxf.dimtih = 0
    ds.dxf.dimtoh = 0
    ds.dxf.dimclrd = 256                 # BYLAYER
    ds.dxf.dimclre = 256
    return doc


def _tag(entity, element_id: str, status: str, refs: list[str]) -> None:
    """Attach provenance so QC (and AutoCAD users) can trace every entity."""
    entity.set_xdata(S.APPID, [(1000, element_id), (1000, status), (1000, ",".join(refs))])


def _ltscale_for(doc: Drawing, linetype: str) -> float:
    tags = doc.linetypes.get(linetype).pattern_tags.tags
    pattern_len = next(t.value for t in tags if t.code == 40)   # group 40 = total pattern length
    if pattern_len <= 0:
        raise ValueError(f"Linetype {linetype} has no pattern length")
    return S.model(S.PAPER["linetype_pattern"]) / pattern_len


# ----------------------------------------------------------------- grid
def bubble_radius(m: ProductionBuilding, fill: float = 0.45) -> float:
    """Standard bubble size, shrunk so adjacent bubbles never overlap on the tightest bay."""
    spacings = [b - a for g in (m.grid_x.coords, m.grid_y.coords) for a, b in zip(g, g[1:])]
    return min(S.model(S.PAPER["bubble_radius"]), fill * min(spacings))


def draw_grid(msp: Modelspace, m: ProductionBuilding, doc: Drawing) -> None:
    gx, gy = m.grid_x.coords, m.grid_y.coords
    over = S.model(S.PAPER["dim_offset_2"] + S.PAPER["grid_overrun"])
    r = bubble_radius(m)
    th = min(S.model(S.PAPER["bubble_text"]), r * 1.1)
    lts = _ltscale_for(doc, "CENTER")
    for axis, grid, lo, hi in (("x", m.grid_x, gy[0], gy[-1]), ("y", m.grid_y, gx[0], gx[-1])):
        status = grid.eff().value
        for line in grid.lines:
            c = line.coord_mm
            p0, p1 = ((c, lo - over), (c, hi + over)) if axis == "x" else ((lo - over, c), (hi + over, c))
            ln = msp.add_line(p0, p1, dxfattribs={"layer": "S-GRID", "ltscale": lts})
            _tag(ln, f"GRID-{line.label}", status, grid.register_refs)
            # bubbles at both ends
            for end, sign in ((p0, -1), (p1, 1)):
                centre = (end[0], end[1] + sign * r) if axis == "x" else (end[0] + sign * r, end[1])
                circ = msp.add_circle(centre, r, dxfattribs={"layer": "S-GRID-BUBL"})
                _tag(circ, f"GRID-{line.label}", status, grid.register_refs)
                txt = msp.add_text(line.label, height=th, dxfattribs={"layer": "S-GRID-IDEN", "style": S.TEXTSTYLE})
                txt.set_placement(centre, align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
                _tag(txt, f"GRID-{line.label}", status, grid.register_refs)


def draw_grid_dims(msp: Modelspace, m: ProductionBuilding) -> None:
    gx, gy = m.grid_x.coords, m.grid_y.coords
    d1, d2 = S.model(S.PAPER["dim_offset_1"]), S.model(S.PAPER["dim_offset_2"])
    attrs = {"layer": "S-GRID-DIMS"}
    # X chains above (north) the building; Y chains on the east side.
    for coords, base_off, angle, fixed in ((gx, gy[-1], 0, "y"), (gy, gx[-1], 90, "x")):
        for off, pairs in ((d1, list(zip(coords, coords[1:]))), (d2, [(coords[0], coords[-1])])):
            for a, b in pairs:
                if fixed == "y":
                    p1, p2, base = (a, base_off), (b, base_off), (a, base_off + off)
                else:
                    p1, p2, base = (base_off, a), (base_off, b), (base_off + off, a)
                dim = msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle=S.DIMSTYLE, dxfattribs=attrs)
                dim.render()


# ----------------------------------------------------------------- members
def _hatch(msp: Modelspace, pts, layer: str, pattern: tuple[str, float], tracked: Tracked, eid: str) -> None:
    h = msp.add_hatch(dxfattribs={"layer": layer})
    name, scale = pattern
    if name == "SOLID":
        h.set_solid_fill(color=256)
    else:
        h.set_pattern_fill(name, scale=scale)
    h.paths.add_polyline_path(pts, is_closed=True)
    _tag(h, eid, tracked.eff().value, tracked.register_refs)


def draw_columns(msp: Modelspace, m: ProductionBuilding) -> None:
    for c in m.columns:
        steel = c.kind == "STEEL_H"
        layer = "S-COLS-STEL" if steel else "S-COLS-CONC"
        pts = column_outline(c)
        pl = msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})
        _tag(pl, c.id, c.eff().value, c.register_refs)
        _hatch(msp, pts, layer + "-PATT", S.STEEL_HATCH if steel else S.CONC_HATCH, c, c.id)


def draw_walls(msp: Modelspace, m: ProductionBuilding) -> None:
    for w in m.walls:
        pts = wall_outline(w)
        pl = msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "A-WALL-EXTR"})
        _tag(pl, w.id, w.eff().value, w.register_refs)
        _hatch(msp, pts, "A-WALL-EXTR-PATT", S.WALL_HATCH, w, w.id)


# ----------------------------------------------------------------- review annotation
def draw_status(msp: Modelspace, m: ProductionBuilding, open_refs: list[str], mode: str) -> None:
    th = S.model(S.PAPER["status_text"])
    r = S.model(4.0)
    gx, gy = m.grid_x.coords, m.grid_y.coords
    for mk in m.markers:
        msp.add_circle((mk.x_mm, mk.y_mm), r, dxfattribs={"layer": "Z-STATUS"})
        t = msp.add_mtext(f"{mk.text}\\P[{', '.join(mk.register_refs)}]",
                          dxfattribs={"layer": "Z-STATUS", "char_height": th, "style": S.TEXTSTYLE})
        on_east = abs(mk.x_mm - gx[-1]) < 1.0      # label inward so it never hits the east dimensions
        t.set_location((mk.x_mm - r * 1.2 if on_east else mk.x_mm + r * 1.2, mk.y_mm),
                       attachment_point=6 if on_east else 4)
    stamp = "PROTOTYPE - NOT APPROVED - NOT FOR CONSTRUCTION" if mode == "prototype" else "FOR REVIEW"
    wm = msp.add_text(stamp, height=S.model(S.PAPER["watermark_text"]),
                      dxfattribs={"layer": "Z-WATERMARK", "style": S.TEXTSTYLE})
    wm.set_placement(((gx[0] + gx[-1]) / 2, gy[-1] + S.model(45)), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    lines = [f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC from DATA/geometry_proposal.json",
             "Units: mm. Origin: grid 1/A. Defaults labelled; nothing structural is verified.",
             *m.notes,
             "Open register items: " + (", ".join(open_refs) if open_refs else "none")]
    note = msp.add_mtext("\\P".join(lines), dxfattribs={"layer": "Z-STATUS", "char_height": th, "style": S.TEXTSTYLE,
                                                         "width": S.model(200)})
    below_bubbles = S.PAPER["dim_offset_2"] + S.PAPER["grid_overrun"] + 2 * S.PAPER["bubble_radius"] + 4
    note.set_location((gx[0], gy[0] - S.model(below_bubbles)), attachment_point=1)


# ----------------------------------------------------------------- entry
def build(model: ProductionBuilding, register: dict, out: Path, mode: str = "prototype") -> dict:
    if mode not in ("prototype", "issue"):
        raise ValueError("mode must be 'prototype' or 'issue'")
    if mode == "issue":
        require_issue_ready(model, register)
    open_refs = blocking_refs(model, register)
    doc = new_document()
    msp = doc.modelspace()
    draw_grid(msp, model, doc)
    draw_grid_dims(msp, model)
    draw_walls(msp, model)
    draw_columns(msp, model)
    draw_status(msp, model, open_refs, mode)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(out)
    log.info("Wrote %s (%s mode, %d open blocking refs)", out, mode, len(open_refs))
    return {"path": str(out), "mode": mode, "open_blocking_refs": open_refs}


def main() -> None:
    ap = argparse.ArgumentParser(description="Stage-2 DXF: grid / columns / walls")
    ap.add_argument("--mode", choices=["prototype", "issue"], default="prototype")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("ezdxf").setLevel(logging.WARNING)
    model, register = load()
    build(model, register, args.out, args.mode)


if __name__ == "__main__":
    main()
