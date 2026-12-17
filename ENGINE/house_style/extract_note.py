"""Cut the user's pasted safety-legend note out of an edited DWG copy (as DXF) into a reusable asset DXF.

Usage: python -m ENGINE.house_style.extract_note --dxf <user.dxf> --window x0 y0 x1 y1 --out <asset.dxf>
Entities whose bounding-box centre lies in the window are copied (with their blocks, layers, styles)
and moved so the window's lower-left corner of their joint extents sits at (0, 0).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import ezdxf
import ezdxf.bbox
from ezdxf import xref


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", type=Path, required=True)
    ap.add_argument("--window", type=float, nargs=4, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    x0, y0, x1, y1 = a.window
    src = ezdxf.readfile(a.dxf)
    sel = []
    for e in src.modelspace():
        b = ezdxf.bbox.extents([e], fast=True)
        if b.has_data and x0 < b.center.x < x1 and y0 < b.center.y < y1:
            sel.append(e)
    ext = ezdxf.bbox.extents(sel, fast=False)
    dst = ezdxf.new("R2018", units=4)
    keep = {id(e) for e in sel}
    xref.load_modelspace(src, dst, filter_fn=lambda e: id(e) in keep)
    for e in dst.modelspace():
        e.translate(-ext.extmin.x, -ext.extmin.y, 0)
    dst.saveas(a.out)
    info = {"source": str(a.dxf), "window": a.window, "entities": len(sel),
            "size_mm": [round(ext.size.x), round(ext.size.y)]}
    a.out.with_suffix(".json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(info)


if __name__ == "__main__":
    main()
