"""Read a house-style drawing (DXF written by AutoCAD) and record how it is drawn.

What it measures, per sheet viewport window and for the whole file:
- sheets: paper layouts, paper size, plotter, viewport scale and the model-space window
  each viewport shows (window = view target + view centre; size = viewport size x scale);
- layers actually used (colour, linetype, lineweight, plot flag, entity count);
- hatches (layer, pattern, scale, angle) -> wall / column / roof conventions;
- blocks inserted (count, layers, typical scale & rotation, definition size, and whether
  the geometry sits far from the base point, which changes how a block must be inserted);
- text: MTEXT inline fonts (Khmer Limon vs Latin), heights, dimension styles used.

Everything here is SOURCE evidence. Interpreting a block as "steel column" etc. is done
in DATA/house_style.json and stays INFERRED until the user confirms it.

Usage:  python -m ENGINE.house_style.profile --dxf <file.dxf> --name sein
        python -m ENGINE.house_style.profile --dwg <file.dwg> --name sein   (converts first)
"""
from __future__ import annotations

import argparse
import collections
import json
import logging
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import ezdxf
from ezdxf import bbox
from ezdxf.document import Drawing

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "DATA" / "house_style"


@dataclass(frozen=True)
class Window:
    """Model-space rectangle shown by a paper-space viewport (mm)."""
    layout: str
    scale: float            # 1:scale
    cx: float
    cy: float
    width: float
    height: float
    paper_cx: float
    paper_cy: float
    paper_w: float
    paper_h: float

    @property
    def box(self) -> tuple[float, float, float, float]:
        return (self.cx - self.width / 2, self.cy - self.height / 2,
                self.cx + self.width / 2, self.cy + self.height / 2)


def viewport_windows(doc: Drawing, min_scale: float = 2.0) -> list[Window]:
    """Drawing viewports (scale > min_scale) of every paper layout, largest first per layout.

    Skips the layout's own paper viewport (scale 1). Raises on twisted or non-plan views,
    which this extractor does not handle."""
    wins: list[Window] = []
    for lay in doc.layouts:
        if lay.name == "Model":
            continue
        for vp in lay.query("VIEWPORT"):
            d = vp.dxf
            if not d.height or not d.view_height:
                continue
            scale = d.view_height / d.height
            if scale <= min_scale:
                continue
            if abs(d.get("view_twist_angle", 0.0)) > 1e-9:
                raise ValueError(f"layout {lay.name}: twisted viewport not supported")
            vdir = d.get("view_direction_vector", (0, 0, 1))
            if abs(vdir[0]) > 1e-9 or abs(vdir[1]) > 1e-9:
                raise ValueError(f"layout {lay.name}: non-plan viewport not supported")
            tgt = d.get("view_target_point", (0, 0, 0))
            wins.append(Window(lay.name, round(scale, 3),
                               tgt[0] + d.view_center_point[0], tgt[1] + d.view_center_point[1],
                               d.width * scale, d.height * scale,
                               d.center[0], d.center[1], d.width, d.height))
    wins.sort(key=lambda w: (w.layout, -w.paper_w * w.paper_h))
    return wins


def entity_box(e, cache: bbox.Cache | None = None):
    try:
        b = bbox.extents([e], fast=True, cache=cache)
    except Exception:          # proxy / broken entity: no extents
        return None
    return b if b.has_data else None


