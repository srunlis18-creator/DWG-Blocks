"""DXF -> native DWG (AutoCAD 2023 accoreconsole) + plot one paper-space layout to PDF + PNG preview.

Headless: never touches a running acad.exe. Works on the given DXF (generated file, not an input).
The layout's own page setup is ignored; the plot is forced to DWG To PDF.pc3, ISO full bleed A3,
landscape, layout extents 1:1, no plot-style table (colour plot, house practice).

Usage:
    python AUTOCAD/dxf_to_dwg_plot.py --dxf OUTPUT/DXF/IMG1787_production.dxf --layout 2 --name IMG1787_production
Writes OUTPUT/DWG/<name>.dwg, OUTPUT/PDF/<name>_layout<layout>.pdf, OUTPUT/PREVIEW/<name>_layout<layout>.png
and OUTPUT/WORK/acad/<name>.log (console transcript).
"""
from __future__ import annotations

import os
import argparse
import subprocess
from pathlib import Path

import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
ACCORE = Path(os.environ.get("ACCORE_EXE", r"C:\Program Files\Autodesk\AutoCAD 2023\accoreconsole.exe"))  # override per machine
PAPER = "ISO full bleed A3 (420.00 x 297.00 MM)"


def script(dwg: Path, pdf: Path | list, layout: str | list) -> str:
    layouts = layout if isinstance(layout, list) else [layout]
    pdfs = pdf if isinstance(pdf, list) else [pdf]
    lines = [
        '(setvar "FILEDIA" 0)', '(setvar "CMDDIA" 0)', '(setvar "BACKGROUNDPLOT" 0)',
        "_.AUDIT", "_Y",
        "_.SAVEAS", "2018", f'"{dwg.as_posix()}"',
    ]
    for lay, pf in zip(layouts, pdfs):
        lines += [
            f'(setvar "CTAB" "{lay}")',
            "_.-PLOT", "_Y", lay, "DWG To PDF.pc3", PAPER, "_M", "_L", "_N",
            "_L",            # plot area: Layout
            "1:1", "0,0",    # scale, offset
            "_Y", ".",       # plot with plot styles / table: none
            "_Y", "_N", "_N", "_N",   # lineweights, scale lw, paper space last, hide
            f'"{pf.as_posix()}"', "_N", "_Y",
        ]
    lines += ([f'(setvar "CTAB" "{layouts[0]}")'] if layouts else []) + ["_.QSAVE", "_.QUIT", "_Y", ""]
    return "\r\n".join(lines)


def run_set(dxf: Path, layouts: list[str], name: str, timeout_s: int = 1800) -> dict:
    """One DWG with several layouts -> OUTPUT/DWG/<name>.dwg + ONE multi-page OUTPUT/PDF/<name>.pdf
    (pages in layout order) + a PNG preview per page (OUTPUT/PREVIEW/<name>_<layout>.png)."""
    dwg = ROOT / "OUTPUT" / "DWG" / f"{name}.dwg"
    pdf = ROOT / "OUTPUT" / "PDF" / f"{name}.pdf"
    work = ROOT / "OUTPUT" / "WORK" / "acad"
    for d in (dwg.parent, pdf.parent, work, ROOT / "OUTPUT" / "PREVIEW"):
        d.mkdir(parents=True, exist_ok=True)
    parts = [work / f"{name}__{lay}.pdf" for lay in layouts]          # per-layout plots (work files)
    for f in [dwg, *([pdf] if parts else []), *parts]:
        if f.exists():
            f.unlink()        # generated outputs only
    scr = work / f"{name}.scr"
    scr.write_bytes(script(dwg, parts, layouts).encode("utf-8"))
    r = subprocess.run([str(ACCORE), "/i", str(dxf.resolve()), "/s", str(scr), "/l", "en-US"],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout_s)
    text = r.stdout.decode("utf-16-le", errors="ignore").replace("\x00", "")
    (work / f"{name}.log").write_text(text, encoding="utf-8")
    res = {"returncode": r.returncode, "dwg": dwg.exists(), "log": str(work / f"{name}.log"),
           "plotted": [p.name for p in parts if p.exists()]}
    if dwg.exists():
        res["dwg_bytes"] = dwg.stat().st_size
        res["dwg_header"] = dwg.read_bytes()[:6].decode("ascii", "ignore")
    if parts and all(p.exists() for p in parts):
        out = fitz.open()
        for p in parts:
            out.insert_pdf(fitz.open(p))
        out.save(pdf)
        res["pdf"], res["pdf_pages"] = str(pdf), out.page_count
        res["png"] = []
        for lay, page in zip(layouts, fitz.open(pdf)):
            png = ROOT / "OUTPUT" / "PREVIEW" / f"{name}_{lay}.png"
            page.get_pixmap(dpi=150).save(png)
            res["png"].append(str(png))
    return res


def run(dxf: Path, layout: str, name: str, timeout_s: int = 900) -> dict:
    dwg = ROOT / "OUTPUT" / "DWG" / f"{name}.dwg"
    pdf = ROOT / "OUTPUT" / "PDF" / f"{name}_layout{layout}.pdf"
    png = ROOT / "OUTPUT" / "PREVIEW" / f"{name}_layout{layout}.png"
    work = ROOT / "OUTPUT" / "WORK" / "acad"
    for d in (dwg.parent, pdf.parent, png.parent, work):
        d.mkdir(parents=True, exist_ok=True)
    for f in (dwg, pdf):
        if f.exists():
            f.unlink()        # generated outputs only
    scr = work / f"{name}.scr"
    scr.write_bytes(script(dwg, pdf, layout).encode("utf-8"))
    r = subprocess.run([str(ACCORE), "/i", str(dxf.resolve()), "/s", str(scr), "/l", "en-US"],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout_s)
    text = r.stdout.decode("utf-16-le", errors="ignore").replace("\x00", "")
    (work / f"{name}.log").write_text(text, encoding="utf-8")
    res = {"returncode": r.returncode, "dwg": dwg.exists(), "pdf": pdf.exists(), "log": str(work / f"{name}.log")}
    if dwg.exists():
        res["dwg_bytes"] = dwg.stat().st_size
        res["dwg_header"] = dwg.read_bytes()[:6].decode("ascii", "ignore")
    if pdf.exists():
        doc = fitz.open(pdf)
        p = doc[0]
        res["pdf_pages"] = doc.page_count
        res["pdf_size_mm"] = [round(p.rect.width / 72 * 25.4), round(p.rect.height / 72 * 25.4)]
        p.get_pixmap(dpi=150).save(png)
        res["png"] = str(png)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", type=Path, required=True)
    ap.add_argument("--layout", default="2")
    ap.add_argument("--layouts", help="comma list: plot every layout into one multi-page PDF")
    ap.add_argument("--no-plot", action="store_true",
                    help="DWG only (user rule 2026-12-15: plot only when the user confirms the work is done)")
    ap.add_argument("--name", required=True)
    a = ap.parse_args()
    if a.no_plot:
        print(run_set(a.dxf, [], a.name))
    elif a.layouts:
        print(run_set(a.dxf, a.layouts.split(","), a.name))
    else:
        print(run(a.dxf, a.layout, a.name))


if __name__ == "__main__":
    main()
