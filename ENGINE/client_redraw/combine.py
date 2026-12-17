"""Combine the site sheet and the floor sheets of a project into ONE drawing (one layout per sheet).

User rule 2026-12-15: "All files 1F, 2F, Overall plan together in one file" - no more one-DWG-per-sheet.
Each sheet DXF is built as before (OUTPUT/DXF/<id>_SITE.dxf, <id>_1F.dxf, <id>_2F.dxf, intermediates). This
script shifts every floor's model space to its own x band (the site stays at the building coordinates),
moves the floor's main viewport view by the same amount, and loads model space + its paper-space layout
into the site drawing. Layout names = sheet number + title ("01-SITE", "02-1F", "03-2F").

Usage:
    python -m ENGINE.client_redraw.combine --model DATA/projects/KH_FACTORY_0821/model.json
Writes OUTPUT/DXF/<id>.dxf (+ <id>_combine_report.json)
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import ezdxf
from ezdxf import xref
from ezdxf.math import Matrix44

from ENGINE.factory_from_sketch.build import ROOT

log = logging.getLogger(__name__)
BAND = 1_000_000.0               # model-space x shift per floor (1 km: clear of the site + park context)
SKIP_LAYOUT_ATTRS = {"handle", "owner", "name", "block_record_handle", "taborder", "viewport"}


def shift(doc, layout: str, dx: float) -> int:
    m = Matrix44.translate(dx, 0, 0)
    n = 0
    for e in doc.modelspace():
        e.transform(m)
        if e.dxftype() == "DIMENSION":
            e.override().render()                 # rebuild the dimension block at the new place
        n += 1
    for vp in doc.layouts.get(layout).query("VIEWPORT"):
        if vp.dxf.get("id", 0) == 1:
            continue                              # paper-space overall viewport
        c = vp.dxf.view_center_point
        vp.dxf.view_center_point = (c.x + dx, c.y, 0)
    return n


def combine(model_path: Path, out_dir: Path = ROOT / "OUTPUT" / "WORK" / "dxf") -> Path:
    model = json.loads(model_path.read_text(encoding="utf-8"))
    pid = model["project"]["id"]
    site = out_dir / f"{pid}_SITE.dxf"
    doc = ezdxf.readfile(site)
    report = {"sheets": []}
    site_lay = next(l.name for l in doc.layouts if l.name != "Model")
    doc.layouts.rename(site_lay, "01-SITE")
    doc.layouts.get("01-SITE").dxf_layout.dxf.taborder = 1
    report["sheets"].append({"layout": "01-SITE", "from": site.name, "dx": 0})
    floors = sorted(model["floors"], key=lambda f: model["floors"][f]["sheet_no"])
    for k, fl in enumerate(floors, start=1):
        src_path = out_dir / f"{pid}_{fl}.dxf"
        src = ezdxf.readfile(src_path)
        src_lay = next(l.name for l in src.layouts if l.name != "Model")
        dx = BAND * k
        n = shift(src, src_lay, dx)
        xref.load_modelspace(src, doc, conflict_policy=xref.ConflictPolicy.KEEP)
        name = f"{model['floors'][fl]['sheet_no']}-{fl}"
        before = {l.name for l in doc.layouts}
        xref.load_paperspace(src.layouts.get(src_lay), doc, conflict_policy=xref.ConflictPolicy.KEEP)
        new = next(l for l in doc.layouts if l.name not in before)
        doc.layouts.rename(new.name, name)
        lay = doc.layouts.get(name)
        attrs = {a: v for a, v in src.layouts.get(src_lay).dxf_layout.dxfattribs().items()
                 if a not in SKIP_LAYOUT_ATTRS and not a.endswith("handle")}   # no source-doc handles
        lay.dxf_layout.update_dxf_attribs(attrs)
        lay.dxf_layout.dxf.taborder = k + 1
        report["sheets"].append({"layout": name, "from": src_path.name, "dx": dx, "model_entities": n})
        log.info("%s -> layout %s (dx %.0f, %d entities)", src_path.name, name, dx, n)
    out = out_dir / f"{pid}.dxf"
    doc.saveas(out)
    report["layouts"] = [l.name for l in doc.layouts]
    (out_dir / f"{pid}_combine_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    log.info("wrote %s  layouts %s", out, report["layouts"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", type=Path, required=True)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    combine(a.model.resolve())


if __name__ == "__main__":
    main()