def entities_in(doc: Drawing, box: tuple[float, float, float, float]) -> list:
    """Model-space entities whose extents touch `box` (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    cache = bbox.Cache()
    hits = []
    for e in doc.modelspace():
        b = entity_box(e, cache)
        if b and not (b.extmax.x < x0 or b.extmin.x > x1 or b.extmax.y < y0 or b.extmin.y > y1):
            hits.append(e)
    return hits


def layer_usage(doc: Drawing, ents: Iterable) -> list[dict]:
    count = collections.Counter(e.dxf.layer for e in ents)
    rows = []
    for name, n in count.most_common():
        lay = doc.layers.get(name) if doc.layers.has_entry(name) else None
        rows.append({
            "layer": name, "entities": n,
            "color": lay.dxf.color if lay else None,
            "true_color": lay.dxf.get("true_color") if lay else None,
            "linetype": lay.dxf.linetype if lay else None,
            "lineweight": lay.dxf.get("lineweight") if lay else None,
            "plot": bool(lay.dxf.get("plot", 1)) if lay else None,
        })
    return rows


def hatch_usage(ents: Iterable) -> list[dict]:
    c = collections.Counter()
    for e in ents:
        if e.dxftype() == "HATCH":
            c[(e.dxf.layer, e.dxf.pattern_name, round(e.dxf.pattern_scale, 3),
               round(e.dxf.pattern_angle % 180, 1), e.dxf.get("color", 256))] += 1
    return [{"layer": k[0], "pattern": k[1], "scale": k[2], "angle": k[3], "color": k[4], "count": n}
            for k, n in c.most_common()]


def block_geometry(doc: Drawing, name: str) -> dict:
    """Size of a block definition and where its geometry sits relative to the base point."""
    blk = doc.blocks.get(name)
    if blk is None:
        return {"defined": False}
    b = bbox.extents(blk, fast=True)
    if not b.has_data:
        return {"defined": True, "empty": True}
    w, h = b.size.x, b.size.y
    cx, cy = b.center.x, b.center.y
    far = math.hypot(cx, cy) > 2 * max(w, h, 1e-9)
    return {"defined": True, "width": round(w, 1), "height": round(h, 1),
            "geom_centre": [round(cx, 1), round(cy, 1)], "far_from_base": far,
            "base_point": [round(v, 1) for v in blk.block.dxf.base_point][:2],
            "attdefs": [a.dxf.tag for a in blk.query("ATTDEF")],
            "is_anonymous": name.startswith("*"),
            "layers_inside": sorted({e.dxf.layer for e in blk})}


def block_usage(doc: Drawing, ents: Iterable, top: int = 60) -> list[dict]:
    by_name: dict[str, list] = collections.defaultdict(list)
    for e in ents:
        if e.dxftype() == "INSERT":
            by_name[e.dxf.name].append(e)
    rows = []
    for name, ins in sorted(by_name.items(), key=lambda kv: -len(kv[1]))[:top]:
        scales = collections.Counter((round(abs(i.dxf.xscale), 3), round(i.dxf.rotation % 360, 1)) for i in ins)
        rows.append({"block": name, "count": len(ins),
                     "layers": dict(collections.Counter(i.dxf.layer for i in ins)),
                     "mirrored": sum(1 for i in ins if i.dxf.xscale * i.dxf.yscale < 0),
                     "common_scale_rot": [[s, r, n] for (s, r), n in scales.most_common(4)],
                     **block_geometry(doc, name)})
    return rows


_FONT = re.compile(r"\\f([^|;]+)")


def text_usage(ents: Iterable) -> dict:
    fonts, heights, styles = collections.Counter(), collections.Counter(), collections.Counter()
    for e in ents:
        t = e.dxftype()
        if t == "MTEXT":
            for f in _FONT.findall(e.text):
                fonts[f.strip()] += 1
            heights[(e.dxf.layer, round(e.dxf.char_height))] += 1
            styles[e.dxf.style] += 1
        elif t == "TEXT":
            heights[(e.dxf.layer, round(e.dxf.height))] += 1
            styles[e.dxf.style] += 1
    return {"inline_fonts": dict(fonts.most_common()),
            "heights": [[k[0], k[1], n] for k, n in heights.most_common(12)],
            "styles": dict(styles)}


def dimension_usage(doc: Drawing, ents: Iterable) -> list[dict]:
    used = collections.Counter(e.dxf.dimstyle for e in ents if e.dxftype() == "DIMENSION")
    rows = []
    for name, n in used.most_common():
        d = doc.dimstyles.get(name)
        keys = ["dimscale", "dimtxt", "dimasz", "dimblk", "dimexe", "dimexo", "dimgap", "dimtad", "dimdec", "dimtxsty"]
        rows.append({"dimstyle": name, "count": n, **({k: d.dxf.get(k) for k in keys} if d else {})})
    return rows


def type_counts(ents: Iterable) -> dict:
    return dict(collections.Counter(e.dxftype() for e in ents).most_common())


def sheet_setup(doc: Drawing) -> list[dict]:
    rows = []
    for lay in doc.layouts:
        if lay.name == "Model":
            continue
        d = lay.dxf_layout.dxf
        title = [i.dxf.name for i in lay.query("INSERT")]
        rows.append({"layout": lay.name, "paper": d.get("paper_size"),
                     "plotter": d.get("plot_configuration_file"),
                     "plot_style": d.get("current_style_sheet") or None,
                     "paper_space_blocks": title,
                     "texts": [e.text[:80] for e in lay.query("MTEXT")][:12]})
    return rows


def profile(doc: Drawing, source: str) -> dict:
    """Whole-file and per-viewport style profile (SOURCE evidence only)."""
    h = doc.header
    wins = viewport_windows(doc)
    sheets = []
    for w in wins:
        ents = entities_in(doc, w.box)
        log.info("layout %s 1:%s -> %d entities", w.layout, w.scale, len(ents))
        sheets.append({"window": asdict(w), "entity_types": type_counts(ents),
                       "layers": layer_usage(doc, ents), "hatches": hatch_usage(ents),
                       "blocks": block_usage(doc, ents), "text": text_usage(ents),
                       "dimensions": dimension_usage(doc, ents)})
    return {
        "source": source, "status": "SOURCE", "dxfversion": doc.dxfversion,
        "header": {k: h.get(k) for k in ["$INSUNITS", "$MEASUREMENT", "$LTSCALE", "$PSLTSCALE",
                                         "$DIMSCALE", "$DIMSTYLE", "$TEXTSTYLE"]},
        "layer_table_size": len(doc.layers), "block_table_size": len(doc.blocks),
        "text_styles": [[s.dxf.name, s.dxf.font, round(s.dxf.width, 3)] for s in doc.styles],
        "sheet_setup": sheet_setup(doc), "viewports": sheets,
    }


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--dxf", type=Path)
    src.add_argument("--dwg", type=Path)
    ap.add_argument("--name", required=True, help="short id, e.g. sein / hkmeitai")
    ap.add_argument("--work", type=Path, default=ROOT / "OUTPUT" / "WORK" / "dwg2dxf")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if a.dwg:
        from ENGINE.house_style.dwg_convert import dwg_to_dxf
        dxf = dwg_to_dxf(a.dwg, a.work)
        source = str(a.dwg)
    else:
        dxf, source = a.dxf, str(a.dxf)
    doc = ezdxf.readfile(dxf)
    data = profile(doc, source)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{a.name}_profile.json"
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    log.info("wrote %s", out)
    return out


if __name__ == "__main__":
    main()
